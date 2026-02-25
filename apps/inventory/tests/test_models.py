"""
Testes unitários dos models de estoque.

O signal `post_save` de `catalog.Product` cria automaticamente um `StockItem`
para cada produto novo. Por isso, nos testes usamos `get_or_create` ou
`update()` para evitar conflitos de UNIQUE constraint.
"""

from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Supplier
from apps.inventory.models import StockEntry, StockItem, StockMovement


def make_supplier():
    """Cria um fornecedor de teste."""
    return Supplier.objects.create(name="Intelbras Test", slug="intelbras-test")


def make_product(supplier=None):
    """Cria um produto de teste (signal criará StockItem automaticamente)."""
    from apps.catalog.models import Product

    if supplier is None:
        supplier = make_supplier()
    return Product.objects.create(
        supplier=supplier,
        category=Product.Category.INVERTER,
        brand="Intelbras",
        model_name="IONS-5K M5",
        power_w=5000,
    )


class StockItemPropertyTests(TestCase):
    """Testes das propriedades calculadas do StockItem."""

    def setUp(self):
        product = make_product()
        # StockItem já foi criado pelo signal post_save do Product.
        # Apenas atualizamos os valores para o cenário do teste.
        StockItem.objects.filter(product=product).update(
            quantity_on_hand=Decimal("10"),
            quantity_reserved=Decimal("3"),
            minimum_quantity=Decimal("5"),
        )
        self.stock = StockItem.objects.get(product=product)

    def test_quantity_available_is_on_hand_minus_reserved(self):
        """Disponível = em mãos - reservado."""
        self.assertEqual(self.stock.quantity_available, Decimal("7"))

    def test_is_below_minimum_false_when_above(self):
        """Não deve indicar estoque baixo quando disponível > mínimo."""
        self.assertFalse(self.stock.is_below_minimum)

    def test_is_below_minimum_true_when_below(self):
        """Deve indicar estoque baixo quando disponível < mínimo."""
        self.stock.quantity_reserved = Decimal("8")
        self.assertTrue(self.stock.is_below_minimum)

    def test_is_negative_true_when_reserved_exceeds_on_hand(self):
        """Deve indicar negativo quando reservado > em mãos."""
        self.stock.quantity_reserved = Decimal("12")
        self.assertTrue(self.stock.is_negative)


class StockMovementImmutabilityTest(TestCase):
    """Testa que StockMovement é imutável após criação."""

    def setUp(self):
        import datetime

        self.product = make_product()
        # Usa o StockItem já criado pelo signal
        self.stock = StockItem.objects.get(product=self.product)
        self.movement = StockMovement.objects.create(
            stock_item=self.stock,
            movement_type=StockMovement.MovementType.PURCHASE,
            quantity=Decimal("5"),
            reference_date=datetime.date.today(),
        )

    def test_editing_stock_movement_raises_error(self):
        """Editar StockMovement existente deve levantar ValueError."""
        with self.assertRaises(ValueError, msg="StockMovement é imutável"):
            self.movement.notes = "tentativa de edição"
            self.movement.save()


class StockEntryPropertyTests(TestCase):
    """Testes das propriedades calculadas de StockEntry."""

    def setUp(self):
        supplier = make_supplier()
        import datetime

        self.entry = StockEntry.objects.create(
            supplier=supplier,
            entry_date=datetime.date.today(),
            entry_number="NF-001",
        )
        product = make_product(supplier)
        self.entry.items.create(  # type: ignore[attr-defined]
            product=product,
            quantity=Decimal("2"),
            unit_cost=Decimal("2900.00"),
        )

    def test_total_value_is_sum_of_line_totals(self):
        """Valor total = soma dos itens (2 × R$2.900 = R$5.800)."""
        self.assertEqual(self.entry.total_value, Decimal("5800.00"))

    def test_total_items_count(self):
        """Total de itens = quantidade de linhas na entrada."""
        self.assertEqual(self.entry.total_items, 1)
