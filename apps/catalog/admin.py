from django.contrib import admin

from .models import Inverter, Product, SolarConfig, SolarPanel, Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "is_active",
        "active_products_count",
        "website",
        "created_at",
    ]
    list_filter = ["is_active"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["name"]

    def active_products_count(self, obj):
        return obj.active_products_count

    active_products_count.short_description = "Produtos ativos"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Admin para produtos genéricos (estrutura, cabeamento, string box, outros)."""

    list_display = [
        "brand",
        "model_name",
        "category",
        "power_w",
        "supplier",
        "cost_price",
        "sale_price",
        "is_active",
    ]
    list_filter = ["category", "supplier", "is_active"]
    search_fields = ["brand", "model_name", "sku"]
    list_editable = ["cost_price", "sale_price", "is_active"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["category", "brand", "model_name"]

    def get_queryset(self, request):
        # Exibe apenas produtos que não são Inversor nem Módulo Solar
        # (esses têm seus próprios admins via InverterAdmin / SolarPanelAdmin)
        qs = super().get_queryset(request)
        return qs.exclude(
            category__in=[Product.Category.INVERTER, Product.Category.PANEL]
        )

    fieldsets = (
        (
            "Identificação",
            {
                "fields": (
                    "supplier",
                    "category",
                    "sku",
                    "brand",
                    "model_name",
                    "description",
                )
            },
        ),
        (
            "Especificações",
            {
                "fields": (
                    "power_w",
                    "efficiency",
                    "inmetro_registry",
                    "warranty_years",
                    "datasheet_url",
                )
            },
        ),
        (
            "Preços",
            {
                "fields": (
                    "cost_price",
                    "sale_price",
                    "last_price_update",
                )
            },
        ),
        (
            "Status",
            {"fields": ("is_active",)},
        ),
        (
            "Auditoria",
            {
                "classes": ("collapse",),
                "fields": ("created_at", "updated_at", "created_by"),
            },
        ),
    )


@admin.register(Inverter)
class InverterAdmin(admin.ModelAdmin):
    """Admin completo para inversores solares."""

    list_display = [
        "brand",
        "model_name",
        "power_w",
        "phase_type",
        "mppt_count",
        "efficiency",
        "supplier",
        "cost_price",
        "is_active",
    ]
    list_filter = ["phase_type", "supplier", "is_active", "mppt_count"]
    search_fields = ["brand", "model_name", "sku", "inmetro_registry"]
    list_editable = ["cost_price", "is_active"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["brand", "model_name"]

    fieldsets = (
        (
            "Identificação",
            {
                "fields": (
                    "supplier",
                    "sku",
                    "brand",
                    "model_name",
                    "description",
                )
            },
        ),
        (
            "Especificações gerais",
            {
                "fields": (
                    "power_w",
                    "phase_type",
                    "efficiency",
                    "inmetro_registry",
                    "warranty_years",
                    "datasheet_url",
                )
            },
        ),
        (
            "Entradas CC / MPPT",
            {
                "fields": (
                    "max_dc_input_kwp",
                    "mppt_count",
                    ("mppt_voltage_min_v", "mppt_voltage_max_v"),
                    "max_input_current_a",
                ),
            },
        ),
        (
            "Saída CA",
            {
                "fields": (
                    "output_voltage_v",
                    "ip_protection",
                ),
            },
        ),
        (
            "Preços",
            {
                "fields": (
                    "cost_price",
                    "sale_price",
                    "last_price_update",
                )
            },
        ),
        (
            "Status",
            {"fields": ("is_active",)},
        ),
        (
            "Auditoria",
            {
                "classes": ("collapse",),
                "fields": ("created_at", "updated_at", "created_by"),
            },
        ),
    )


@admin.register(SolarPanel)
class SolarPanelAdmin(admin.ModelAdmin):
    """Admin completo para módulos fotovoltaicos."""

    list_display = [
        "brand",
        "model_name",
        "power_w",
        "cell_type",
        "voc_v",
        "efficiency",
        "supplier",
        "cost_price",
        "is_active",
    ]
    list_filter = ["cell_type", "supplier", "is_active", "max_system_voltage_v"]
    search_fields = ["brand", "model_name", "sku", "inmetro_registry", "cell_type"]
    list_editable = ["cost_price", "is_active"]
    readonly_fields = ["created_at", "updated_at", "created_by"]
    ordering = ["brand", "model_name"]

    fieldsets = (
        (
            "Identificação",
            {
                "fields": (
                    "supplier",
                    "sku",
                    "brand",
                    "model_name",
                    "description",
                )
            },
        ),
        (
            "Especificações gerais",
            {
                "fields": (
                    "power_w",
                    "efficiency",
                    "inmetro_registry",
                    "warranty_years",
                    "warranty_performance_years",
                    "datasheet_url",
                )
            },
        ),
        (
            "Parâmetros elétricos STC",
            {
                "fields": (
                    ("voc_v", "vmp_v"),
                    ("isc_a", "imp_a"),
                ),
            },
        ),
        (
            "Coeficientes de temperatura",
            {
                "classes": ("collapse",),
                "fields": (
                    ("temp_coeff_pmax", "temp_coeff_voc", "temp_coeff_isc"),
                    ("nmot_c", "max_system_voltage_v"),
                ),
            },
        ),
        (
            "Célula e dimensões",
            {
                "classes": ("collapse",),
                "fields": (
                    ("cell_type", "cell_count"),
                    "dimensions_mm",
                    "weight_kg",
                ),
            },
        ),
        (
            "Preços",
            {
                "fields": (
                    "cost_price",
                    "sale_price",
                    "last_price_update",
                )
            },
        ),
        (
            "Status",
            {"fields": ("is_active",)},
        ),
        (
            "Auditoria",
            {
                "classes": ("collapse",),
                "fields": ("created_at", "updated_at", "created_by"),
            },
        ),
    )


@admin.register(SolarConfig)
class SolarConfigAdmin(admin.ModelAdmin):
    fieldsets = (
        (
            "Tarifas de energia",
            {
                "fields": ("tarifa_kwh", "taxa_disponibilidade"),
                "description": "Valores da distribuidora de energia local.",
            },
        ),
        (
            "Parâmetros técnicos",
            {
                "fields": ("hsp", "fator_perda", "oversizing_inversor"),
                "description": "Parâmetros de dimensionamento fotovoltaico.",
            },
        ),
        (
            "Precificação",
            {
                "fields": (
                    "markup_padrao",
                    "mao_de_obra_por_kwp",
                    "frete_fixo",
                    "projeto_eletrico",
                    "desconto_avista_pct",
                    "rwp_minimo",
                ),
            },
        ),
        (
            "Financiamento",
            {
                "fields": (
                    "carencia_dias",
                    "taxa_mensal_financiamento",
                    "taxa_mensal_cartao",
                    "max_parcelas_financiamento",
                    "max_parcelas_cartao",
                    "entrada_minima_pct",
                ),
            },
        ),
        (
            "Proposta",
            {
                "fields": ("validade_dias",),
            },
        ),
    )

    def has_add_permission(self, request):
        # Só permite criar se ainda não existir
        return not SolarConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
