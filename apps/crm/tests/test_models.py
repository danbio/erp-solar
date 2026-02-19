from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.crm.models import Lead

User = get_user_model()


class LeadTransitionTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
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
        self.assertEqual(log.from_status, Lead.Status.LEAD)
        self.assertEqual(log.to_status, Lead.Status.QUALIFIED)

    def test_transition_raises_if_invalid(self):
        lead = self._lead(Lead.Status.WON)
        with self.assertRaises(ValueError):
            lead.transition_to(Lead.Status.LEAD)
