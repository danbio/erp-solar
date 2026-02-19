from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Modelo de usuário customizado do ERP Solar.
    Estende AbstractUser para facilitar futuras extensões
    (foto, cargo, telefone, etc.) sem migração destrutiva.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        MANAGER = "manager", "Gerente"
        SALES = "sales", "Comercial"
        ENGINEER = "engineer", "Engenheiro"
        INSTALLER = "installer", "Instalador"
        SUPPORT = "support", "Suporte"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.SALES,
        verbose_name="Papel",
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="Telefone",
    )

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return self.get_full_name() or self.username
