from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.crm.models import Lead
from apps.sales.models import Contract

User = get_user_model()


def create_fixtures():
    user = User.objects.create_user(  # type: ignore[attr-defined]
        username="billing_user", password="pass", role="manager"
    )
    lead = Lead.objects.create(
        name="Cliente Billing",
        email="b@test.com",
        status=Lead.Status.WON,
        created_by=user,
    )
    contract = Contract.objects.create(
        lead=lead,
        kwp=8,
        total_value=40000,
        entry_value=12000,
        status=Contract.Status.INVOICED,
        payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        created_by=user,
    )
    return user, contract


class PaymentEntryConfirmTest(TestCase):
    """
    Testa que confirmar um PaymentEntry desbloqueia o gate financeiro do contrato.
    """

    def setUp(self):
        from apps.billing.models import Invoice

        self.user, self.contract = create_fixtures()
        self.invoice = Invoice.objects.create(
            contract=self.contract,
            description="Entrada do projeto",
            value=12000,
            due_date=timezone.now().date(),
            is_entry=True,
            created_by=self.user,
        )

    def test_confirm_payment_entry_updates_contract(self):
        """Confirmar o lançamento de entrada muda contract.payment_entry_status para confirmed."""
        from apps.billing.models import PaymentEntry

        entry = PaymentEntry.objects.create(
            invoice=self.invoice,
            amount=12000,
            method=PaymentEntry.Method.PIX,
            created_by=self.user,
        )
        entry.confirm(user=self.user)

        self.contract.refresh_from_db()
        self.assertEqual(
            self.contract.payment_entry_status,
            Contract.PaymentEntryStatus.CONFIRMED,
        )
        self.assertIsNotNone(self.contract.payment_confirmed_at)
        self.assertEqual(self.contract.payment_confirmed_by, self.user)

    def test_after_confirmation_gate_is_unlocked(self):
        """Após confirmação, contrato pode transitar para ReadyToInstall."""
        from apps.billing.models import PaymentEntry

        entry = PaymentEntry.objects.create(
            invoice=self.invoice,
            amount=12000,
            method=PaymentEntry.Method.PIX,
            created_by=self.user,
        )
        entry.confirm(user=self.user)
        self.contract.refresh_from_db()

        # Gate exige pagamento confirmado E contrato assinado
        self.contract.sign_status = Contract.ContractSignStatus.SIGNED
        self.contract.save(update_fields=["sign_status"])

        can, error = self.contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertTrue(can)
        self.assertEqual(error, "")

    def test_double_confirm_is_idempotent(self):
        """Confirmar duas vezes não levanta erro nem duplica dados."""
        from apps.billing.models import PaymentEntry

        entry = PaymentEntry.objects.create(
            invoice=self.invoice,
            amount=12000,
            method=PaymentEntry.Method.BOLETO,
            created_by=self.user,
        )
        entry.confirm(user=self.user)
        first_confirmed_at = entry.confirmed_at
        entry.confirm(user=self.user)  # segunda chamada — deve ser noop
        self.assertEqual(entry.confirmed_at, first_confirmed_at)
