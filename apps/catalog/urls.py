from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    # ── Fornecedores ──────────────────────────────────────────────────────
    path("fornecedores/", views.SupplierListView.as_view(), name="supplier-list"),
    path(
        "fornecedores/novo/", views.SupplierCreateView.as_view(), name="supplier-create"
    ),
    path(
        "fornecedores/<int:pk>/",
        views.SupplierDetailView.as_view(),
        name="supplier-detail",
    ),
    path(
        "fornecedores/<int:pk>/editar/",
        views.SupplierUpdateView.as_view(),
        name="supplier-update",
    ),
    # ── Produtos (lista + detalhe + genérico) ────────────────────────────
    path("produtos/", views.ProductListView.as_view(), name="product-list"),
    path(
        "produtos/<int:pk>/", views.ProductDetailView.as_view(), name="product-detail"
    ),
    path("produtos/novo/", views.ProductCreateView.as_view(), name="product-create"),
    path(
        "produtos/<int:pk>/editar/",
        views.ProductUpdateView.as_view(),
        name="product-update",
    ),
    path(
        "produtos/<int:pk>/inativar/",
        views.ProductToggleActiveView.as_view(),
        name="product-toggle",
    ),
    # ── Inversores ────────────────────────────────────────────────────────
    path(
        "produtos/inversores/novo/",
        views.InverterCreateView.as_view(),
        name="inverter-create",
    ),
    path(
        "produtos/inversores/<int:pk>/editar/",
        views.InverterUpdateView.as_view(),
        name="inverter-update",
    ),
    # ── Módulos fotovoltaicos ─────────────────────────────────────────────
    path(
        "produtos/modulos/novo/",
        views.SolarPanelCreateView.as_view(),
        name="solarpanel-create",
    ),
    path(
        "produtos/modulos/<int:pk>/editar/",
        views.SolarPanelUpdateView.as_view(),
        name="solarpanel-update",
    ),
    # ── API HTMX ──────────────────────────────────────────────────────────
    path("api/produtos/", views.ProductSearchView.as_view(), name="product-search"),
    # ── Configurações ─────────────────────────────────────────────────────
    path("configuracoes/", views.SettingsIndexView.as_view(), name="settings"),
    path(
        "configuracoes/solar/",
        views.SolarConfigUpdateView.as_view(),
        name="config-edit",
    ),
]
