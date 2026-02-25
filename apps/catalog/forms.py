from django import forms

from .models import Inverter, Product, SolarConfig, SolarPanel, Supplier

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = [
            "name",
            "slug",
            "logo",
            "website",
            "contact_email",
            "contact_phone",
            "notes",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: Intelbras"}
            ),
            "slug": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: intelbras"}
            ),
            "logo": forms.ClearableFileInput(attrs={"class": INPUT_CSS}),
            "website": forms.URLInput(
                attrs={"class": INPUT_CSS, "placeholder": "https://..."}
            ),
            "contact_email": forms.EmailInput(attrs={"class": INPUT_CSS}),
            "contact_phone": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "(63) 99999-0000"}
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 rounded border-slate-border text-solar-500"}
            ),
        }


class ProductForm(forms.ModelForm):
    """Formulário genérico para produtos de outras categorias (estrutura, cabeamento…)."""

    class Meta:
        model = Product
        fields = [
            "supplier",
            "category",
            "sku",
            "brand",
            "model_name",
            "power_w",
            "efficiency",
            "inmetro_registry",
            "warranty_years",
            "datasheet_url",
            "description",
            "cost_price",
            "sale_price",
            "last_price_update",
            "is_active",
        ]
        widgets = {
            "supplier": forms.Select(attrs={"class": INPUT_CSS}),
            "category": forms.Select(attrs={"class": INPUT_CSS}),
            "sku": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Código do fornecedor"}
            ),
            "brand": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: Intelbras"}
            ),
            "model_name": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: IMS-605-NH"}
            ),
            "power_w": forms.NumberInput(
                attrs={"class": INPUT_CSS, "placeholder": "Watts"}
            ),
            "efficiency": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "%"}
            ),
            "inmetro_registry": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: 002457/2024"}
            ),
            "warranty_years": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 0}),
            "datasheet_url": forms.URLInput(
                attrs={"class": INPUT_CSS, "placeholder": "https://..."}
            ),
            "description": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
            "cost_price": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "sale_price": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "last_price_update": forms.DateInput(
                attrs={"class": INPUT_CSS, "type": "date"}
            ),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 rounded border-slate-border text-solar-500"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)


class InverterForm(forms.ModelForm):
    """Formulário completo para cadastro/edição de inversores."""

    class Meta:
        model = Inverter
        fields = [
            "supplier",
            "sku",
            "brand",
            "model_name",
            "power_w",
            "phase_type",
            "max_dc_input_kwp",
            "mppt_count",
            "mppt_voltage_min_v",
            "mppt_voltage_max_v",
            "max_input_current_a",
            "output_voltage_v",
            "ip_protection",
            "efficiency",
            "inmetro_registry",
            "warranty_years",
            "datasheet_url",
            "description",
            "cost_price",
            "sale_price",
            "last_price_update",
            "is_active",
        ]
        widgets = {
            "supplier": forms.Select(attrs={"class": INPUT_CSS}),
            "sku": forms.TextInput(attrs={"class": INPUT_CSS}),
            "brand": forms.TextInput(attrs={"class": INPUT_CSS}),
            "model_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "power_w": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "phase_type": forms.Select(attrs={"class": INPUT_CSS}),
            "max_dc_input_kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "mppt_count": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 1}),
            "mppt_voltage_min_v": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "mppt_voltage_max_v": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "max_input_current_a": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.1"}
            ),
            "output_voltage_v": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "ip_protection": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "IP65"}
            ),
            "efficiency": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "inmetro_registry": forms.TextInput(attrs={"class": INPUT_CSS}),
            "warranty_years": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 0}),
            "datasheet_url": forms.URLInput(attrs={"class": INPUT_CSS}),
            "description": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
            "cost_price": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "sale_price": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "last_price_update": forms.DateInput(
                attrs={"class": INPUT_CSS, "type": "date"}
            ),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 rounded border-slate-border text-solar-500"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)


