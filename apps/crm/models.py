"""
Models do CRM: pipeline de leads até fechamento.
"""

from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import AuditModelMixin


class Lead(AuditModelMixin, models.Model):
    """
    Oportunidade de negócio desde o primeiro contato até o fechamento.
    Fluxo: Lead → Qualified → ProposalSent → Won | Lost
    """

    class Status(models.TextChoices):
        LEAD = "lead", "Lead"
        QUALIFIED = "qualified", "Qualificado"
        PROPOSAL_SENT = "proposal_sent", "Proposta Enviada"
        WON = "won", "Ganho"
        LOST = "lost", "Perdido"

    class Source(models.TextChoices):
        WEBSITE = "website", "Site"
        REFERRAL = "referral", "Indicação"
        SOCIAL = "social", "Rede Social"
        COLD_CALL = "cold_call", "Prospecção Ativa"
        EVENT = "event", "Evento"
        LANDING_PAGE = "landing_page", "Landing Page"
        OTHER = "other", "Outro"

    # Identificação
    name = models.CharField(max_length=200, verbose_name="Nome do contato")
    company = models.CharField(max_length=200, blank=True, verbose_name="Empresa")
    email = models.EmailField(blank=True, verbose_name="E-mail")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Telefone")
    city = models.CharField(
        max_length=100,
        blank=True,
        default="Gurupi - TO",
        verbose_name="Cidade/UF",
    )
    monthly_energy_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Gasto mensal em energia (R$)",
    )

    # Pipeline
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.LEAD,
        verbose_name="Status",
        db_index=True,
    )
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.OTHER,
        verbose_name="Origem",
    )

    # Qualificação
    estimated_kwp = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="kWp estimado",
    )
    notes = models.TextField(blank=True, verbose_name="Observações")
    lost_reason = models.CharField(
        max_length=200, blank=True, verbose_name="Motivo da perda"
    )

    # Transições válidas
    VALID_TRANSITIONS = {
        Status.LEAD: [Status.QUALIFIED, Status.LOST],
        Status.QUALIFIED: [Status.PROPOSAL_SENT, Status.LOST],
        Status.PROPOSAL_SENT: [Status.WON, Status.LOST],
    }

    # Gate de negócio: ProposalSent → Won só é permitido se:
    # 1. Lead possui ClientProfile com campos obrigatórios preenchidos
    # 2. Existe pelo menos uma Proposal com status=sent ou accepted
    # 3. A proposta possui ao menos um item de equipamento
    TRANSITION_GATES = {
        (Status.PROPOSAL_SENT, Status.WON): {
            "check": lambda self: (
                hasattr(self, "client_profile")
                and self.client_profile.is_complete
                and self.proposals.filter(status__in=["sent", "accepted"]).exists()
                and self.proposals.filter(
                    status__in=["sent", "accepted"], items__isnull=False
                )
                .distinct()
                .exists()
            ),
            "error": (
                "Para marcar como Ganho é necessário: "
                "(1) perfil do cliente completo (CPF, endereço), "
                "(2) pelo menos uma proposta enviada ou aceita e "
                "(3) a proposta deve conter pelo menos um item de equipamento."
            ),
        },
    }

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Lead"
        verbose_name_plural = "Leads"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"  # type: ignore[attr-defined]

    def can_transition_to(self, new_status):
        allowed = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            return (
                False,
                f"Transição de '{self.get_status_display()}' para '{new_status}' não permitida.",  # type: ignore[attr-defined]
            )
        gate = self.TRANSITION_GATES.get((self.status, new_status))
        if gate and not gate["check"](self):
            return False, gate["error"]
        return True, ""

    def get_transition_logs(self):
        """Retorna o histórico de transições de status deste lead (GenericForeignKey safe)."""
        from django.contrib.contenttypes.models import ContentType

        from apps.core.models import StatusTransitionLog

        ct = ContentType.objects.get_for_model(self)
        return StatusTransitionLog.objects.filter(content_type=ct, object_id=self.pk)

    def transition_to(self, new_status, user=None, notes=""):
        from django.contrib.contenttypes.models import ContentType

        from apps.core.models import StatusTransitionLog

        can, error = self.can_transition_to(new_status)
        if not can:
            raise ValueError(error)

        old_status = self.status
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])

        StatusTransitionLog.objects.create(
            content_type=ContentType.objects.get_for_model(self),
            object_id=self.pk,
            from_status=old_status,
            to_status=new_status,
            user=user,
            notes=notes,
        )


