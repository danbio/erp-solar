from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.views import View
from django.views.generic import DetailView, ListView

from .forms import WorkOrderForm
from .models import WorkOrder, create_work_order


class WorkOrderListView(LoginRequiredMixin, ListView):
    model = WorkOrder
    template_name = "installation/work_order_list.html"
    context_object_name = "work_orders"
    paginate_by = 20

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .select_related("contract", "contract__lead", "assigned_to")
        )
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = WorkOrder.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


class WorkOrderDetailView(LoginRequiredMixin, DetailView):
    model = WorkOrder
    template_name = "installation/work_order_detail.html"
    context_object_name = "work_order"

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("contract", "contract__lead", "assigned_to", "created_by")
        )


class WorkOrderCreateView(LoginRequiredMixin, View):
    """Criação de OS com gate explícito via factory function."""

    def get(self, request):
        form = WorkOrderForm()
        return TemplateResponse(
            request, "installation/work_order_form.html", {"form": form}
        )

    def post(self, request):
        form = WorkOrderForm(request.POST)
        if not form.is_valid():
            return TemplateResponse(
                request, "installation/work_order_form.html", {"form": form}
            )

        contract = form.cleaned_data["contract"]
        scheduled_date = form.cleaned_data["scheduled_date"]
        notes = form.cleaned_data.get("notes", "")

        try:
            work_order = create_work_order(
                contract=contract,
                scheduled_date=scheduled_date,
                user=request.user,
                notes=notes,
            )
        except ValueError as e:
            form.add_error("contract", str(e))
            return TemplateResponse(
                request, "installation/work_order_form.html", {"form": form}, status=422
            )

        return redirect("installation:work-order-detail", pk=work_order.pk)


class WorkOrderTransitionView(LoginRequiredMixin, View):
    """Endpoint HTMX para transição de status da OS."""

    def post(self, request, pk, new_status):
        work_order = get_object_or_404(WorkOrder, pk=pk)

        valid_statuses = [s for s, _ in WorkOrder.Status.choices]
        if new_status not in valid_statuses:
            return HttpResponse("Status inválido.", status=400)

        try:
            work_order.transition_to(new_status, user=request.user)
        except ValueError as e:
            return TemplateResponse(
                request,
                "installation/partials/_gate_error.html",
                {"error": str(e)},
                status=422,
            )

        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "installation/partials/_work_order_status.html",
                {"work_order": work_order},
            )
        return redirect("installation:work-order-detail", pk=pk)
