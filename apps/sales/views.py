import datetime

from django.contrib import messages
from django.db import models
from django.db.models import F
from django.forms import inlineformset_factory
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import (
    BaseProposalItemFormSet,
    ContractCompleteForm,
    ContractCreateForm,
    ContractUpdateForm,
    ProposalForm,
    ProposalItemForm,
    ProposalItemFormSet,
)
from .models import Contract, Proposal, ProposalItem
from .services import proposal_build_sizing, proposal_change_status

# Roles com acesso ao módulo de Vendas
SALES_ROLES = [User.Role.ADMIN, User.Role.MANAGER, User.Role.SALES]
# Apenas Admin/Gerente podem confirmar recebimentos
FINANCE_ROLES = [User.Role.ADMIN, User.Role.MANAGER]


class ContractListView(RoleRequiredMixin, ListView):
    allowed_roles = SALES_ROLES
    model = Contract
    template_name = "sales/contract_list.html"
    context_object_name = "contracts"
    paginate_by = 20

    def get_queryset(self) -> models.QuerySet:
        qs = super().get_queryset().select_related("lead")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                models.Q(code__icontains=q)
                | models.Q(lead__name__icontains=q)
                | models.Q(lead__email__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Contract.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["current_q"] = self.request.GET.get("q", "")
        ctx["gate_blocked_count"] = Contract.objects.filter(
            status=Contract.Status.INVOICED,
            payment_entry_status=Contract.PaymentEntryStatus.PENDING,
        ).count()
        return ctx


class ContractDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = SALES_ROLES
    model = Contract
    template_name = "sales/contract_detail.html"
    context_object_name = "contract"

    def get_queryset(self) -> models.QuerySet:
        return (
            super()
            .get_queryset()
            .select_related("lead", "created_by", "lead__client_profile")
        )

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["contract_complete_form"] = ContractCompleteForm(instance=self.object)
        ctx["transition_logs"] = self.object.get_transition_logs()
        return ctx


class ContractCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = SALES_ROLES
    model = Contract
    form_class = ContractCreateForm
    template_name = "sales/contract_form.html"
    success_url = reverse_lazy("sales:contract-list")

    def get_initial(self) -> dict:
        initial = super().get_initial()
        lead_pk = self.request.GET.get("lead")
        proposal_pk = self.request.GET.get("proposal")
        if lead_pk:
            from apps.crm.models import Lead

            try:
                lead = Lead.objects.get(pk=lead_pk, status=Lead.Status.WON)
                initial["lead"] = lead
            except Lead.DoesNotExist:
                pass
        if proposal_pk:
            try:
                proposal = Proposal.objects.get(pk=proposal_pk)
                initial.setdefault("kwp", proposal.system_kwp)
                initial.setdefault("total_value", proposal.total_value)
                initial.setdefault("entry_value", proposal.entry_value)
                if proposal.notes:
                    initial.setdefault("notes", proposal.notes)
            except Proposal.DoesNotExist:
                pass
        return initial

    def form_valid(self, form: ContractCreateForm) -> HttpResponse:
        form.instance.created_by = self.request.user
        proposal_pk = self.request.GET.get("proposal")
        if proposal_pk:
            try:
                form.instance.proposal = Proposal.objects.get(pk=proposal_pk)
            except Proposal.DoesNotExist:
                pass
        return super().form_valid(form)


class ContractUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = SALES_ROLES
    model = Contract
    form_class = ContractUpdateForm
    template_name = "sales/contract_form.html"

    def get_success_url(self) -> str:
        return str(reverse_lazy("sales:contract-detail", kwargs={"pk": self.object.pk}))


class ContractTransitionView(RoleRequiredMixin, View):
    """Endpoint HTMX para transições de status do contrato com gate de negócio."""

    allowed_roles = SALES_ROLES

    def post(self, request: HttpRequest, pk: int, new_status: str) -> HttpResponse:
        contract = get_object_or_404(Contract, pk=pk)

        valid_statuses = [s for s, _ in Contract.Status.choices]
        if new_status not in valid_statuses:
            return HttpResponse("Status inválido.", status=400)

        try:
            contract.transition_to(new_status, user=request.user)
        except ValueError as e:
            return TemplateResponse(
                request,
                "sales/partials/_gate_error.html",
                {"error": str(e), "contract": contract},
                status=422,
            )

        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "sales/partials/_contract_status.html",
                {
                    "contract": contract,
                    "is_htmx_response": True,
                    "transition_logs": contract.get_transition_logs(),
                },
            )
        return redirect("sales:contract-detail", pk=pk)


