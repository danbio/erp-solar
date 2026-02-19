"""
Models do módulo de Vendas: contratos, propostas e o gate financeiro.
"""

from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import AuditModelMixin, StatusTransitionLog
from apps.crm.models import Lead


class Contract(AuditModelMixin, models.Model):
    """
    Contrato firmado após fechamento de lead.
    Controla o ciclo de vida do projeto desde a engenharia até O&M.

    GATE CRÍTICO: transição Invoiced → ReadyToInstall exige
    payment_entry_status = 'confirmed'. Nunca bypassar esta regra.
    """

    class Status(models.TextChoices):
        ENGINEERING = "engineering", "Engenharia"
        INVOICED = "invoiced", "Faturado"
        READY_TO_INSTALL = "ready_to_install", "Pronto p/ Instalação"
        INSTALLED = "installed", "Instalado"
        OM_ACTIVE = "om_active", "O&M Ativo"
        CANCELLED = "cancelled", "Cancelado"

    class PaymentEntryStatus(models.TextChoices):
        PENDING = "pending", "Pendente"
        CONFIRMED = "confirmed", "Confirmado"
        FAILED = "failed", "Falhou"

    # Relacionamento
    lead = models.OneToOneField(
        Lead,
        on_delete=models.PROTECT,
        related_name="contract",
        verbose_name="Lead",
    )

    # Dados do projeto
    code = models.CharField(
        max_length=30, unique=True, verbose_name="Código", blank=True
    )
    kwp = models.DecimalField(
        max_digits=8, decimal_places=2, verbose_name="Potência (kWp)"
    )
    total_value = models.DecimalField(
        max_digits=12, decimal_places=2, verbose_name="Valor total (R$)"
    )
    entry_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Valor da entrada (R$)",
        help_text="Valor cobrado na entrada antes de iniciar a instalação.",
    )
    notes = models.TextField(blank=True, verbose_name="Observações")

    # Status do workflow
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.ENGINEERING,
        verbose_name="Status",
        db_index=True,
    )

    # Gate financeiro — campo crítico de negócio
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

    # ─── Mapa de transições válidas ──────────────────────────────────
    VALID_TRANSITIONS = {
        Status.ENGINEERING: [Status.INVOICED, Status.CANCELLED],
        Status.INVOICED: [Status.READY_TO_INSTALL, Status.CANCELLED],
        Status.READY_TO_INSTALL: [Status.INSTALLED],
        Status.INSTALLED: [Status.OM_ACTIVE],
    }

    # ─── Gates obrigatórios ──────────────────────────────────────────
    # REGRA DE NEGÓCIO NÃO NEGOCIÁVEL:
    # Instalação só começa com entrada paga confirmada.
    TRANSITION_GATES = {
        (Status.INVOICED, Status.READY_TO_INSTALL): {
            "check": lambda self: (
                self.payment_entry_status == Contract.PaymentEntryStatus.CONFIRMED
            ),
            "error": (
                "Instalação só pode iniciar após confirmação da entrada. "
                "Confirme o pagamento da entrada antes de prosseguir."
            ),
        },
    }

    class Meta:
        verbose_name = "Contrato"
        verbose_name_plural = "Contratos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code or f'C-{self.pk}'} — {self.lead.name}"

    def save(self, *args, **kwargs):
        if not self.code and not self.pk:
            super().save(*args, **kwargs)
            self.code = f"C-{self.pk:05d}"
            # Segundo save apenas para persistir o code — nunca force_insert
            super().save(update_fields=["code"])
            return
        super().save(*args, **kwargs)

    def can_transition_to(self, new_status):
        """Verifica se a transição é válida e se o gate de negócio é atendido."""
        allowed = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            return (
                False,
                f"Transição de '{self.get_status_display()}' para '{new_status}' não permitida.",
            )

        gate = self.TRANSITION_GATES.get((self.status, new_status))
        if gate:
            check_fn = gate["check"]
            if not check_fn(self):
                return False, gate["error"]

        return True, ""

    def transition_to(self, new_status, user=None, notes=""):
        """Executa a transição com auditoria imutável. Levanta ValueError se o gate falhar."""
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

    @property
    def is_ready_to_install(self):
        return self.status == self.Status.READY_TO_INSTALL

    @property
    def gate_blocked(self):
        """True se o gate financeiro está bloqueando a progressão."""
        return (
            self.status == self.Status.INVOICED
            and self.payment_entry_status != self.PaymentEntryStatus.CONFIRMED
        )
