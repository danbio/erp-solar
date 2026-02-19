from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("", views.InvoiceListView.as_view(), name="invoice-list"),
    path("nova/", views.InvoiceCreateView.as_view(), name="invoice-create"),
    path("<int:pk>/", views.InvoiceDetailView.as_view(), name="invoice-detail"),
    path(
        "lancamento/novo/",
        views.PaymentEntryCreateView.as_view(),
        name="payment-entry-create",
    ),
    path(
        "lancamento/<int:pk>/confirmar/",
        views.PaymentEntryConfirmView.as_view(),
        name="payment-entry-confirm",
    ),
]