# ---------------------------------------------------------------------------
# Proposal views
# ---------------------------------------------------------------------------


class ProposalListView(RoleRequiredMixin, ListView):
    allowed_roles = SALES_ROLES
    model = Proposal
    template_name = "sales/proposal_list.html"
    context_object_name = "proposals"
    paginate_by = 20

    def get_queryset(self) -> models.QuerySet:
        # Expire proposals before listing so users always see up-to-date status
        Proposal.check_and_expire()
        qs = super().get_queryset().select_related("lead")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        lead_pk = self.request.GET.get("lead")
        if lead_pk:
            qs = qs.filter(lead__pk=lead_pk)
        return qs.order_by("-created_at")

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Proposal.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


class ProposalCreateView(RoleRequiredMixin, View):
    allowed_roles = SALES_ROLES
    template_name = "sales/proposal_form.html"

    def _get_lead(self):
        from apps.crm.models import Lead

        lead_pk = self.request.GET.get("lead") or self.kwargs.get("lead_pk")
        if lead_pk:
            return get_object_or_404(Lead, pk=lead_pk)
        return None

    def _build_sizing(self, lead):
        """Delega dimensionamento ao service layer."""
        result = proposal_build_sizing(lead)
        if result is None:
            return None, None
        return result.sizing, {
            "form_initial": result.form_initial,
            "items_initial": result.items_initial,
            "hsp_used": result.hsp_used,
            "hsp_source": result.hsp_source,
        }

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        lead = self._get_lead()
        sizing, suggestion = self._build_sizing(lead)

        form_initial = suggestion["form_initial"] if suggestion else {}
        items_initial = suggestion["items_initial"] if suggestion else []

        form = ProposalForm(lead=lead, initial=form_initial)

        # Monta formset pré-preenchido se houver sugestão
        if items_initial:
            n_extras = len(items_initial)
            SuggestedFormSet = inlineformset_factory(
                Proposal,
                ProposalItem,
                form=ProposalItemForm,
                formset=BaseProposalItemFormSet,
                extra=n_extras,
                can_delete=True,
                min_num=1,
                validate_min=True,
            )
            formset = SuggestedFormSet(initial=items_initial)
        else:
            formset = ProposalItemFormSet()

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "formset": formset,
                "lead": lead,
                "sizing": sizing,
                "suggestion": suggestion,
            },
        )

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        lead = self._get_lead()
        form = ProposalForm(request.POST, lead=lead)
        formset = ProposalItemFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            proposal = form.save(commit=False)
            # Se o lead foi passado via GET, garante que está setado
            if lead and not proposal.lead_id:
                proposal.lead = lead
            proposal.created_by = request.user
            proposal.save()
            formset.instance = proposal
            formset.save()
            proposal.recalc_totals()
            messages.success(request, f"Proposta {proposal.code} criada com sucesso.")
            return redirect("sales:proposal-detail", pk=proposal.pk)
        return TemplateResponse(
            request,
            self.template_name,
            {"form": form, "formset": formset, "lead": lead},
            status=422,
        )


class ProposalDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = SALES_ROLES
    model = Proposal
    template_name = "sales/proposal_detail.html"
    context_object_name = "proposal"

    def get_queryset(self) -> models.QuerySet:
        # Expire proposals so the detail page always shows the correct status
        Proposal.check_and_expire()
        return (
            super()
            .get_queryset()
            .select_related("lead", "created_by")
            .prefetch_related("items")
        )


