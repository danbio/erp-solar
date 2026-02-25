from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.crm.models import Lead
from apps.installation.models import WorkOrder, create_work_order
from apps.sales.models import Contract

User = get_user_model()


def setup_fixtures():
    user = User.objects.create_user(  # type: ignore[attr-defined]
        username="installer_test", password="pass", role="installer"
    )
    lead = Lead.objects.create(
        name="Cliente OS", email="os@test.com", status=Lead.Status.WON, created_by=user
    )
    return user, lead


class WorkOrderGateTest(TestCase):
    """
    Verifica que WorkOrder só pode ser criada para contratos ReadyToInstall,
    garantindo que o gate financeiro foi respeitado em toda a cadeia.
    """

    def setUp(self):
        self.user, self.lead = setup_fixtures()

    def _contract(self, status, payment_entry_status="pending", **kwargs):
        return Contract.objects.create(
            lead=self.lead,
            kwp=5,
            total_value=25000,
            entry_value=7500,
            status=status,
            payment_entry_status=payment_entry_status,
            created_by=self.user,
            **kwargs,
        )

    def test_cannot_create_work_order_for_invoiced_contract(self):
        """OS não pode ser criada para contrato faturado mas sem entrada confirmada."""
        contract = self._contract(
            Contract.Status.INVOICED,
            Contract.PaymentEntryStatus.PENDING,
        )
        with self.assertRaises(ValueError) as ctx:
            create_work_order(
                contract=contract,
                scheduled_date=timezone.now().date(),
                user=self.user,
            )
        self.assertIn("entrada paga", str(ctx.exception).lower())

    def test_cannot_create_work_order_for_engineering_contract(self):
        """OS não pode ser criada para contrato em engenharia."""
        contract = self._contract(Contract.Status.ENGINEERING)
        with self.assertRaises(ValueError):
            create_work_order(
                contract=contract,
                scheduled_date=timezone.now().date(),
                user=self.user,
            )

    def test_can_create_work_order_for_ready_contract(self):
        """OS pode ser criada apenas quando contrato está em ReadyToInstall."""
        contract = self._contract(
            Contract.Status.READY_TO_INSTALL,
            Contract.PaymentEntryStatus.CONFIRMED,
        )
        work_order = create_work_order(
            contract=contract,
            scheduled_date=timezone.now().date(),
            user=self.user,
        )
        self.assertIsNotNone(work_order.pk)
        self.assertEqual(work_order.status, WorkOrder.Status.SCHEDULED)
        self.assertTrue(work_order.code.startswith("OS-"))

    def test_complete_work_order_advances_contract_to_installed(self):
        """Concluir OS avança contrato para Installed."""
        contract = self._contract(
            Contract.Status.READY_TO_INSTALL,
            Contract.PaymentEntryStatus.CONFIRMED,
            payment_complement_status=Contract.PaymentEntryStatus.CONFIRMED,
            sign_status=Contract.ContractSignStatus.SIGNED,
        )
        wo = create_work_order(
            contract=contract, scheduled_date=timezone.now().date(), user=self.user
        )
        # Gate exige instalador atribuído antes de iniciar execução
        wo.assigned_to = self.user
        wo.save(update_fields=["assigned_to"])
        wo.transition_to(WorkOrder.Status.IN_PROGRESS, user=self.user)
        wo.transition_to(WorkOrder.Status.COMMISSIONED, user=self.user)
        wo.transition_to(WorkOrder.Status.COMPLETED, user=self.user)

        contract.refresh_from_db()
        self.assertEqual(contract.status, Contract.Status.INSTALLED)

    def test_cannot_start_work_order_without_assigned_installer(self):
        """Gate bloqueia transição SCHEDULED→IN_PROGRESS sem instalador atribuído."""
        contract = self._contract(
            Contract.Status.READY_TO_INSTALL,
            Contract.PaymentEntryStatus.CONFIRMED,
        )
        wo = create_work_order(
            contract=contract, scheduled_date=timezone.now().date(), user=self.user
        )
        # assigned_to é None por padrão
        self.assertIsNone(wo.assigned_to)
        with self.assertRaises(ValueError) as ctx:
            wo.transition_to(WorkOrder.Status.IN_PROGRESS, user=self.user)
        self.assertIn("responsável", str(ctx.exception).lower())
