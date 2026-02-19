from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import LeadForm, LeadLostForm
from .models import Lead


class LeadListView(LoginRequiredMixin, ListView):
    model = Lead
    template_name = "crm/lead_list.html"
    context_object_name = "leads"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(name__icontains=q) | qs.filter(email__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Lead.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["counts"] = {
            s: Lead.objects.filter(status=s).count() for s, _ in Lead.Status.choices
        }
        return ctx


class LeadDetailView(LoginRequiredMixin, DetailView):
    model = Lead
    template_name = "crm/lead_detail.html"
    context_object_name = "lead"


class LeadCreateView(LoginRequiredMixin, CreateView):
    model = Lead
    form_class = LeadForm
    template_name = "crm/lead_form.html"
    success_url = reverse_lazy("crm:lead-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class LeadUpdateView(LoginRequiredMixin, UpdateView):
    model = Lead
    form_class = LeadForm
    template_name = "crm/lead_form.html"

    def get_success_url(self):
        return reverse_lazy("crm:lead-detail", kwargs={"pk": self.object.pk})


class LeadTransitionView(LoginRequiredMixin, View):
    """Endpoint HTMX para transição de status do lead."""

    def post(self, request, pk, new_status):
        lead = get_object_or_404(Lead, pk=pk)

        # Validar se é um status válido
        valid_statuses = [s for s, _ in Lead.Status.choices]
        if new_status not in valid_statuses:
            return HttpResponse("Status inválido.", status=400)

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
            return TemplateResponse(
                request,
                "crm/partials/_lead_row.html",
                {"lead": lead},
            )
        from django.shortcuts import redirect

        return redirect("crm:lead-detail", pk=pk)
