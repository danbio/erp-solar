"""
Models do módulo de Estoque (inventory).

StockItem        — Saldo atual de um produto no depósito
StockMovement    — Registro imutável de cada movimentação (entrada, saída, reserva)
StockEntry       — Nota de entrada de mercadoria do fornecedor
StockEntryItem   — Linha de produto dentro de uma nota de entrada
StockReservation — Reserva vinculada a um contrato (proposta aceita → expedição)

Regras críticas:
  • StockMovement nunca é editado — erros são corrigidos com estorno
  • quantity_available = on_hand − reserved
  • Expedição (DISPATCH) só ocorre quando WorkOrder passa a IN_PROGRESS
  • Ajuste manual exige justificativa e permissão inventory.can_adjust
"""

from decimal import Decimal

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import AuditModelMixin

# ---------------------------------------------------------------------------
# Saldo por produto
# ---------------------------------------------------------------------------


class StockItem(AuditModelMixin, models.Model):
    """
    Saldo atual de um produto no depósito.
    Criado automaticamente via signal ao salvar um Product do catálogo.
    """

    product = models.OneToOneField(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock",
        verbose_name="Produto",
    )
    quantity_on_hand = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        verbose_name="Quantidade em estoque",
        help_text="Total físico disponível no depósito.",
    )
    quantity_reserved = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        verbose_name="Quantidade reservada",
        help_text="Comprometida por reservas de contratos ativos.",
    )
    minimum_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        verbose_name="Estoque mínimo",
        help_text="Abaixo desse nível é gerado alerta de reposição.",
    )
    location = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Localização no depósito",
        help_text="Ex.: Prateleira A3, Área 2.",
    )

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Item de estoque"
        verbose_name_plural = "Itens de estoque"
        ordering = ["product__category", "product__brand", "product__model_name"]
        permissions = [
            ("can_adjust", "Pode realizar ajuste de inventário"),
            ("confirm_stockentry", "Pode confirmar nota de entrada"),
            ("view_reports", "Pode visualizar relatórios de estoque"),
        ]

    def __str__(self) -> str:
        return f"{self.product} — {self.quantity_available} disponível"

    @property
    def quantity_available(self) -> Decimal:
        """Disponível real = em mãos − reservado."""
        return self.quantity_on_hand - self.quantity_reserved

    @property
    def is_below_minimum(self) -> bool:
        return self.quantity_available < self.minimum_quantity

    @property
    def is_negative(self) -> bool:
        return self.quantity_available < 0


# ---------------------------------------------------------------------------
# Histórico imutável de movimentações
# ---------------------------------------------------------------------------

# Tipos que aumentam on_hand
_INBOUND_TYPES = {"purchase", "return", "adjustment_in"}
# Tipos que reduzem on_hand
_OUTBOUND_TYPES = {"dispatch", "write_off", "adjustment_out", "transfer"}
# Tipos que operam sobre quantity_reserved
_RESERVE_TYPES = {"reserve", "unreserve"}


class StockMovement(AuditModelMixin, models.Model):
    """
    Registro imutável de cada movimentação de estoque.

    NUNCA editar após criação. Para corrigir, criar um estorno
    (movement_type=ADJUSTMENT) com quantidade inversa.
    """

    class MovementType(models.TextChoices):
        # ── Entradas (aumentam on_hand) ───────────────────────────────────
        PURCHASE = "purchase", "Compra de fornecedor"
        RETURN = "return", "Devolução de instalação"
        ADJUSTMENT_IN = "adjustment_in", "Ajuste de entrada (inventário)"
        # ── Saídas (reduzem on_hand) ──────────────────────────────────────
        DISPATCH = "dispatch", "Expedição para instalação"
        WRITE_OFF = "write_off", "Baixa / descarte"
        ADJUSTMENT_OUT = "adjustment_out", "Ajuste de saída (inventário)"
        TRANSFER = "transfer", "Transferência interna"
        # ── Controle de reserva (operam sobre quantity_reserved) ──────────
        RESERVE = "reserve", "Reserva (contrato ReadyToInstall)"
        UNRESERVE = "unreserve", "Cancelamento de reserva"

    # Tipos de entrada/saída como propriedade de classe para uso nos serviços
    INBOUND_TYPES = _INBOUND_TYPES
    OUTBOUND_TYPES = _OUTBOUND_TYPES
    RESERVE_TYPES = _RESERVE_TYPES

    stock_item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name="movements",
        verbose_name="Item de estoque",
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
        verbose_name="Tipo",
        db_index=True,
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Quantidade",
        help_text="Sempre positivo. O tipo define se é entrada ou saída.",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Custo unitário (R$)",
    )
    reference_date = models.DateField(verbose_name="Data de referência")
    notes = models.TextField(blank=True, verbose_name="Observações")

    # Rastreabilidade — vínculo genérico com documento de origem
    # (StockEntry, WorkOrder ou Contract)
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Tipo do documento",
    )
    object_id = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="ID do documento"
    )
    source_document = GenericForeignKey("content_type", "object_id")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Movimentação de estoque"
        verbose_name_plural = "Movimentações de estoque"
        ordering = ["-reference_date", "-created_at"]
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
            models.Index(fields=["stock_item", "movement_type"]),
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_movement_type_display()} — "  # type: ignore[attr-defined]
            f"{self.stock_item.product} — {self.quantity} un"
        )

    def save(self, *args, **kwargs):  # type: ignore[override]
        """StockMovement é imutável após criação."""
        if self.pk:
            raise ValueError(
                "StockMovement é imutável. Crie um estorno em vez de editar."
            )
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Nota de entrada (compra de fornecedor)
# ---------------------------------------------------------------------------


