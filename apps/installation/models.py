"""
Models do módulo de Instalação: ordens de serviço e comissionamento.
Só é possível criar WorkOrder para contratos em status ReadyToInstall,
garantindo que o gate financeiro foi respeitado.
"""

from django.db import models
from django.utils import timezone

from apps.core.models import AuditModelMixin, StateMachineMixin
from apps.sales.models import Contract


class WorkOrder(StateMachineMixin, AuditModelMixin, models.Model):
    """
    Ordem de Serviço de instalação.

    PRÉ-CONDIÇÃO NÃO NEGOCIÁVEL: contract.status == ReadyToInstall.
    Isso garante que o gate financeiro (entrada confirmada) foi respeitado.

    Herda state machine genérica de ``StateMachineMixin``.
    Hooks de timestamp e cascata para contrato via ``on_transition``.
    """

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Agendada"
        IN_PROGRESS = "in_progress", "Em Execução"
        COMMISSIONED = "commissioned", "Comissionada"
        COMPLETED = "completed", "Concluída"
        CANCELLED = "cancelled", "Cancelada"

    contract = models.OneToOneField(
        Contract,
        on_delete=models.PROTECT,
        related_name="work_order",
        verbose_name="Contrato",
    )
    code = models.CharField(
        max_length=30, unique=True, blank=True, verbose_name="Código OS"
    )

    # Equipe
    assigned_to = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="work_orders_assigned",
        verbose_name="Responsável",
        limit_choices_to={"role__in": ["installer", "engineer", "manager"]},
    )

    # Datas
    scheduled_date = models.DateField(verbose_name="Data agendada")
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Início")
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name="Conclusão")

    # Status
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
        verbose_name="Status",
        db_index=True,
    )

    notes = models.TextField(blank=True, verbose_name="Observações técnicas")

    VALID_TRANSITIONS = {
        Status.SCHEDULED: [Status.IN_PROGRESS, Status.CANCELLED],
        Status.IN_PROGRESS: [Status.COMMISSIONED, Status.CANCELLED],
        Status.COMMISSIONED: [Status.COMPLETED],
    }

    # Gates de negócio para transições críticas
    TRANSITION_GATES = {
        # SCHEDULED → IN_PROGRESS: responsável deve estar definido
        (Status.SCHEDULED, Status.IN_PROGRESS): {
            "check": lambda self: self.assigned_to is not None,
            "error": (
                "Não é possível iniciar a execução sem um responsável atribuído. "
                "Edite a OS e selecione o instalador antes de avançar."
            ),
        },
        # IN_PROGRESS → COMMISSIONED: pagamento complementar precisa estar confirmado
        (Status.IN_PROGRESS, Status.COMMISSIONED): {
            "check": lambda self: (
                self.contract.payment_complement_status
                == self.contract.PaymentEntryStatus.CONFIRMED
            ),
            "error": (
                "O comissionamento só pode ocorrer após a confirmação do pagamento "
                "complementar (saldo restante). Confirme o recebimento no módulo de Faturamento."
            ),
        },
    }

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Ordem de Serviço"
        verbose_name_plural = "Ordens de Serviço"
        ordering = ["scheduled_date", "-created_at"]

    def __str__(self):
        return f"{self.code or f'OS-{self.pk}'} — {self.contract.code}"

    def save(self, *args, **kwargs):
        if not self.code and not self.pk:
            super().save(*args, **kwargs)
            self.code = f"OS-{self.pk:05d}"
            super().save(update_fields=["code"])
            return
        super().save(*args, **kwargs)

    def on_transition(self, old_status, new_status, user=None):
        """
        Hook pós-validação: preenche timestamps e cascateia status do contrato.
        """
        # Marca início da instalação
        if new_status == self.Status.IN_PROGRESS and not self.started_at:
            self.started_at = timezone.now()
        # Marca conclusão
        elif new_status == self.Status.COMPLETED and not self.completed_at:
            self.completed_at = timezone.now()

    def get_transition_update_fields(self):
        """Inclui campos de timestamp no save da transição."""
        return ["started_at", "completed_at"]

    def transition_to(self, new_status, user=None, notes=""):
        """
        Sobrescreve para cascatear o status do contrato ao concluir a OS.
        A cascata deve ocorrer APÓS o save e log (por isso override ao invés de on_transition).
        """
        super().transition_to(new_status, user=user, notes=notes)

        # Ao completar, avançar o contrato para Installed
        if new_status == self.Status.COMPLETED:
            try:
                self.contract.transition_to(
                    Contract.Status.INSTALLED,
                    user=user,
                    notes="OS concluída automaticamente.",
                )
            except ValueError:
                pass  # Contrato pode já estar em status diferente


def create_work_order(contract, scheduled_date, assigned_to=None, user=None, notes=""):
    """
    Factory function com gate explícito.
    Levanta ValueError se o contrato não estiver em ReadyToInstall.
    """
    if contract.status != Contract.Status.READY_TO_INSTALL:
        raise ValueError(
            f"Não é possível criar OS: o contrato '{contract.code}' está em "
            f"'{contract.get_status_display()}'. "
            f"É necessário estar em 'Pronto p/ Instalação' (entrada paga confirmada)."
        )

    return WorkOrder.objects.create(
        contract=contract,
        scheduled_date=scheduled_date,
        assigned_to=assigned_to,
        created_by=user,
        notes=notes,
    )
