"""
Testes de views do módulo CRM.
Cobre: acesso autenticado, HTMX dual-mode, transições, atividades, handoff Won→Contract.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.crm.models import Lead, LeadActivity

User = get_user_model()


def make_user(username="vendedor", role="sales"):
    return User.objects.create_user(  # type: ignore[attr-defined]
        username=username, password="testpass123", role=role
    )


def make_lead(**kwargs):
    defaults = {"name": "Lead Teste", "status": Lead.Status.LEAD}
    defaults.update(kwargs)
    return Lead.objects.create(**defaults)


class LeadListViewTest(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        make_lead(name="Alpha")
        make_lead(name="Beta", status=Lead.Status.QUALIFIED)

    def test_list_renders_ok(self):
        resp = self.client.get(reverse("crm:lead-list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Alpha")

    def test_filter_by_status(self):
        resp = self.client.get(reverse("crm:lead-list"), {"status": "qualified"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Beta")
        self.assertNotContains(resp, "Alpha")

    def test_search_by_name(self):
        resp = self.client.get(reverse("crm:lead-list"), {"q": "alph"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Alpha")
        self.assertNotContains(resp, "Beta")

    def test_htmx_returns_fragment(self):
        resp = self.client.get(
            reverse("crm:lead-list"),
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(resp.status_code, 200)
        # Fragmento não deve conter o layout base
        self.assertNotContains(resp, "<html")

    def test_unauthenticated_redirects(self):
        self.client.logout()
        resp = self.client.get(reverse("crm:lead-list"))
        self.assertRedirects(
            resp, "/users/login/?next=/crm/", fetch_redirect_response=False
        )

    def test_installer_denied(self):
        installer = make_user(username="instal", role="installer")
        self.client.force_login(installer)
        resp = self.client.get(reverse("crm:lead-list"))
        self.assertEqual(resp.status_code, 403)


class LeadDetailViewTest(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        self.lead = make_lead()

    def test_detail_renders_ok(self):
        resp = self.client.get(reverse("crm:lead-detail", kwargs={"pk": self.lead.pk}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.lead.name)

    def test_detail_shows_city_and_energy(self):
        lead = make_lead(
            name="Solar Hero", city="Palmas - TO", monthly_energy_cost="350.00"
        )
        resp = self.client.get(reverse("crm:lead-detail", kwargs={"pk": lead.pk}))
        self.assertContains(resp, "Palmas - TO")
        self.assertContains(resp, "350")

    def test_detail_contains_activity_form(self):
        resp = self.client.get(reverse("crm:lead-detail", kwargs={"pk": self.lead.pk}))
        self.assertContains(resp, "activity_type")

    def test_detail_not_found(self):
        resp = self.client.get(reverse("crm:lead-detail", kwargs={"pk": 9999}))
        self.assertEqual(resp.status_code, 404)


class LeadCreateViewTest(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def test_create_lead_success(self):
        resp = self.client.post(
            reverse("crm:lead-create"),
            {
                "name": "Novo Lead",
                "phone": "11999999999",
                "source": Lead.Source.REFERRAL,
            },
        )
        self.assertRedirects(resp, reverse("crm:lead-list"))
        self.assertTrue(Lead.objects.filter(name="Novo Lead").exists())

    def test_create_lead_with_city_energy(self):
        self.client.post(
            reverse("crm:lead-create"),
            {
                "name": "Lead Completo",
                "phone": "11999999999",
                "source": Lead.Source.WEBSITE,
                "city": "Gurupi - TO",
                "monthly_energy_cost": "480.00",
            },
        )
        lead = Lead.objects.get(name="Lead Completo")
        self.assertEqual(lead.city, "Gurupi - TO")
        self.assertEqual(str(lead.monthly_energy_cost), "480.00")

    def test_create_lead_missing_name_shows_form(self):
        resp = self.client.post(reverse("crm:lead-create"), {"phone": "11999999999"})
        self.assertEqual(resp.status_code, 200)  # re-renders form
        self.assertFalse(Lead.objects.exists())


class LeadTransitionViewTest(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def test_transition_lead_to_qualified(self):
        lead = make_lead(status=Lead.Status.LEAD)
        resp = self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "qualified"}
            )
        )
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.QUALIFIED)

    def test_transition_creates_log(self):
        from apps.core.models import StatusTransitionLog

        lead = make_lead(status=Lead.Status.LEAD)
        self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "qualified"}
            )
        )
        self.assertEqual(
            StatusTransitionLog.objects.filter(object_id=lead.pk).count(), 1
        )

    def test_lost_without_reason_fails(self):
        lead = make_lead(status=Lead.Status.LEAD)
        resp = self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "lost"}
            ),
            {},  # sem reason
        )
        self.assertEqual(resp.status_code, 422)
        lead.refresh_from_db()
        self.assertNotEqual(lead.status, Lead.Status.LOST)

    def test_lost_with_reason_succeeds(self):
        lead = make_lead(status=Lead.Status.LEAD)
        self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "lost"}
            ),
            {"reason": "Preço alto"},
        )
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.LOST)
        self.assertEqual(lead.lost_reason, "Preço alto")

    def test_htmx_from_list_returns_row_partial(self):
        lead = make_lead(status=Lead.Status.LEAD)
        resp = self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "qualified"}
            ),
            HTTP_HX_REQUEST="true",
            HTTP_HX_CURRENT_URL="http://testserver/crm/",
        )
        self.assertEqual(resp.status_code, 200)

    def test_htmx_from_detail_returns_actions_partial(self):
        lead = make_lead(status=Lead.Status.LEAD)
        detail_url = reverse("crm:lead-detail", kwargs={"pk": lead.pk})
        resp = self.client.post(
            reverse(
                "crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "qualified"}
            ),
            HTTP_HX_REQUEST="true",
            HTTP_HX_CURRENT_URL=f"http://testserver{detail_url}",
        )
        self.assertEqual(resp.status_code, 200)

    def test_won_transition_from_list_normal(self):
        from apps.crm.models import ClientProfile
        from apps.sales.models import Proposal, ProposalItem

        lead = make_lead(status=Lead.Status.PROPOSAL_SENT)
        # Gate exige ClientProfile completo + Proposal "sent" com itens
        ClientProfile.objects.create(
            lead=lead,
            legal_name="Teste LTDA",
            cpf_cnpj="12345678000190",
            address="Rua Sol",
            city="Palmas",
            zip_code="77000-000",
        )
        proposal = Proposal.objects.create(
            lead=lead, status="sent", created_by=self.user
        )
        ProposalItem.objects.create(
            proposal=proposal,
            item_type=ProposalItem.ItemType.PANEL,
            brand="Test",
            model_name="TST-500",
            quantity=4,
            unit_price=0,
        )

        resp = self.client.post(
            reverse("crm:lead-transition", kwargs={"pk": lead.pk, "new_status": "won"})
        )
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.WON)


class LeadActivityViewTest(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        self.lead = make_lead()

    def test_create_activity_success(self):
        resp = self.client.post(
            reverse("crm:activity-create", kwargs={"lead_pk": self.lead.pk}),
            {
                "activity_type": LeadActivity.ActivityType.CALL,
                "description": "Ligação de follow-up",
                "completed": True,
            },
        )
        self.assertEqual(LeadActivity.objects.filter(lead=self.lead).count(), 1)

    def test_create_activity_htmx_returns_list(self):
        resp = self.client.post(
            reverse("crm:activity-create", kwargs={"lead_pk": self.lead.pk}),
            {
                "activity_type": LeadActivity.ActivityType.NOTE,
                "description": "Nota importante",
                "completed": True,
            },
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Nota importante")

    def test_delete_activity_requires_manager(self):
        activity = LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.NOTE,
            description="Nota",
        )
        resp = self.client.post(
            reverse("crm:activity-delete", kwargs={"pk": activity.pk})
        )
        # Sales não pode deletar — deve retornar 403
        self.assertEqual(resp.status_code, 403)

    def test_manager_can_delete_activity(self):
        manager = make_user(username="mgr", role="manager")
        self.client.force_login(manager)
        activity = LeadActivity.objects.create(
            lead=self.lead,
            activity_type=LeadActivity.ActivityType.NOTE,
            description="Nota para deletar",
        )
        self.client.post(reverse("crm:activity-delete", kwargs={"pk": activity.pk}))
        self.assertFalse(LeadActivity.objects.filter(pk=activity.pk).exists())
