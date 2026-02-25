from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.crm.models import Lead, LeadActivity

User = get_user_model()


class LeadTransitionTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(  # type: ignore[attr-defined]
            username="vendedor",
            password="testpass123",
            role="sales",
        )

    def _lead(self, status=Lead.Status.LEAD):
        return Lead.objects.create(
            name="Cliente Teste",
            email="teste@exemplo.com",
            status=status,
            created_by=self.user,
        )

    def test_lead_qualifies_successfully(self):
        lead = self._lead(Lead.Status.LEAD)
        can, _ = lead.can_transition_to(Lead.Status.QUALIFIED)
        self.assertTrue(can)

    def test_lead_cannot_skip_to_won(self):
        lead = self._lead(Lead.Status.LEAD)
        can, error = lead.can_transition_to(Lead.Status.WON)
        self.assertFalse(can)
        self.assertIn("não permitida", error)

    def test_transition_to_creates_log(self):
        from apps.core.models import StatusTransitionLog

        lead = self._lead(Lead.Status.LEAD)
        lead.transition_to(Lead.Status.QUALIFIED, user=self.user)

        self.assertEqual(lead.status, Lead.Status.QUALIFIED)
        log = StatusTransitionLog.objects.filter(object_id=lead.pk).first()
        self.assertIsNotNone(log)
        assert log is not None
        self.assertEqual(log.from_status, Lead.Status.LEAD)
        self.assertEqual(log.to_status, Lead.Status.QUALIFIED)

    def test_transition_raises_if_invalid(self):
        lead = self._lead(Lead.Status.WON)
        with self.assertRaises(ValueError):
            lead.transition_to(Lead.Status.LEAD)

    def test_get_transition_logs_returns_correct_logs(self):

        lead = self._lead(Lead.Status.LEAD)
        lead.transition_to(Lead.Status.QUALIFIED, user=self.user)
        lead.transition_to(Lead.Status.PROPOSAL_SENT, user=self.user)

        logs = lead.get_transition_logs()
        self.assertEqual(logs.count(), 2)

    def test_get_transition_logs_isolates_by_instance(self):
        lead1 = self._lead(Lead.Status.LEAD)
        lead2 = self._lead(Lead.Status.LEAD)
        lead1.transition_to(Lead.Status.QUALIFIED, user=self.user)

        self.assertEqual(lead1.get_transition_logs().count(), 1)
        self.assertEqual(lead2.get_transition_logs().count(), 0)

    def test_lead_str_representation(self):
        lead = self._lead(Lead.Status.LEAD)
        self.assertIn("Cliente Teste", str(lead))
        self.assertIn("Lead", str(lead))


class LeadActivityTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(  # type: ignore[attr-defined]
            username="vendedor2",
            password="testpass123",
            role="sales",
        )
        self.lead = Lead.objects.create(
            name="Lead com Atividade",
            status=Lead.Status.LEAD,
        )

    def test_create_activity(self):
        activity = LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.CALL,
            description="Ligação de apresentação",
            created_by=self.user,
        )
        self.assertEqual(activity.lead, self.lead)
        self.assertEqual(activity.activity_type, LeadActivity.ActivityType.CALL)
        self.assertTrue(activity.completed)

    def test_activity_str_representation(self):
        activity = LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.NOTE,
            description="Nota de teste",
        )
        self.assertIn("Nota", str(activity))
        self.assertIn(self.lead.name, str(activity))

    def test_activities_related_to_lead(self):
        LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.EMAIL,
            description="Email enviado",
        )
        LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.WHATSAPP,
            description="WhatsApp enviado",
        )
        self.assertEqual(self.lead.activities.count(), 2)
