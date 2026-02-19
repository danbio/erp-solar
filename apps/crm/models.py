"""
Models do CRM: pipeline de leads até fechamento.
"""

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
        OTHER = "other", "Outro"

    # Identificação
    name = models.CharField(max_length=200, verbose_name="Nome do contato")
    company = models.CharField(max_length=200, blank=True, verbose_name="Empresa")
    email = models.EmailField(verbose_name="E-mail")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Telefone")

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

    class Meta:
        verbose_name = "Lead"
        verbose_name_plural = "Leads"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"

    def can_transition_to(self, new_status):
        allowed = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            return (
                False,
                f"Transição de '{self.get_status_display()}' para '{new_status}' não permitida.",
            )
        return True, ""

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
