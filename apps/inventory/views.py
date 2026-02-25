"""Views do módulo de estoque."""

from django.contrib import messages
from django.db import models
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.views import View
from django.views.generic import DetailView, ListView

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import (
    StockAdjustmentForm,
    StockEntryForm,
    StockEntryItemFormSet,
    StockItemMinimumForm,
)
from .models import StockEntry, StockItem, StockMovement, StockReservation
from .services import InventoryService

# ── Roles ──────────────────────────────────────────────────────────────────────

INVENTORY_ROLES: list[str] = [
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.ENGINEER,
    User.Role.INSTALLER,
    User.Role.SALES,
]
INVENTORY_MANAGE_ROLES: list[str] = [User.Role.ADMIN, User.Role.MANAGER]


# ── Dashboard ──────────────────────────────────────────────────────────────────


class DashboardView(RoleRequiredMixin, View):
    allowed_roles = INVENTORY_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        items = (
            StockItem.objects.select_related("product", "product__supplier")
            .prefetch_related("reservations")
            .order_by("product__category", "product__brand", "product__model_name")
        )
        alerts = [i for i in items if i.is_below_minimum or i.is_negative]
        pending_entries = StockEntry.objects.filter(
            status=StockEntry.Status.DRAFT
        ).count()

        ctx = {
            "stock_items": items,
            "alerts": alerts,
            "pending_entries": pending_entries,
        }
        return TemplateResponse(request, "inventory/dashboard.html", ctx)


# ── StockItem detail + edição de mínimo ───────────────────────────────────────


class StockItemDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = INVENTORY_ROLES
    model = StockItem
    template_name = "inventory/stock_item_detail.html"
    context_object_name = "stock_item"

    def get_queryset(self) -> models.QuerySet:
        return (
            super()
            .get_queryset()
            .select_related("product", "product__supplier", "created_by")
        )

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["movements"] = self.object.movements.select_related("created_by").order_by(
            "-reference_date", "-created_at"
        )[:50]
        ctx["reservations"] = self.object.reservations.select_related(
            "contract", "contract__lead"
        ).filter(
            status__in=[
                StockReservation.Status.ACTIVE,
                StockReservation.Status.PARTIAL,
            ]
        )
        ctx["minimum_form"] = StockItemMinimumForm(instance=self.object)
        return ctx


class StockItemUpdateMinimumView(RoleRequiredMixin, View):
    """Atualiza estoque mínimo e localização via HTMX."""

    allowed_roles = INVENTORY_MANAGE_ROLES

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        stock_item = get_object_or_404(StockItem, pk=pk)
        form = StockItemMinimumForm(request.POST, instance=stock_item)
        if form.is_valid():
            form.save()
            if request.headers.get("HX-Request"):
                from .models import StockItem as SI

                si = get_object_or_404(SI, pk=pk)
                return TemplateResponse(
                    request,
                    "inventory/partials/_stock_badge.html",
                    {"stock_item": si},
                )
        return redirect("inventory:stock-item-detail", pk=pk)


# ── Disponibilidade (partial para catálogo) ───────────────────────────────────


class AvailabilityView(RoleRequiredMixin, View):
    """Retorna o card de disponibilidade para embed via HTMX no catálogo."""

    allowed_roles = INVENTORY_ROLES

    def get(self, request: HttpRequest, product_pk: int) -> HttpResponse:
        from apps.catalog.models import Product

        product = get_object_or_404(Product, pk=product_pk)
        availability = InventoryService.get_availability(product)
        ctx = {"product": product, "availability": availability}
        return TemplateResponse(
            request, "inventory/partials/_availability_card.html", ctx
        )


# ── Nota de entrada ────────────────────────────────────────────────────────────


class StockEntryListView(RoleRequiredMixin, ListView):
    allowed_roles = INVENTORY_MANAGE_ROLES
    model = StockEntry
    template_name = "inventory/stock_entry_list.html"
    context_object_name = "entries"
    paginate_by = 20

    def get_queryset(self) -> models.QuerySet:
        qs = super().get_queryset().select_related("supplier", "created_by")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = StockEntry.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


class StockEntryCreateView(RoleRequiredMixin, View):
    allowed_roles = INVENTORY_MANAGE_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        form = StockEntryForm()
        formset = StockEntryItemFormSet()
        return TemplateResponse(
            request,
            "inventory/stock_entry_form.html",
            {"form": form, "formset": formset, "is_new": True},
        )

    def post(self, request: HttpRequest) -> HttpResponse:
        form = StockEntryForm(request.POST)
        formset = StockEntryItemFormSet(request.POST)

        if form.is_valid() and formset.is_valid():
            entry = form.save(commit=False)
            entry.created_by = request.user
            entry.save()
            formset.instance = entry
            formset.save()
            messages.success(request, f"Nota de entrada {entry} criada com sucesso.")
            return redirect("inventory:stock-entry-detail", pk=entry.pk)

        return TemplateResponse(
            request,
            "inventory/stock_entry_form.html",
            {"form": form, "formset": formset, "is_new": True},
        )


class StockEntryDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = INVENTORY_MANAGE_ROLES
    model = StockEntry
    template_name = "inventory/stock_entry_detail.html"
    context_object_name = "entry"

    def get_queryset(self) -> models.QuerySet:
        return (
            super()
            .get_queryset()
            .select_related("supplier", "created_by")
            .prefetch_related("items__product")
        )


class StockEntryConfirmView(RoleRequiredMixin, View):
    """Confirma a nota de entrada via POST (HTMX)."""

    allowed_roles = INVENTORY_MANAGE_ROLES

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        entry = get_object_or_404(StockEntry, pk=pk)
        try:
            InventoryService.receive_entry(entry, user=request.user)
            messages.success(
                request, f"Nota de entrada {entry} confirmada. Estoque atualizado."
            )
        except ValueError as exc:
            messages.error(request, str(exc))

        if request.headers.get("HX-Request"):
            entry.refresh_from_db()
            return TemplateResponse(
                request,
                "inventory/partials/_entry_status_badge.html",
                {"entry": entry},
            )
        return redirect("inventory:stock-entry-detail", pk=pk)


class StockEntryCancelView(RoleRequiredMixin, View):
    """Cancela nota de entrada em rascunho."""

    allowed_roles = INVENTORY_MANAGE_ROLES

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        entry = get_object_or_404(StockEntry, pk=pk, status=StockEntry.Status.DRAFT)
        entry.status = StockEntry.Status.CANCELLED
        entry.save(update_fields=["status", "updated_at"])
        messages.warning(request, f"Nota de entrada {entry} cancelada.")
        return redirect("inventory:stock-entry-list")


# ── Item dinâmico na nota (HTMX) ───────────────────────────────────────────────


class EntryItemRowAddView(RoleRequiredMixin, View):
    """Retorna nova linha vazia do formset via HTMX."""

    allowed_roles = INVENTORY_MANAGE_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        form_index = int(request.GET.get("form_index", 0))
        # Usa o form vazio do formset com o índice correto
        empty_form = StockEntryItemFormSet(prefix="items").empty_form
        return TemplateResponse(
            request,
            "inventory/partials/_entry_item_row.html",
            {"form": empty_form, "form_index": form_index},
        )


# ── Reservas ───────────────────────────────────────────────────────────────────


class ReservationListView(RoleRequiredMixin, ListView):
    allowed_roles = INVENTORY_MANAGE_ROLES
    model = StockReservation
    template_name = "inventory/reservation_list.html"
    context_object_name = "reservations"
    paginate_by = 30

    def get_queryset(self) -> models.QuerySet:
        qs = (
            super()
            .get_queryset()
            .select_related(
                "contract",
                "contract__lead",
                "stock_item__product",
            )
        )
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = StockReservation.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


# ── Ajuste de inventário ───────────────────────────────────────────────────────


class AdjustmentView(RoleRequiredMixin, View):
    """Ajuste manual de inventário (somente managers)."""

    allowed_roles = INVENTORY_MANAGE_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        form = StockAdjustmentForm()
        return TemplateResponse(
            request, "inventory/adjustment_form.html", {"form": form}
        )

    def post(self, request: HttpRequest) -> HttpResponse:
        form = StockAdjustmentForm(request.POST)
        if not form.is_valid():
            return TemplateResponse(
                request, "inventory/adjustment_form.html", {"form": form}
            )

        if not request.user.has_perm("inventory.can_adjust"):
            messages.error(
                request, "Você não tem permissão para realizar ajustes de inventário."
            )
            return redirect("inventory:dashboard")

        product = form.cleaned_data["product"]
        delta = form.cleaned_data["quantity_delta"]
        justification = form.cleaned_data["justification"]

        try:
            movement = InventoryService.adjust_stock(
                product, delta, justification, request.user
            )
            assert isinstance(movement, StockMovement)
            messages.success(
                request,
                f"Ajuste registrado: {movement.get_movement_type_display()} "  # type: ignore[attr-defined]
                f"{movement.quantity} un — {product}",
            )
        except ValueError as exc:
            messages.error(request, str(exc))

        return redirect("inventory:dashboard")


# ── Movimentações (HTMX partial) ───────────────────────────────────────────────


class MovementListPartialView(RoleRequiredMixin, View):
    """Retorna lista de movimentações de um StockItem via HTMX."""

    allowed_roles = INVENTORY_ROLES

    def get(self, request: HttpRequest, stock_item_pk: int) -> HttpResponse:
        stock_item = get_object_or_404(StockItem, pk=stock_item_pk)
        movements = (
            StockMovement.objects.filter(stock_item=stock_item)
            .select_related("created_by")
            .order_by("-reference_date", "-created_at")[:50]
        )
        return TemplateResponse(
            request,
            "inventory/partials/_movement_row.html",
            {"movements": movements, "stock_item": stock_item},
        )
