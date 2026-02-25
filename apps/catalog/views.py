from django.contrib import messages
from django.db import models
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import (
    InverterForm,
    ProductForm,
    SolarConfigForm,
    SolarPanelForm,
    SupplierForm,
)
from .models import Inverter, Product, SolarConfig, SolarPanel, Supplier

# Roles com acesso ao Catálogo
CATALOG_ROLES = [User.Role.ADMIN, User.Role.MANAGER, User.Role.SALES]


# ---------------------------------------------------------------------------
# Fornecedores
# ---------------------------------------------------------------------------


class SupplierListView(RoleRequiredMixin, ListView):
    allowed_roles = CATALOG_ROLES
    model = Supplier
    template_name = "catalog/supplier_list.html"
    context_object_name = "suppliers"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(name__icontains=q)
        active = self.request.GET.get("active")
        if active == "1":
            qs = qs.filter(is_active=True)
        elif active == "0":
            qs = qs.filter(is_active=False)
        return qs


class SupplierDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = CATALOG_ROLES
    model = Supplier
    template_name = "catalog/supplier_detail.html"
    context_object_name = "supplier"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["products"] = self.object.products.filter(is_active=True).order_by(
            "category", "brand", "model_name"
        )
        return ctx


class SupplierCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Supplier
    form_class = SupplierForm
    template_name = "catalog/supplier_form.html"
    success_url = reverse_lazy("catalog:supplier-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class SupplierUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Supplier
    form_class = SupplierForm
    template_name = "catalog/supplier_form.html"

    def get_success_url(self):
        return str(
            reverse_lazy("catalog:supplier-detail", kwargs={"pk": self.object.pk})
        )


# ---------------------------------------------------------------------------
# Produtos
# ---------------------------------------------------------------------------


class ProductListView(RoleRequiredMixin, ListView):
    allowed_roles = CATALOG_ROLES
    model = Product
    template_name = "catalog/product_list.html"
    context_object_name = "products"
    paginate_by = 30

    def get_queryset(self):
        qs = super().get_queryset().select_related("supplier")
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(
                models.Q(brand__icontains=q)
                | models.Q(model_name__icontains=q)
                | models.Q(sku__icontains=q)
            )
        category = self.request.GET.get("category")
        if category:
            qs = qs.filter(category=category)
        supplier = self.request.GET.get("supplier")
        if supplier:
            qs = qs.filter(supplier_id=supplier)
        active = self.request.GET.get("active")
        if active == "1":
            qs = qs.filter(is_active=True)
        elif active == "0":
            qs = qs.filter(is_active=False)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["category_choices"] = Product.Category.choices
        ctx["current_category"] = self.request.GET.get("category", "")
        ctx["suppliers"] = Supplier.objects.filter(is_active=True)
        ctx["current_supplier"] = self.request.GET.get("supplier", "")
        return ctx


class ProductDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = CATALOG_ROLES
    model = Product
    template_name = "catalog/product_detail.html"
    context_object_name = "product"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        product = self.object
        try:
            ctx["inverter"] = product.inverter
        except Inverter.DoesNotExist:
            ctx["inverter"] = None
        try:
            ctx["solarpanel"] = product.solarpanel
        except SolarPanel.DoesNotExist:
            ctx["solarpanel"] = None
        return ctx


class ProductCreateView(RoleRequiredMixin, CreateView):
    """Criação de produtos genéricos (estrutura, cabeamento, outros)."""

    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Product
    form_class = ProductForm
    template_name = "catalog/product_form.html"
    success_url = reverse_lazy("catalog:product-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Produto criado com sucesso.")
        return super().form_valid(form)


class ProductUpdateView(RoleRequiredMixin, UpdateView):
    """Edição de produtos genéricos. Inversores/módulos usam views dedicadas."""

    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Product
    form_class = ProductForm
    template_name = "catalog/product_form.html"

    def get_success_url(self):
        return str(
            reverse_lazy("catalog:product-detail", kwargs={"pk": self.object.pk})
        )

    def form_valid(self, form):
        messages.success(self.request, "Produto atualizado com sucesso.")
        return super().form_valid(form)


class ProductToggleActiveView(RoleRequiredMixin, View):
    """Ativa/inativa produto via HTMX POST (soft delete)."""

    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        product.is_active = not product.is_active
        product.save(update_fields=["is_active"])
        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "catalog/partials/_product_row.html",
                {"product": product},
            )
        verb = "ativado" if product.is_active else "inativado"
        messages.success(request, f"Produto {verb}.")
        return redirect("catalog:product-list")


# ---------------------------------------------------------------------------
# Inversores
# ---------------------------------------------------------------------------


class InverterCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Inverter
    form_class = InverterForm
    template_name = "catalog/inverter_form.html"
    success_url = reverse_lazy("catalog:product-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Inversor criado com sucesso.")
        return super().form_valid(form)


class InverterUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = Inverter
    form_class = InverterForm
    template_name = "catalog/inverter_form.html"

    def get_success_url(self):
        return str(
            reverse_lazy("catalog:product-detail", kwargs={"pk": self.object.pk})
        )

    def form_valid(self, form):
        messages.success(self.request, "Inversor atualizado com sucesso.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Módulos fotovoltaicos
# ---------------------------------------------------------------------------


class SolarPanelCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = SolarPanel
    form_class = SolarPanelForm
    template_name = "catalog/solarpanel_form.html"
    success_url = reverse_lazy("catalog:product-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Módulo solar criado com sucesso.")
        return super().form_valid(form)


class SolarPanelUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]
    model = SolarPanel
    form_class = SolarPanelForm
    template_name = "catalog/solarpanel_form.html"

    def get_success_url(self):
        return str(
            reverse_lazy("catalog:product-detail", kwargs={"pk": self.object.pk})
        )

    def form_valid(self, form):
        messages.success(self.request, "Módulo solar atualizado com sucesso.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Configurações do sistema
# ---------------------------------------------------------------------------

SETTINGS_ROLES = [User.Role.ADMIN, User.Role.MANAGER]


class SettingsIndexView(RoleRequiredMixin, TemplateView):
    """Hub central de configurações do sistema."""

    allowed_roles = SETTINGS_ROLES
    template_name = "catalog/settings.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["config"] = SolarConfig.load()
        return ctx


class SolarConfigUpdateView(RoleRequiredMixin, UpdateView):
    """Edição do singleton SolarConfig."""

    allowed_roles = SETTINGS_ROLES
    model = SolarConfig
    form_class = SolarConfigForm
    template_name = "catalog/config_form.html"
    success_url = reverse_lazy("catalog:settings")

    def get_object(self, queryset=None):
        return SolarConfig.load()

    def form_valid(self, form):
        messages.success(self.request, "Configurações salvas com sucesso.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# API HTMX — busca de produtos para uso no formulário de proposta
# ---------------------------------------------------------------------------


class ProductSearchView(RoleRequiredMixin, View):
    """
    Endpoint HTMX que retorna opções de produtos filtradas por categoria.
    Usada no formulário de proposta para popular <select> de produtos.
    """

    allowed_roles = CATALOG_ROLES

    def get(self, request):
        category = request.GET.get("category", "")
        supplier_id = request.GET.get("supplier", "")
        products = Product.objects.filter(is_active=True)
        if category:
            products = products.filter(category=category)
        if supplier_id:
            products = products.filter(supplier_id=supplier_id)
        products = products.select_related("supplier").order_by("brand", "model_name")
        return TemplateResponse(
            request,
            "catalog/partials/_product_options.html",
            {"products": products},
        )
