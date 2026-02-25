"""URLs do módulo de estoque."""

from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    # Dashboard
    path("", views.DashboardView.as_view(), name="dashboard"),
    # Saldo por produto
    path(
        "produto/<int:pk>/",
        views.StockItemDetailView.as_view(),
        name="stock-item-detail",
    ),
    path(
        "produto/<int:pk>/minimo/",
        views.StockItemUpdateMinimumView.as_view(),
        name="stock-item-update-minimum",
    ),
    # Disponibilidade (HTMX embed no catálogo)
    path(
        "disponibilidade/<int:product_pk>/",
        views.AvailabilityView.as_view(),
        name="availability",
    ),
    # Notas de entrada
    path("entradas/", views.StockEntryListView.as_view(), name="stock-entry-list"),
    path(
        "entradas/nova/",
        views.StockEntryCreateView.as_view(),
        name="stock-entry-create",
    ),
    path(
        "entradas/<int:pk>/",
        views.StockEntryDetailView.as_view(),
        name="stock-entry-detail",
    ),
    path(
        "entradas/<int:pk>/confirmar/",
        views.StockEntryConfirmView.as_view(),
        name="stock-entry-confirm",
    ),
    path(
        "entradas/<int:pk>/cancelar/",
        views.StockEntryCancelView.as_view(),
        name="stock-entry-cancel",
    ),
    # HTMX: linha de item na nota de entrada
    path(
        "entradas/item-row/",
        views.EntryItemRowAddView.as_view(),
        name="entry-item-row-add",
    ),
    # Reservas
    path("reservas/", views.ReservationListView.as_view(), name="reservation-list"),
    # Ajuste de inventário
    path("ajuste/", views.AdjustmentView.as_view(), name="adjustment"),
    # Movimentações partial (HTMX)
    path(
        "movimentacoes/<int:stock_item_pk>/",
        views.MovementListPartialView.as_view(),
        name="movement-list",
    ),
]
