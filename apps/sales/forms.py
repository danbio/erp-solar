from django import forms

from apps.crm.models import Lead

from .models import Contract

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
        # Só permite vincular leads que foram Ganhos e ainda não têm contrato
        self.fields["lead"].queryset = Lead.objects.filter(
            status=Lead.Status.WON,
            contract__isnull=True,
        )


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
