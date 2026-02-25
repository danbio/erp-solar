from django.db import models
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, ListView, UpdateView

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import WorkOrderForm, WorkOrderUpdateForm
from .models import WorkOrder, create_work_order

# Roles com acesso ao módulo de Instalação
INSTALL_ROLES = [
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.ENGINEER,
    User.Role.INSTALLER,
]
# Criação e transição de OS: sem instalador (apenas supervisor)
INSTALL_MANAGE_ROLES = [User.Role.ADMIN, User.Role.MANAGER, User.Role.ENGINEER]


class WorkOrderListView(RoleRequiredMixin, ListView):
    allowed_roles = INSTALL_ROLES
    model = WorkOrder
    template_name = "installation/work_order_list.html"
    context_object_name = "work_orders"
    paginate_by = 20

    def get_queryset(self) -> models.QuerySet:
        qs = (
            super()
            .get_queryset()
            .select_related("contract", "contract__lead", "assigned_to")
        )
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                models.Q(code__icontains=q)
                | models.Q(contract__code__icontains=q)
                | models.Q(contract__lead__name__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = WorkOrder.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["current_q"] = self.request.GET.get("q", "")
        return ctx


class WorkOrderDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = INSTALL_ROLES
    model = WorkOrder
    template_name = "installation/work_order_detail.html"
    context_object_name = "work_order"

    def get_queryset(self) -> models.QuerySet:
        return (
            super()
            .get_queryset()
            .select_related("contract", "contract__lead", "assigned_to", "created_by")
        )


class WorkOrderUpdateView(RoleRequiredMixin, UpdateView):
    """Edição de OS (responsável, data, observações)."""

    allowed_roles = INSTALL_MANAGE_ROLES
    model = WorkOrder
    form_class = WorkOrderUpdateForm
    template_name = "installation/work_order_form.html"

    def get_success_url(self) -> str:
        return str(
            reverse_lazy(
                "installation:work-order-detail", kwargs={"pk": self.object.pk}
            )
        )


class WorkOrderCreateView(RoleRequiredMixin, View):
    """Criação de OS com gate explícito via factory function."""

    allowed_roles = INSTALL_MANAGE_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        form = WorkOrderForm()
        return TemplateResponse(
            request, "installation/work_order_form.html", {"form": form}
        )

    def post(self, request: HttpRequest) -> HttpResponse:
        form = WorkOrderForm(request.POST)
        if not form.is_valid():
            return TemplateResponse(
                request, "installation/work_order_form.html", {"form": form}
            )

        contract = form.cleaned_data["contract"]
        scheduled_date = form.cleaned_data["scheduled_date"]
        assigned_to = form.cleaned_data.get("assigned_to")
        notes = form.cleaned_data.get("notes", "")

        try:
            work_order = create_work_order(
                contract=contract,
                scheduled_date=scheduled_date,
                assigned_to=assigned_to,
                user=request.user,
                notes=notes,
            )
        except ValueError as e:
            form.add_error("contract", str(e))
            return TemplateResponse(
                request, "installation/work_order_form.html", {"form": form}, status=422
            )

        return redirect("installation:work-order-detail", pk=work_order.pk)


class WorkOrderTransitionView(RoleRequiredMixin, View):
    """Endpoint HTMX para transição de status da OS."""

    allowed_roles = INSTALL_MANAGE_ROLES

    def post(self, request: HttpRequest, pk: int, new_status: str) -> HttpResponse:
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
