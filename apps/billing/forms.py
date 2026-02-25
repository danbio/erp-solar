from django import forms
from django.db.models import Q
from django.utils import timezone

from .models import Invoice, PaymentEntry

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = [
            "contract",
            "description",
            "value",
            "due_date",
            "is_entry",
            "is_complement",
            "notes",
        ]
        widgets = {
            "contract": forms.Select(attrs={"class": INPUT_CSS}),
            "description": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Ex: Entrada do projeto fotovoltaico",
                }
            ),
            "value": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "due_date": forms.DateInput(attrs={"class": INPUT_CSS, "type": "date"}),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 2}),
        }


class PaymentEntryForm(forms.ModelForm):
    class Meta:
        model = PaymentEntry
        fields = ["invoice", "amount", "method", "paid_at", "transaction_id", "notes"]
        widgets = {
            "invoice": forms.Select(attrs={"class": INPUT_CSS}),
            "amount": forms.NumberInput(attrs={"class": INPUT_CSS, "step": "0.01"}),
            "method": forms.Select(attrs={"class": INPUT_CSS}),
            "paid_at": forms.DateTimeInput(
                attrs={"class": INPUT_CSS, "type": "datetime-local"}
            ),
            "transaction_id": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "ID ou comprovante"}
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Faturas de entrada OU complemento não pagas
        from .models import Invoice

        self.fields["invoice"].queryset = Invoice.objects.filter(  # type: ignore[attr-defined]
            Q(is_entry=True) | Q(is_complement=True),
            status__in=[
                Invoice.Status.DRAFT,
                Invoice.Status.SENT,
                Invoice.Status.OVERDUE,
            ],
        ).select_related("contract")
        if not self.initial.get("paid_at"):
            self.initial["paid_at"] = timezone.now().strftime("%Y-%m-%dT%H:%M")
