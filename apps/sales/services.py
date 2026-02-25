"""
Camada de serviços do módulo de Vendas.

Seguindo o Django Styleguide (hacksoftware), toda lógica de negócio
que envolve múltiplos models ou efeitos colaterais deve residir aqui,
NUNCA nas views.

As views ficam responsáveis apenas por:
- Autenticação/autorização
- Serialização de request/response
- Chamar o serviço adequado

Funções:
- proposal_build_sizing: dimensionamento automático a partir do custo do lead
- proposal_accept: aceita proposta, transiciona lead, cria contrato
- proposal_change_status: muda status da proposta com lógica de gate de margem
"""

import copy
import datetime
import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.catalog.hsp import hsp_para_cidade
from apps.catalog.models import SolarConfig
from apps.catalog.services import SolarSizingService
from apps.crm.models import ClientProfile

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Dataclasses de retorno (desacoplam views do serviço)
# ---------------------------------------------------------------------------


@dataclass
class SizingResult:
    """Resultado do dimensionamento automático."""

    sizing: Any  # SolarSizingResult do catalog
    form_initial: dict[str, Any]
    items_initial: list[dict[str, Any]]
    hsp_used: Decimal
    hsp_source: str  # "cidade" ou "config"


@dataclass
class StatusChangeResult:
    """Resultado de uma mudança de status na proposta."""

    success: bool
    proposal: Any  # Proposal instance
    warning: str = ""
    error: str = ""
    contract_created: bool = False


# ---------------------------------------------------------------------------
# Serviços
# ---------------------------------------------------------------------------


def proposal_build_sizing(lead) -> SizingResult | None:
    """
    Calcula o dimensionamento automático do sistema solar
    a partir do custo mensal de energia do lead.

    Retorna None se o lead não possui custo mensal informado.
    """
    if not lead or not lead.monthly_energy_cost:
        return None

    config = SolarConfig.load()
    hsp_override = hsp_para_cidade(lead.city)

    # Clona config em memória para não alterar o singleton no DB
    config_local = copy.copy(config)
    if hsp_override:
        config_local.hsp = hsp_override

    service = SolarSizingService(config_local)
    sizing = service.sizing_from_cost(lead.monthly_energy_cost)

    # Monta dados iniciais para o formulário
    form_initial = {
        "system_kwp": sizing.kwp,
        "labor_cost": (config_local.mao_de_obra_por_kwp * sizing.kwp).quantize(
            Decimal("0.01")
        ),
        "freight_cost": config_local.frete_fixo,
        "project_cost": config_local.projeto_eletrico,
        "valid_until": (
            datetime.date.today() + datetime.timedelta(days=config_local.validade_dias)
        ).isoformat(),
        "payment_terms": "Entrada + 12x no financiamento",
        "installation_days": 30,
    }

    # Monta initial dos itens (painéis e inversor sugeridos)
    items_initial: list[dict[str, Any]] = []
    if sizing.painel:
        items_initial.append(
            {
                "product": sizing.painel.pk,
                "item_type": "panel",
                "brand": sizing.painel.brand,
                "model_name": sizing.painel.model_name,
                "quantity": sizing.num_paineis,
                "unit_power_w": sizing.painel.power_w,
                "unit_price": sizing.painel.get_sale_price(),
            }
        )
    if sizing.inversor:
        items_initial.append(
            {
                "product": sizing.inversor.pk,
                "item_type": "inverter",
                "brand": sizing.inversor.brand,
                "model_name": sizing.inversor.model_name,
                "quantity": 1,
                "unit_power_w": sizing.inversor.power_w,
                "unit_price": sizing.inversor.get_sale_price(),
            }
        )

    logger.info(
        "Dimensionamento calculado para lead #%s: %.2f kWp, %d painéis",
        lead.pk,
        sizing.kwp,
        sizing.num_paineis,
    )

    return SizingResult(
        sizing=sizing,
        form_initial=form_initial,
        items_initial=items_initial,
        hsp_used=config_local.hsp,
        hsp_source="cidade" if hsp_override else "config",
    )


