"""Testes do SolarSizingService."""

from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import Product, SolarConfig, Supplier
from apps.catalog.services import SolarSizingService
from apps.inventory.models import StockItem


class SolarSizingServiceTest(TestCase):
    def setUp(self):
        SolarConfig.objects.all().delete()
        self.config = SolarConfig.objects.create(
            pk=1,
            tarifa_kwh=Decimal("0.85"),
            taxa_disponibilidade=Decimal("50.00"),
            hsp=Decimal("5.20"),
            fator_perda=Decimal("0.20"),
            oversizing_inversor=Decimal("1.20"),
            markup_padrao=Decimal("0.30"),
            mao_de_obra_por_kwp=Decimal("500.00"),
            frete_fixo=Decimal("0.00"),
            projeto_eletrico=Decimal("0.00"),
            desconto_avista_pct=Decimal("0.07"),
            rwp_minimo=Decimal("3.50"),
            entrada_minima_pct=Decimal("0.30"),
            taxa_mensal_financiamento=Decimal("0.0199"),
            taxa_mensal_cartao=Decimal("0.0299"),
            max_parcelas_financiamento=60,
            max_parcelas_cartao=21,
            validade_dias=15,
        )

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
        self.inverter = Product.objects.create(
            supplier=self.supplier,
            category=Product.Category.INVERTER,
            brand="Intelbras",
            model_name="INV-8000",
            power_w=8000,
            cost_price=Decimal("5000.00"),
            is_active=True,
        )

        # O signal post_save de Product cria StockItem com qty=0.
        # Precisamos popular estoque para que suggest_panels/suggest_inverter
        # encontrem produtos com estoque disponível.
        StockItem.objects.filter(product=self.panel).update(quantity_on_hand=100)
        StockItem.objects.filter(product=self.inverter).update(quantity_on_hand=10)

        self.service = SolarSizingService(self.config)

    # ── Dimensionamento ──────────────────────────────────────────

    def test_kwh_from_cost(self):
        # (450 - 50) / 0.85 ≈ 470.59
        result = self.service.kwh_from_cost(Decimal("450.00"))
        self.assertEqual(result, Decimal("470.59"))

    def test_kwh_from_cost_below_taxa(self):
        result = self.service.kwh_from_cost(Decimal("30.00"))
        self.assertEqual(result, Decimal("0"))

    def test_kwp_from_kwh(self):
        # 470.59 / (5.2 × 30 × 0.80) = 470.59 / 124.8 ≈ 3.77
        result = self.service.kwp_from_kwh(Decimal("470.59"))
        self.assertEqual(result, Decimal("3.77"))

    def test_kwh_from_kwp(self):
        # 8 × 5.2 × 30 × 0.80 = 998.4
        result = self.service.kwh_from_kwp(Decimal("8.00"))
        self.assertEqual(result, Decimal("998.40"))

    def test_economia_mensal(self):
        # 998.4 × 0.85 = 848.64
        result = self.service.economia_mensal(Decimal("998.40"))
        self.assertEqual(result, Decimal("848.64"))

    def test_suggest_panels(self):
        # 8 kWp = 8000W / 605W = 13.22 → 14 painéis
        qty, panel = self.service.suggest_panels(Decimal("8.00"))
        self.assertEqual(qty, 14)
        self.assertEqual(panel, self.panel)

    def test_suggest_panels_no_panel_available(self):
        # Zerar estoque para simular "sem painel disponível"
        # (em vez de deletar, pois StockItem protege contra deleção)
        StockItem.objects.filter(product__category=Product.Category.PANEL).update(
            quantity_on_hand=0, quantity_reserved=0
        )
        qty, panel = self.service.suggest_panels(Decimal("8.00"))
        self.assertEqual(qty, 0)
        self.assertIsNone(panel)

    def test_suggest_inverter(self):
        # 14 × 605 = 8470W, mínimo = 8470 / 1.20 ≈ 7058W
        # Inversor de 8000W deve ser sugerido
        inverter = self.service.suggest_inverter(8470)
        self.assertEqual(inverter, self.inverter)

    def test_sizing_from_cost_full_flow(self):
        sizing = self.service.sizing_from_cost(Decimal("450.00"))
        self.assertEqual(sizing.consumo_kwh, Decimal("470.59"))
        self.assertGreater(sizing.kwp, Decimal("0"))
        self.assertGreater(sizing.num_paineis, 0)
        self.assertIsNotNone(sizing.painel)
        self.assertGreater(sizing.geracao_estimada_kwh, Decimal("0"))
        self.assertGreater(sizing.economia_mensal, Decimal("0"))

    def test_sizing_from_kwp_full_flow(self):
        sizing = self.service.sizing_from_kwp(Decimal("8.00"))
        self.assertGreater(sizing.kwp, Decimal("0"))
        self.assertEqual(sizing.num_paineis, 14)
        self.assertGreater(sizing.geracao_estimada_kwh, Decimal("0"))

    # ── Precificação ─────────────────────────────────────────────

    def test_calculate_pricing(self):
        # 14 painéis × R$850 + 1 inversor × R$5000 = R$16.900
        custo_equip = Decimal("16900.00")
        kwp = Decimal("8.47")  # 14×605=8470W

        pricing = self.service.calculate_pricing(custo_equip, kwp)

        # Total: 16900 × 1.30 + 500 × 8.47 = 21970 + 4235 = 26205
        self.assertEqual(pricing.valor_total, Decimal("26205.00"))
        # À vista: 26205 × 0.93 = 24370.65
        self.assertEqual(pricing.valor_avista, Decimal("24370.65"))
        # R$/Wp: 24370.65 / 8470 ≈ 2.88
        self.assertGreater(pricing.rwp, Decimal("0"))

    def test_pricing_margem_gate(self):
        # Com custo muito baixo, R$/Wp deve ficar abaixo do mínimo
        pricing = self.service.calculate_pricing(Decimal("5000.00"), Decimal("8.00"))
        # Se rwp < 3.50, margem_ok deve ser False
        if pricing.rwp < self.config.rwp_minimo:
            self.assertFalse(pricing.margem_ok)

    def test_pricing_with_custom_markup(self):
        pricing = self.service.calculate_pricing(
            Decimal("10000.00"),
            Decimal("5.00"),
            markup=Decimal("0.50"),
        )
        # 10000 × 1.50 + 500 × 5 = 15000 + 2500 = 17500
        self.assertEqual(pricing.valor_total, Decimal("17500.00"))
        self.assertEqual(pricing.markup_aplicado, Decimal("0.50"))

    # ── Pagamento ────────────────────────────────────────────────

    def test_simulate_payment(self):
        payment = self.service.simulate_payment(Decimal("26000.00"), Decimal("850.00"))
        # À vista com 7% desconto
        self.assertEqual(
            payment.valor_avista,
            Decimal("24180.00"),
        )
        # Entrada mínima: 26000 × 0.30 = 7800
        self.assertEqual(payment.entrada_minima, Decimal("7800.00"))
        # Deve ter opções de financiamento
        self.assertGreater(len(payment.financiamento), 0)
        # Deve ter opções de cartão
        self.assertGreater(len(payment.cartao), 0)
        # Payback: 24180 / 850 ≈ 29 meses
        self.assertGreater(payment.payback_meses, 0)

    def test_simulate_payment_zero_economia(self):
        payment = self.service.simulate_payment(Decimal("26000.00"), Decimal("0"))
        self.assertEqual(payment.payback_meses, 0)
