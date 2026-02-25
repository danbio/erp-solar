"""
Models do modulo de Vendas: propostas, contratos e o gate financeiro.
"""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.utils import timezone

from apps.catalog.models import Product, SolarConfig
from apps.core.models import AuditModelMixin, StateMachineMixin
from apps.crm.models import Lead

# ---------------------------------------------------------------------------
# Proposta comercial
# ---------------------------------------------------------------------------


class Proposal(AuditModelMixin, models.Model):
    """
    Proposta comercial enviada ao cliente para aprovacao.
    Uma proposta aceita origina um Contract automaticamente.

    Wizard multi-step: dados persistidos progressivamente a cada step.
    Campo ``current_step`` rastreia o progresso do vendedor.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        AWAITING_APPROVAL = "awaiting_approval", "Aguardando Aprovação"
        SENT = "sent", "Enviada"
        ACCEPTED = "accepted", "Aceita"
        REJECTED = "rejected", "Rejeitada"
        EXPIRED = "expired", "Expirada"

    class GridVoltage(models.TextChoices):
        V127_220 = "127_220", "127/220V"
        V220_380 = "220_380", "220/380V"
        V380_440 = "380_440", "380/440V"

    class PhaseType(models.TextChoices):
        SINGLE = "single", "Monofásico"
        BI = "bi", "Bifásico"
        TRI = "tri", "Trifásico"

    class SizingMethod(models.TextChoices):
        BY_CONSUMPTION = "by_consumption", "Por consumo"
        BY_KWP = "by_kwp", "Por kWp direto"

    class PanelLayout(models.TextChoices):
        PORTRAIT = "portrait", "Retrato"
        LANDSCAPE = "landscape", "Paisagem"

    class RoofType(models.TextChoices):
        FIBER_CEMENT = "fiber_cement", "Fibrocimento"
        CERAMIC = "ceramic", "Cerâmico"
        METAL = "metal", "Metálico"
        GROUND = "ground", "Solo"
        SLAB = "slab", "Laje"

    class ProposalType(models.TextChoices):
        WITH_INSTALL = "with_install", "Gerador com instalação"
        WITHOUT_INSTALL = "without_install", "Gerador sem instalação"
        EQUIPMENT_ONLY = "equipment_only", "Apenas equipamentos"

    class InverterType(models.TextChoices):
        INVERTER = "inverter", "Inversor"
        MICRO = "micro", "Microinversor"

    lead = models.ForeignKey(
        Lead,
        on_delete=models.PROTECT,
        related_name="proposals",
        verbose_name="Lead",
    )
    code = models.CharField(
        max_length=30, unique=True, blank=True, verbose_name="Codigo"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="Status",
        db_index=True,
    )

    # ── Wizard control ───────────────────────────────────────────────
    current_step = models.PositiveIntegerField(
        default=1, verbose_name="Step atual do wizard"
    )
    title = models.CharField(
        max_length=200, blank=True, verbose_name="Título do projeto"
    )

    # ── Step 2 — Configurações do Gerador ────────────────────────────
    grid_voltage = models.CharField(
        max_length=10,
        choices=GridVoltage.choices,
        default=GridVoltage.V220_380,
        blank=True,
        verbose_name="Tensão da rede",
    )
    phase_type = models.CharField(
        max_length=10,
        choices=PhaseType.choices,
        default=PhaseType.SINGLE,
        blank=True,
        verbose_name="Número de fases",
    )
    utility_company = models.CharField(
        max_length=100, blank=True, default="Energisa TO", verbose_name="Concessionária"
    )
    loss_factor = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.15"),
        verbose_name="Fator de perdas",
    )
    tariff_kwh_used = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name="Tarifa kWh usada no cálculo",
    )
    simultaneity_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.30"),
        verbose_name="Simultaneidade (%)",
    )
    project_type = models.CharField(
        max_length=10,
        blank=True,
        default="group_b",
        choices=[("group_a", "Grupo A"), ("group_b", "Grupo B")],
        verbose_name="Tipo de projeto",
    )
    inverter_type = models.CharField(
        max_length=20,
        blank=True,
        choices=InverterType.choices,
        default=InverterType.INVERTER,
        verbose_name="Tipo de inversor",
    )
    hsp_used = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="HSP utilizado",
    )
    sizing_method = models.CharField(
        max_length=15,
        blank=True,
        choices=SizingMethod.choices,
        verbose_name="Método de dimensionamento",
    )
    monthly_consumption = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Consumo mensal kWh",
        help_text='Lista de {"month": "Fev/2025", "kwh": 600.00}',
    )
    avg_consumption_kwh = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name="Consumo médio (kWh)",
    )

    # ── Step 3 — Configuração dos módulos ────────────────────────────
    panel_layout = models.CharField(
        max_length=10,
        blank=True,
        choices=PanelLayout.choices,
        default=PanelLayout.PORTRAIT,
        verbose_name="Disposição dos módulos",
    )
    panel_rows = models.PositiveIntegerField(
        default=1, verbose_name="Quantidade de fileiras"
    )
    roof_type = models.CharField(
        max_length=15,
        blank=True,
        choices=RoofType.choices,
        default=RoofType.FIBER_CEMENT,
        verbose_name="Tipo de telhado",
    )

    # ── Step 6 — Tipo de proposta ────────────────────────────────────
    proposal_type = models.CharField(
        max_length=20,
        blank=True,
        choices=ProposalType.choices,
        default=ProposalType.WITH_INSTALL,
        verbose_name="Tipo de proposta",
    )
    annual_maintenance_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name="Custo anual manutenção (R$)",
    )
    valid_until = models.DateField(null=True, blank=True, verbose_name="Valida ate")
    payment_terms = models.TextField(blank=True, verbose_name="Condicoes de pagamento")
    installation_days = models.PositiveIntegerField(
        default=30, verbose_name="Prazo de instalacao (dias)"
    )
    warranty_years = models.PositiveIntegerField(
        default=5, verbose_name="Garantia mao de obra (anos)"
    )
    subtotal = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Subtotal (R$)"
    )
    discount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Desconto (R$)"
    )
    total_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Valor total (R$)"
    )
    entry_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Valor da entrada (R$)"
    )
    cash_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Valor à vista (R$)"
    )

    # Custos separados (equipamentos vs serviços)
    equipment_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Custo de equipamentos (R$)",
        help_text="Soma dos preços de custo dos itens do catálogo.",
    )
    service_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Custo de serviços (R$)",
        help_text="Mão de obra + frete + projeto elétrico.",
    )
    labor_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Mão de obra (R$)"
    )
    freight_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Frete (R$)"
    )
    project_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Projeto elétrico (R$)"
    )
    markup = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=0,
        verbose_name="Markup aplicado",
    )

    # Dados de dimensionamento / geração
    system_kwp = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
        verbose_name="Potência do sistema (kWp)",
    )
    estimated_generation_kwh = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name="Geração estimada (kWh/mês)",
    )
    monthly_savings = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name="Economia mensal (R$)"
    )
    payback_months = models.PositiveIntegerField(
        default=0, verbose_name="Payback (meses)"
    )
    rwp = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
        verbose_name="R$/Wp",
        help_text="Reais por Watt-pico — métrica de precificação.",
    )

    notes = models.TextField(blank=True, verbose_name="Observacoes")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Proposta"
        verbose_name_plural = "Propostas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code or f'P-{self.pk}'} — {self.lead.name}"

    def save(self, *args, **kwargs):
        if not self.code and not self.pk:
            super().save(*args, **kwargs)
            self.code = f"P-{self.pk:05d}"
            super().save(update_fields=["code"])
            return
        super().save(*args, **kwargs)

    @classmethod
    def check_and_expire(cls) -> int:
        """
        Marca como EXPIRED todas as propostas com valid_until anterior a hoje
        que ainda estejam em status ativo (DRAFT, AWAITING_APPROVAL ou SENT).

        Retorna o número de propostas expiradas nesta chamada.
        """
        today = timezone.localdate()
        expirable_statuses = [
            cls.Status.DRAFT,
            cls.Status.AWAITING_APPROVAL,
            cls.Status.SENT,
        ]
        updated = cls.objects.filter(
            status__in=expirable_statuses,
            valid_until__lt=today,
            valid_until__isnull=False,
        ).update(status=cls.Status.EXPIRED)
        return updated

    @property
    def kwp_total(self):
        total = sum(
            (i.quantity * i.unit_power_w / 1000)
            for i in self.items.filter(item_type=ProposalItem.ItemType.PANEL)
            if i.unit_power_w
        )
        return round(total, 2)

    def recalc_totals(self):
        """Recalcula subtotal, total, custos separados, R$/Wp e check de margem."""
        items = list(self.items.all())
        self.subtotal = sum(i.line_total for i in items)

        # Custos separados de equipamentos vs serviços
        self.equipment_cost = sum(
            i.line_total for i in items if i.item_type != ProposalItem.ItemType.OTHER
        )
        self.service_cost = self.labor_cost + self.freight_cost + self.project_cost

        self.total_value = self.subtotal + self.service_cost - self.discount

        # Calcula valor à vista e R$/Wp
        config = SolarConfig.load()
        if self.total_value > 0:
            self.cash_value = (
                self.total_value * (1 - config.desconto_avista_pct)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        system_w = self.system_kwp * 1000
        if system_w > 0 and self.cash_value > 0:
            self.rwp = (self.cash_value / system_w).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        self.save(
            update_fields=[
                "subtotal",
                "total_value",
                "equipment_cost",
                "service_cost",
                "cash_value",
                "rwp",
                "updated_at",
            ]
        )

    @property
    def needs_approval(self):
        """Verifica se o R$/Wp está abaixo do mínimo configurado."""
        config = SolarConfig.load()
        return self.rwp > 0 and self.rwp < config.rwp_minimo

    @property
    def can_send(self):
        """Proposta só pode ser enviada se não precisar de aprovação."""
        return self.status == self.Status.DRAFT and not self.needs_approval


class ProposalItem(AuditModelMixin, models.Model):
    """Linha de item dentro de uma proposta (equipamento ou servico)."""

    class ItemType(models.TextChoices):
        PANEL = "panel", "Modulo Solar"
        INVERTER = "inverter", "Inversor"
        STRUCTURE = "structure", "Estrutura de Fixacao"
        STRING_BOX = "string_box", "String Box / Protecoes"
        WIRING = "wiring", "Cabeamento e Conectores"
        OTHER = "other", "Outros"

    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Proposta",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proposal_items",
        verbose_name="Produto do catálogo",
        help_text="Vincule a um produto do catálogo ou deixe em branco para item manual.",
    )
    item_type = models.CharField(
        max_length=20,
        choices=ItemType.choices,
        default=ItemType.OTHER,
        verbose_name="Tipo",
    )
    brand = models.CharField(max_length=100, blank=True, verbose_name="Marca")
    model_name = models.CharField(max_length=100, blank=True, verbose_name="Modelo")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Qtd")
    unit_power_w = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="Potencia unitaria (W)"
    )
    unit_price = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Preco unit. (R$)"
    )
    description = models.CharField(
        max_length=300, blank=True, verbose_name="Descricao adicional"
    )

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Item de proposta"
        verbose_name_plural = "Itens de proposta"
        ordering = ["item_type", "pk"]

    def __str__(self):
        return f"{self.get_item_type_display()} — {self.brand} {self.model_name}"

    @property
    def line_total(self):
        return self.quantity * self.unit_price


# ---------------------------------------------------------------------------
# Contrato
# ---------------------------------------------------------------------------


class Contract(StateMachineMixin, AuditModelMixin, models.Model):
    """
    Contrato firmado apos fechamento de lead.
    Controla o ciclo de vida do projeto desde a engenharia ate O&M.

    GATE CRITICO: transicao Invoiced -> ReadyToInstall exige
    payment_entry_status = 'confirmed'. Nunca bypassar esta regra.

    Herda state machine genérica de ``StateMachineMixin``.
    """

    class Status(models.TextChoices):
        ENGINEERING = "engineering", "Engenharia"
        INVOICED = "invoiced", "Faturado"
        READY_TO_INSTALL = "ready_to_install", "Pronto p/ Instalacao"
        INSTALLED = "installed", "Instalado"
        OM_ACTIVE = "om_active", "O&M Ativo"
        CANCELLED = "cancelled", "Cancelado"

    class PaymentEntryStatus(models.TextChoices):
        PENDING = "pending", "Pendente"
        CONFIRMED = "confirmed", "Confirmado"
        FAILED = "failed", "Falhou"

    class ContractSignStatus(models.TextChoices):
        UNSIGNED = "unsigned", "Aguardando assinatura"
        SIGNED = "signed", "Assinado"
        CANCELLED = "cancelled", "Cancelado"

    class ConnectionType(models.TextChoices):
        SINGLE_PHASE = "single", "Monofasico"
        BI_PHASE = "bi", "Bifasico"
        THREE_PHASE = "three", "Trifasico"

    # Relacionamentos
    lead = models.OneToOneField(
        Lead,
        on_delete=models.PROTECT,
        related_name="contract",
        verbose_name="Lead",
    )
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contracts",
        verbose_name="Proposta de origem",
    )

    # Identificacao
    code = models.CharField(
        max_length=30, unique=True, verbose_name="Codigo", blank=True
    )

    # Projeto
    kwp = models.DecimalField(
        max_digits=8, decimal_places=2, verbose_name="Potencia (kWp)"
    )
    total_value = models.DecimalField(
        max_digits=12, decimal_places=2, verbose_name="Valor total (R$)"
    )
    entry_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Valor da entrada (R$)",
        help_text="Valor cobrado na entrada antes de iniciar a instalacao.",
    )
    notes = models.TextField(blank=True, verbose_name="Observacoes")
    payment_terms = models.TextField(blank=True, verbose_name="Condicoes de pagamento")
    installation_days = models.PositiveIntegerField(
        default=30, verbose_name="Prazo de instalacao (dias)"
    )
    warranty_years = models.PositiveIntegerField(
        default=5, verbose_name="Garantia mao de obra (anos)"
    )

    # Dados tecnicos
    utility_company = models.CharField(
        max_length=100, blank=True, verbose_name="Distribuidora de energia"
    )
    connection_type = models.CharField(
        max_length=10,
        choices=ConnectionType.choices,
        blank=True,
        verbose_name="Tipo de ligacao",
    )
    equipment_description = models.TextField(
        blank=True, verbose_name="Especificacao de equipamentos"
    )

    # Endereco de instalacao
    install_address = models.CharField(
        max_length=200, blank=True, verbose_name="Logradouro da instalacao"
    )
    install_address_number = models.CharField(
        max_length=20, blank=True, verbose_name="Numero"
    )
    install_address_complement = models.CharField(
        max_length=100, blank=True, verbose_name="Complemento"
    )
    install_neighborhood = models.CharField(
        max_length=100, blank=True, verbose_name="Bairro"
    )
    install_city = models.CharField(max_length=100, blank=True, verbose_name="Cidade")
    install_state = models.CharField(max_length=2, blank=True, verbose_name="UF")
    install_zip_code = models.CharField(max_length=9, blank=True, verbose_name="CEP")

    # Status do workflow
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.ENGINEERING,
        verbose_name="Status",
        db_index=True,
    )

    # Gate financeiro — entrada
    payment_entry_status = models.CharField(
        max_length=20,
        choices=PaymentEntryStatus.choices,
        default=PaymentEntryStatus.PENDING,
        verbose_name="Status da entrada",
        db_index=True,
    )
    payment_confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Entrada confirmada em"
    )
    payment_confirmed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_confirmations",
        verbose_name="Confirmado por",
    )

    # Gate financeiro — complemento (saldo restante antes do comissionamento)
    payment_complement_status = models.CharField(
        max_length=20,
        choices=PaymentEntryStatus.choices,
        default=PaymentEntryStatus.PENDING,
        verbose_name="Status do pagamento complementar",
        db_index=True,
        help_text="Confirmado quando o saldo restante é recebido antes do comissionamento.",
    )
    payment_complement_confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Complemento confirmado em"
    )
    payment_complement_confirmed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="complement_payment_confirmations",
        verbose_name="Complemento confirmado por",
    )

    # Assinatura digital
    sign_status = models.CharField(
        max_length=20,
        choices=ContractSignStatus.choices,
        default=ContractSignStatus.UNSIGNED,
        verbose_name="Status da assinatura",
        db_index=True,
    )
    # Token gerado automaticamente no save() — nao usar default=callable no campo
    # para evitar o aviso de unique callable default nas migrations.
    signature_token = models.UUIDField(
        null=True,
        blank=True,
        unique=True,
        editable=False,
        verbose_name="Token de assinatura",
    )
    signed_at = models.DateTimeField(null=True, blank=True, verbose_name="Assinado em")
    signed_ip = models.GenericIPAddressField(
        null=True, blank=True, verbose_name="IP da assinatura"
    )
    signed_name = models.CharField(
        max_length=200, blank=True, verbose_name="Nome confirmado na assinatura"
    )

    # Mapa de transicoes
    VALID_TRANSITIONS = {
        Status.ENGINEERING: [Status.INVOICED, Status.CANCELLED],
        Status.INVOICED: [Status.READY_TO_INSTALL, Status.CANCELLED],
        Status.READY_TO_INSTALL: [Status.INSTALLED],
        Status.INSTALLED: [Status.OM_ACTIVE],
    }

    TRANSITION_GATES = {
        # Engineering → Invoiced: dados técnicos completos (distribuidora, tipo ligação, equipamentos)
        (Status.ENGINEERING, Status.INVOICED): {
            "check": lambda self: self.is_complete,
            "error": (
                "Para emitir fatura é necessário preencher os dados técnicos do contrato: "
                "distribuidora, tipo de conexão e descrição dos equipamentos."
            ),
        },
        # Invoiced → ReadyToInstall: entrada confirmada E contrato assinado
        (Status.INVOICED, Status.READY_TO_INSTALL): {
            "check": lambda self: (
                self.payment_entry_status == Contract.PaymentEntryStatus.CONFIRMED
                and self.sign_status == Contract.ContractSignStatus.SIGNED
            ),
            "error": (
                "Para liberar a instalação são necessários dois requisitos: "
                "(1) confirmação do recebimento da entrada e "
                "(2) contrato assinado pelo cliente."
            ),
        },
    }

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Contrato"
        verbose_name_plural = "Contratos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code or f'C-{self.pk}'} — {self.lead.name}"

    def save(self, *args, **kwargs):
        if not self.signature_token:
            self.signature_token = uuid.uuid4()
        if not self.code and not self.pk:
            super().save(*args, **kwargs)
            self.code = f"C-{self.pk:05d}"
            super().save(update_fields=["code", "signature_token"])
            return
        super().save(*args, **kwargs)

    # can_transition_to e transition_to herdados de StateMachineMixin

    @property
    def is_ready_to_install(self):
        return self.status == self.Status.READY_TO_INSTALL

    @property
    def gate_blocked(self):
        """Gate financeiro: entrada pendente de confirmação."""
        return (
            self.status == self.Status.INVOICED
            and self.payment_entry_status != self.PaymentEntryStatus.CONFIRMED
        )

    @property
    def gate_sign_blocked(self):
        """Gate de assinatura: contrato não assinado quando em Invoiced."""
        return (
            self.status == self.Status.INVOICED
            and self.sign_status != self.ContractSignStatus.SIGNED
        )

    @property
    def gate_complement_blocked(self):
        """Gate de complemento: pagamento complementar não confirmado."""
        return (
            self.status == self.Status.READY_TO_INSTALL
            and self.payment_complement_status != self.PaymentEntryStatus.CONFIRMED
        )

    @property
    def is_complete(self):
        return bool(
            self.utility_company and self.connection_type and self.equipment_description
        )

    @property
    def install_full_address(self):
        parts = [self.install_address]
        if self.install_address_number:
            parts.append(f"n° {self.install_address_number}")
        if self.install_address_complement:
            parts.append(self.install_address_complement)
        if self.install_neighborhood:
            parts.append(self.install_neighborhood)
        if self.install_city and self.install_state:
            parts.append(f"{self.install_city}/{self.install_state}")
        elif self.install_city:
            parts.append(self.install_city)
        if self.install_zip_code:
            parts.append(f"CEP {self.install_zip_code}")
        return ", ".join(filter(None, parts))
