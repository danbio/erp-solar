"""
Testes do RoleRequiredMixin — controle de acesso por role.

Testa que views protegidas com RoleRequiredMixin bloqueiam
usuários sem role adequada e permitem superusuários.
"""

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.views import View

from apps.core.views import RoleRequiredMixin

User = get_user_model()


class TestRoleView(RoleRequiredMixin, View):
    """View de teste com roles restritas a 'admin' e 'manager'."""

    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]

    def get(self, request):
        return HttpResponse("OK")


class RoleRequiredMixinTest(TestCase):
    """Testes unitários do RoleRequiredMixin."""

    def setUp(self):
        self.factory = RequestFactory()
        # Usuário com role 'admin' — deve ter acesso
        self.admin = User.objects.create_user(
            username="admin_test", password="pass", role="admin"
        )
        # Usuário com role 'sales' — NÃO deve ter acesso
        self.sales = User.objects.create_user(
            username="sales_test", password="pass", role="sales"
        )
        # Superusuário — deve ter acesso independente do role
        self.superuser = User.objects.create_superuser(
            username="super_test", password="pass", role="support"
        )

    def _dispatch(self, user):
        """Helper: cria request GET e despacha na TestRoleView."""
        request = self.factory.get("/fake-url/")
        request.user = user
        view = TestRoleView.as_view()
        return view(request)

    def test_admin_tem_acesso(self):
        """Usuário com role 'admin' deve receber 200."""
        response = self._dispatch(self.admin)
        self.assertEqual(response.status_code, 200)

    def test_sales_nao_tem_acesso(self):
        """Usuário com role 'sales' deve receber PermissionDenied."""
        with self.assertRaises(PermissionDenied):
            self._dispatch(self.sales)

    def test_superuser_sempre_tem_acesso(self):
        """Superusuário deve ter acesso mesmo com role não listada."""
        response = self._dispatch(self.superuser)
        self.assertEqual(response.status_code, 200)

    def test_usuario_anonimo_redireciona_login(self):
        """Usuário não autenticado deve ser redirecionado para login."""
        from django.contrib.auth.models import AnonymousUser

        request = self.factory.get("/fake-url/")
        request.user = AnonymousUser()
        view = TestRoleView.as_view()
        response = view(request)
        # LoginRequiredMixin redireciona (302) para login
        self.assertEqual(response.status_code, 302)