class ProposalStatusView(RoleRequiredMixin, View):
    """HTMX — Muda status da proposta. Delega lógica ao service layer."""

    allowed_roles = SALES_ROLES

    def post(self, request: HttpRequest, pk: int, new_status: str) -> HttpResponse:
        proposal = get_object_or_404(Proposal, pk=pk)
        result = proposal_change_status(proposal, new_status, user=request.user)

        # Monta contexto de resposta a partir do resultado do serviço
        ctx = {"proposal": result.proposal}
        status_code = 200

        if not result.success:
            ctx["error"] = result.error
            status_code = 422 if result.error != "Transição inválida." else 400
        elif result.warning:
            ctx["warning"] = result.warning

        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "sales/partials/_proposal_status.html",
                ctx,
                status=status_code,
            )

        if not result.success and result.error == "Transição inválida.":
            return HttpResponse("Transição inválida.", status=400)

        return redirect("sales:proposal-detail", pk=pk)


# ---------------------------------------------------------------------------
# Contract complement and document views
# ---------------------------------------------------------------------------


class ContractCompleteView(RoleRequiredMixin, View):
    """HTMX — Preenche os dados técnicos do contrato (distribuidora, endereço de instalação…)."""

    allowed_roles = SALES_ROLES

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        contract = get_object_or_404(Contract, pk=pk)
        form = ContractCompleteForm(request.POST, instance=contract)
        if form.is_valid():
            form.save()
            return TemplateResponse(
                request,
                "sales/partials/_contract_complete_form.html",
                {"contract": contract, "form": form, "saved": True},
            )
        return TemplateResponse(
            request,
            "sales/partials/_contract_complete_form.html",
            {"contract": contract, "form": form},
            status=422,
        )

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        contract = get_object_or_404(Contract, pk=pk)
        form = ContractCompleteForm(instance=contract)
        return TemplateResponse(
            request,
            "sales/partials/_contract_complete_form.html",
            {"contract": contract, "form": form},
        )


class ContractDocumentView(RoleRequiredMixin, DetailView):
    """Renderiza o HTML imprimível do contrato. Sem base.html."""

    allowed_roles = SALES_ROLES

    model = Contract
    template_name = "sales/contract_document.html"
    context_object_name = "contract"

    def get_queryset(self) -> models.QuerySet:
        return (
            super()
            .get_queryset()
            .select_related("lead", "lead__client_profile", "proposal")
            .prefetch_related("proposal__items")
        )


class ProposalUpdateView(RoleRequiredMixin, View):
    """Edição de proposta em rascunho. Reusa proposal_form.html."""

    allowed_roles = SALES_ROLES
    template_name = "sales/proposal_form.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        form = ProposalForm(instance=proposal, lead=proposal.lead)
        formset = ProposalItemFormSet(instance=proposal)
        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "formset": formset,
                "lead": proposal.lead,
                "proposal": proposal,
            },
        )

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        lead = proposal.lead
        form = ProposalForm(request.POST, instance=proposal, lead=lead)
        formset = ProposalItemFormSet(request.POST, instance=proposal)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            proposal.recalc_totals()
            messages.success(request, f"Proposta {proposal.code} atualizada.")
            return redirect("sales:proposal-detail", pk=proposal.pk)
        return TemplateResponse(
            request,
            self.template_name,
            {"form": form, "formset": formset, "lead": lead, "proposal": proposal},
            status=422,
        )


class ProposalItemRowView(RoleRequiredMixin, View):
    """HTMX — retorna uma nova linha vazia de item do formset."""

    allowed_roles = SALES_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        index = int(request.GET.get("items-TOTAL_FORMS", 0))
        item_form = ProposalItemForm(prefix=f"items-{index}")
        return TemplateResponse(
            request,
            "sales/partials/_item_row.html",
            {"item_form": item_form, "index": index, "can_delete": True},
        )


