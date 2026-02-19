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
]
