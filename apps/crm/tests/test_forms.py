"""
Testes de formulários do módulo CRM.
"""

from django.test import TestCase

from apps.crm.forms import LandingCaptureForm, LeadActivityForm, LeadForm
from apps.crm.models import Lead, LeadActivity


class LeadFormTest(TestCase):
    def test_valid_form_minimal(self):
        form = LeadForm(
            data={
                "name": "João Silva",
                "source": Lead.Source.REFERRAL,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_valid_form_with_city_energy(self):
        form = LeadForm(
            data={
                "name": "Maria Solar",
                "phone": "6399999999",
                "source": Lead.Source.WEBSITE,
                "city": "Gurupi - TO",
                "monthly_energy_cost": "450.00",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_form_missing_name(self):
        form = LeadForm(data={"source": Lead.Source.OTHER})
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_form_contains_expected_fields(self):
        form = LeadForm()
        expected = [
            "name",
            "company",
            "email",
            "phone",
            "city",
            "source",
            "estimated_kwp",
            "monthly_energy_cost",
            "notes",
        ]
        for field in expected:
            self.assertIn(field, form.fields)


class LandingCaptureFormTest(TestCase):
    def test_valid_minimal(self):
        form = LandingCaptureForm(
            data={"name": "Pedro Fazendeiro", "phone": "6499999999"}
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_valid_with_city_and_energy(self):
        form = LandingCaptureForm(
            data={
                "name": "Carlos Rural",
                "phone": "6399991234",
                "city": "Dianópolis - TO",
                "monthly_energy_cost": "800.00",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_missing_name(self):
        form = LandingCaptureForm(data={"phone": "6399991234"})
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_invalid_missing_phone(self):
        form = LandingCaptureForm(data={"name": "Sem Fone"})
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)

    def test_city_not_required(self):
        form = LandingCaptureForm(data={"name": "Sem Cidade", "phone": "6399991234"})
        self.assertTrue(form.is_valid(), form.errors)

    def test_energy_not_required(self):
        form = LandingCaptureForm(data={"name": "Sem Energia", "phone": "6399991234"})
        self.assertTrue(form.is_valid(), form.errors)


class LeadActivityFormTest(TestCase):
    def test_valid_activity(self):
        form = LeadActivityForm(
            data={
                "activity_type": LeadActivity.ActivityType.CALL,
                "description": "Ligação de apresentação do produto",
                "completed": True,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_missing_description(self):
        form = LeadActivityForm(
            data={
                "activity_type": LeadActivity.ActivityType.NOTE,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("description", form.errors)

    def test_all_activity_types_valid(self):
        for activity_type, _ in LeadActivity.ActivityType.choices:
            form = LeadActivityForm(
                data={
                    "activity_type": activity_type,
                    "description": f"Teste de {activity_type}",
                    "completed": True,
                }
            )
            self.assertTrue(
                form.is_valid(), f"Tipo {activity_type} falhou: {form.errors}"
            )
