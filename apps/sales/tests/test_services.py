"""
Testes da camada de serviços do módulo de Vendas.

Cobre: proposal_change_status, proposal_accept e proposal_build_sizing.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.crm.models import ClientProfile, Lead
from apps.sales.models import Contract, Proposal, ProposalItem
from apps.sales.services import (
    proposal_accept,
    proposal_build_sizing,
    proposal_change_status,
)

User = get_user_model()


def _make_user() -> "User":
    """Cria um usuário vendedor para testes."""
    return User.objects.create_user(
        username="svc_test_user",
        password="pass",
        role="sales",
    )


def _make_lead(user, status: str = Lead.Status.PROPOSAL_SENT) -> Lead:
    """Cria um lead no status especificado."""
    return Lead.objects.create(
        name="Cliente Solar SVC",
        email="svc@teste.com",
        status=status,
        created_by=user,
    )


def _make_proposal(lead, user, status=Proposal.Status.SENT) -> Proposal:
    """Cria uma proposta mínima para testes de transição."""
    p = Proposal.objects.create(
        lead=lead,
        status=status,
        system_kwp=Decimal("8.00"),
        total_value=Decimal("35000.00"),
        entry_value=Decimal("10000.00"),
        cash_value=Decimal("32550.00"),
        rwp=Decimal("4.07"),  # Acima do mínimo (3.50)
        payment_terms="12x financiamento",
        installation_days=30,
        warranty_years=5,
        created_by=user,
    )
    # Adiciona item de equipamento — necessário para gate do Lead (WON)
    ProposalItem.objects.create(
        proposal=p,
        item_type=ProposalItem.ItemType.PANEL,
        brand="Teste Solar",
        model_name="TS-550",
        quantity=14,
        unit_power_w=550,
        unit_price=Decimal("600.00"),
        created_by=user,
    )
    return p


def _make_complete_profile(lead, user) -> ClientProfile:
    """Cria um perfil de cliente completo (necessário para aceitar proposta)."""
    return ClientProfile.objects.create(
        lead=lead,
        legal_name="Maria Solar",
        cpf_cnpj="123.456.789-00",
        address="Rua do Sol, 100",
        city="Palmas",
        state="TO",
        zip_code="77000-000",
        created_by=user,
    )


# ---------------------------------------------------------------------------
# Testes de proposal_change_status
# ---------------------------------------------------------------------------


class ProposalChangeStatusTest(TestCase):
    """Testes do orquestrador de mudanças de status."""

    def setUp(self):
        self.user = _make_user()
        self.lead = _make_lead(self.user, status=Lead.Status.PROPOSAL_SENT)

    def test_transicao_simples_sent_para_rejected(self):
        """Status SENT → REJECTED deve funcionar sem erros."""
        proposal = _make_proposal(self.lead, self.user, status=Proposal.Status.SENT)
        result = proposal_change_status(
            proposal, Proposal.Status.REJECTED, user=self.user
        )
        self.assertTrue(result.success)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, Proposal.Status.REJECTED)

    def test_transicao_invalida_retorna_erro(self):
        """Status EXPIRED → SENT deve ser bloqueado."""
        proposal = _make_proposal(self.lead, self.user, status=Proposal.Status.EXPIRED)
        result = proposal_change_status(proposal, Proposal.Status.SENT, user=self.user)
        self.assertFalse(result.success)
        self.assertEqual(result.error, "Transição inválida.")

    def test_gate_margem_redireciona_para_awaiting(self):
        """draft → sent com R$/Wp baixo deve ir para AWAITING_APPROVAL."""
        proposal = _make_proposal(self.lead, self.user, status=Proposal.Status.DRAFT)
        # Força rwp abaixo do mínimo (3.50)
        proposal.rwp = Decimal("2.50")
        proposal.save(update_fields=["rwp"])

        result = proposal_change_status(proposal, Proposal.Status.SENT, user=self.user)
        self.assertTrue(result.success)
        self.assertIn("aprovação", result.warning)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, Proposal.Status.AWAITING_APPROVAL)


# ---------------------------------------------------------------------------
# Testes de proposal_accept
# ---------------------------------------------------------------------------


class ProposalAcceptTest(TestCase):
    """Testes do fluxo de aceitação de proposta."""

    def setUp(self):
        self.user = _make_user()
        self.lead = _make_lead(self.user, status=Lead.Status.PROPOSAL_SENT)

    def test_aceitar_sem_perfil_retorna_erro(self):
        """Aceitar sem ClientProfile completo deve falhar."""
        proposal = _make_proposal(self.lead, self.user)
        result = proposal_accept(proposal, user=self.user)
        self.assertFalse(result.success)
        self.assertIn("perfil do cliente", result.error)

    def test_aceitar_com_perfil_completo_cria_contrato(self):
        """Aceitar com perfil válido deve criar contrato e transicionar lead."""
        _make_complete_profile(self.lead, self.user)
        proposal = _make_proposal(self.lead, self.user)

        result = proposal_accept(proposal, user=self.user)

        self.assertTrue(result.success)
        self.assertTrue(result.contract_created)

        # Lead deve estar WON
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.WON)

        # Contrato deve existir
        self.assertTrue(Contract.objects.filter(lead=self.lead).exists())

    def test_aceitar_nao_duplica_contrato(self):
        """Se contrato já existe, não deve criar outro."""
        _make_complete_profile(self.lead, self.user)
        # Cria contrato manualmente
        Contract.objects.create(
            lead=self.lead,
            kwp=Decimal("8.00"),
            total_value=Decimal("35000.00"),
            entry_value=Decimal("10000.00"),
            created_by=self.user,
        )
        # Recarrega lead para limpar cache
        self.lead = Lead.objects.get(pk=self.lead.pk)
        proposal = _make_proposal(self.lead, self.user)
        result = proposal_accept(proposal, user=self.user)
        self.assertTrue(result.success)
        self.assertFalse(result.contract_created)
        # Deve ter apenas 1 contrato
        self.assertEqual(Contract.objects.filter(lead=self.lead).count(), 1)


# ---------------------------------------------------------------------------
# Testes de proposal_build_sizing
# ---------------------------------------------------------------------------


class ProposalBuildSizingTest(TestCase):
    """Testes do dimensionamento automático via service."""

    def setUp(self):
        self.user = _make_user()

    def test_lead_sem_custo_retorna_none(self):
        """Lead sem monthly_energy_cost deve retornar None."""
        lead = Lead.objects.create(
            name="Lead sem custo",
            email="s@t.com",
            created_by=self.user,
        )
        result = proposal_build_sizing(lead)
        self.assertIsNone(result)

    def test_lead_none_retorna_none(self):
        """Passar None como lead deve retornar None."""
        result = proposal_build_sizing(None)
        self.assertIsNone(result)

    def test_lead_com_custo_retorna_sizing(self):
        """Lead com custo mensal deve retornar SizingResult com dados válidos."""
        lead = Lead.objects.create(
            name="Lead com custo",
            email="c@t.com",
            monthly_energy_cost=Decimal("450.00"),
            created_by=self.user,
        )
        result = proposal_build_sizing(lead)
        self.assertIsNotNone(result)
        self.assertGreater(result.sizing.kwp, 0)
        self.assertIn("system_kwp", result.form_initial)
        self.assertIn(result.hsp_source, ["cidade", "config"])
