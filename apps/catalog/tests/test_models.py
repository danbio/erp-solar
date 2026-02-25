"""Testes dos models da app catalog."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.catalog.models import Product, SolarConfig, Supplier


class SupplierModelTest(TestCase):
    def setUp(self):
        self.supplier = Supplier.objects.create(
            name="Intelbras",
            slug="intelbras",
            website="https://intelbras.com.br",
            is_active=True,
        )

    def test_str_returns_name(self):
        self.assertEqual(str(self.supplier), "Intelbras")

    def test_active_products_count_empty(self):
        self.assertEqual(self.supplier.active_products_count, 0)

    def test_active_products_count_with_products(self):
        Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.PANEL,
            brand="Intelbras",
            model_name="IMS-605",
            power_w=605,
            cost_price=Decimal("850.00"),
            is_active=True,
        )
        Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.PANEL,
            brand="Intelbras",
            model_name="IMS-400",
            power_w=400,
            cost_price=Decimal("600.00"),
            is_active=False,  # inativo
        )
        self.assertEqual(self.supplier.active_products_count, 1)


class ProductModelTest(TestCase):
    def setUp(self):
        self.supplier = Supplier.objects.create(
            name="Intelbras", slug="intelbras", is_active=True
        )
        self.panel = Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.PANEL,
            brand="Intelbras",
            model_name="IMS-605-NH",
            power_w=605,
            cost_price=Decimal("850.00"),
            is_active=True,
        )

    def test_str_includes_power(self):
        self.assertEqual(str(self.panel), "Intelbras IMS-605-NH 605W")

    def test_str_without_power(self):
        product = Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.STRUCTURE,
            brand="K2",
            model_name="SingleRail",
            cost_price=Decimal("150.00"),
        )
        self.assertEqual(str(product), "K2 SingleRail")

    def test_clean_panel_requires_power(self):
        product = Product(
            supplier=self.supplier,
            category=Product.Category.PANEL,
            brand="Test",
            model_name="Test",
            cost_price=Decimal("100.00"),
            power_w=None,
        )
        with self.assertRaises(ValidationError) as ctx:
            product.clean()
        self.assertIn("power_w", ctx.exception.message_dict)

    def test_clean_inverter_requires_power(self):
        product = Product(
            supplier=self.supplier,
            category=Product.Category.INVERTER,
            brand="Test",
            model_name="Test",
            cost_price=Decimal("100.00"),
            power_w=None,
        )
        with self.assertRaises(ValidationError):
            product.clean()

    def test_clean_structure_no_power_required(self):
        product = Product(
            supplier=self.supplier,
            category=Product.Category.STRUCTURE,
            brand="Test",
            model_name="Test",
            cost_price=Decimal("100.00"),
        )
        # Não deve levantar exceção
        product.clean()

    def test_get_sale_price_explicit(self):
        self.panel.sale_price = Decimal("1100.00")
        self.panel.save()
        self.assertEqual(self.panel.get_sale_price(), Decimal("1100.00"))

    def test_get_sale_price_calculated_with_markup(self):
        SolarConfig.objects.all().delete()
        SolarConfig.objects.create(pk=1, markup_padrao=Decimal("0.30"))
        price = self.panel.get_sale_price()
        expected = Decimal("1105.00")  # 850 × 1.30 = 1105
        self.assertEqual(price, expected)

    def test_unique_supplier_sku_constraint(self):
        Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.INVERTER,
            brand="Intelbras",
            model_name="INV-8000",
            sku="INV-8000",
            power_w=8000,
            cost_price=Decimal("5000.00"),
        )
        with self.assertRaises(Exception):
            Product.objects.create(
                supplier=self.supplier,
                category=Product.Category.INVERTER,
                brand="Intelbras",
                model_name="INV-8000-DUP",
                sku="INV-8000",  # duplicado
                power_w=8000,
                cost_price=Decimal("5500.00"),
            )


class SolarConfigModelTest(TestCase):
    def test_load_creates_default(self):
        SolarConfig.objects.all().delete()
        config = SolarConfig.load()
        self.assertIsNotNone(config)
        self.assertEqual(config.pk, 1)
        self.assertEqual(config.tarifa_kwh, Decimal("0.8500"))

    def test_load_returns_same_instance(self):
        SolarConfig.objects.all().delete()
        config1 = SolarConfig.load()
        config2 = SolarConfig.load()
        self.assertEqual(config1.pk, config2.pk)

    def test_str(self):
        config = SolarConfig.load()
        self.assertEqual(str(config), "Configuração Solar")

    def test_clean_prevents_second_instance(self):
        SolarConfig.load()  # Cria primeira
        second = SolarConfig()
        with self.assertRaises(ValidationError):
            second.clean()
