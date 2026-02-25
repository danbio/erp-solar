"""
Models do módulo Catálogo: fornecedores, produtos e configurações solares.

Supplier    — Cadastro de fornecedores de equipamentos (Intelbras, Soollar…)
Product     — Base polimórfica com campos comuns (preço, garantia, INMETRO…)
Inverter    — Herda Product; adiciona specs de inversor solar (MPPT, fase, CC…)
SolarPanel  — Herda Product; adiciona specs de módulo FV (Voc, Vmp, temp. coef…)
SolarConfig — Singleton com parâmetros de dimensionamento, precificação e financiamento

Arquitetura: herança multi-tabela (multi-table inheritance) do Django.
  • catalog_product   — campos comuns de todos os produtos
  • catalog_inverter  — campos exclusivos de inversores (JOIN por product_ptr)
  • catalog_solarpanel— campos exclusivos de módulos  (JOIN por product_ptr)
  • Produtos de outras categorias (estrutura, cabeamento…) usam Product diretamente.
"""

import logging
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import AuditModelMixin

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Fornecedor
# ---------------------------------------------------------------------------


class Supplier(AuditModelMixin, models.Model):
    """
    Fornecedor de equipamentos fotovoltaicos.
    Ex.: Intelbras, Soollar, BYD etc.
    """

    name = models.CharField(max_length=150, unique=True, verbose_name="Nome")
    slug = models.SlugField(max_length=150, unique=True, verbose_name="Slug")
    logo = models.ImageField(
        upload_to="suppliers/logos/",
        blank=True,
        verbose_name="Logotipo",
    )
    website = models.URLField(blank=True, verbose_name="Site")
    contact_email = models.EmailField(blank=True, verbose_name="E-mail de contato")
    contact_phone = models.CharField(max_length=20, blank=True, verbose_name="Telefone")
    notes = models.TextField(blank=True, verbose_name="Observações")

    # Futuro: integração via API
    api_url = models.URLField(blank=True, verbose_name="URL da API")
    api_key = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Chave da API",
        help_text="Credencial para sincronização automática de catálogo.",
    )

    is_active = models.BooleanField(default=True, verbose_name="Ativo")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Fornecedor"
        verbose_name_plural = "Fornecedores"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def active_products_count(self):
        return self.products.filter(is_active=True).count()


# ---------------------------------------------------------------------------
# Produto do catálogo (base)
# ---------------------------------------------------------------------------


class Product(AuditModelMixin, models.Model):
    """
    Tabela base para todos os itens do catálogo fotovoltaico.
    Contém campos comuns: identificação, preços, garantia e INMETRO.

    Use as subclasses ``Inverter`` e ``SolarPanel`` para inversores e módulos.
    Produtos de outras categorias (estrutura, cabeamento…) usam esta classe
    diretamente.
    """

    class Category(models.TextChoices):
        PANEL = "panel", "Módulo Solar"
        INVERTER = "inverter", "Inversor"
        STRUCTURE = "structure", "Estrutura de Fixação"
        STRING_BOX = "string_box", "String Box / Proteções"
        WIRING = "wiring", "Cabeamento e Conectores"
        OTHER = "other", "Outros"

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Fornecedor",
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        verbose_name="Categoria",
        db_index=True,
    )
    sku = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="SKU / Código",
        help_text="Código do produto no fornecedor.",
    )
    brand = models.CharField(max_length=100, verbose_name="Marca")
    model_name = models.CharField(max_length=150, verbose_name="Modelo")

    # ── Especificações comuns ─────────────────────────────────────────
    power_w = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Potência (W)",
        help_text="Potência nominal em Watts (obrigatório para painéis e inversores).",
    )
    inmetro_registry = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Registro INMETRO",
        help_text="Número de registro no INMETRO. Ex.: 002457/2024.",
    )
    efficiency = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Eficiência (%)",
    )
    warranty_years = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="Garantia (anos)"
    )
    datasheet_url = models.URLField(blank=True, verbose_name="Link do datasheet")
    description = models.TextField(blank=True, verbose_name="Descrição técnica")

    # Preços
    cost_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Preço de custo (R$)",
        help_text="Preço de tabela/custo do fornecedor.",
    )
    sale_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Preço de venda sugerido (R$)",
        help_text="Se vazio, será calculado usando markup padrão.",
    )
    last_price_update = models.DateField(
        null=True,
        blank=True,
        verbose_name="Última atualização de preço",
    )

    is_active = models.BooleanField(default=True, verbose_name="Ativo")

    class Meta(AuditModelMixin.Meta):
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
        ordering = ["category", "brand", "model_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "sku"],
                condition=models.Q(sku__gt=""),
                name="unique_supplier_sku",
            ),
        ]

    def __str__(self):
        power = f" {self.power_w}W" if self.power_w else ""
        return f"{self.brand} {self.model_name}{power}"

    def clean(self):
        super().clean()
        if self.category in (self.Category.PANEL, self.Category.INVERTER):
            if not self.power_w:
                raise ValidationError(
                    {"power_w": "Potência é obrigatória para painéis e inversores."}
                )

    def get_sale_price(self, markup=None):
        """Retorna preço de venda: explícito ou calculado com markup."""
        if self.sale_price:
            return self.sale_price
        if not self.cost_price:
            return Decimal("0.00")
        if markup is None:
            config = SolarConfig.load()
            markup = config.markup_padrao
        return round(self.cost_price * (1 + markup), 2)


