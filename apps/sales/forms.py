from django import forms
from django.db.models import F
from django.forms import BaseInlineFormSet, inlineformset_factory

from apps.crm.models import Lead

from .models import Contract, Proposal, ProposalItem

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)


class ContractCreateForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = ["lead", "kwp", "total_value", "entry_value", "notes"]
        widgets = {
            "lead": forms.Select(attrs={"class": INPUT_CSS}),
            "kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "Ex: 7.5"}
            ),
            "total_value": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "entry_value": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Só permite vincular leads Ganhos sem contrato
        self.fields["lead"].queryset = Lead.objects.filter(
            status=Lead.Status.WON,
            contract__isnull=True,
        )


class ProposalForm(forms.ModelForm):
    class Meta:
        model = Proposal
        fields = [
            "lead",
            "valid_until",
            "payment_terms",
            "installation_days",
            "warranty_years",
            "discount",
            "entry_value",
            "labor_cost",
            "freight_cost",
            "project_cost",
            "system_kwp",
            "estimated_generation_kwh",
            "monthly_savings",
            "payback_months",
            "notes",
        ]
        widgets = {
            "lead": forms.Select(attrs={"class": INPUT_CSS}),
            "valid_until": forms.DateInput(attrs={"class": INPUT_CSS, "type": "date"}),
            "payment_terms": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: 30/60/90 dias no boleto"}
            ),
            "installation_days": forms.NumberInput(
                attrs={"class": INPUT_CSS, "min": 1}
            ),
            "warranty_years": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 1}),
            "discount": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "entry_value": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "labor_cost": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "freight_cost": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "project_cost": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "system_kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "kWp"}
            ),
            "estimated_generation_kwh": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "kWh/mês",
                    "readonly": "readonly",
                }
            ),
            "monthly_savings": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "R$/mês",
                    "readonly": "readonly",
                }
            ),
            "payback_months": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "meses",
                    "readonly": "readonly",
                }
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
        }

    def __init__(self, *args, lead=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Se lead já foi fornecido pelo contexto da URL, fixa e desbilita o campo
        if lead is not None:
            self.fields["lead"].initial = lead
            self.fields["lead"].widget = forms.HiddenInput()
        else:
            self.fields["lead"].queryset = Lead.objects.filter(
                status__in=[
                    Lead.Status.QUALIFIED,
                    Lead.Status.PROPOSAL_SENT,
                    Lead.Status.WON,
                ]
            )
        # Campos calculados automaticamente não são obrigatórios no formulário
        for fname in ("estimated_generation_kwh", "monthly_savings", "payback_months"):
            if fname in self.fields:
                self.fields[fname].required = False
        # Marca campos financeiros para o painel de cálculo ao vivo
        for fname in (
            "system_kwp",
            "labor_cost",
            "freight_cost",
            "project_cost",
            "discount",
        ):
            if fname in self.fields:
                w = self.fields[fname].widget
                w.attrs["class"] = w.attrs.get("class", "") + " calc-trigger"


class ProposalItemForm(forms.ModelForm):
    class Meta:
        model = ProposalItem
        fields = [
            "product",
            "item_type",
            "brand",
            "model_name",
            "quantity",
            "unit_power_w",
            "unit_price",
            "description",
        ]
        widgets = {
            "product": forms.Select(attrs={"class": INPUT_CSS}),
            "item_type": forms.Select(attrs={"class": INPUT_CSS}),
            "brand": forms.TextInput(attrs={"class": INPUT_CSS}),
            "model_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "quantity": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 1}),
            "unit_power_w": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "1", "placeholder": "Watts"}
            ),
            "unit_price": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "R$ 0,00"}
            ),
            "description": forms.TextInput(attrs={"class": INPUT_CSS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.catalog.models import Product

        self.fields["product"].queryset = Product.objects.filter(
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        ).select_related("supplier")
        self.fields["product"].required = False


class BaseProposalItemFormSet(BaseInlineFormSet):
    """Garante que toda proposta tenha ao menos um Módulo Solar e um Inversor."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return  # Não valida se já há erros individuais
        types = set()
        for form in self.forms:
            if not form.cleaned_data:
                continue
            if form.cleaned_data.get("DELETE"):
                continue
            item_type = form.cleaned_data.get("item_type")
            if item_type:
                types.add(item_type)
        missing = []
        if "panel" not in types:
            missing.append("Módulo Solar")
        if "inverter" not in types:
            missing.append("Inversor")
        if missing:
            raise forms.ValidationError(
                f"A proposta deve conter obrigatoriamente: {', '.join(missing)}."
            )


ProposalItemFormSet = inlineformset_factory(
    Proposal,
    ProposalItem,
    form=ProposalItemForm,
    formset=BaseProposalItemFormSet,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)


class ContractCompleteForm(forms.ModelForm):
    """Formulário HTMX para preenchimento dos dados técnicos do contrato."""

    class Meta:
        model = Contract
        fields = [
            "utility_company",
            "connection_type",
            "equipment_description",
            "install_address",
            "install_address_number",
            "install_address_complement",
            "install_neighborhood",
            "install_city",
            "install_state",
            "install_zip_code",
            "payment_terms",
            "installation_days",
            "warranty_years",
        ]
        widgets = {
            "utility_company": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: CEMIG, COPEL, ENEL…"}
            ),
            "connection_type": forms.Select(attrs={"class": INPUT_CSS}),
            "equipment_description": forms.Textarea(
                attrs={
                    "class": INPUT_CSS,
                    "rows": 4,
                    "placeholder": "Ex: 14x Painel 540Wp + 1x Inversor 8kW…",
                }
            ),
            "install_address": forms.TextInput(attrs={"class": INPUT_CSS}),
            "install_address_number": forms.TextInput(attrs={"class": INPUT_CSS}),
            "install_address_complement": forms.TextInput(attrs={"class": INPUT_CSS}),
            "install_neighborhood": forms.TextInput(attrs={"class": INPUT_CSS}),
            "install_city": forms.TextInput(attrs={"class": INPUT_CSS}),
            "install_state": forms.TextInput(
                attrs={"class": INPUT_CSS, "maxlength": 2, "placeholder": "UF"}
            ),
            "install_zip_code": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "00000-000"}
            ),
            "payment_terms": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: 30/60/90 dias no boleto"}
            ),
            "installation_days": forms.NumberInput(
                attrs={"class": INPUT_CSS, "min": 1}
            ),
            "warranty_years": forms.NumberInput(attrs={"class": INPUT_CSS, "min": 1}),
        }


class ContractUpdateForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = ["kwp", "total_value", "entry_value", "notes"]
        widgets = {
            "kwp": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "total_value": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "entry_value": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01"}
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
        }
