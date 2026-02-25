from django.db import models
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.views import RoleRequiredMixin
from apps.users.models import User

from .forms import ClientProfileForm, LeadActivityForm, LeadForm, LeadLostForm
from .models import ClientProfile, Lead, LeadActivity

# Roles que têm acesso ao módulo CRM
CRM_ROLES = [User.Role.ADMIN, User.Role.MANAGER, User.Role.SALES]


class LeadListView(RoleRequiredMixin, ListView):
    model = Lead
    template_name = "crm/lead_list.html"
    context_object_name = "leads"
    paginate_by = 20
    allowed_roles = CRM_ROLES

    def get_template_names(self) -> list[str]:
        """Dual-mode: retorna fragmento para HTMX, página completa para navegação normal."""
        if self.request.headers.get("HX-Request"):
            return ["crm/partials/_lead_table.html"]
        return [self.template_name]

    def get_queryset(self) -> models.QuerySet:
        qs = super().get_queryset()
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        source = self.request.GET.get("source")
        if source:
            qs = qs.filter(source=source)
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(name__icontains=q) | qs.filter(email__icontains=q)
        return qs

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Lead.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["current_source"] = self.request.GET.get("source", "")
        ctx["source_choices"] = Lead.Source.choices
        ctx["status_counts"] = [
            (s, label, Lead.objects.filter(status=s).count())
            for s, label in Lead.Status.choices
        ]
        # Parâmetros extras para paginação (preserva filtros ativos)
        parts = []
        if self.request.GET.get("status"):
            parts.append(f"status={self.request.GET['status']}")
        if self.request.GET.get("source"):
            parts.append(f"source={self.request.GET['source']}")
        if self.request.GET.get("q"):
            parts.append(f"q={self.request.GET['q']}")
        ctx["extra_params"] = "&".join(parts)
        return ctx


class LeadDetailView(RoleRequiredMixin, DetailView):
    model = Lead
    template_name = "crm/lead_detail.html"
    context_object_name = "lead"
    allowed_roles = CRM_ROLES

    def get_queryset(self) -> models.QuerySet:
        return super().get_queryset().prefetch_related("activities__created_by")

    def get_context_data(self, **kwargs) -> dict:
        ctx = super().get_context_data(**kwargs)
        ctx["transition_logs"] = self.object.get_transition_logs()
        ctx["activities"] = self.object.activities.select_related(
            "created_by"
        ).order_by("-created_at")
        ctx["activity_form"] = LeadActivityForm()
        # Perfil do cliente — cria objeto vazio se nao existe
        profile, _ = ClientProfile.objects.get_or_create(lead=self.object)
        ctx["client_profile"] = profile
        ctx["profile_form"] = ClientProfileForm(instance=profile)
        return ctx


class LeadCreateView(RoleRequiredMixin, CreateView):
    model = Lead
    form_class = LeadForm
    template_name = "crm/lead_form.html"
    success_url = reverse_lazy("crm:lead-list")
    allowed_roles = CRM_ROLES

    def form_valid(self, form: LeadForm) -> HttpResponse:
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class LeadUpdateView(RoleRequiredMixin, UpdateView):
    model = Lead
    form_class = LeadForm
    template_name = "crm/lead_form.html"
    allowed_roles = CRM_ROLES

    def get_success_url(self) -> str:
        return str(reverse_lazy("crm:lead-detail", kwargs={"pk": self.object.pk}))


