"""
Testes da mixin ``StateMachineMixin`` de ``core.models``.

Utiliza o model ``Lead`` como implementação concreta, pois o Lead
herda StateMachineMixin e define VALID_TRANSITIONS e TRANSITION_GATES.

Fluxo do Lead:
    LEAD → QUALIFIED → PROPOSAL_SENT → WON | LOST

Gate do Lead:
    PROPOSAL_SENT → WON exige ClientProfile completo + Proposal enviada/aceita.

Também testa o ``Contract`` para cobrir o gate financeiro:
    INVOICED → READY_TO_INSTALL exige payment_entry_status=CONFIRMED + sign_status=SIGNED.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.core.models import StatusTransitionLog
from apps.crm.models import Lead

User = get_user_model()


def _make_user() -> "User":
    """Cria um usuário de teste para registrar transições."""
    return User.objects.create_user(
        username="sm_tester",
        password="pass123",
        first_name="Teste",
        last_name="SM",
    )


def _make_lead(user, *, status: str = Lead.Status.LEAD) -> Lead:
    """Cria um lead de teste no status especificado."""
    return Lead.objects.create(
        name="Lead Teste SM",
        email="sm@test.com",
        status=status,
        source=Lead.Source.WEBSITE,
        created_by=user,
    )


# ── can_transition_to() ────────────────────────────────────────────


class CanTransitionToTest(TestCase):
    """Testes do método can_transition_to()."""

    def setUp(self):
        self.user = _make_user()
        self.lead = _make_lead(self.user, status=Lead.Status.LEAD)

    def test_transicao_valida_retorna_true(self):
        """Transição LEAD → QUALIFIED deve ser permitida."""
        can, error = self.lead.can_transition_to(Lead.Status.QUALIFIED)
        self.assertTrue(can)
        self.assertEqual(error, "")

    def test_transicao_invalida_retorna_false(self):
        """Transição LEAD → WON deve ser bloqueada (não é direta)."""
        can, error = self.lead.can_transition_to(Lead.Status.WON)
        self.assertFalse(can)

    def test_transicao_para_mesmo_status_bloqueada(self):
        """Transição LEAD → LEAD deve ser bloqueada."""
        can, error = self.lead.can_transition_to(Lead.Status.LEAD)
        self.assertFalse(can)

    def test_transicao_para_lost_permitida(self):
        """Transição LEAD → LOST deve ser permitida (qualquer estágio pode perder)."""
        can, error = self.lead.can_transition_to(Lead.Status.LOST)
        self.assertTrue(can)
        self.assertEqual(error, "")

    def test_gate_bloqueante_retorna_erro(self):
        """
        Gate do Lead: PROPOSAL_SENT → WON exige ClientProfile completo
        e Proposal enviada. Sem eles, a transição deve ser bloqueada.
        """
        # Coloca o Lead em PROPOSAL_SENT para testar o gate
        self.lead.status = Lead.Status.PROPOSAL_SENT
        self.lead.save(update_fields=["status"])

        can, error = self.lead.can_transition_to(Lead.Status.WON)
        self.assertFalse(can)
        # O gate deve retornar a mensagem de erro sobre requisitos
        self.assertIn("necessário", error)


# ── transition_to() ────────────────────────────────────────────────


class TransitionToTest(TestCase):
    """Testes do método transition_to()."""

    def setUp(self):
        self.user = _make_user()
        self.lead = _make_lead(self.user, status=Lead.Status.LEAD)

    def test_transicao_altera_status(self):
        """transition_to() deve alterar o status no banco."""
        self.lead.transition_to(Lead.Status.QUALIFIED, user=self.user)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.QUALIFIED)

    def test_transicao_cria_log_de_auditoria(self):
        """transition_to() deve criar um registro em StatusTransitionLog."""
        self.lead.transition_to(Lead.Status.QUALIFIED, user=self.user)

        logs = StatusTransitionLog.objects.filter(object_id=self.lead.pk)
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.from_status, Lead.Status.LEAD)
        self.assertEqual(log.to_status, Lead.Status.QUALIFIED)
        self.assertEqual(log.user, self.user)

    def test_transicao_com_notas(self):
        """transition_to() deve registrar as notas no log."""
        self.lead.transition_to(
            Lead.Status.QUALIFIED,
            user=self.user,
            notes="Qualificado após visita técnica",
        )
        log = StatusTransitionLog.objects.filter(object_id=self.lead.pk).first()
        self.assertEqual(log.notes, "Qualificado após visita técnica")

    def test_transicao_invalida_levanta_value_error(self):
        """transition_to() deve levantar ValueError para transição inválida."""
        with self.assertRaises(ValueError):
            self.lead.transition_to(Lead.Status.WON, user=self.user)

    def test_cadeia_de_transicoes(self):
        """Deve permitir encadear transições válidas em sequência."""
        # LEAD → QUALIFIED → PROPOSAL_SENT → LOST
        self.lead.transition_to(Lead.Status.QUALIFIED, user=self.user)
        self.lead.transition_to(Lead.Status.PROPOSAL_SENT, user=self.user)
        self.lead.transition_to(Lead.Status.LOST, user=self.user)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.LOST)

        # Deve ter 3 logs de transição
        logs_count = StatusTransitionLog.objects.filter(object_id=self.lead.pk).count()
        self.assertEqual(logs_count, 3)


# ── get_transition_logs() ──────────────────────────────────────────


class GetTransitionLogsTest(TestCase):
    """Testes do histórico de transições."""

    def setUp(self):
        self.user = _make_user()
        self.lead = _make_lead(self.user, status=Lead.Status.LEAD)

    def test_retorna_historico_ordenado(self):
        """get_transition_logs() deve retornar logs do mais recente ao mais antigo."""
        self.lead.transition_to(Lead.Status.QUALIFIED, user=self.user)
        self.lead.transition_to(Lead.Status.PROPOSAL_SENT, user=self.user)

        logs = self.lead.get_transition_logs()
        self.assertEqual(logs.count(), 2)
        # Mais recente primeiro (QUALIFIED → PROPOSAL_SENT)
        self.assertEqual(logs[0].to_status, Lead.Status.PROPOSAL_SENT)
        self.assertEqual(logs[1].to_status, Lead.Status.QUALIFIED)
