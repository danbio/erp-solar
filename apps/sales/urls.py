from django.urls import path

from . import views

app_name = "sales"

urlpatterns = [
    path("", views.ContractListView.as_view(), name="contract-list"),
    path("novo/", views.ContractCreateView.as_view(), name="contract-create"),
    path("<int:pk>/", views.ContractDetailView.as_view(), name="contract-detail"),
    path(
        "<int:pk>/editar/", views.ContractUpdateView.as_view(), name="contract-update"
    ),
    path(
        "<int:pk>/transicao/<str:new_status>/",
        views.ContractTransitionView.as_view(),
        name="contract-transition",
    ),
]