class LeadTransitionView(RoleRequiredMixin, View):
    """Endpoint HTMX para transição de status do lead."""

    allowed_roles = CRM_ROLES

    def post(self, request: HttpRequest, pk: int, new_status: str) -> HttpResponse:
        lead = get_object_or_404(Lead, pk=pk)

        # Validar se é um status válido
        valid_statuses = [s for s, _ in Lead.Status.choices]
        if new_status not in valid_statuses:
            return HttpResponse("Status inválido.", status=400)

        # Gate especial: WON com múltiplas propostas → exige seleção
        if new_status == Lead.Status.WON:
            accepted_proposal_pk = request.POST.get("accepted_proposal_pk", "")
            active_proposals = lead.proposals.exclude(  # type: ignore[attr-defined]
                status__in=["rejected", "expired"]
            )
            if active_proposals.count() > 1 and not accepted_proposal_pk:
                # Retorna o picker de proposta
                return TemplateResponse(
                    request,
                    "crm/partials/_proposal_picker.html",
                    {
                        "lead": lead,
                        "proposals": active_proposals.order_by("-created_at"),
                    },
                )
            # Se só há uma proposta ativa, ela é automaticamente a aceita
            if not accepted_proposal_pk and active_proposals.count() == 1:
                accepted_proposal_pk = str(active_proposals.first().pk)  # type: ignore[union-attr]
            # Marca a proposta selecionada como Aceita e rejeita as demais
            if accepted_proposal_pk:
                from apps.sales.models import Proposal

                lead.proposals.exclude(pk=accepted_proposal_pk).update(  # type: ignore[attr-defined]
                    status=Proposal.Status.REJECTED
                )
                lead.proposals.filter(pk=accepted_proposal_pk).update(  # type: ignore[attr-defined]
                    status=Proposal.Status.ACCEPTED
                )

        # Gate de perda: exige motivo
        if new_status == Lead.Status.LOST:
            form = LeadLostForm(request.POST)
            if not form.is_valid():
                return TemplateResponse(
                    request,
                    "crm/partials/_lead_lost_form.html",
                    {"lead": lead, "form": form},
                    status=422,
                )
            lead.lost_reason = form.cleaned_data["reason"]
            lead.save(update_fields=["lost_reason", "updated_at"])

        try:
            lead.transition_to(new_status, user=request.user)
        except ValueError as e:
            return TemplateResponse(
                request,
                "crm/partials/_transition_error.html",
                {"error": str(e)},
                status=422,
            )

        if request.headers.get("HX-Request"):
            # Detecta se chamado da página de detalhe (retorna ações) ou da lista (retorna linha)
            hx_current_url = request.headers.get("HX-Current-URL", "")
            detail_url = reverse("crm:lead-detail", kwargs={"pk": pk})
            if detail_url in hx_current_url:
                # Handoff Won → Contract: instrui HTMX a redirecionar
                if new_status == Lead.Status.WON:
                    contract_url = reverse("sales:contract-create") + f"?lead={pk}"
                    if accepted_proposal_pk:
                        contract_url += f"&proposal={accepted_proposal_pk}"
                    response = HttpResponse(status=204)
                    response["HX-Redirect"] = contract_url
                    return response
                return TemplateResponse(
                    request,
                    "crm/partials/_transition_actions.html",
                    {"lead": lead, "is_htmx_response": True},
                )
            return TemplateResponse(
                request,
                "crm/partials/_lead_row.html",
                {"lead": lead},
            )

        # Non-HTMX fallback
        if new_status == Lead.Status.WON:
            url = reverse("sales:contract-create") + f"?lead={pk}"
            if accepted_proposal_pk:
                url += f"&proposal={accepted_proposal_pk}"
            return redirect(url)
        return redirect("crm:lead-detail", pk=pk)


class LeadProposalPickerView(RoleRequiredMixin, View):
    """HTMX — retorna formulário de seleção de proposta aceita (múltiplas propostas)."""

    allowed_roles = CRM_ROLES

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        lead = get_object_or_404(Lead, pk=pk)
        proposals = lead.proposals.exclude(  # type: ignore[attr-defined]
            status__in=["rejected", "expired"]
        ).order_by("-created_at")
        return TemplateResponse(
            request,
            "crm/partials/_proposal_picker.html",
            {"lead": lead, "proposals": proposals},
        )


class LeadActivityCreateView(RoleRequiredMixin, View):
    """Endpoint HTMX para registrar nova atividade num lead."""

    allowed_roles = CRM_ROLES

    def post(self, request: HttpRequest, lead_pk: int) -> HttpResponse:
        lead = get_object_or_404(Lead, pk=lead_pk)
        form = LeadActivityForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.lead = lead
            activity.created_by = request.user
            activity.save()
            if request.headers.get("HX-Request"):
                activities = lead.activities.select_related("created_by").order_by(
                    "-created_at"
                )
                return TemplateResponse(
                    request,
                    "crm/partials/_activity_list.html",
                    {
                        "lead": lead,
                        "activities": activities,
                        "activity_form": LeadActivityForm(),
                    },
                )
        # Form inválido
        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "crm/partials/_activity_form.html",
                {"lead": lead, "activity_form": form},
                status=422,
            )
        return redirect("crm:lead-detail", pk=lead_pk)


class LeadActivityDeleteView(RoleRequiredMixin, View):
    """Endpoint HTMX para remover uma atividade."""

    allowed_roles = [User.Role.ADMIN, User.Role.MANAGER]

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        activity = get_object_or_404(LeadActivity, pk=pk)
        lead = activity.lead
        activity.delete()
        if request.headers.get("HX-Request"):
            activities = lead.activities.select_related("created_by").order_by(
                "-created_at"
            )
            return TemplateResponse(
                request,
                "crm/partials/_activity_list.html",
                {
                    "lead": lead,
                    "activities": activities,
                    "activity_form": LeadActivityForm(),
                },
            )
        return redirect("crm:lead-detail", pk=lead.pk)


class ClientProfileUpdateView(RoleRequiredMixin, View):
    """Endpoint HTMX para salvar/atualizar o perfil do cliente inline."""

    allowed_roles = CRM_ROLES

    def post(self, request: HttpRequest, lead_pk: int) -> HttpResponse:
        lead = get_object_or_404(Lead, pk=lead_pk)
        profile, _ = ClientProfile.objects.get_or_create(lead=lead)
        form = ClientProfileForm(request.POST, instance=profile)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = obj.created_by or request.user
            obj.save()
            if request.headers.get("HX-Request"):
                return TemplateResponse(
                    request,
                    "crm/partials/_client_profile.html",
                    {
                        "lead": lead,
                        "client_profile": obj,
                        "profile_form": ClientProfileForm(instance=obj),
                        "saved": True,
                    },
                )
        if request.headers.get("HX-Request"):
            return TemplateResponse(
                request,
                "crm/partials/_client_profile.html",
                {"lead": lead, "client_profile": profile, "profile_form": form},
                status=422,
            )
        return redirect("crm:lead-detail", pk=lead_pk)
