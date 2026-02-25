"""
Forms específicos para cada step do wizard de propostas.
"""

from django import forms

from .models import Proposal

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)

SELECT_CSS = INPUT_CSS


class WizardStep1Form(forms.ModelForm):
    """Step 1 — Dados do Cliente / Projeto."""

    # Campos do Lead expostos como campos de form (não salvos no Proposal)
    client_name = forms.CharField(
        max_length=200,
        label="Nome do cliente",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )
    client_email = forms.EmailField(
        required=False,
        label="Email",
        widget=forms.EmailInput(attrs={"class": INPUT_CSS}),
    )
    client_phone = forms.CharField(
        max_length=20,
        required=False,
        label="Telefone",
        widget=forms.TextInput(
            attrs={"class": INPUT_CSS, "placeholder": "(63) 99999-0000"}
        ),
    )
    client_cpf_cnpj = forms.CharField(
        max_length=18,
        required=False,
        label="CPF / CNPJ",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )
    client_cep = forms.CharField(
        max_length=9,
        required=False,
        label="CEP",
        widget=forms.TextInput(
            attrs={
                "class": INPUT_CSS,
                "placeholder": "77000-000",
                "hx-get": "",  # preenchido no template
                "hx-trigger": "blur changed delay:300ms",
                "hx-target": "#address-fields",
            }
        ),
    )
    client_state = forms.CharField(
        max_length=2,
        required=False,
        label="UF",
        widget=forms.TextInput(attrs={"class": INPUT_CSS, "maxlength": "2"}),
    )
    client_city = forms.CharField(
        max_length=100,
        label="Cidade",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )
    client_street = forms.CharField(
        max_length=200,
        required=False,
        label="Rua",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )
    client_number = forms.CharField(
        max_length=20,
        required=False,
        label="Número",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )
    client_neighborhood = forms.CharField(
        max_length=100,
        required=False,
        label="Bairro",
        widget=forms.TextInput(attrs={"class": INPUT_CSS}),
    )

    class Meta:
        model = Proposal
        fields = ["lead", "title"]
        widgets = {
            "lead": forms.HiddenInput(),
            "title": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Ex: Sistema 5kWp — João Silva",
                }
            ),
        }

    def __init__(self, *args, lead=None, **kwargs):
        super().__init__(*args, **kwargs)
        if lead:
            self.fields["lead"].initial = lead.pk
            self.fields["client_name"].initial = lead.name
            self.fields["client_email"].initial = lead.email
            self.fields["client_phone"].initial = lead.phone
            self.fields["title"].initial = f"Sistema Solar — {lead.name}"
            # City parsing: "Gurupi - TO"
            if lead.city:
                parts = lead.city.split(" - ")
                self.fields["client_city"].initial = parts[0].strip()
                if len(parts) > 1:
                    self.fields["client_state"].initial = parts[1].strip()
            # ClientProfile fields
            if hasattr(lead, "client_profile"):
                cp = lead.client_profile
                self.fields["client_cpf_cnpj"].initial = cp.cpf_cnpj
                self.fields["client_cep"].initial = cp.zip_code
                self.fields["client_state"].initial = (
                    cp.state or self.fields["client_state"].initial
                )
                self.fields["client_city"].initial = (
                    cp.city or self.fields["client_city"].initial
                )
                self.fields["client_street"].initial = cp.address
                self.fields["client_number"].initial = cp.address_number
                self.fields["client_neighborhood"].initial = cp.neighborhood

    def clean_client_name(self):
        val = self.cleaned_data["client_name"]
        if len(val.strip()) < 3:
            raise forms.ValidationError("Nome do cliente é obrigatório.")
        return val.strip()

    def clean_client_city(self):
        val = self.cleaned_data["client_city"]
        if not val or len(val.strip()) < 2:
            raise forms.ValidationError("Cidade é obrigatória.")
        return val.strip()


