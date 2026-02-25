from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.core.views import RoleRequiredMixin

from .forms import SetPasswordForm, UserCreateForm, UserUpdateForm
from .models import User

ADMIN_ROLES: list[str] = [User.Role.ADMIN]


class UserListView(RoleRequiredMixin, ListView):
    allowed_roles = ADMIN_ROLES
    model = User
    template_name = "users/user_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        qs = User.objects.order_by("first_name", "last_name", "username")
        q = self.request.GET.get("q")
        if q:
            from django.db.models import Q

            qs = qs.filter(
                Q(username__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
                | Q(email__icontains=q)
            )
        role = self.request.GET.get("role")
        if role:
            qs = qs.filter(role=role)
        active = self.request.GET.get("active")
        if active == "1":
            qs = qs.filter(is_active=True)
        elif active == "0":
            qs = qs.filter(is_active=False)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["role_choices"] = User.Role.choices
        ctx["current_role"] = self.request.GET.get("role", "")
        return ctx


class UserCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ADMIN_ROLES
    model = User
    form_class = UserCreateForm
    template_name = "users/user_form.html"
    success_url = reverse_lazy("users:user-list")

    def form_valid(self, form):
        messages.success(self.request, "Usuário criado com sucesso.")
        return super().form_valid(form)


class UserUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = ADMIN_ROLES
    model = User
    form_class = UserUpdateForm
    template_name = "users/user_form.html"
    success_url = reverse_lazy("users:user-list")

    def form_valid(self, form):
        messages.success(self.request, "Usuário atualizado com sucesso.")
        return super().form_valid(form)


class UserSetPasswordView(RoleRequiredMixin, View):
    """Redefine senha de qualquer usuário pelo admin."""

    allowed_roles = ADMIN_ROLES

    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        form = SetPasswordForm()
        return render(
            request, "users/user_set_password.html", {"form": form, "target_user": user}
        )

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        form = SetPasswordForm(request.POST)
        if form.is_valid():
            user.set_password(form.cleaned_data["password1"])
            user.save()
            messages.success(request, f"Senha de {user} redefinida com sucesso.")
            return redirect("users:user-list")
        return render(
            request, "users/user_set_password.html", {"form": form, "target_user": user}
        )
