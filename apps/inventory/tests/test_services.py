"""
Testes dos serviços de estoque (InventoryService).
"""

import datetime
from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Product, Supplier
from apps.inventory.models import StockEntry, StockItem, StockMovement
from apps.inventory.services import InventoryService
from apps.users.models import User


def make_supplier(name="FornecedorTeste", slug="fornecedor-teste"):
    return Supplier.objects.create(name=name, slug=slug)


def make_product(supplier=None, model_name="IONS-5K M5"):
    if supplier is None:
        supplier = make_supplier()
    return Product.objects.create(
        supplier=supplier,
        category=Product.Category.INVERTER,
        brand="Intelbras",
        model_name=model_name,
        power_w=5000,
    )


def make_entry(supplier, products_qtd_cost: list[tuple]):
    """
    Cria StockEntry em DRAFT com os itens informados.
    products_qtd_cost: lista de (product, qty, unit_cost)
    """
    entry = StockEntry.objects.create(
        supplier=supplier,
        entry_date=datetime.date.today(),
        entry_number="NF-TEST-001",
    )
    for product, qty, cost in products_qtd_cost:
        entry.items.create(product=product, quantity=qty, unit_cost=cost)  # type: ignore[attr-defined]
    return entry


class ReceiveEntryTests(TestCase):
    def setUp(self):
        self.supplier = make_supplier()
        self.product = make_product(self.supplier)
        self.user = User.objects.create_user(
            username="gestor", password="testpass", role=User.Role.MANAGER
        )

    def test_receive_entry_updates_on_hand(self):
        entry = make_entry(
            self.supplier, [(self.product, Decimal("5"), Decimal("2900"))]
        )

        InventoryService.receive_entry(entry, user=self.user)

        stock = StockItem.objects.get(product=self.product)
        self.assertEqual(stock.quantity_on_hand, Decimal("5"))

    def test_receive_entry_creates_purchase_movement(self):
        entry = make_entry(
            self.supplier, [(self.product, Decimal("3"), Decimal("2900"))]
        )

        InventoryService.receive_entry(entry, user=self.user)

        movements = StockMovement.objects.filter(
            movement_type=StockMovement.MovementType.PURCHASE
        )
        self.assertEqual(movements.count(), 1)
        first = movements.first()
        self.assertIsNotNone(first)
        assert first is not None
        self.assertEqual(first.quantity, Decimal("3"))

    def test_receive_entry_transitions_status_to_confirmed(self):
        entry = make_entry(
            self.supplier, [(self.product, Decimal("2"), Decimal("2900"))]
        )

        InventoryService.receive_entry(entry)

        entry.refresh_from_db()
        self.assertEqual(entry.status, StockEntry.Status.CONFIRMED)

    def test_receive_entry_raises_if_already_confirmed(self):
        entry = make_entry(
            self.supplier, [(self.product, Decimal("1"), Decimal("2900"))]
        )
        InventoryService.receive_entry(entry)

        with self.assertRaises(ValueError):
            InventoryService.receive_entry(entry)

    def test_receive_entry_raises_if_no_items(self):
        entry = StockEntry.objects.create(
            supplier=self.supplier,
            entry_date=datetime.date.today(),
        )
        with self.assertRaises(ValueError):
            InventoryService.receive_entry(entry)


class AdjustStockTests(TestCase):
    def setUp(self):
        self.product = make_product()
        self.user = User.objects.create_user(
            username="gestor2", password="testpass", role=User.Role.MANAGER
        )
        self.stock = InventoryService.get_or_create_stock_item(self.product)
        self.stock.quantity_on_hand = Decimal("10")
        self.stock.save()

    def test_positive_delta_increases_on_hand(self):
        InventoryService.adjust_stock(
            self.product, Decimal("3"), "Inventário físico", self.user
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity_on_hand, Decimal("13"))

    def test_negative_delta_decreases_on_hand(self):
        InventoryService.adjust_stock(
            self.product, Decimal("-4"), "Peça danificada", self.user
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity_on_hand, Decimal("6"))

    def test_adjust_stock_raises_without_justification(self):
        with self.assertRaises(ValueError):
            InventoryService.adjust_stock(self.product, Decimal("1"), "  ", self.user)

    def test_adjustment_creates_movement_in(self):
        InventoryService.adjust_stock(
            self.product, Decimal("2"), "Contagem física", self.user
        )
        m = StockMovement.objects.filter(
            stock_item__product=self.product,
            movement_type=StockMovement.MovementType.ADJUSTMENT_IN,
        )
        self.assertEqual(m.count(), 1)

    def test_adjustment_creates_movement_out(self):
        InventoryService.adjust_stock(
            self.product, Decimal("-2"), "Descarte", self.user
        )
        m = StockMovement.objects.filter(
            stock_item__product=self.product,
            movement_type=StockMovement.MovementType.ADJUSTMENT_OUT,
        )
        self.assertEqual(m.count(), 1)


class GetAvailabilityTests(TestCase):
    def setUp(self):
        self.product = make_product()
        stock = InventoryService.get_or_create_stock_item(self.product)
        stock.quantity_on_hand = Decimal("8")
        stock.quantity_reserved = Decimal("3")
        stock.save()

    def test_get_availability_returns_correct_values(self):
        result = InventoryService.get_availability(self.product)
        self.assertEqual(result["on_hand"], Decimal("8"))
        self.assertEqual(result["reserved"], Decimal("3"))
        self.assertEqual(result["available"], Decimal("5"))
