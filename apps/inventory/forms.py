"""Forms do módulo de estoque."""

from decimal import Decimal

from django import forms
from django.forms import inlineformset_factory

from .models import StockEntry, StockEntryItem, StockItem


class StockEntryForm(forms.ModelForm):
    """Formulário de cabeçalho da nota de entrada."""

    class Meta:
        model = StockEntry
        fields = ["supplier", "entry_number", "entry_date", "notes"]
        widgets = {
            "entry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class StockEntryItemForm(forms.ModelForm):
    """Formulário de linha de item (dentro do formset)."""

    class Meta:
        model = StockEntryItem
        fields = ["product", "quantity", "unit_cost", "serial_numbers"]
        widgets = {
            "serial_numbers": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Um por linha"}
            ),
        }

    def clean_quantity(self):
        qty = self.cleaned_data.get("quantity")
        if qty is not None and qty <= 0:
            raise forms.ValidationError("Quantidade deve ser maior que zero.")
        return qty

    def clean_unit_cost(self):
        cost = self.cleaned_data.get("unit_cost")
        if cost is not None and cost < 0:
            raise forms.ValidationError("Custo não pode ser negativo.")
        return cost


StockEntryItemFormSet = inlineformset_factory(
    StockEntry,
    StockEntryItem,
    form=StockEntryItemForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)


class StockAdjustmentForm(forms.Form):
    """Formulário de ajuste manual de inventário."""

    product = forms.ModelChoiceField(
        queryset=None,
        label="Produto",
    )
    quantity_delta = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        label="Quantidade (positivo = entrada, negativo = saída)",
    )
    justification = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Justificativa",
        min_length=10,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.catalog.models import Product

        self.fields["product"].queryset = Product.objects.filter(
            is_active=True
        ).order_by(  # type: ignore[attr-defined]
            "category", "brand", "model_name"
        )

    def clean_quantity_delta(self):
        qty = self.cleaned_data.get("quantity_delta")
        if qty == Decimal("0"):
            raise forms.ValidationError("O delta não pode ser zero.")
        return qty


class StockItemMinimumForm(forms.ModelForm):
    """Formulário simples para editar estoque mínimo e localização."""

    class Meta:
        model = StockItem
        fields = ["minimum_quantity", "location"]