class ProposalItemLookupView(RoleRequiredMixin, View):
    """HTMX — pré-preenche uma linha com dados do produto selecionado no catálogo."""

    allowed_roles = SALES_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        from apps.catalog.models import Product

        index = int(request.GET.get("index", 0))
        product_pk = request.GET.get(f"items-{index}-product")

        item_form = ProposalItemForm(prefix=f"items-{index}")

        if product_pk:
            product = Product.objects.filter(
                pk=product_pk,
                is_active=True,
                stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
            ).first()
            if product:
                item_form = ProposalItemForm(
                    initial={
                        "product": product.pk,
                        "item_type": product.category,
                        "brand": product.brand,
                        "model_name": product.model_name,
                        "unit_power_w": product.power_w,
                        "unit_price": product.get_sale_price(),
                    },
                    prefix=f"items-{index}",
                )

        return TemplateResponse(
            request,
            "sales/partials/_item_row.html",
            {"item_form": item_form, "index": index, "can_delete": True},
        )


class ProposalSuggestItemsView(RoleRequiredMixin, View):
    """
    HTMX — recalcula a sugestão de kit a partir de um lead_pk e retorna as
    linhas do formset já preenchidas com os itens sugeridos.

    Target: #formset-container (innerHTML swap).
    Também retorna o número total de forms via header HX-Trigger para o JS
    atualizar o management form.
    """

    allowed_roles = SALES_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:

        import copy

        from apps.catalog.hsp import hsp_para_cidade
        from apps.catalog.models import SolarConfig
        from apps.catalog.services import SolarSizingService
        from apps.crm.models import Lead

        lead_pk = request.GET.get("lead_pk")
        if not lead_pk:
            return HttpResponse("lead_pk obrigatório.", status=400)

        lead = get_object_or_404(Lead, pk=lead_pk)
        if not lead.monthly_energy_cost:
            return HttpResponse("Lead não possui gasto mensal informado.", status=400)

        config = SolarConfig.load()
        hsp_override = hsp_para_cidade(lead.city)
        config_local = copy.copy(config)
        if hsp_override:
            config_local.hsp = hsp_override

        service = SolarSizingService(config_local)
        sizing = service.sizing_from_cost(lead.monthly_energy_cost)

        items_initial = []
        if sizing.painel:
            items_initial.append(
                {
                    "product": sizing.painel.pk,
                    "item_type": "panel",
                    "brand": sizing.painel.brand,
                    "model_name": sizing.painel.model_name,
                    "quantity": sizing.num_paineis,
                    "unit_power_w": sizing.painel.power_w,
                    "unit_price": sizing.painel.get_sale_price(),
                }
            )
        if sizing.inversor:
            items_initial.append(
                {
                    "product": sizing.inversor.pk,
                    "item_type": "inverter",
                    "brand": sizing.inversor.brand,
                    "model_name": sizing.inversor.model_name,
                    "quantity": 1,
                    "unit_power_w": sizing.inversor.power_w,
                    "unit_price": sizing.inversor.get_sale_price(),
                }
            )

        n_extras = max(len(items_initial), 1)
        SuggestedFormSet = inlineformset_factory(
            Proposal,
            ProposalItem,
            form=ProposalItemForm,
            formset=BaseProposalItemFormSet,
            extra=n_extras,
            can_delete=True,
            min_num=1,
            validate_min=True,
        )
        formset = SuggestedFormSet(initial=items_initial)

        response = TemplateResponse(
            request,
            "sales/partials/_suggest_items.html",
            {"formset": formset, "total_items": n_extras},
        )
        # Dispara evento HTMX para o JS atualizar o TOTAL_FORMS
        response["HX-Trigger"] = f'{{"suggestItemsLoaded": {n_extras}}}'
        return response


