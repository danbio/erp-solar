"""
Signals do módulo de estoque.

  • catalog.Product  post_save → cria StockItem automaticamente
  • sales.Contract   post_save → reserva / cancela conforme status
  • installation.WorkOrder post_save → expede conforme status
  • billing.PaymentEntry post_save → firma reservas ao confirmar entrada
"""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


# ── Catalog: criar StockItem ao cadastrar produto ─────────────────────────────


@receiver(post_save, sender="catalog.Product")
def create_stock_item_for_product(sender, instance, created, **kwargs):
    """Cria StockItem automaticamente ao cadastrar um novo produto."""
    if created:
        from apps.inventory.services import InventoryService

        InventoryService.get_or_create_stock_item(instance)
        logger.info("StockItem criado para produto %s (pk=%s)", instance, instance.pk)


# ── Sales: reservar / cancelar ao mudar status do contrato ───────────────────


@receiver(post_save, sender="sales.Contract")
def handle_contract_status_change(sender, instance, **kwargs):
    """
    Dispara reserva de estoque ao entrar em ReadyToInstall,
    e cancela reservas se o contrato for cancelado.
    """
    from apps.inventory.services import InventoryService
    from apps.sales.models import Contract

    status = instance.status

    if status == Contract.Status.READY_TO_INSTALL:
        try:
            reservations = InventoryService.create_reservations_for_contract(instance)
            logger.info(
                "Contrato %s → ReadyToInstall: %d reservas criadas",
                instance.code,
                len(reservations),
            )
        except Exception:
            logger.exception("Erro ao criar reservas para contrato %s", instance.code)

    elif status == Contract.Status.CANCELLED:
        try:
            InventoryService.cancel_reservations_for_contract(instance)
            logger.info("Contrato %s → Cancelado: reservas canceladas", instance.code)
        except Exception:
            logger.exception("Erro ao cancelar reservas do contrato %s", instance.code)


# ── Installation: expedir ao iniciar OS ──────────────────────────────────────


@receiver(post_save, sender="installation.WorkOrder")
def handle_work_order_status_change(sender, instance, **kwargs):
    """
    Expede itens reservados quando WorkOrder muda para IN_PROGRESS.
    """
    from apps.installation.models import WorkOrder
    from apps.inventory.services import InventoryService

    if instance.status == WorkOrder.Status.IN_PROGRESS:
        try:
            movements = InventoryService.dispatch_for_work_order(instance)
            logger.info(
                "OS %s → IN_PROGRESS: %d movimentos de expedição criados",
                instance.code,
                len(movements),
            )
        except Exception:
            logger.exception("Erro ao expedir itens para OS %s", instance.code)


# ── Billing: firmar reservas ao confirmar entrada paga ───────────────────────


@receiver(post_save, sender="billing.PaymentEntry")
def handle_payment_entry_confirmed(sender, instance, **kwargs):
    """
    Marca as reservas do contrato como is_confirmed=True quando
    o PaymentEntry de entrada é confirmado.
    """
    from apps.inventory.services import InventoryService

    if instance.confirmed:
        try:
            contract = instance.invoice.contract
            InventoryService.confirm_reservations_for_contract(contract)
            logger.info(
                "PaymentEntry %s confirmado: reservas do contrato %s firmadas",
                instance.pk,
                contract.code,
            )
        except Exception:
            logger.exception(
                "Erro ao firmar reservas para PaymentEntry %s", instance.pk
            )
