from django import forms

from .models import Lead

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)
SELECT_CSS = INPUT_CSS


class LeadForm(forms.ModelForm):
    class Meta:
        model = Lead
        fields = [
            "name",
            "company",
            "email",
            "phone",
            "source",
            "estimated_kwp",
            "notes",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Nome completo"}
            ),
            "company": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Empresa (opcional)"}
            ),
            "email": forms.EmailInput(
                attrs={"class": INPUT_CSS, "placeholder": "email@exemplo.com"}
            ),
            "phone": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "(00) 00000-0000"}
            ),
            "source": forms.Select(attrs={"class": SELECT_CSS}),
            "estimated_kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "Ex: 5.5"}
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": INPUT_CSS,
                    "rows": 3,
                    "placeholder": "Informações adicionais...",
                }
            ),
        }


class LeadLostForm(forms.Form):
    reason = forms.CharField(
        label="Motivo da perda",
        max_length=200,
        widget=forms.TextInput(
            attrs={"class": INPUT_CSS, "placeholder": "Descreva o motivo..."}
        ),
    )