class SolarPanelForm(forms.ModelForm):
    """Formulário completo para cadastro/edição de módulos fotovoltaicos."""

    class Meta:
        model = SolarPanel
        fields = [
            "supplier",
            "sku",
            "brand",
            "model_name",
            "power_w",
            "voc_v",
            "vmp_v",
            "isc_a",
            "imp_a",
            "efficiency",
            "temp_coeff_pmax",
            "temp_coeff_voc",
            "temp_coeff_isc",
            "nmot_c",
            "max_system_voltage_v",
            "cell_type",
            "cell_count",
            "dimensions_mm",
            "weight_kg",
            "inmetro_registry",
            "warranty_years",
            "warranty_performance_years",
            "datasheet_url",
            "description",
            "cost_price",
            "sale_price",
            "last_price_update",
            "is_active",
        ]
        widgets = {
            "supplier": forms.Select(attrs={"class": INPUT_CSS}),
            "sku": forms.TextInput(attrs={"class": INPUT_CSS}),
            "brand": forms.TextInput(attrs={"class": INPUT_CSS}),
            "model_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "power_w": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "voc_v": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "vmp_v": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "isc_a": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "imp_a": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "efficiency": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "temp_coeff_pmax": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "temp_coeff_voc": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "temp_coeff_isc": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "nmot_c": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "max_system_voltage_v": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "cell_type": forms.TextInput(attrs={"class": INPUT_CSS}),
            "cell_count": forms.NumberInput(attrs={"class": INPUT_CSS}),
            "dimensions_mm": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "L×A×P mm"}
            ),
            "weight_kg": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.1"}),
            "inmetro_registry": forms.TextInput(attrs={"class": INPUT_CSS}),
            "warranty_years": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 0}),
            "warranty_performance_years": forms.NumberInput(
                attrs={"class": INPUT_CSS, "min": 0}
            ),
            "datasheet_url": forms.URLInput(attrs={"class": INPUT_CSS}),
            "description": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
            "cost_price": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "sale_price": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "last_price_update": forms.DateInput(
                attrs={"class": INPUT_CSS, "type": "date"}
            ),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 rounded border-slate-border text-solar-500"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)


class SolarConfigForm(forms.ModelForm):
    """Formulário para edição do singleton SolarConfig."""

    class Meta:
        model = SolarConfig
        fields = [
            # Tarifa
            "tarifa_kwh",
            "taxa_disponibilidade",
            # Técnicos
            "hsp",
            "fator_perda",
            "oversizing_inversor",
            # Precificação
            "markup_padrao",
            "mao_de_obra_por_kwp",
            "frete_fixo",
            "projeto_eletrico",
            "desconto_avista_pct",
            "rwp_minimo",
            # Financiamento
            "carencia_dias",
            "taxa_mensal_financiamento",
            "taxa_mensal_cartao",
            "max_parcelas_financiamento",
            "max_parcelas_cartao",
            "entrada_minima_pct",
            # Proposta
            "validade_dias",
        ]
        widgets = {
            "tarifa_kwh": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "taxa_disponibilidade": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "hsp": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "fator_perda": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "oversizing_inversor": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "markup_padrao": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "mao_de_obra_por_kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "frete_fixo": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "projeto_eletrico": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "desconto_avista_pct": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "rwp_minimo": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "carencia_dias": forms.NumberInput(attrs={"class": INPUT_CSS, "min": "0"}),
            "taxa_mensal_financiamento": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "taxa_mensal_cartao": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "max_parcelas_financiamento": forms.NumberInput(
                attrs={"class": INPUT_CSS, "min": "1"}
            ),
            "max_parcelas_cartao": forms.NumberInput(
                attrs={"class": INPUT_CSS, "min": "1"}
            ),
            "entrada_minima_pct": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001"}
            ),
            "validade_dias": forms.NumberInput(attrs={"class": INPUT_CSS, "min": "1"}),
        }