# ---------------------------------------------------------------------------
# Inversor solar (herança multi-tabela de Product)
# ---------------------------------------------------------------------------


class Inverter(Product):
    """
    Inversor solar grid-tie.
    Herda todos os campos base de ``Product`` e adiciona specs CC/CA.
    A tabela ``catalog_inverter`` armazena apenas os campos adicionais;
    o JOIN com ``catalog_product`` é feito automaticamente pelo Django ORM.
    """

    class PhaseType(models.TextChoices):
        SINGLE = "single", "Monofásico"
        BI = "bi", "Bifásico"
        THREE = "three", "Trifásico"

    # Fase
    phase_type = models.CharField(
        max_length=10,
        choices=PhaseType.choices,
        blank=True,
        verbose_name="Tipo de fase",
    )

    # Entrada CC / MPPT
    max_dc_input_kwp = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Potência máx. entrada CC (kWp)",
        help_text="Potência máxima recomendada de painéis conectados.",
    )
    mppt_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Nº de rastreadores MPPT",
    )
    mppt_voltage_min_v = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Tensão mín. MPPT (V)",
        help_text="Tensão mínima da faixa de operação MPPT.",
    )
    mppt_voltage_max_v = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Tensão máx. MPPT (V)",
        help_text="Tensão máxima da faixa de operação MPPT.",
    )
    max_input_current_a = models.DecimalField(
        max_digits=6,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Corrente máx. entrada CC (A)",
    )

    # Saída CA
    output_voltage_v = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Tensão nominal saída CA (V)",
        help_text="Ex.: 220 V ou 380 V.",
    )

    # Proteção
    ip_protection = models.CharField(
        max_length=10,
        blank=True,
        verbose_name="Proteção IP",
        help_text="Ex.: IP65, IP66.",
    )

    class Meta:
        verbose_name = "Inversor"
        verbose_name_plural = "Inversores"
        ordering = ["brand", "model_name"]

    def save(self, *args, **kwargs):
        # Garante que a categoria base sempre reflita o tipo correto.
        self.category = Product.Category.INVERTER
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Módulo fotovoltaico (herança multi-tabela de Product)
# ---------------------------------------------------------------------------


class SolarPanel(Product):
    """
    Módulo fotovoltaico (painel solar).
    Herda os campos base de ``Product`` e adiciona parâmetros elétricos STC,
    coeficientes de temperatura, dimensões e garantia de desempenho.
    A tabela ``catalog_solarpanel`` armazena apenas os campos adicionais.
    """

    # ── Parâmetros elétricos STC ──────────────────────────────────────
    voc_v = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Voc – Tensão circuito aberto (V)",
        help_text="STC. Usado para calcular nº máximo de módulos em série.",
    )
    vmp_v = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Vmp – Tensão de operação (V)",
        help_text="STC. Usado para verificar faixa MPPT do inversor.",
    )
    isc_a = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Isc – Corrente de curto-circuito (A)",
        help_text="STC. Usado para dimensionar proteções.",
    )
    imp_a = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Imp – Corrente de operação (A)",
        help_text="STC. Usado para dimensionar cabeamento.",
    )

    # ── Coeficientes de temperatura ───────────────────────────────────
    temp_coeff_pmax = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name="Coef. temperatura Pmax (%/°C)",
        help_text="Negativo. Ex.: -0.0029 equivale a -0.29%/°C.",
    )
    temp_coeff_voc = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name="Coef. temperatura Voc (%/°C)",
        help_text="Negativo. Ex.: -0.0026 equivale a -0.26%/°C.",
    )
    temp_coeff_isc = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name="Coef. temperatura Isc (%/°C)",
        help_text="Positivo. Ex.: 0.00045 equivale a +0.045%/°C.",
    )

    # ── NMOT / tensão máx. sistema ────────────────────────────────────
    nmot_c = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="NMOT (°C)",
        help_text="Temperatura nominal do módulo em operação.",
    )
    max_system_voltage_v = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Tensão máx. do sistema (V)",
        help_text="1000 V ou 1500 V — define número máximo de módulos em série.",
    )

    # ── Célula ────────────────────────────────────────────────────────
    cell_type = models.CharField(
        max_length=80,
        blank=True,
        verbose_name="Tipo de célula",
        help_text="Ex.: Monocristalino N-type, Policristalino, etc.",
    )
    cell_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Nº de células",
    )

    # ── Físico ────────────────────────────────────────────────────────
    dimensions_mm = models.CharField(
        max_length=40,
        blank=True,
        verbose_name="Dimensões (mm)",
        help_text="Formato: L×A×P em mm. Ex.: 2278×1134×30.",
    )
    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Peso (kg)",
    )

    # ── Garantia de desempenho ────────────────────────────────────────
    warranty_performance_years = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Garantia de desempenho (anos)",
        help_text="Garantia de geração mínima (ex.: 30 anos).",
    )

    class Meta:
        verbose_name = "Módulo Solar"
        verbose_name_plural = "Módulos Solares"
        ordering = ["brand", "model_name"]

    def save(self, *args, **kwargs):
        # Garante que a categoria base sempre reflita o tipo correto.
        self.category = Product.Category.PANEL
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Configuração Solar (singleton)
# ---------------------------------------------------------------------------


