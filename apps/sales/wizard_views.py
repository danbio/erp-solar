"""
Views do wizard multi-step de propostas.

Cada step é uma View com GET (renderiza) e POST (valida, salva, redireciona).
A Proposal é criada em status=draft no Step 1 e atualizada progressivamente.
"""

import datetime
import json
import math
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.views import View

from apps.catalog.hsp import hsp_para_cidade
from apps.catalog.models import Inverter, Product, SolarConfig, SolarPanel
from apps.catalog.services import SolarSizingService
from apps.core.views import RoleRequiredMixin
from apps.crm.models import Lead
from apps.users.models import User

from .models import Proposal, ProposalItem
from .wizard_forms import (
    WizardStep1Form,
    WizardStep2Form,
    WizardStep3Form,
    WizardStep4Form,
    WizardStep5Form,
    WizardStep6Form,
)

SALES_ROLES: list[str] = [User.Role.ADMIN, User.Role.MANAGER, User.Role.SALES]


# ---------------------------------------------------------------------------
# Step 1 — Dados do Cliente / Configurações
# ---------------------------------------------------------------------------


class ProposalWizardStep1View(RoleRequiredMixin, View):
    """Cria ou edita a proposta: dados do cliente e título do projeto."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step1.html"

    def _get_lead(self):
        lead_pk = self.request.GET.get("lead")
        if lead_pk:
            return get_object_or_404(Lead, pk=lead_pk)
        return None

    def _get_proposal_for_edit(self):
        edit_pk = self.request.GET.get("edit") or self.request.POST.get("edit_pk")
        if edit_pk:
            return get_object_or_404(Proposal, pk=edit_pk, status=Proposal.Status.DRAFT)
        return None

    def get(self, request):
        proposal = self._get_proposal_for_edit()
        lead = proposal.lead if proposal else self._get_lead()

        if proposal:
            assert lead is not None  # proposal.lead é FK não-nulo
            form = WizardStep1Form(instance=proposal, lead=lead)
            # Populate client fields from current lead data
            form.fields["client_name"].initial = lead.name
            form.fields["client_email"].initial = lead.email
            form.fields["client_phone"].initial = lead.phone
        else:
            form = WizardStep1Form(lead=lead)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "lead": lead,
                "proposal": proposal,
                "current_step": 1,
            },
        )

    def post(self, request):
        proposal = self._get_proposal_for_edit()
        lead_pk = request.POST.get("lead")
        lead = None
        if lead_pk:
            lead = get_object_or_404(Lead, pk=lead_pk)

        # Se não há lead, cria um automaticamente a partir dos dados
        if not lead:
            client_name = request.POST.get("client_name", "").strip()
            if not client_name:
                form = WizardStep1Form(request.POST, instance=proposal)
                return TemplateResponse(
                    request,
                    self.template_name,
                    {
                        "form": form,
                        "lead": None,
                        "proposal": proposal,
                        "current_step": 1,
                    },
                    status=422,
                )

            lead = Lead.objects.create(
                name=client_name,
                email=request.POST.get("client_email", ""),
                phone=request.POST.get("client_phone", ""),
                city=request.POST.get("client_city", ""),
                status=Lead.Status.LEAD,
                created_by=request.user,
            )

        # Inject lead no POST data para o form aceitar
        post_data = request.POST.copy()
        post_data["lead"] = str(lead.pk)

        form = WizardStep1Form(post_data, instance=proposal, lead=lead)
        if form.is_valid():
            prop = form.save(commit=False)
            if not prop.pk:
                prop.created_by = request.user
            prop.current_step = max(prop.current_step, 1)
            prop.save()

            # Atualiza dados do lead/client profile
            lead.name = form.cleaned_data["client_name"]
            lead.email = form.cleaned_data.get("client_email", "")
            lead.phone = form.cleaned_data.get("client_phone", "")
            city = form.cleaned_data.get("client_city", "")
            state = form.cleaned_data.get("client_state", "")
            lead.city = f"{city} - {state}" if state else city
            lead.save(update_fields=["name", "email", "phone", "city", "updated_at"])

            return redirect("sales:proposal-wizard-step2", pk=prop.pk)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "lead": lead,
                "proposal": proposal,
                "current_step": 1,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# Step 2 — Dimensionamento
# ---------------------------------------------------------------------------


class ProposalWizardStep2View(RoleRequiredMixin, View):
    """Configurações técnicas + cálculo de potência."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step2.html"

    def get(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        config = SolarConfig.load()

        # HSP automático pela cidade do lead
        hsp_auto = hsp_para_cidade(proposal.lead.city)
        if not proposal.hsp_used:
            proposal.hsp_used = hsp_auto or config.hsp
        if not proposal.tariff_kwh_used:
            proposal.tariff_kwh_used = config.tarifa_kwh

        form = WizardStep2Form(instance=proposal)

        # Dados de consumo para pré-popular os campos (JSON para evitar locale)
        monthly_kwh = {}
        if proposal.monthly_consumption:
            for i, entry in enumerate(proposal.monthly_consumption):
                monthly_kwh[i] = entry.get("kwh", "")
        monthly_kwh_json = json.dumps(monthly_kwh)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "current_step": 2,
                "config": config,
                "hsp_auto": hsp_auto,
                "monthly_kwh": monthly_kwh,
                "monthly_kwh_json": monthly_kwh_json,
            },
        )

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        config = SolarConfig.load()

        form = WizardStep2Form(request.POST, instance=proposal)
        if form.is_valid():
            prop = form.save(commit=False)

            # Processar consumo mensal se houver
            monthly_data = []
            for i in range(12):
                month_key = f"month_{i}"
                kwh_key = f"kwh_{i}"
                month_val = request.POST.get(month_key, "").strip()
                kwh_val = request.POST.get(kwh_key, "").strip()
                if month_val and kwh_val:
                    try:
                        monthly_data.append(
                            {
                                "month": month_val,
                                "kwh": float(Decimal(kwh_val.replace(",", "."))),
                            }
                        )
                    except (InvalidOperation, ValueError):
                        pass

            if monthly_data:
                prop.monthly_consumption = monthly_data
                avg = sum(d["kwh"] for d in monthly_data) / len(monthly_data)
                prop.avg_consumption_kwh = Decimal(str(avg)).quantize(Decimal("0.01"))
                prop.sizing_method = Proposal.SizingMethod.BY_CONSUMPTION

                # Calcula system_kwp a partir do consumo médio
                hsp = float(prop.hsp_used or config.hsp)
                loss = float(prop.loss_factor or Decimal("0.15"))
                if hsp > 0:
                    kwp = avg / (hsp * 30 * (1 - loss))
                    prop.system_kwp = Decimal(str(kwp)).quantize(Decimal("0.01"))

            elif prop.system_kwp and prop.system_kwp > 0:
                prop.sizing_method = Proposal.SizingMethod.BY_KWP

            # Calcula geração estimada
            if prop.system_kwp and prop.system_kwp > 0 and prop.hsp_used:
                loss = prop.loss_factor or Decimal("0.15")
                prop.estimated_generation_kwh = (
                    prop.system_kwp * prop.hsp_used * 30 * (1 - loss)
                ).quantize(Decimal("0.01"))
                tariff = prop.tariff_kwh_used or config.tarifa_kwh
                prop.monthly_savings = (
                    prop.estimated_generation_kwh * tariff
                ).quantize(Decimal("0.01"))

            prop.current_step = max(prop.current_step, 2)
            prop.save()

            return redirect("sales:proposal-wizard-step3", pk=prop.pk)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "current_step": 2,
                "config": config,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# Step 3 — Seleção de Módulos
