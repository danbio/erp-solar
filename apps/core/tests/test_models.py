"""
Testes dos models de ``core``: ``AuditModelMixin`` e ``StatusTransitionLog``.

``AuditModelMixin`` é abstract, então testamos seus campos via ``Lead``
que herda dele. ``StatusTransitionLog`` é testado diretamente.
"""

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase

from apps.core.models import StatusTransitionLog
from apps.crm.models import Lead

User = get_user_model()


# ── AuditModelMixin ────────────────────────────────────────────────


class AuditModelMixinTest(TestCase):
    """Testa campos herdados de AuditModelMixin via Lead."""

    def setUp(self):
        self.user = User.objects.create_user(username="auditor", password="pass123")
        self.lead = Lead.objects.create(
            name="Lead Auditoria",
            email="audit@test.com",
            source=Lead.Source.WEBSITE,
            created_by=self.user,
        )

    def test_created_at_preenchido_automaticamente(self):
        """created_at deve ser preenchido automaticamente ao criar."""
        self.assertIsNotNone(self.lead.created_at)

    def test_updated_at_preenchido_automaticamente(self):
        """updated_at deve ser preenchido automaticamente ao salvar."""
        self.assertIsNotNone(self.lead.updated_at)

    def test_updated_at_muda_ao_salvar(self):
        """updated_at deve mudar quando o registro é atualizado."""
        old_updated = self.lead.updated_at
        self.lead.notes = "Atualizado para teste"
        self.lead.save()
        self.lead.refresh_from_db()
        self.assertGreater(self.lead.updated_at, old_updated)

    def test_created_by_registra_usuario(self):
        """created_by deve apontar para o usuário que criou o registro."""
        self.assertEqual(self.lead.created_by, self.user)

    def test_created_by_aceita_null(self):
        """created_by deve aceitar null (registro sem usuário autenticado)."""
        lead = Lead.objects.create(
            name="Lead Anônimo",
            source=Lead.Source.WEBSITE,
            created_by=None,
        )
        self.assertIsNone(lead.created_by)


# ── StatusTransitionLog ────────────────────────────────────────────


class StatusTransitionLogTest(TestCase):
    """Testa o modelo de log de transições."""

    def setUp(self):
        self.user = User.objects.create_user(username="logger", password="pass123")
        self.lead = Lead.objects.create(
            name="Lead Log",
            email="log@test.com",
            source=Lead.Source.WEBSITE,
            created_by=self.user,
        )
        # Cria log via transition_to() para garantir que o fluxo funciona
        self.lead.transition_to(Lead.Status.QUALIFIED, user=self.user)

    def test_log_criado_apos_transicao(self):
        """Deve existir um log após chamar transition_to()."""
        logs = StatusTransitionLog.objects.filter(object_id=self.lead.pk)
        self.assertEqual(logs.count(), 1)

    def test_log_campos_from_to(self):
        """O log deve registrar o status anterior e o novo."""
        log = StatusTransitionLog.objects.filter(object_id=self.lead.pk).first()
        self.assertEqual(log.from_status, "lead")
        self.assertEqual(log.to_status, "qualified")

    def test_log_registra_usuario(self):
        """O log deve registrar o usuário que realizou a transição."""
        log = StatusTransitionLog.objects.filter(object_id=self.lead.pk).first()
        self.assertEqual(log.user, self.user)

    def test_log_registra_notas(self):
        """Notas fornecidas devem ser salvas no log."""
        self.lead.transition_to(
            Lead.Status.PROPOSAL_SENT,
            user=self.user,
            notes="Proposta enviada ao cliente",
        )
        log = StatusTransitionLog.objects.filter(
            object_id=self.lead.pk,
            to_status="proposal_sent",
        ).first()
        self.assertEqual(log.notes, "Proposta enviada ao cliente")

    def test_str_do_log(self):
        """__str__ deve incluir tipo, ID e transição."""
        log = StatusTransitionLog.objects.filter(object_id=self.lead.pk).first()
        texto = str(log)
        self.assertIn("lead", texto)
        self.assertIn("qualified", texto)

    def test_ordering_mais_recente_primeiro(self):
        """Logs devem ser ordenados do mais recente ao mais antigo."""
        self.lead.transition_to(Lead.Status.PROPOSAL_SENT, user=self.user)

        logs = StatusTransitionLog.objects.filter(object_id=self.lead.pk)
        # O mais recente (→ proposal_sent) deve vir primeiro
        self.assertEqual(logs[0].to_status, "proposal_sent")
        self.assertEqual(logs[1].to_status, "qualified")

    def test_content_type_aponta_para_lead(self):
        """O content_type do log deve ser o do model Lead."""
        log = StatusTransitionLog.objects.filter(object_id=self.lead.pk).first()
        expected_ct = ContentType.objects.get_for_model(Lead)
        self.assertEqual(log.content_type, expected_ct)

    def test_index_existe_em_content_type_object_id(self):
        """Deve haver um índice em (content_type, object_id)."""
        # Verifica que o Meta.indexes inclui o índice composto
        index_fields = [idx.fields for idx in StatusTransitionLog._meta.indexes]
        self.assertIn(["content_type", "object_id"], index_fields)
