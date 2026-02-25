from django.urls import path

from . import views

app_name = "crm"

urlpatterns = [
    path("", views.LeadListView.as_view(), name="lead-list"),
    path("novo/", views.LeadCreateView.as_view(), name="lead-create"),
    path("<int:pk>/", views.LeadDetailView.as_view(), name="lead-detail"),
    path("<int:pk>/editar/", views.LeadUpdateView.as_view(), name="lead-update"),
    path(
        "<int:pk>/transicao/<str:new_status>/",
        views.LeadTransitionView.as_view(),
        name="lead-transition",
    ),
    path(
        "<int:pk>/selecionar-proposta-aceita/",
        views.LeadProposalPickerView.as_view(),
        name="lead-proposal-picker",
    ),
    # Atividades
    path(
        "<int:lead_pk>/atividades/",
        views.LeadActivityCreateView.as_view(),
        name="activity-create",
    ),
    path(
        "atividades/<int:pk>/excluir/",
        views.LeadActivityDeleteView.as_view(),
        name="activity-delete",
    ),
    # Perfil do cliente
    path(
        "<int:lead_pk>/perfil/",
        views.ClientProfileUpdateView.as_view(),
        name="client-profile-update",
    ),
]