# ---------------------------------------------------------------------------


class ProposalWizardStep3View(RoleRequiredMixin, View):
    """Seleção de módulo solar, quantidade, layout e tipo de telhado."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step3.html"

    def get(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        panels = SolarPanel.objects.filter(
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        ).order_by("-power_w")

        # Se já tem painel selecionado, recupera
        current_panel_item = proposal.items.filter(  # type: ignore[attr-defined]
            item_type=ProposalItem.ItemType.PANEL
        ).first()

        # Cálculo sugerido de quantidade
        suggested_qty = {}
        for panel in panels:
            if panel.power_w and proposal.system_kwp:
                qty = math.ceil(float(proposal.system_kwp * 1000) / panel.power_w)
                suggested_qty[panel.pk] = max(qty, 1)

        form = WizardStep3Form(instance=proposal)
        if current_panel_item:
            form.fields["selected_panel"].initial = current_panel_item.product_id
            form.fields["panel_quantity"].initial = current_panel_item.quantity

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "panels": panels,
                "suggested_qty": suggested_qty,
                "current_panel_item": current_panel_item,
                "current_step": 3,
            },
        )

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        panels = SolarPanel.objects.filter(
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        ).order_by("-power_w")

        form = WizardStep3Form(request.POST, instance=proposal)
        if form.is_valid():
            proposal = form.save(commit=False)
            proposal.current_step = max(proposal.current_step, 3)
            proposal.save()

            panel = form.cleaned_data["selected_panel"]
            qty = form.cleaned_data["panel_quantity"]

            # Cria ou atualiza ProposalItem para o painel
            item, _ = ProposalItem.objects.update_or_create(
                proposal=proposal,
                item_type=ProposalItem.ItemType.PANEL,
                defaults={
                    "product": panel,
                    "brand": panel.brand,
                    "model_name": panel.model_name,
                    "quantity": qty,
                    "unit_power_w": panel.power_w,
                    "unit_price": panel.get_sale_price(),
                },
            )

            # Atualiza kWp real
            real_kwp = Decimal(str(qty * panel.power_w / 1000))
            proposal.system_kwp = real_kwp

            # Recalcula geração com kWp real
            if proposal.hsp_used:
                loss = proposal.loss_factor or Decimal("0.15")
                proposal.estimated_generation_kwh = (
                    real_kwp * proposal.hsp_used * 30 * (1 - loss)
                ).quantize(Decimal("0.01"))
                config = SolarConfig.load()
                tariff = proposal.tariff_kwh_used or config.tarifa_kwh
                proposal.monthly_savings = (
                    proposal.estimated_generation_kwh * tariff
                ).quantize(Decimal("0.01"))

            proposal.save()

            return redirect("sales:proposal-wizard-step4", pk=proposal.pk)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "panels": panels,
                "suggested_qty": {},
                "current_step": 3,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# Step 4 — Seleção de Inversores
# ---------------------------------------------------------------------------


class ProposalWizardStep4View(RoleRequiredMixin, View):
    """Seleção de inversores compatíveis com o sistema dimensionado."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step4.html"

    def _get_inverters(self, proposal):
        return Inverter.objects.filter(
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        ).order_by("power_w")

    def _get_recommended(self, inverters, proposal):
        """Retorna o inversor recomendado (menor potência >= kWp sistema)."""
        config = SolarConfig.load()
        system_w = float(proposal.system_kwp * 1000) if proposal.system_kwp else 0
        for inv in inverters:
            if inv.power_w and inv.power_w >= system_w / float(
                config.oversizing_inversor
            ):
                return inv
        return None

    def get(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        inverters = self._get_inverters(proposal)
        recommended = self._get_recommended(inverters, proposal)

        # Inversores já selecionados
        current_items = {}
        for item in proposal.items.filter(item_type=ProposalItem.ItemType.INVERTER):  # type: ignore[attr-defined]
            if item.product_id:
                current_items[item.product_id] = item.quantity

        return TemplateResponse(
            request,
            self.template_name,
            {
                "proposal": proposal,
                "inverters": inverters,
                "recommended": recommended,
                "current_items": current_items,
                "current_step": 4,
            },
        )

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)

        form = WizardStep4Form(request.POST)
        if form.is_valid():
            inverter_selections = form.cleaned_data["inverter_data"]

            # Remove inversores antigos
            proposal.items.filter(item_type=ProposalItem.ItemType.INVERTER).delete()  # type: ignore[attr-defined]

            # Cria novos
            for sel in inverter_selections:
                inv_id = int(sel["id"])
                qty = int(sel["qty"])
                if qty < 1:
                    continue
                inverter = Inverter.objects.filter(
                    pk=inv_id,
                    is_active=True,
                    stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
                ).first()
                if not inverter:
                    continue
                ProposalItem.objects.create(
                    proposal=proposal,
                    product=inverter,
                    item_type=ProposalItem.ItemType.INVERTER,
                    brand=inverter.brand,
                    model_name=inverter.model_name,
                    quantity=qty,
                    unit_power_w=inverter.power_w,
                    unit_price=inverter.get_sale_price(),
                )

            proposal.current_step = max(proposal.current_step, 4)
            proposal.save()
            return redirect("sales:proposal-wizard-step5", pk=proposal.pk)

        # Se falhou validação
        inverters = self._get_inverters(proposal)
        recommended = self._get_recommended(inverters, proposal)
        return TemplateResponse(
            request,
            self.template_name,
            {
                "proposal": proposal,
                "inverters": inverters,
                "recommended": recommended,
                "current_items": {},
                "current_step": 4,
                "form_errors": form.errors,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# Step 5 — Solução Completa (BOM)
# ---------------------------------------------------------------------------


class ProposalWizardStep5View(RoleRequiredMixin, View):
    """Visualização e edição da lista completa de materiais."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step5.html"

    def get(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        items = (
            proposal.items.all().select_related("product").order_by("item_type", "pk")  # type: ignore[attr-defined]
        )

        # Se não tem itens além de painel/inversor, sugere BOM
        non_pi_items = items.exclude(
            item_type__in=[ProposalItem.ItemType.PANEL, ProposalItem.ItemType.INVERTER]
        )
        if not non_pi_items.exists():
            self._auto_suggest_bom(proposal)
            items = (
                proposal.items.all()  # type: ignore[attr-defined]
                .select_related("product")
                .order_by("item_type", "pk")
            )

        # Agrupar por tipo
        items_by_type = {}
        for item in items:
            type_label = item.get_item_type_display()
            if type_label not in items_by_type:
                items_by_type[type_label] = []
            items_by_type[type_label].append(item)

        return TemplateResponse(
            request,
            self.template_name,
            {
                "proposal": proposal,
                "items": items,
                "items_by_type": items_by_type,
                "current_step": 5,
            },
        )

    def _auto_suggest_bom(self, proposal):
        """Sugere itens de BOM com base no dimensionamento."""
        panel_item = proposal.items.filter(  # type: ignore[attr-defined]
            item_type=ProposalItem.ItemType.PANEL
        ).first()
        if not panel_item:
            return

        n_modulos = panel_item.quantity

        # Estruturas de fixação
        products_structure = Product.objects.filter(
            category=Product.Category.STRUCTURE,
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        )
        for prod in products_structure:
            # Lógica simplificada de sugestão
            qty = max(1, n_modulos // 2)
            ProposalItem.objects.get_or_create(
                proposal=proposal,
                product=prod,
                item_type=ProposalItem.ItemType.STRUCTURE,
                defaults={
                    "brand": prod.brand,
                    "model_name": prod.model_name,
                    "quantity": qty,
                    "unit_price": prod.get_sale_price(),
                },
            )

        # String Box / Proteções
        products_sb = Product.objects.filter(
            category=Product.Category.STRING_BOX,
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        )
        for prod in products_sb:
            ProposalItem.objects.get_or_create(
                proposal=proposal,
                product=prod,
                item_type=ProposalItem.ItemType.STRING_BOX,
                defaults={
                    "brand": prod.brand,
                    "model_name": prod.model_name,
                    "quantity": 1,
                    "unit_price": prod.get_sale_price(),
                },
            )

        # Cabeamento
        products_wiring = Product.objects.filter(
            category=Product.Category.WIRING,
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        )
        for prod in products_wiring:
            ProposalItem.objects.get_or_create(
                proposal=proposal,
                product=prod,
                item_type=ProposalItem.ItemType.WIRING,
                defaults={
                    "brand": prod.brand,
                    "model_name": prod.model_name,
                    "quantity": 1,
                    "unit_price": prod.get_sale_price(),
                },
            )

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)

        form = WizardStep5Form(request.POST)
        if form.is_valid():
            bom_data = form.cleaned_data["bom_data"]

            # Atualiza quantidades dos itens existentes
            for entry in bom_data:
                item_id = int(entry.get("item_id", 0))
                qty = int(entry.get("qty", 0))
                if item_id:
                    try:
                        item = ProposalItem.objects.get(pk=item_id, proposal=proposal)
                        if qty <= 0:
                            item.delete()
                        else:
                            item.quantity = qty
                            item.save(update_fields=["quantity", "updated_at"])
                    except ProposalItem.DoesNotExist:
                        pass

            proposal.current_step = max(proposal.current_step, 5)
            proposal.save()
            return redirect("sales:proposal-wizard-step6", pk=proposal.pk)

        items = (
            proposal.items.all().select_related("product").order_by("item_type", "pk")  # type: ignore[attr-defined]
        )
        items_by_type = {}
        for item in items:
            type_label = item.get_item_type_display()
            if type_label not in items_by_type:
                items_by_type[type_label] = []
            items_by_type[type_label].append(item)
        return TemplateResponse(
            request,
            self.template_name,
            {
                "proposal": proposal,
                "items": items,
                "items_by_type": items_by_type,
                "current_step": 5,
                "form_errors": form.errors,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# Step 6 — Valor Total e Finalização
# ---------------------------------------------------------------------------


class ProposalWizardStep6View(RoleRequiredMixin, View):
    """Composição de preço, simulação e finalização."""

    allowed_roles = SALES_ROLES
    template_name = "sales/wizard/step6.html"

    def get(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        config = SolarConfig.load()

        # Pré-preenche serviços se vazios
        if not proposal.labor_cost and proposal.system_kwp:
            proposal.labor_cost = (
                config.mao_de_obra_por_kwp * proposal.system_kwp
            ).quantize(Decimal("0.01"))
            proposal.freight_cost = config.frete_fixo
            proposal.project_cost = config.projeto_eletrico
            if not proposal.valid_until:
                proposal.valid_until = datetime.date.today() + datetime.timedelta(
                    days=config.validade_dias
                )
            proposal.save()

        form = WizardStep6Form(instance=proposal)

        # Calcular totais para preview
        proposal.recalc_totals()
        proposal.refresh_from_db()

        # Simulação de pagamento
        service = SolarSizingService(config)
        payment = None
        if proposal.total_value > 0 and proposal.monthly_savings > 0:
            payment = service.simulate_payment(
                proposal.total_value, proposal.monthly_savings
            )

        items = proposal.items.all().select_related("product").order_by("item_type")  # type: ignore[attr-defined]

        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "config": config,
                "payment": payment,
                "items": items,
                "current_step": 6,
            },
        )

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, status=Proposal.Status.DRAFT)
        config = SolarConfig.load()

        form = WizardStep6Form(request.POST, instance=proposal)
        if form.is_valid():
            prop = form.save(commit=False)
            prop.current_step = max(prop.current_step, 6)

            # Validade automática
            if not prop.valid_until:
                prop.valid_until = datetime.date.today() + datetime.timedelta(
                    days=config.validade_dias
                )

            prop.save()
            prop.recalc_totals()

            messages.success(
                request,
                f"Proposta {prop.code} finalizada com sucesso! "
                f"Valor total: R$ {prop.total_value:,.2f}",
            )
            return redirect("sales:proposal-detail", pk=prop.pk)

        # Falhou validação
        proposal.recalc_totals()
        proposal.refresh_from_db()
        items = proposal.items.all().select_related("product").order_by("item_type")  # type: ignore[attr-defined]
        return TemplateResponse(
            request,
            self.template_name,
            {
                "form": form,
                "proposal": proposal,
                "config": config,
                "items": items,
                "current_step": 6,
            },
            status=422,
        )


# ---------------------------------------------------------------------------
# HTMX endpoints auxiliares do wizard
# ---------------------------------------------------------------------------


class WizardCalcPotenciaView(RoleRequiredMixin, View):
    """HTMX — Calcula kWp a partir do consumo mensal informado."""

    allowed_roles = SALES_ROLES

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk)
        config = SolarConfig.load()

        # Lê HSP
        hsp = Decimal(str(request.POST.get("hsp_used", "0")).replace(",", ".") or "0")
        if hsp <= 0:
            hsp = proposal.hsp_used or config.hsp

        loss = Decimal(
            str(request.POST.get("loss_factor", "0.15")).replace(",", ".") or "0.15"
        )

        # Lê consumos mensais
        total_kwh = Decimal("0")
        count = 0
        for i in range(12):
            kwh_val = request.POST.get(f"kwh_{i}", "").strip()
            if kwh_val:
                try:
                    total_kwh += Decimal(kwh_val.replace(",", "."))
                    count += 1
                except (InvalidOperation, ValueError):
                    pass

        if count == 0:
            return HttpResponse(
                '<p class="text-danger text-sm">Informe pelo menos 1 mês de consumo.</p>'
            )

        avg_kwh = (total_kwh / count).quantize(Decimal("0.01"))
        divisor = hsp * 30 * (1 - loss)
        kwp = (
            (avg_kwh / divisor).quantize(Decimal("0.01"))
            if divisor > 0
            else Decimal("0")
        )

        generation = (kwp * hsp * 30 * (1 - loss)).quantize(Decimal("0.01"))

        return TemplateResponse(
            request,
            "sales/wizard/partials/_calc_result.html",
            {
                "kwp": kwp,
                "avg_kwh": avg_kwh,
                "generation": generation,
                "hsp": hsp,
                "count": count,
            },
        )
