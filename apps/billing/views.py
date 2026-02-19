from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from .forms import InvoiceForm, PaymentEntryForm
from .models import Invoice, PaymentEntry


class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = "billing/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("contract", "contract__lead")
        contract_pk = self.request.GET.get("contract")
        if contract_pk:
            qs = qs.filter(contract_id=contract_pk)
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Invoice.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        # Entradas pendentes de confirmação
        ctx["pending_entries"] = PaymentEntry.objects.filter(
            confirmed=False, invoice__is_entry=True
        ).count()
        return ctx


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    template_name = "billing/invoice_detail.html"
    context_object_name = "invoice"

    def get_queryset(self):
        return super().get_queryset().select_related("contract", "contract__lead")


class InvoiceCreateView(LoginRequiredMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "billing/invoice_form.html"
    success_url = reverse_lazy("billing:invoice-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class PaymentEntryCreateView(LoginRequiredMixin, CreateView):
    model = PaymentEntry
    form_class = PaymentEntryForm
    template_name = "billing/payment_entry_form.html"
    success_url = reverse_lazy("billing:invoice-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class PaymentEntryConfirmView(LoginRequiredMixin, View):
    """
    Confirma um lançamento de entrada.
    Esta ação desbloqueia o gate financeiro do contrato.
    """

    def post(self, request, pk):
        entry = get_object_or_404(PaymentEntry, pk=pk)

        if entry.confirmed:
            return HttpResponse("Pagamento já confirmado.", status=400)

        entry.confirm(user=request.user)

        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "billing/partials/_payment_entry_confirmed.html",
                {"entry": entry},
            )
        from django.shortcuts import redirect

        return redirect("billing:invoice-detail", pk=entry.invoice.pk)