class ProposalCalcView(RoleRequiredMixin, View):
    """HTMX — calcula e retorna o painel financeiro em tempo real."""

    allowed_roles = SALES_ROLES

    def get(self, request: HttpRequest) -> HttpResponse:
        from decimal import Decimal, InvalidOperation

        from apps.catalog.models import SolarConfig

        def to_dec(val):
            try:
                v = Decimal(str(val).replace(",", "."))
                return v if v >= 0 else Decimal("0")
            except (InvalidOperation, TypeError, ValueError):
                return Decimal("0")

        config = SolarConfig.load()
        kwp = to_dec(request.GET.get("system_kwp"))
        labor = to_dec(request.GET.get("labor_cost"))
        freight = to_dec(request.GET.get("freight_cost"))
        project = to_dec(request.GET.get("project_cost"))
        discount = to_dec(request.GET.get("discount"))
        service_cost = labor + freight + project
        net_total = to_dec(request.GET.get("net_total"))
        # net_total pode vir calculado pelo template ou omitido

        generation = Decimal("0")
        savings = Decimal("0")
        payback = 0
        rwp = Decimal("0")
        cash_value = Decimal("0")

        if kwp > 0:
            generation = (kwp * config.hsp * 30 * (1 - config.fator_perda)).quantize(
                Decimal("0.01")
            )
            savings = (generation * config.tarifa_kwh).quantize(Decimal("0.01"))

        if net_total > 0 and savings > 0:
            payback = int((net_total + service_cost - discount) / savings)

        system_w = kwp * 1000
        if system_w > 0 and net_total > 0:
            rwp = ((net_total + service_cost - discount) / system_w).quantize(
                Decimal("0.01")
            )

        if net_total > 0:
            cash_value = (
                (net_total + service_cost - discount) * (1 - config.desconto_avista_pct)
            ).quantize(Decimal("0.01"))

        total_parcial = net_total + service_cost - discount

        return TemplateResponse(
            request,
            "sales/partials/_proposal_financials.html",
            {
                "kwp": kwp,
                "generation": generation,
                "savings": savings,
                "payback": payback,
                "rwp": rwp,
                "cash_value": cash_value,
                "net_total": net_total,
                "service_cost": service_cost,
                "discount": discount,
                "total_parcial": total_parcial,
                "margin_ok": rwp <= 0 or rwp >= config.rwp_minimo,
                "rwp_minimo": config.rwp_minimo,
                "desconto_avista_pct": int(config.desconto_avista_pct * 100),
            },
        )


class ContractSignView(View):
    """View PÚBLICA — cliente assina o contrato via link com token UUID."""

    template_name = "sales/sign_contract.html"

    def _get_contract(self, token):
        return get_object_or_404(Contract, signature_token=token)

    def get(self, request: HttpRequest, token: str) -> HttpResponse:
        contract = self._get_contract(token)
        if contract.sign_status == Contract.ContractSignStatus.SIGNED:
            return TemplateResponse(
                request,
                self.template_name,
                {"contract": contract, "already_signed": True},
            )
        return TemplateResponse(
            request,
            self.template_name,
            {"contract": contract, "already_signed": False},
        )

    def post(self, request: HttpRequest, token: str) -> HttpResponse:
        contract = self._get_contract(token)
        if contract.sign_status == Contract.ContractSignStatus.SIGNED:
            return TemplateResponse(
                request,
                self.template_name,
                {"contract": contract, "already_signed": True},
            )
        signed_name = request.POST.get("signed_name", "").strip()
        if not signed_name:
            return TemplateResponse(
                request,
                self.template_name,
                {
                    "contract": contract,
                    "already_signed": False,
                    "error": "Informe seu nome completo.",
                },
                status=422,
            )
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            ip = x_forwarded_for.split(",")[0].strip()
        else:
            ip = request.META.get("REMOTE_ADDR", "")

        contract.sign_status = Contract.ContractSignStatus.SIGNED
        contract.signed_at = datetime.datetime.now(tz=datetime.timezone.utc)
        contract.signed_ip = ip
        contract.signed_name = signed_name
        contract.save(
            update_fields=["sign_status", "signed_at", "signed_ip", "signed_name"]
        )
        return TemplateResponse(
            request,
            self.template_name,
            {"contract": contract, "just_signed": True},
        )
