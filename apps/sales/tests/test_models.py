from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.crm.models import Lead
from apps.sales.models import Contract

User = get_user_model()


def make_user():
    return User.objects.create_user(username="user_test", password="pass", role="sales")  # type: ignore[attr-defined]


def make_lead(user):
    return Lead.objects.create(
        name="Cliente Solar",
        email="solar@teste.com",
        status=Lead.Status.WON,
        created_by=user,
    )


def make_contract(
    lead,
    user,
    status=Contract.Status.ENGINEERING,
    payment_entry_status="pending",
    sign_status=Contract.ContractSignStatus.UNSIGNED,
):
    return Contract.objects.create(
        lead=lead,
        kwp=7.5,
        total_value=35000,
        entry_value=10000,
        status=status,
        payment_entry_status=payment_entry_status,
        sign_status=sign_status,
        created_by=user,
    )


class ContractGateTest(TestCase):
    """
    Testes do gate financeiro — REGRA NÃO NEGOCIÁVEL:
    instalação só inicia com payment_entry_status = confirmed.
    """

    def setUp(self):
        self.user = make_user()
        self.lead = make_lead(self.user)

    def test_gate_blocks_ready_to_install_without_payment(self):
        """Gate bloqueia ReadyToInstall quando entrada está pendente."""
        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        )
        can, error = contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertFalse(can)
        self.assertIn("entrada", error.lower())

    def test_gate_blocks_ready_to_install_with_failed_payment(self):
        """Gate bloqueia ReadyToInstall quando pagamento falhou."""
        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.FAILED,
        )
        can, error = contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertFalse(can)

    def test_gate_allows_ready_to_install_with_confirmed_payment(self):
        """Gate permite ReadyToInstall quando entrada foi confirmada."""
        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.CONFIRMED,
            sign_status=Contract.ContractSignStatus.SIGNED,
        )
        can, error = contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertTrue(can)
        self.assertEqual(error, "")

    def test_transition_to_raises_when_gate_fails(self):
        """transition_to() levanta ValueError quando gate financeiro falha."""
        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        )
        with self.assertRaises(ValueError) as ctx:
            contract.transition_to(Contract.Status.READY_TO_INSTALL, user=self.user)
        self.assertIn("entrada", str(ctx.exception).lower())

    def test_transition_to_creates_audit_log(self):
        """transition_to() com pagamento confirmado cria log de auditoria."""
        from apps.core.models import StatusTransitionLog

        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.CONFIRMED,
            sign_status=Contract.ContractSignStatus.SIGNED,
        )
        contract.transition_to(Contract.Status.READY_TO_INSTALL, user=self.user)

        self.assertEqual(contract.status, Contract.Status.READY_TO_INSTALL)
        log = StatusTransitionLog.objects.filter(object_id=contract.pk).first()
        self.assertIsNotNone(log)
        assert log is not None
        self.assertEqual(log.from_status, Contract.Status.INVOICED)
        self.assertEqual(log.to_status, Contract.Status.READY_TO_INSTALL)
        self.assertEqual(log.user, self.user)

    def test_gate_blocked_property(self):
        """Propriedade gate_blocked indica corretamente o bloqueio."""
        contract = make_contract(
            self.lead,
            self.user,
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        )
        self.assertTrue(contract.gate_blocked)

        contract.payment_entry_status = Contract.PaymentEntryStatus.CONFIRMED
        self.assertFalse(contract.gate_blocked)

    def test_cannot_skip_engineering_to_installed(self):
        """Transição inválida é bloqueada pelo mapa de transições."""
        contract = make_contract(
            self.lead, self.user, status=Contract.Status.ENGINEERING
        )
        can, error = contract.can_transition_to(Contract.Status.INSTALLED)
        self.assertFalse(can)