class WizardStep2Form(forms.ModelForm):
    """Step 2 — Configurações do Gerador / Dimensionamento."""

    class Meta:
        model = Proposal
        fields = [
            "grid_voltage",
            "phase_type",
            "utility_company",
            "loss_factor",
            "inverter_type",
            "project_type",
            "tariff_kwh_used",
            "simultaneity_pct",
            "sizing_method",
            "system_kwp",
            "hsp_used",
        ]
        widgets = {
            "grid_voltage": forms.Select(attrs={"class": SELECT_CSS}),
            "phase_type": forms.Select(attrs={"class": SELECT_CSS}),
            "utility_company": forms.TextInput(attrs={"class": INPUT_CSS}),
            "loss_factor": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "min": "0",
                    "max": "1",
                    "placeholder": "0.15 (15%)",
                }
            ),
            "inverter_type": forms.Select(attrs={"class": SELECT_CSS}),
            "project_type": forms.Select(attrs={"class": SELECT_CSS}),
            "tariff_kwh_used": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.0001", "placeholder": "R$/kWh"}
            ),
            "simultaneity_pct": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "min": "0",
                    "max": "1",
                    "placeholder": "0.30 (30%)",
                }
            ),
            "sizing_method": forms.RadioSelect(
                choices=Proposal.SizingMethod.choices,
                attrs={"class": "sr-only peer"},
            ),
            "system_kwp": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "min": "0",
                    "placeholder": "kWp",
                }
            ),
            "hsp_used": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "min": "0",
                    "placeholder": "horas/dia",
                }
            ),
        }

    def clean_system_kwp(self):
        val = self.cleaned_data.get("system_kwp")
        method = self.cleaned_data.get("sizing_method")
        # Se dimensionando por consumo, system_kwp será calculado no POST
        if method == Proposal.SizingMethod.BY_CONSUMPTION:
            return val
        if not val or val <= 0:
            raise forms.ValidationError("Potência do sistema deve ser maior que zero.")
        return val


class WizardStep3Form(forms.ModelForm):
    """Step 3 — Seleção de Módulo + Layout."""

    selected_panel = forms.IntegerField(
        widget=forms.HiddenInput(),
        label="Módulo selecionado",
    )
    panel_quantity = forms.IntegerField(
        min_value=1,
        label="Quantidade de módulos",
        widget=forms.NumberInput(attrs={"class": INPUT_CSS, "min": "1"}),
    )

    class Meta:
        model = Proposal
        fields = ["panel_layout", "panel_rows", "roof_type"]
        widgets = {
            "panel_layout": forms.Select(attrs={"class": SELECT_CSS}),
            "panel_rows": forms.NumberInput(attrs={"class": INPUT_CSS, "min": "1"}),
            "roof_type": forms.Select(attrs={"class": SELECT_CSS}),
        }

    def clean_selected_panel(self):
        from django.db.models import F

        from apps.catalog.models import SolarPanel

        pk = self.cleaned_data["selected_panel"]
        panel = SolarPanel.objects.filter(
            pk=pk,
            is_active=True,
            stock__quantity_on_hand__gt=F("stock__quantity_reserved"),
        ).first()
        if not panel:
            raise forms.ValidationError(
                "Este módulo não está disponível em estoque. Selecione outro."
            )
        return panel


class WizardStep4Form(forms.Form):
    """Step 4 — Seleção de Inversores (dinâmico — processado na view)."""

    inverter_data = forms.CharField(
        widget=forms.HiddenInput(),
        required=True,
        help_text="JSON com inversores selecionados: [{id: X, qty: Y}, ...]",
    )

    def clean_inverter_data(self):
        import json

        raw = self.cleaned_data["inverter_data"]
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            raise forms.ValidationError("Dados de inversores inválidos.")
        if not isinstance(data, list) or not data:
            raise forms.ValidationError("Selecione pelo menos um inversor.")
        for item in data:
            if not isinstance(item, dict) or "id" not in item or "qty" not in item:
                raise forms.ValidationError("Formato inválido.")
            if int(item["qty"]) < 1:
                continue
        # Filtra apenas com qty > 0
        return [i for i in data if int(i.get("qty", 0)) > 0]


class WizardStep5Form(forms.Form):
    """Step 5 — BOM / Solução completa (dinâmico — processado na view)."""

    bom_data = forms.CharField(
        widget=forms.HiddenInput(),
        required=True,
        help_text="JSON com todos os itens: [{id: X, qty: Y, type: Z, price: W}, ...]",
    )

    def clean_bom_data(self):
        import json

        raw = self.cleaned_data["bom_data"]
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            raise forms.ValidationError("Dados do BOM inválidos.")
        if not isinstance(data, list):
            raise forms.ValidationError("Formato inválido.")
        return data


class WizardStep6Form(forms.ModelForm):
    """Step 6 — Valor Total e Finalização."""

    class Meta:
        model = Proposal
        fields = [
            "proposal_type",
            "labor_cost",
            "freight_cost",
            "project_cost",
            "discount",
            "entry_value",
            "annual_maintenance_cost",
            "payment_terms",
            "installation_days",
            "warranty_years",
            "notes",
        ]
        widgets = {
            "proposal_type": forms.Select(attrs={"class": SELECT_CSS}),
            "labor_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS + " calc-trigger",
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "freight_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS + " calc-trigger",
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "project_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS + " calc-trigger",
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "discount": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS + " calc-trigger",
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "entry_value": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "annual_maintenance_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "R$ 0,00",
                }
            ),
            "payment_terms": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Ex: Entrada + 12x financiamento",
                }
            ),
            "installation_days": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "min": "1",
                }
            ),
            "warranty_years": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "min": "1",
                }
            ),
            "notes": forms.Textarea(attrs={"class": INPUT_CSS, "rows": 3}),
        }