def proposal_accept(proposal, user=None) -> StatusChangeResult:
    """
    Aceita uma proposta: valida perfil do cliente, transiciona o lead
    para WON e cria o contrato automaticamente.

    Concentra TODA a lógica de aceite em um único lugar testável.
    """
    from .models import Contract, Proposal

    # Gate: perfil do cliente completo
    try:
        profile = proposal.lead.client_profile
    except ClientProfile.DoesNotExist:
        profile = None

    if not profile or not profile.is_complete:
        return StatusChangeResult(
            success=False,
            proposal=proposal,
            error=(
                "O perfil do cliente (CPF e endereço) precisa estar completo "
                "antes de aceitar uma proposta."
            ),
        )

    # Transiciona o lead para WON
    lead = proposal.lead
    try:
        lead.transition_to(lead.Status.WON, user=user)
    except ValueError as e:
        return StatusChangeResult(
            success=False,
            proposal=proposal,
            error=str(e),
        )

    # Marca proposta como aceita
    proposal.status = Proposal.Status.ACCEPTED
    proposal.save(update_fields=["status", "updated_at"])

    # Cria contrato se não existir
    contract_created = False
    if not hasattr(lead, "contract"):
        Contract.objects.create(
            lead=lead,
            proposal=proposal,
            kwp=proposal.system_kwp or proposal.kwp_total,
            total_value=proposal.total_value,
            entry_value=proposal.entry_value,
            payment_terms=proposal.payment_terms,
            installation_days=proposal.installation_days,
            warranty_years=proposal.warranty_years,
            created_by=user,
        )
        contract_created = True

    logger.info(
        "Proposta %s aceita. Lead #%s → WON. Contrato criado: %s",
        proposal.code,
        lead.pk,
        contract_created,
    )

    return StatusChangeResult(
        success=True,
        proposal=proposal,
        contract_created=contract_created,
    )


def proposal_change_status(proposal, new_status: str, user=None) -> StatusChangeResult:
    """
    Altera o status de uma proposta com validação de transições
    e gate automático de margem (R$/Wp).

    Delega para proposal_accept() quando new_status == ACCEPTED.
    """
    from .models import Proposal

    allowed = {
        Proposal.Status.DRAFT: [
            Proposal.Status.SENT,
            Proposal.Status.AWAITING_APPROVAL,
        ],
        Proposal.Status.AWAITING_APPROVAL: [
            Proposal.Status.SENT,
            Proposal.Status.DRAFT,
        ],
        Proposal.Status.SENT: [
            Proposal.Status.ACCEPTED,
            Proposal.Status.REJECTED,
        ],
        Proposal.Status.ACCEPTED: [],
        Proposal.Status.REJECTED: [Proposal.Status.DRAFT],
        Proposal.Status.EXPIRED: [],
    }

    # Gate de margem: draft → sent com R$/Wp abaixo do mínimo
    if (
        proposal.status == Proposal.Status.DRAFT
        and new_status == Proposal.Status.SENT
        and proposal.needs_approval
    ):
        proposal.status = Proposal.Status.AWAITING_APPROVAL
        proposal.save(update_fields=["status", "updated_at"])

        logger.warning(
            "Proposta %s: R$/Wp (%.2f) abaixo do mínimo. Enviada para aprovação.",
            proposal.code,
            proposal.rwp,
        )

        return StatusChangeResult(
            success=True,
            proposal=proposal,
            warning=(
                f"R$/Wp ({proposal.rwp}) abaixo do mínimo configurado. "
                "Proposta enviada para aprovação do gerente."
            ),
        )

    # Valida transição
    allowed_statuses = allowed.get(proposal.status, [])
    if new_status not in allowed_statuses:
        return StatusChangeResult(
            success=False,
            proposal=proposal,
            error="Transição inválida.",
        )

    # Caso especial: aceitar proposta (tem lógica própria)
    if new_status == Proposal.Status.ACCEPTED:
        return proposal_accept(proposal, user=user)

    # Transição simples
    proposal.status = new_status
    proposal.save(update_fields=["status", "updated_at"])

    logger.info(
        "Proposta %s: status alterado para %s por %s",
        proposal.code,
        new_status,
        user,
    )

    return StatusChangeResult(
        success=True,
        proposal=proposal,
    )
