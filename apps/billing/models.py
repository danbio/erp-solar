"""
Models do módulo de Faturamento: faturas e lançamentos de entrada.
Este módulo é o RESPONSÁVEL por confirmar o payment_entry_status do contrato.
"""

from django.db import models
from django.utils import timezone

from apps.core.models import AuditModelMixin
from apps.sales.models import Contract


class Invoice(AuditModelMixin, models.Model):
    """Fatura emitida para o cliente."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        SENT = "sent", "Enviada"
        PAID = "paid", "Paga"
        OVERDUE = "overdue", "Vencida"
        CANCELLED = "cancelled", "Cancelada"

    contract = models.ForeignKey(
        Contract,
        on_delete=models.PROTECT,
        related_name="invoices",
        verbose_name="Contrato",
    )
    number = models.CharField(
        max_length=30, unique=True, blank=True, verbose_name="Número NF"
    )
    description = models.CharField(max_length=200, verbose_name="Descrição")
    value = models.DecimalField(
        max_digits=12, decimal_places=2, verbose_name="Valor (R$)"
    )
    due_date = models.DateField(verbose_name="Vencimento")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="Status",
        db_index=True,
    )
    is_entry = models.BooleanField(
        default=False,
        verbose_name="É a entrada?",
        help_text="Quando marcada como paga, confirma o pagamento de entrada do contrato.",
    )
    is_complement = models.BooleanField(
        default=False,
        verbose_name="É o complemento?",
        help_text="Fatura do saldo restante. Quando paga, desbloqueia o comissionamento.",
    )
    notes = models.TextField(blank=True, verbose_name="Observações")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Fatura"
        verbose_name_plural = "Faturas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Fatura {self.number or self.pk} — {self.contract.code}"

    def save(self, *args, **kwargs):
        if not self.number and not self.pk:
            super().save(*args, **kwargs)
            self.number = f"NF-{self.pk:06d}"
            super().save(update_fields=["number"])
            return
        super().save(*args, **kwargs)


class PaymentEntry(AuditModelMixin, models.Model):
    """
    Lançamento de pagamento de entrada.
    Ao ser confirmado, desbloqueia o gate financeiro do contrato.
    """

    class Method(models.TextChoices):
        PIX = "pix", "PIX"
        BOLETO = "boleto", "Boleto"
        CREDIT_CARD = "credit_card", "Cartão de Crédito"
        TRANSFER = "transfer", "Transferência"

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="payment_entries",
        verbose_name="Fatura",
    )
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, verbose_name="Valor recebido (R$)"
    )
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
        verbose_name="Forma de pagamento",
    )
    paid_at = models.DateTimeField(
        default=timezone.now, verbose_name="Data/hora do pagamento"
    )
    transaction_id = models.CharField(
        max_length=100, blank=True, verbose_name="ID da transação", db_index=True
    )
    confirmed = models.BooleanField(default=False, verbose_name="Confirmado?")
    confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Confirmado em"
    )
    confirmed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_payments",
        verbose_name="Confirmado por",
    )
    notes = models.TextField(blank=True, verbose_name="Observações")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Lançamento de entrada"
        verbose_name_plural = "Lançamentos de entrada"
        ordering = ["-paid_at"]

    def __str__(self):
        return f"Pagamento de {self.amount} — {self.invoice}"

    def confirm(self, user=None):
        """
        Confirma o pagamento e desbloqueia o gate financeiro do contrato.
        - Se is_entry: desbloqueia a transição Invoiced → ReadyToInstall.
        - Se is_complement: desbloqueia o comissionamento (IN_PROGRESS → COMMISSIONED).
        Esta é a operação crítica que permite avançar no fluxo de instalação.
        """
        if self.confirmed:
            return

        self.confirmed = True
        self.confirmed_at = timezone.now()
        self.confirmed_by = user
        self.save(
            update_fields=["confirmed", "confirmed_at", "confirmed_by", "updated_at"]
        )

        # Atualizar a fatura para paga
        if self.invoice.is_entry or self.invoice.is_complement:
            self.invoice.status = Invoice.Status.PAID
            self.invoice.save(update_fields=["status", "updated_at"])

            contract = self.invoice.contract

            if self.invoice.is_entry:
                # GATE: desbloquear contrato para ReadyToInstall
                contract.payment_entry_status = Contract.PaymentEntryStatus.CONFIRMED
                contract.payment_confirmed_at = self.confirmed_at
                contract.payment_confirmed_by = user
                contract.save(
                    update_fields=[
                        "payment_entry_status",
                        "payment_confirmed_at",
                        "payment_confirmed_by",
                        "updated_at",
                    ]
                )

            if self.invoice.is_complement:
                # GATE: desbloquear comissionamento
                contract.payment_complement_status = (
                    Contract.PaymentEntryStatus.CONFIRMED
                )
                contract.payment_complement_confirmed_at = self.confirmed_at
                contract.payment_complement_confirmed_by = user
                contract.save(
                    update_fields=[
                        "payment_complement_status",
                        "payment_complement_confirmed_at",
                        "payment_complement_confirmed_by",
                        "updated_at",
                    ]
                )