class SolarConfig(models.Model):
    """
    Singleton com parâmetros dinâmicos de dimensionamento, precificação
    e financiamento. Editável via Django Admin sem necessidade de deploy.

    Uso: SolarConfig.load() — retorna a instância única, criando se necessário.
    """

    # ── Tarifas ──────────────────────────────────────────────────────
    tarifa_kwh = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        default=Decimal("0.8500"),
        verbose_name="Tarifa (R$/kWh)",
        help_text="Tarifa média da distribuidora local (ex: Energisa TO).",
    )
    taxa_disponibilidade = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("50.00"),
        verbose_name="Taxa de disponibilidade (R$)",
        help_text="Custo mínimo da conta de luz (iluminação pública, etc.).",
    )

    # ── Técnicos ─────────────────────────────────────────────────────
    hsp = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal("5.20"),
        verbose_name="HSP (h/dia)",
        help_text="Horas de Sol Pleno da região.",
    )
    fator_perda = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal("0.20"),
        verbose_name="Fator de perda",
        help_text="Perdas do sistema (0.20 = 20%).",
    )
    oversizing_inversor = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal("1.20"),
        verbose_name="Oversizing do inversor",
        help_text="Fator de sobredimensionamento do inversor (ex: 1.20 = 120%).",
    )

    # ── Precificação ─────────────────────────────────────────────────
    markup_padrao = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.3000"),
        verbose_name="Markup padrão",
        help_text="Margem sobre equipamentos (0.30 = 30%).",
    )
    mao_de_obra_por_kwp = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("500.00"),
        verbose_name="Mão de obra (R$/kWp)",
        help_text="Custo de instalação por kWp.",
    )
    frete_fixo = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Frete fixo (R$)",
        help_text="Valor fixo de frete (0 se incluso na MO).",
    )
    projeto_eletrico = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Projeto elétrico (R$)",
        help_text="Custo do projeto elétrico (0 se incluso na MO).",
    )
    desconto_avista_pct = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0700"),
        verbose_name="Desconto à vista (%)",
        help_text="Desconto para pagamento à vista (0.07 = 7%).",
    )
    rwp_minimo = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("3.50"),
        verbose_name="R$/Wp mínimo",
        help_text="Piso de preço por Watt-pico. Abaixo disso, proposta precisa de aprovação.",
    )

    # ── Financiamento ────────────────────────────────────────────────
    carencia_dias = models.PositiveIntegerField(
        default=90,
        verbose_name="Carência financiamento (dias)",
        help_text="Prazo de carência para primeira parcela de financiamento bancário.",
    )
    taxa_mensal_financiamento = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        default=Decimal("0.0199"),
        verbose_name="Taxa mensal financiamento",
        help_text="Taxa de juros mensal para simulação de financiamento (0.0199 = 1.99%).",
    )
    taxa_mensal_cartao = models.DecimalField(
        max_digits=6,
        decimal_places=4,
        default=Decimal("0.0299"),
        verbose_name="Taxa mensal cartão",
        help_text="Taxa de juros mensal para parcelas no cartão (0.0299 = 2.99%).",
    )
    max_parcelas_financiamento = models.PositiveIntegerField(
        default=60,
        verbose_name="Máx. parcelas financiamento",
    )
    max_parcelas_cartao = models.PositiveIntegerField(
        default=21,
        verbose_name="Máx. parcelas cartão",
    )
    entrada_minima_pct = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.3000"),
        verbose_name="Entrada mínima (%)",
        help_text="Percentual mínimo de entrada para pagamento no cartão (0.30 = 30%).",
    )

    # ── Proposta ─────────────────────────────────────────────────────
    validade_dias = models.PositiveIntegerField(
        default=15,
        verbose_name="Validade da proposta (dias)",
    )

    class Meta:
        verbose_name = "Configuração Solar"
        verbose_name_plural = "Configuração Solar"

    def __str__(self):
        return "Configuração Solar"

    def clean(self):
        super().clean()
        # Impede criação de múltiplas instâncias
        if not self.pk and SolarConfig.objects.exists():
            raise ValidationError(
                "Já existe uma configuração solar. Edite a existente."
            )

    @classmethod
    def load(cls):
        """
        Retorna a instância singleton, criando com defaults se não existir.
        Em caso de DB inacessível (migrate pendente, fresh deploy),
        retorna instância em memória com valores padrão.
        """
        try:
            obj, created = cls.objects.get_or_create(pk=1)
            if created:
                logger.info("SolarConfig criado com valores padrão.")
            return obj
        except Exception:
            logger.warning(
                "SolarConfig.load(): tabela inacessível (migrate pendente?). "
                "Usando instância em memória com defaults.",
                exc_info=True,
            )
            return cls()
