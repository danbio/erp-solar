from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.generic import TemplateView, View


class RoleRequiredMixin(LoginRequiredMixin):
    """
    Restringe o acesso a usuários com os roles especificados.
    Defina `allowed_roles` na view usando User.Role values.
    Superusuários sempre têm acesso.
    """

    allowed_roles: list[str] = []

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if (
            not request.user.is_superuser
            and request.user.role not in self.allowed_roles
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class HomeView(LoginRequiredMixin, TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from decimal import Decimal

        from django.db.models import Sum

        from apps.billing.models import PaymentEntry
        from apps.crm.models import Lead
        from apps.installation.models import WorkOrder
        from apps.sales.models import Contract, Proposal

        today = timezone.localdate()
        week_start = today - timezone.timedelta(days=today.weekday())
        week_end = week_start + timezone.timedelta(days=6)
        month_start = today.replace(day=1)

        # Leads ativos no funil (excluindo fechados)
        ctx["leads_active"] = Lead.objects.filter(
            status__in=[
                Lead.Status.LEAD,
                Lead.Status.QUALIFIED,
                Lead.Status.PROPOSAL_SENT,
            ]
        ).count()

        # Contratos bloqueados pelo gate financeiro (entrada pendente)
        ctx["gate_blocked"] = Contract.objects.filter(
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        ).count()

        # Propostas aguardando aprovação do gerente
        ctx["awaiting_approval"] = Proposal.objects.filter(
            status=Proposal.Status.AWAITING_APPROVAL
        ).count()

        # OS da semana (agendadas + em execução)
        ctx["os_week"] = WorkOrder.objects.filter(
            scheduled_date__range=(week_start, week_end),
            status__in=[WorkOrder.Status.SCHEDULED, WorkOrder.Status.IN_PROGRESS],
        ).count()

        # OS concluídas no mês
        ctx["os_completed_month"] = WorkOrder.objects.filter(
            status=WorkOrder.Status.COMPLETED,
            completed_at__date__gte=month_start,
        ).count()

        # Receita confirmada no mês (entradas pagas)
        receita_qs = PaymentEntry.objects.filter(
            confirmed=True,
            paid_at__date__gte=month_start,
        ).aggregate(total=Sum("amount"))
        ctx["receita_mes"] = receita_qs["total"] or Decimal("0")

        return ctx


class LandingView(View):
    """Landing page pública de captura de leads (sem login)."""

    template_name = "landing/index.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        from apps.crm.forms import LandingCaptureForm

        return render(request, self.template_name, {"form": LandingCaptureForm()})

    def post(self, request: HttpRequest) -> HttpResponse:
        from apps.crm.forms import LandingCaptureForm
        from apps.crm.models import ClientProfile, Lead

        form = LandingCaptureForm(request.POST)
        if form.is_valid():
            zip_code = form.cleaned_data.get("zip_code", "").strip()
            is_qualified = bool(zip_code)

            lead = form.save(commit=False)
            lead.source = Lead.Source.LANDING_PAGE
            lead.status = Lead.Status.QUALIFIED if is_qualified else Lead.Status.LEAD
            energy = lead.monthly_energy_cost
            address_info = (
                f" | Endereço: CEP {zip_code}, {form.cleaned_data.get('address', '')}, "
                f"nº {form.cleaned_data.get('address_number', '') or 'S/N'}, "
                f"{form.cleaned_data.get('neighborhood', '')}"
                if is_qualified
                else ""
            )
            lead.notes = (
                f"Capturado via landing page. "
                f"Gasto mensal: R$ {energy if energy else '(não informado)'}."
                f"{address_info}"
            )
            lead.save()

            # Cria ClientProfile automaticamente quando endereço foi fornecido
            if is_qualified:
                city_raw = lead.city or ""
                # city pode vir como "Gurupi - TO" — extrai só a cidade
                city_name = (
                    city_raw.split(" - ")[0].strip() if " - " in city_raw else city_raw
                )
                ClientProfile.objects.update_or_create(
                    lead=lead,
                    defaults={
                        "legal_name": lead.name,
                        "zip_code": zip_code,
                        "address": form.cleaned_data.get("address", ""),
                        "address_number": form.cleaned_data.get("address_number", ""),
                        "neighborhood": form.cleaned_data.get("neighborhood", ""),
                        "city": city_name,
                        "state": form.cleaned_data.get("state", ""),
                    },
                )

            # Registra transição no log de auditoria (apenas se qualificado)
            if is_qualified:
                from django.contrib.contenttypes.models import ContentType

                from apps.core.models import StatusTransitionLog

                StatusTransitionLog.objects.create(
                    content_type=ContentType.objects.get_for_model(lead),
                    object_id=lead.pk,
                    from_status=Lead.Status.LEAD,
                    to_status=Lead.Status.QUALIFIED,
                    user=None,
                    notes="Qualificado automaticamente via landing page (endereço fornecido).",
                )

            # Retorno HTMX: partial para swap inline
            if request.headers.get("HX-Request"):
                return render(
                    request,
                    "landing/partials/success.html",
                    {"name": lead.name, "is_qualified": is_qualified},
                )
            # Retorno padrão: página completa com flag de sucesso
            return render(
                request,
                self.template_name,
                {
                    "form": LandingCaptureForm(),
                    "success": True,
                    "name": lead.name,
                    "is_qualified": is_qualified,
                },
            )

        if request.headers.get("HX-Request"):
            return render(
                request,
                "landing/partials/form_errors.html",
                {"form": form},
                status=422,
            )
        return render(
            request,
            self.template_name,
            {"form": form},
        )