class StockEntry(AuditModelMixin, models.Model):
    """
    Nota de entrada: recebimento físico de mercadoria do fornecedor.
    Ao ser confirmada, gera StockMovements do tipo PURCHASE e atualiza saldo.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        CONFIRMED = "confirmed", "Confirmada"
        CANCELLED = "cancelled", "Cancelada"

    supplier = models.ForeignKey(
        "catalog.Supplier",
        on_delete=models.PROTECT,
        related_name="stock_entries",
        verbose_name="Fornecedor",
    )
    entry_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Nº nota fiscal / pedido",
        help_text="Número da NF de entrada ou pedido de compra.",
    )
    entry_date = models.DateField(verbose_name="Data de recebimento")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="Status",
        db_index=True,
    )
    notes = models.TextField(blank=True, verbose_name="Observações")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Nota de entrada"
        verbose_name_plural = "Notas de entrada"
        ordering = ["-entry_date", "-created_at"]

    def __str__(self) -> str:
        ref = self.entry_number or f"#{self.pk}"
        return f"Entrada {ref} — {self.supplier.name} ({self.entry_date})"

    @property
    def total_value(self) -> Decimal:
        return sum((i.line_total for i in self.items.all()), Decimal("0"))  # type: ignore[attr-defined]

    @property
    def total_items(self) -> int:
        return self.items.count()  # type: ignore[attr-defined]


class StockEntryItem(AuditModelMixin, models.Model):
    """Linha de produto dentro de uma nota de entrada."""

    entry = models.ForeignKey(
        StockEntry,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Nota de entrada",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="entry_items",
        verbose_name="Produto",
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Quantidade",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Custo unitário (R$)",
    )
    serial_numbers = models.TextField(
        blank=True,
        verbose_name="Números de série",
        help_text="Um número de série por linha.",
    )

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Item da nota de entrada"
        verbose_name_plural = "Itens da nota de entrada"
        ordering = ["pk"]

    def __str__(self) -> str:
        return f"{self.product} × {self.quantity}"

    @property
    def line_total(self) -> Decimal:
        return self.quantity * self.unit_cost


# ---------------------------------------------------------------------------
# Reserva de estoque por contrato
# ---------------------------------------------------------------------------


class StockReservation(AuditModelMixin, models.Model):
    """
    Reserva de estoque vinculada a um contrato.

    Ciclo de vida:
      ACTIVE     — criada quando contrato entra em ReadyToInstall
      DISPATCHED — convertida quando WorkOrder entra em IN_PROGRESS
      PARTIAL    — expedida parcialmente (devolução registrada)
      CANCELLED  — contrato cancelado (sistema cancela automaticamente)

    Após billing confirmar a entrada, is_confirmed=True impede cancelamento
    sem aprovação de manager.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Ativa"
        DISPATCHED = "dispatched", "Expedida"
        PARTIAL = "partial", "Expedida parcialmente"
        CANCELLED = "cancelled", "Cancelada"

    contract = models.ForeignKey(
        "sales.Contract",
        on_delete=models.PROTECT,
        related_name="stock_reservations",
        verbose_name="Contrato",
    )
    stock_item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="Item de estoque",
    )
    quantity_reserved = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Quantidade reservada",
    )
    quantity_dispatched = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0"),
        verbose_name="Quantidade expedida",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name="Status",
        db_index=True,
    )
    is_confirmed = models.BooleanField(
        default=False,
        verbose_name="Confirmada pelo faturamento",
        help_text=(
            "Marcado automaticamente quando a entrada paga é confirmada. "
            "Impede cancelamento sem aprovação."
        ),
    )

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Reserva de estoque"
        verbose_name_plural = "Reservas de estoque"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["contract", "stock_item"],
                condition=models.Q(status__in=["active", "partial"]),
                name="unique_active_reservation_per_contract_item",
            )
        ]

    def __str__(self) -> str:
        return (
            f"Reserva {self.contract.code} — "
            f"{self.stock_item.product} × {self.quantity_reserved}"
        )

    @property
    def quantity_pending(self) -> Decimal:
        """Ainda não expedido."""
        return self.quantity_reserved - self.quantity_dispatched
