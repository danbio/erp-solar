"""
Mixins e modelos de infraestrutura usados por todas as apps do ERP Solar.
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class AuditModelMixin(models.Model):
    """
    Mixin de auditoria padrão para todas as entidades de negócio.
    Registra criação, atualização e criador do registro.
    """

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualizado em")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_created",
        verbose_name="Criado por",
    )

    class Meta:
        abstract = True


class StatusTransitionLog(models.Model):
    """
    Trilha de auditoria imutável para todas as transições de status de negócio.
    Usa GenericForeignKey para registrar qualquer model que implemente o gate.
    """

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        verbose_name="Tipo do objeto",
    )
    object_id = models.PositiveIntegerField(verbose_name="ID do objeto")
    content_object = GenericForeignKey("content_type", "object_id")

    from_status = models.CharField(max_length=50, verbose_name="Status anterior")
    to_status = models.CharField(max_length=50, verbose_name="Novo status")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="status_transitions",
        verbose_name="Usuário",
    )
    notes = models.TextField(blank=True, verbose_name="Observações")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Data/hora")

    class Meta:
        verbose_name = "Log de transição"
        verbose_name_plural = "Logs de transição"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self):
        return f"{self.content_type} #{self.object_id}: {self.from_status} → {self.to_status}"
