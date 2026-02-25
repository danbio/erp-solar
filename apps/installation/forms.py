from django import forms

from apps.sales.models import Contract
from apps.users.models import User

from .models import WorkOrder

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)


class WorkOrderForm(forms.Form):
    """Formulário para criação de OS — usa factory function com gate."""

    contract = forms.ModelChoiceField(
        queryset=Contract.objects.filter(status=Contract.Status.READY_TO_INSTALL),
        label="Contrato",
        widget=forms.Select(attrs={"class": INPUT_CSS}),
        help_text="Apenas contratos com entrada paga confirmada.",
    )
    scheduled_date = forms.DateField(
        label="Data agendada",
        widget=forms.DateInput(attrs={"class": INPUT_CSS, "type": "date"}),
    )
    assigned_to = forms.ModelChoiceField(
        queryset=User.objects.filter(
            role__in=[User.Role.INSTALLER, User.Role.ENGINEER, User.Role.MANAGER]
        ).order_by("first_name", "last_name"),
        label="Responsável",
        required=False,
        empty_label="— Selecione o responsável —",
        widget=forms.Select(attrs={"class": INPUT_CSS}),
    )
    notes = forms.CharField(
        label="Observações técnicas",
        required=False,
        widget=forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
    )


class WorkOrderUpdateForm(forms.ModelForm):
    class Meta:
        model = WorkOrder
        fields = ["scheduled_date", "assigned_to", "notes"]
        widgets = {
            "scheduled_date": forms.DateInput(
                attrs={"class": INPUT_CSS, "type": "date"}
            ),
            "assigned_to": forms.Select(attrs={"class": INPUT_CSS}),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
        }
