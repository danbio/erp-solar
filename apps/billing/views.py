from django.db import models
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import InvoiceForm, PaymentEntryForm
from .models import Invoice, PaymentEntry

# Roles com acesso ao módulo de Faturamento
BILLING_ROLES = [User.Role.ADMIN, User.Role.MANAGER, User.Role.SALES]
# Confirmação de recebimento: apenas admin/gerente (financeiro)
FINANCE_ROLES = [User.Role.ADMIN, User.Role.MANAGER]


class InvoiceListView(RoleRequiredMixin, ListView):
    allowed_roles = BILLING_ROLES
    model = Invoice
    template_name = "billing/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 20

    def get_queryset(self) -> models.QuerySet:
        qs = super().get_queryset().select_related("contract", "contract__lead")
        contract_pk = self.request.GET.get("contract")
        if contract_pk:
            qs = qs.filter(contract_id=contract_pk)
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Invoice.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        # Entradas pendentes de confirmação
        ctx["pending_entries"] = PaymentEntry.objects.filter(
            confirmed=False, invoice__is_entry=True
        ).count()
        return ctx


class InvoiceDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = BILLING_ROLES
    model = Invoice
    template_name = "billing/invoice_detail.html"
    context_object_name = "invoice"

    def get_queryset(self) -> models.QuerySet:
        return super().get_queryset().select_related("contract", "contract__lead")


class InvoiceCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = BILLING_ROLES
    model = Invoice
    form_class = InvoiceForm
    template_name = "billing/invoice_form.html"
    success_url = reverse_lazy("billing:invoice-list")

    def form_valid(self, form: InvoiceForm) -> HttpResponse:
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class PaymentEntryCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = BILLING_ROLES
    model = PaymentEntry
    form_class = PaymentEntryForm
    template_name = "billing/payment_entry_form.html"
    success_url = reverse_lazy("billing:invoice-list")

    def form_valid(self, form: PaymentEntryForm) -> HttpResponse:
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class PaymentEntryConfirmView(RoleRequiredMixin, View):
    """
    Confirma um lançamento de entrada.
    Esta ação desbloqueia o gate financeiro do contrato.
    Restrito a Admin e Gerente (financeiro).
    """

    allowed_roles = FINANCE_ROLES

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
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
