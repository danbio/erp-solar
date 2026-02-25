"""
Mixins e modelos de infraestrutura usados por todas as apps do ERP Solar.
"""

import logging
from typing import Any

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

logger = logging.getLogger(__name__)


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


class StateMachineMixin(models.Model):
    """
    Mixin genérico para modelos com máquina de estados.

    Subclasses DEVEM definir:
    - ``status``: campo CharField com TextChoices
    - ``VALID_TRANSITIONS``: dict[str, list[str]] — mapa de transições permitidas
    - ``TRANSITION_GATES``: dict[tuple[str,str], dict] — gates de negócio (opcional)
      Formato do gate: ``{(from_status, to_status): {"check": lambda self: bool, "error": str}}``

    Subclasses PODEM sobrescrever:
    - ``on_transition(old_status, new_status, user)``: hook pós-transição
    - ``get_transition_update_fields()``: campos extras para salvar no update
    """

    # Subclasses devem definir estes atributos
    VALID_TRANSITIONS: dict[str, list[str]] = {}
    TRANSITION_GATES: dict[tuple[str, str], dict[str, Any]] = {}

    class Meta:
        abstract = True

    def can_transition_to(self, new_status: str) -> tuple[bool, str]:
        """
        Verifica se a transição de status é válida e se os gates permitem.
        Retorna (True, "") se permitida, ou (False, mensagem_de_erro) caso contrário.
        """
        allowed = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            return (
                False,
                f"Transição de '{self.get_status_display()}' para "  # type: ignore[attr-defined]
                f"'{new_status}' não permitida.",
            )
        # Verifica gates de negócio para esta transição específica
        gate = self.TRANSITION_GATES.get((self.status, new_status))
        if gate and not gate["check"](self):
            return False, gate["error"]
        return True, ""

    def transition_to(
        self,
        new_status: str,
        user: "Any | None" = None,
        notes: str = "",
    ) -> None:
        """
        Executa a transição de status com validação, log de auditoria e hook.
        Levanta ValueError se a transição não for permitida.
        """
        can, error = self.can_transition_to(new_status)
        if not can:
            logger.warning(
                "Transição bloqueada: %s #%s → %s. Motivo: %s",
                self.__class__.__name__,
                self.pk,
                new_status,
                error,
            )
            raise ValueError(error)

        old_status = self.status
        self.status = new_status

        # Hook para lógica pós-transição (ex: timestamps, cascatas)
        self.on_transition(old_status, new_status, user)

        # Salva com campos mínimos + extras definidos pela subclasse
        update_fields = ["status", "updated_at"] + self.get_transition_update_fields()
        self.save(update_fields=update_fields)

        # Registra no log de auditoria imutável
        StatusTransitionLog.objects.create(
            content_type=ContentType.objects.get_for_model(self),
            object_id=self.pk,
            from_status=old_status,
            to_status=new_status,
            user=user,
            notes=notes,
        )

        logger.info(
            "Transição realizada: %s #%s: %s → %s por %s",
            self.__class__.__name__,
            self.pk,
            old_status,
            new_status,
            user,
        )

    def on_transition(
        self,
        old_status: str,
        new_status: str,
        user: "Any | None" = None,
    ) -> None:
        """
        Hook executado ANTES do save, APÓS validação.
        Sobrescreva na subclasse para lógica adicional (ex: timestamps).
        """
        pass

    def get_transition_update_fields(self) -> list[str]:
        """
        Campos extras a incluir no update_fields do save() na transição.
        Sobrescreva para adicionar campos como 'started_at', 'completed_at'.
        """
        return []

    def get_transition_logs(self):
        """Retorna o histórico de transições de status deste objeto."""
        ct = ContentType.objects.get_for_model(self)
        return StatusTransitionLog.objects.filter(content_type=ct, object_id=self.pk)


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
