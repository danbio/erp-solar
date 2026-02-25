from django.urls import path

from . import views

app_name = "installation"

urlpatterns = [
    path("", views.WorkOrderListView.as_view(), name="work-order-list"),
    path("nova/", views.WorkOrderCreateView.as_view(), name="work-order-create"),
    path("<int:pk>/", views.WorkOrderDetailView.as_view(), name="work-order-detail"),
    path(
        "<int:pk>/editar/",
        views.WorkOrderUpdateView.as_view(),
        name="work-order-update",
    ),
    path(
        "<int:pk>/transicao/<str:new_status>/",
        views.WorkOrderTransitionView.as_view(),
        name="work-order-transition",
    ),
]
