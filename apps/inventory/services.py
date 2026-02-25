"""
InventoryService — camada de serviço do módulo de estoque.

Toda lógica de negócio que afeta saldos passa por aqui.
Views e signals chamam estes métodos; nunca manipulam StockItem diretamente.
"""

from datetime import date
from decimal import Decimal

from django.db import transaction


class InventoryService:
    """Serviços de movimentação e controle de estoque."""

    # ── Consulta ──────────────────────────────────────────────────────────────

    @staticmethod
    def get_or_create_stock_item(product):
        """Retorna (ou cria) o StockItem vinculado ao produto."""
        from apps.inventory.models import StockItem

        item, _ = StockItem.objects.get_or_create(product=product)
        return item

    @staticmethod
    def get_availability(product) -> dict:
        """
        Retorna dicionário com saldo atual do produto.

        Returns:
            {
                "on_hand": Decimal,
                "reserved": Decimal,
                "available": Decimal,
                "below_minimum": bool,
                "is_negative": bool,
            }
        """
        stock = InventoryService.get_or_create_stock_item(product)
        return {
            "on_hand": stock.quantity_on_hand,
            "reserved": stock.quantity_reserved,
            "available": stock.quantity_available,
            "below_minimum": stock.is_below_minimum,
            "is_negative": stock.is_negative,
        }

    # ── Nota de entrada ────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def receive_entry(entry, user=None):
        """
        Confirma uma nota de entrada (StockEntry DRAFT → CONFIRMED).

        Para cada StockEntryItem:
          1. Garante que StockItem existe
          2. Cria StockMovement PURCHASE
          3. Incrementa quantity_on_hand

        Returns:
            list[StockMovement] — movimentos criados
        """
        from apps.inventory.models import StockEntry, StockMovement

        if entry.status != StockEntry.Status.DRAFT:
            raise ValueError(
                f"Não é possível confirmar entrada com status '{entry.status}'."
            )
        if not entry.items.exists():
            raise ValueError("A nota de entrada não possui itens.")

        movements = []
        today = date.today()

        for item in entry.items.select_related("product"):
            stock = InventoryService.get_or_create_stock_item(item.product)

            movement = StockMovement(
                stock_item=stock,
                movement_type=StockMovement.MovementType.PURCHASE,
                quantity=item.quantity,
                unit_cost=item.unit_cost,
                reference_date=today,
                notes=f"Entrada NF {entry.entry_number or entry.pk} — {entry.supplier.name}",
                content_type_id=_content_type_id(entry),
                object_id=entry.pk,
                created_by=user,
            )
            movement.save()
            movements.append(movement)

            stock.quantity_on_hand += item.quantity
            stock.save(update_fields=["quantity_on_hand", "updated_at"])

        entry.status = StockEntry.Status.CONFIRMED
        entry.save(update_fields=["status", "updated_at"])

        return movements

    # ── Reservas ───────────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def create_reservations_for_contract(contract, user=None):
        """
        Cria StockReservations e StockMovements RESERVE para cada
        ProposalItem com produto vinculado do contrato.

        Chamado via signal quando Contract → READY_TO_INSTALL.

        Returns:
            list[StockReservation]
        """
        from apps.inventory.models import StockMovement, StockReservation
        from apps.sales.models import ProposalItem

        # Itens do contrato com produto do catálogo vinculado
        proposal = contract.proposal
        items = ProposalItem.objects.filter(
            proposal=proposal,
            product__isnull=False,
        ).select_related("product")

        today = date.today()
        reservations = []

        for item in items:
            stock = InventoryService.get_or_create_stock_item(item.product)
            qty = Decimal(str(item.quantity))

            # Cria ou atualiza reserva (pode já existir se contrato foi revertido)
            reservation, created = StockReservation.objects.get_or_create(
                contract=contract,
                stock_item=stock,
                defaults={
                    "quantity_reserved": qty,
                    "status": StockReservation.Status.ACTIVE,
                    "created_by": user,
                },
            )

            if not created:
                # Reativar reserva cancelada
                reservation.quantity_reserved = qty
                reservation.quantity_dispatched = Decimal("0")
                reservation.status = StockReservation.Status.ACTIVE
                reservation.save(
                    update_fields=[
                        "quantity_reserved",
                        "quantity_dispatched",
                        "status",
                        "updated_at",
                    ]
                )

            # Cria movement RESERVE
            StockMovement(
                stock_item=stock,
                movement_type=StockMovement.MovementType.RESERVE,
                quantity=qty,
                reference_date=today,
                notes=f"Reserva — contrato {contract.code}",
                content_type_id=_content_type_id(contract),
                object_id=contract.pk,
                created_by=user,
            ).save()

            stock.quantity_reserved += qty
            stock.save(update_fields=["quantity_reserved", "updated_at"])

            reservations.append(reservation)

        return reservations

    @staticmethod
    @transaction.atomic
    def cancel_reservations_for_contract(contract, user=None):
        """
        Cancela todas as reservas ACTIVE ou PARTIAL do contrato.
        Devolve quantity_reserved ao saldo disponível.

        Chamado via signal quando Contract → CANCELLED.
        """
        from apps.inventory.models import StockMovement, StockReservation

        today = date.today()
        reservations = StockReservation.objects.filter(
            contract=contract,
            status__in=[
                StockReservation.Status.ACTIVE,
                StockReservation.Status.PARTIAL,
            ],
        ).select_related("stock_item")

        for reservation in reservations:
            remaining = reservation.quantity_pending
            if remaining > 0:
                StockMovement(
                    stock_item=reservation.stock_item,
                    movement_type=StockMovement.MovementType.UNRESERVE,
                    quantity=remaining,
                    reference_date=today,
                    notes=f"Cancelamento — contrato {contract.code}",
                    content_type_id=_content_type_id(contract),
                    object_id=contract.pk,
                    created_by=user,
                ).save()

                reservation.stock_item.quantity_reserved -= remaining
                reservation.stock_item.save(
                    update_fields=["quantity_reserved", "updated_at"]
                )

            reservation.status = StockReservation.Status.CANCELLED
            reservation.save(update_fields=["status", "updated_at"])

    @staticmethod
    @transaction.atomic
    def confirm_reservations_for_contract(contract):
        """
        Marca as reservas do contrato como is_confirmed=True.
        Chamado quando o billing confirma a entrada paga.
        """
        from apps.inventory.models import StockReservation

        StockReservation.objects.filter(
            contract=contract,
            status=StockReservation.Status.ACTIVE,
        ).update(is_confirmed=True)

    # ── Expedição (WorkOrder → IN_PROGRESS) ────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def dispatch_for_work_order(work_order, user=None):
        """
        Converte as reservas ACTIVE do contrato em expedição real.
        Decrementa quantity_on_hand e quantity_reserved.

        Chamado via signal quando WorkOrder → IN_PROGRESS.

        Returns:
            list[StockMovement]
        """
        from apps.inventory.models import StockMovement, StockReservation

        today = date.today()
        reservations = StockReservation.objects.filter(
            contract=work_order.contract,
            status__in=[
                StockReservation.Status.ACTIVE,
                StockReservation.Status.PARTIAL,
            ],
        ).select_related("stock_item")

        movements = []
        for reservation in reservations:
            qty_to_dispatch = reservation.quantity_pending
            if qty_to_dispatch <= 0:
                continue

            movement = StockMovement(
                stock_item=reservation.stock_item,
                movement_type=StockMovement.MovementType.DISPATCH,
                quantity=qty_to_dispatch,
                reference_date=today,
                notes=f"Expedição OS {work_order.code} — contrato {work_order.contract.code}",
                content_type_id=_content_type_id(work_order),
                object_id=work_order.pk,
                created_by=user,
            )
            movement.save()
            movements.append(movement)

            stock = reservation.stock_item
            stock.quantity_on_hand -= qty_to_dispatch
            stock.quantity_reserved -= qty_to_dispatch
            stock.save(
                update_fields=["quantity_on_hand", "quantity_reserved", "updated_at"]
            )

            reservation.quantity_dispatched += qty_to_dispatch
            reservation.status = StockReservation.Status.DISPATCHED
            reservation.save(
                update_fields=["quantity_dispatched", "status", "updated_at"]
            )

        return movements

    # ── Devolução (WorkOrder → COMMISSIONED) ──────────────────────────────────

    @staticmethod
    @transaction.atomic
    def return_items(work_order, items_data: list[dict], user=None):
        """
        Registra devolução de peças sobressalentes ao estoque.

        Args:
            work_order: WorkOrder concluída/comissionada
            items_data: lista de dicts {"product": Product, "quantity": Decimal}
            user: usuário responsável

        Returns:
            list[StockMovement]
        """
        from apps.inventory.models import StockMovement

        today = date.today()
        movements = []

        for item_data in items_data:
            product = item_data["product"]
            qty = Decimal(str(item_data["quantity"]))
            if qty <= 0:
                continue

            stock = InventoryService.get_or_create_stock_item(product)
            movement = StockMovement(
                stock_item=stock,
                movement_type=StockMovement.MovementType.RETURN,
                quantity=qty,
                reference_date=today,
                notes=f"Devolução OS {work_order.code}",
                content_type_id=_content_type_id(work_order),
                object_id=work_order.pk,
                created_by=user,
            )
            movement.save()
            movements.append(movement)

            stock.quantity_on_hand += qty
            stock.save(update_fields=["quantity_on_hand", "updated_at"])

        return movements

    # ── Ajuste manual ──────────────────────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def adjust_stock(
        product, quantity_delta: Decimal, justification: str, user
    ) -> object:
        """
        Ajuste manual de inventário.
        quantity_delta positivo = entrada; negativo = saída.

        Requer permissão inventory.can_adjust (verificada na view).

        Returns:
            StockMovement criado
        """
        from apps.inventory.models import StockMovement

        if not justification.strip():
            raise ValueError("Justificativa é obrigatória para ajuste de inventário.")

        qty = abs(quantity_delta)
        movement_type = (
            StockMovement.MovementType.ADJUSTMENT_IN
            if quantity_delta >= 0
            else StockMovement.MovementType.ADJUSTMENT_OUT
        )

        stock = InventoryService.get_or_create_stock_item(product)

        movement = StockMovement(
            stock_item=stock,
            movement_type=movement_type,
            quantity=qty,
            reference_date=date.today(),
            notes=justification,
            created_by=user,
        )
        movement.save()

        stock.quantity_on_hand += quantity_delta
        stock.save(update_fields=["quantity_on_hand", "updated_at"])

        return movement


# ── Helpers internos ──────────────────────────────────────────────────────────


def _content_type_id(obj) -> int:
    """Retorna o ContentType.id do objeto informado."""
    from django.contrib.contenttypes.models import ContentType

    return ContentType.objects.get_for_model(obj).pk
