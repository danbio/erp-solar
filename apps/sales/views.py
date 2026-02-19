from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import ContractCreateForm, ContractUpdateForm
from .models import Contract


class ContractListView(LoginRequiredMixin, ListView):
    model = Contract
    template_name = "sales/contract_list.html"
    context_object_name = "contracts"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("lead")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Contract.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["gate_blocked_count"] = Contract.objects.filter(
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        ).count()
        return ctx


class ContractDetailView(LoginRequiredMixin, DetailView):
    model = Contract
    template_name = "sales/contract_detail.html"
    context_object_name = "contract"

    def get_queryset(self):
        return super().get_queryset().select_related("lead", "created_by")


class ContractCreateView(LoginRequiredMixin, CreateView):
    model = Contract
    form_class = ContractCreateForm
    template_name = "sales/contract_form.html"
    success_url = reverse_lazy("sales:contract-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ContractUpdateView(LoginRequiredMixin, UpdateView):
    model = Contract
    form_class = ContractUpdateForm
    template_name = "sales/contract_form.html"

    def get_success_url(self):
        return reverse_lazy("sales:contract-detail", kwargs={"pk": self.object.pk})


class ContractTransitionView(LoginRequiredMixin, View):
    """Endpoint HTMX para transições de status do contrato com gate de negócio."""

    def post(self, request, pk, new_status):
        contract = get_object_or_404(Contract, pk=pk)

        valid_statuses = [s for s, _ in Contract.Status.choices]
        if new_status not in valid_statuses:
            return HttpResponse("Status inválido.", status=400)

        try:
            contract.transition_to(new_status, user=request.user)
        except ValueError as e:
            return TemplateResponse(
                request,
                "sales/partials/_gate_error.html",
                {"error": str(e), "contract": contract},
                status=422,
            )

        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "sales/partials/_contract_status.html",
                {"contract": contract},
            )
        from django.shortcuts import redirect

        return redirect("sales:contract-detail", pk=pk)
