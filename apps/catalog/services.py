"""
Serviço de dimensionamento e precificação de sistemas fotovoltaicos.

Centraliza todos os cálculos de:
- Conversão de gasto mensal → consumo (kWh) → potência (kWp)
- Sugestão de kit (painéis + inversor)
- Composição de preço com markup e serviços
- Simulação de pagamento (à vista, financiamento, cartão)
- Cálculo de payback
"""

import math
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import F

from .models import Product, SolarConfig


@dataclass
class SizingResult:
    """Resultado do dimensionamento fotovoltaico."""

    consumo_kwh: Decimal = Decimal("0")
    kwp: Decimal = Decimal("0")
    geracao_estimada_kwh: Decimal = Decimal("0")
    economia_mensal: Decimal = Decimal("0")
    num_paineis: int = 0
    painel: Product | None = None
    potencia_dc_total_w: int = 0
    inversor: Product | None = None
    inversor_potencia_w: int = 0


@dataclass
class PricingResult:
    """Resultado da composição de preço."""

    custo_equipamentos: Decimal = Decimal("0")
    custo_servicos: Decimal = Decimal("0")
    mao_de_obra: Decimal = Decimal("0")
    frete: Decimal = Decimal("0")
    projeto_eletrico: Decimal = Decimal("0")
    valor_total: Decimal = Decimal("0")
    valor_avista: Decimal = Decimal("0")
    rwp: Decimal = Decimal("0")
    margem_ok: bool = True
    markup_aplicado: Decimal = Decimal("0")


@dataclass
class InstallmentOption:
    """Uma opção de parcelamento."""

    parcelas: int = 0
    valor_parcela: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    taxa_mensal: Decimal = Decimal("0")


@dataclass
class PaymentSimulation:
    """Simulação completa de formas de pagamento."""

    valor_avista: Decimal = Decimal("0")
    financiamento: list[InstallmentOption] = field(default_factory=list)
    cartao: list[InstallmentOption] = field(default_factory=list)
    entrada_minima: Decimal = Decimal("0")
    payback_meses: int = 0


