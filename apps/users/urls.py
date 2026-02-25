from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="users/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    # Gestão de usuários
    path("", views.UserListView.as_view(), name="user-list"),
    path("novo/", views.UserCreateView.as_view(), name="user-create"),
    path("<int:pk>/editar/", views.UserUpdateView.as_view(), name="user-update"),
    path(
        "<int:pk>/senha/", views.UserSetPasswordView.as_view(), name="user-set-password"
    ),
]