class LeadActivity(AuditModelMixin, models.Model):
    """
    Registro de interações e atividades realizadas com um lead.
    Exemplos: ligações, e-mails, reuniões, notas, visitas.
    """

    class ActivityType(models.TextChoices):
        CALL = "call", "Ligação"
        EMAIL = "email", "E-mail"
        MEETING = "meeting", "Reunião"
        WHATSAPP = "whatsapp", "WhatsApp"
        VISIT = "visit", "Visita"
        NOTE = "note", "Nota"

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="activities",
        verbose_name="Lead",
    )
    activity_type = models.CharField(
        max_length=20,
        choices=ActivityType.choices,
        default=ActivityType.NOTE,
        verbose_name="Tipo",
    )
    description = models.TextField(verbose_name="Descrição")
    scheduled_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Agendado para"
    )
    completed = models.BooleanField(default=True, verbose_name="Concluída")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Atividade"
        verbose_name_plural = "Atividades"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_activity_type_display()} — {self.lead.name}"  # type: ignore[attr-defined]


class ClientProfile(AuditModelMixin, models.Model):
    """
    Dados cadastrais completos do cliente associado a um Lead.
    Necessários para emissão de contrato, faturamento e homologação.
    Criado/atualizado na etapa de Proposta antes do fechamento (WON).
    """

    class PersonType(models.TextChoices):
        PF = "pf", "Pessoa Física"
        PJ = "pj", "Pessoa Jurídica"

    lead = models.OneToOneField(
        Lead,
        on_delete=models.CASCADE,
        related_name="client_profile",
        verbose_name="Lead",
    )

    # Identificação
    person_type = models.CharField(
        max_length=2,
        choices=PersonType.choices,
        default=PersonType.PF,
        verbose_name="Tipo de pessoa",
    )
    legal_name = models.CharField(
        max_length=200,
        verbose_name="Nome completo / Razão social",
        help_text="Nome completo (PF) ou razão social (PJ) para o contrato.",
    )
    cpf_cnpj = models.CharField(
        max_length=18,
        verbose_name="CPF / CNPJ",
        validators=[
            RegexValidator(
                r"^(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{11}|\d{14})$",
                "Informe CPF (000.000.000-00) ou CNPJ (00.000.000/0000-00).",
            )
        ],
    )
    rg = models.CharField(max_length=30, blank=True, verbose_name="RG / Identidade")
    issuing_body = models.CharField(
        max_length=30, blank=True, verbose_name="Órgão expedidor"
    )
    birth_date = models.DateField(
        null=True, blank=True, verbose_name="Data de nascimento"
    )
    nationality = models.CharField(
        max_length=50, blank=True, default="Brasileira", verbose_name="Nacionalidade"
    )
    marital_status = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Estado civil",
    )
    profession = models.CharField(max_length=100, blank=True, verbose_name="Profissão")

    # Endereço
    zip_code = models.CharField(
        max_length=9,
        blank=True,
        verbose_name="CEP",
        validators=[RegexValidator(r"^\d{5}-?\d{3}$", "CEP inválido. Ex: 77410-000")],
    )
    address = models.CharField(max_length=200, blank=True, verbose_name="Logradouro")
    address_number = models.CharField(max_length=20, blank=True, verbose_name="Número")
    address_complement = models.CharField(
        max_length=100, blank=True, verbose_name="Complemento"
    )
    neighborhood = models.CharField(max_length=100, blank=True, verbose_name="Bairro")
    city = models.CharField(max_length=100, blank=True, verbose_name="Cidade")
    state = models.CharField(max_length=2, blank=True, verbose_name="UF")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Perfil do cliente"
        verbose_name_plural = "Perfis de clientes"

    def __str__(self):
        return f"Perfil de {self.legal_name or self.lead.name}"

    @property
    def is_complete(self):
        """True se o perfil tem os campos mínimos para emissão de contrato."""
        return bool(
            self.legal_name
            and self.cpf_cnpj
            and self.address
            and self.city
            and self.zip_code
        )

    @property
    def full_address(self):
        parts = [self.address]
        if self.address_number:
            parts.append(f"n° {self.address_number}")
        if self.address_complement:
            parts.append(self.address_complement)
        if self.neighborhood:
            parts.append(self.neighborhood)
        if self.city and self.state:
            parts.append(f"{self.city}/{self.state}")
        elif self.city:
            parts.append(self.city)
        if self.zip_code:
            parts.append(f"CEP {self.zip_code}")
        return ", ".join(filter(None, parts))