class SolarSizingService:
    """
    Motor de cálculo para dimensionamento e precificação solar.

    Uso:
        config = SolarConfig.load()
        service = SolarSizingService(config)

        # Caminho automático: gasto mensal → kit
        sizing = service.sizing_from_cost(gasto_mensal=Decimal("450"))

        # Caminho manual: kWp direto
        sizing = service.sizing_from_kwp(kwp=Decimal("8.0"))

        # Precificação
        pricing = service.calculate_pricing(items_custo, kwp)

        # Pagamento
        payment = service.simulate_payment(valor_total, economia_mensal)
    """

    def __init__(self, config: SolarConfig | None = None):
        self.config = config or SolarConfig.load()

    # ── Dimensionamento ──────────────────────────────────────────────

    def kwh_from_cost(self, gasto_mensal: Decimal) -> Decimal:
        """Converte gasto mensal (R$) em consumo estimado (kWh)."""
        liquido = gasto_mensal - self.config.taxa_disponibilidade
        if liquido <= 0:
            return Decimal("0")
        return (liquido / self.config.tarifa_kwh).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def kwp_from_kwh(self, kwh_mensal: Decimal) -> Decimal:
        """Converte consumo mensal (kWh) em potência necessária (kWp)."""
        divisor = self.config.hsp * 30 * (1 - self.config.fator_perda)
        if divisor <= 0:
            return Decimal("0")
        return (kwh_mensal / divisor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def kwh_from_kwp(self, kwp: Decimal) -> Decimal:
        """Converte potência (kWp) em geração mensal estimada (kWh)."""
        return (kwp * self.config.hsp * 30 * (1 - self.config.fator_perda)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def economia_mensal(self, geracao_kwh: Decimal) -> Decimal:
        """Calcula economia mensal baseada na geração."""
        return (geracao_kwh * self.config.tarifa_kwh).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def suggest_panels(
        self, kwp: Decimal, painel: Product | None = None
    ) -> tuple[int, Product | None]:
        """
        Sugere quantidade de painéis para atingir a potência desejada.

        Se painel não for fornecido, seleciona o painel ativo de maior potência.
        Retorna (quantidade, painel_selecionado).
        """
        if painel is None:
            painel = (
                Product.objects.filter(
                    category=Product.Category.PANEL,
                    is_active=True,
                    power_w__isnull=False,
                    stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
                )
                .order_by("-power_w")
                .first()
            )
        if painel is None or not painel.power_w:
            return 0, None

        kwp_w = kwp * 1000  # kWp → Watts
        quantidade = math.ceil(float(kwp_w) / painel.power_w)
        return max(quantidade, 1), painel

    def suggest_inverter(self, dc_power_w: int) -> Product | None:
        """
        Sugere inversor compatível com a potência DC total dos painéis.
        Aplica o fator de oversizing configurado.
        """
        min_power = int(dc_power_w / float(self.config.oversizing_inversor))
        return (
            Product.objects.filter(
                category=Product.Category.INVERTER,
                is_active=True,
                power_w__gte=min_power,
                stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
            )
            .order_by("power_w")
            .first()
        )

    def sizing_from_cost(self, gasto_mensal: Decimal) -> SizingResult:
        """Caminho automático: gasto mensal (R$) → kit sugerido completo."""
        consumo = self.kwh_from_cost(gasto_mensal)
        kwp = self.kwp_from_kwh(consumo)
        return self._build_sizing(consumo, kwp)

    def sizing_from_kwp(self, kwp: Decimal) -> SizingResult:
        """Caminho manual: kWp direto → geração estimada + kit sugerido."""
        geracao = self.kwh_from_kwp(kwp)
        consumo = geracao  # No caminho manual, consumo é a geração estimada
        return self._build_sizing(consumo, kwp)

    def _build_sizing(self, consumo_kwh: Decimal, kwp: Decimal) -> SizingResult:
        """Constrói resultado de dimensionamento com sugestão de kit."""
        num_paineis, painel = self.suggest_panels(kwp)
        potencia_dc = num_paineis * (painel.power_w if painel else 0)
        inversor = self.suggest_inverter(potencia_dc) if potencia_dc > 0 else None

        # Recalcula kWp real baseado nos painéis selecionados
        kwp_real = Decimal(str(potencia_dc / 1000)) if potencia_dc else kwp
        geracao = self.kwh_from_kwp(kwp_real)
        economia = self.economia_mensal(geracao)

        return SizingResult(
            consumo_kwh=consumo_kwh,
            kwp=kwp_real,
            geracao_estimada_kwh=geracao,
            economia_mensal=economia,
            num_paineis=num_paineis,
            painel=painel,
            potencia_dc_total_w=potencia_dc,
            inversor=inversor,
            inversor_potencia_w=inversor.power_w if inversor else 0,
        )

    # ── Precificação ─────────────────────────────────────────────────

    def calculate_pricing(
        self,
        custo_equipamentos: Decimal,
        kwp: Decimal,
        markup: Decimal | None = None,
        mao_de_obra: Decimal | None = None,
        frete: Decimal | None = None,
        projeto: Decimal | None = None,
    ) -> PricingResult:
        """
        Calcula composição de preço completa.

        custo_equipamentos: soma dos preços de custo dos itens
        kwp: potência total do sistema
        markup: margem sobre equipamentos (se None, usa config)
        mao_de_obra/frete/projeto: override dos valores de config
        """
        mk = markup if markup is not None else self.config.markup_padrao
        mo = (
            mao_de_obra
            if mao_de_obra is not None
            else (self.config.mao_de_obra_por_kwp * kwp)
        )
        fr = frete if frete is not None else self.config.frete_fixo
        pj = projeto if projeto is not None else self.config.projeto_eletrico

        equip_com_markup = (custo_equipamentos * (1 + mk)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        custo_servicos = (mo + fr + pj).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        valor_total = equip_com_markup + custo_servicos
        valor_avista = (valor_total * (1 - self.config.desconto_avista_pct)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        kwp_w = kwp * 1000
        rwp = (
            (valor_avista / kwp_w).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if kwp_w > 0
            else Decimal("0")
        )

        return PricingResult(
            custo_equipamentos=custo_equipamentos,
            custo_servicos=custo_servicos,
            mao_de_obra=mo.quantize(Decimal("0.01")),
            frete=fr,
            projeto_eletrico=pj,
            valor_total=valor_total,
            valor_avista=valor_avista,
            rwp=rwp,
            margem_ok=rwp >= self.config.rwp_minimo,
            markup_aplicado=mk,
        )

    # ── Simulação de pagamento ───────────────────────────────────────

    def simulate_payment(
        self,
        valor_total: Decimal,
        economia_mensal: Decimal,
    ) -> PaymentSimulation:
        """Simula todas as formas de pagamento e calcula payback."""
        valor_avista = (valor_total * (1 - self.config.desconto_avista_pct)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        entrada_minima = (valor_total * self.config.entrada_minima_pct).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Financiamento bancário (valor cheio)
        financiamento = self._calc_installments(
            valor_total,
            self.config.taxa_mensal_financiamento,
            [12, 24, 36, 48, 60],
            self.config.max_parcelas_financiamento,
        )

        # Cartão de crédito (sobre valor restante após entrada)
        valor_cartao = valor_total - entrada_minima
        cartao = self._calc_installments(
            valor_cartao,
            self.config.taxa_mensal_cartao,
            list(range(1, self.config.max_parcelas_cartao + 1)),
            self.config.max_parcelas_cartao,
        )

        # Payback (baseado no valor à vista)
        payback = 0
        if economia_mensal > 0:
            payback = math.ceil(float(valor_avista / economia_mensal))

        return PaymentSimulation(
            valor_avista=valor_avista,
            financiamento=financiamento,
            cartao=cartao,
            entrada_minima=entrada_minima,
            payback_meses=payback,
        )

    def _calc_installments(
        self,
        valor: Decimal,
        taxa: Decimal,
        parcelas_list: list[int],
        max_parcelas: int,
    ) -> list[InstallmentOption]:
        """Calcula tabela Price para lista de quantidades de parcelas."""
        result = []
        taxa_f = float(taxa)
        valor_f = float(valor)

        for n in parcelas_list:
            if n > max_parcelas:
                break
            if n <= 0:
                continue

            if taxa_f == 0:
                parcela = valor_f / n
            else:
                # Tabela Price: PMT = PV × [i(1+i)^n] / [(1+i)^n - 1]
                fator = (taxa_f * (1 + taxa_f) ** n) / ((1 + taxa_f) ** n - 1)
                parcela = valor_f * fator

            parcela_dec = Decimal(str(parcela)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            total = parcela_dec * n

            result.append(
                InstallmentOption(
                    parcelas=n,
                    valor_parcela=parcela_dec,
                    total=total,
                    taxa_mensal=taxa,
                )
            )

        return result
