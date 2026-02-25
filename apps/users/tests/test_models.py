"""
Testes do modelo ``User`` customizado do ERP Solar.

Cobre: criação com role padrão, todos os roles disponíveis,
``__str__`` e ``Meta.ordering``.
"""

from django.test import TestCase

from apps.users.models import User


class UserCreationTest(TestCase):
    """Testes de criação do modelo User."""

    def test_usuario_criado_com_role_padrao_sales(self):
        """Um novo usuário deve ter role=SALES por padrão."""
        user = User.objects.create_user(
            username="vendedor1",
            password="pass123",
        )
        self.assertEqual(user.role, User.Role.SALES)

    def test_usuario_criado_com_role_especifico(self):
        """Deve aceitar role explícito na criação."""
        user = User.objects.create_user(
            username="eng1",
            password="pass123",
            role=User.Role.ENGINEER,
        )
        self.assertEqual(user.role, User.Role.ENGINEER)

    def test_todos_os_roles_sao_validos(self):
        """Todos os valores do enum Role devem ser válidos."""
        roles_esperados = {
            "admin",
            "manager",
            "sales",
            "engineer",
            "installer",
            "support",
        }
        roles_do_enum = {r.value for r in User.Role}
        self.assertEqual(roles_do_enum, roles_esperados)


class UserStrTest(TestCase):
    """Testes do __str__ do User."""

    def test_str_retorna_nome_completo(self):
        """__str__ deve retornar o nome completo quando preenchido."""
        user = User.objects.create_user(
            username="daniela",
            password="pass123",
            first_name="Daniela",
            last_name="Souza",
        )
        self.assertEqual(str(user), "Daniela Souza")

    def test_str_retorna_username_quando_sem_nome(self):
        """__str__ deve retornar username quando nome completo está vazio."""
        user = User.objects.create_user(
            username="admin_sys",
            password="pass123",
        )
        self.assertEqual(str(user), "admin_sys")


class UserMetaTest(TestCase):
    """Testes da Meta do User."""

    def test_ordering_por_first_name_last_name(self):
        """Usuários devem ser ordenados por first_name, last_name."""
        User.objects.create_user(
            username="z_user",
            password="pass123",
            first_name="Zira",
            last_name="Alves",
        )
        User.objects.create_user(
            username="a_user",
            password="pass123",
            first_name="Ana",
            last_name="Borges",
        )
        users = list(User.objects.values_list("first_name", flat=True))
        self.assertEqual(users, ["Ana", "Zira"])

    def test_verbose_name(self):
        """Meta.verbose_name deve ser 'Usuário'."""
        self.assertEqual(User._meta.verbose_name, "Usuário")
