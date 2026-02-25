import re

from django import forms

from .models import ClientProfile, Lead, LeadActivity

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)
SELECT_CSS = INPUT_CSS

_MINOR_WORDS = frozenset(
    ["de", "da", "do", "das", "dos", "e", "em", "no", "na", "dos", "das"]
)


def _title_case(value: str) -> str:
    """Capitaliza respeitando preposições e artigos do português."""
    words = value.strip().split()
    result = []
    for i, word in enumerate(words):
        w = word.lower()
        result.append(w if (i > 0 and w in _MINOR_WORDS) else w.capitalize())
    return " ".join(result)


_PHONE_RE = re.compile(r"^\(?\d{2}\)?\s?\d{4,5}-?\d{4}$")


class LeadForm(forms.ModelForm):
    class Meta:
        model = Lead
        fields = [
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
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Nome completo",
                    "data-capitalize": "true",
                }
            ),
            "company": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Empresa (opcional)"}
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "email@exemplo.com",
                    "autocomplete": "email",
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "(00) 00000-0000",
                    "data-phone-mask": "true",
                    "autocomplete": "tel",
                    "inputmode": "tel",
                }
            ),
            "city": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Ex: Gurupi - TO"}
            ),
            "source": forms.Select(attrs={"class": SELECT_CSS}),
            "estimated_kwp": forms.NumberInput(
                attrs={"class": INPUT_CSS, "step": "0.01", "placeholder": "Ex: 5.5"}
            ),
            "monthly_energy_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "Ex: 450.00",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": INPUT_CSS,
                    "rows": 3,
                    "placeholder": "Informações adicionais...",
                }
            ),
        }

    def clean_name(self):
        return _title_case(self.cleaned_data["name"])

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "")
        digits_only = re.sub(r"\D", "", phone)
        if phone and not _PHONE_RE.match(phone) and len(digits_only) not in (10, 11):
            raise forms.ValidationError("Informe um telefone válido: (XX) XXXXX-XXXX")
        return phone


class LeadLostForm(forms.Form):
    reason = forms.CharField(
        label="Motivo da perda",
        max_length=200,
        widget=forms.TextInput(
            attrs={"class": INPUT_CSS, "placeholder": "Descreva o motivo..."}
        ),
    )


class LeadActivityForm(forms.ModelForm):
    class Meta:
        model = LeadActivity
        fields = ["activity_type", "description", "scheduled_at", "completed"]
        widgets = {
            "activity_type": forms.Select(attrs={"class": SELECT_CSS}),
            "description": forms.Textarea(
                attrs={
                    "class": INPUT_CSS,
                    "rows": 3,
                    "placeholder": "Descreva a interação...",
                }
            ),
            "scheduled_at": forms.DateTimeInput(
                attrs={"class": INPUT_CSS, "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "completed": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 text-solar-500 rounded"}
            ),
        }


class LandingCaptureForm(forms.ModelForm):
    """
    Formulário de captura de leads via landing page.

    Regra de qualificação automática:
    - Campos básicos (nome + telefone) → status = LEAD
    - Preencheu CEP (+ endereço auto-completado) → status = QUALIFIED
      e ClientProfile é criado automaticamente com os dados de endereço.
    """

    # ── Campos extras de endereço (não são campos do model Lead) ──────────
    zip_code = forms.CharField(
        required=False,
        max_length=9,
        label="CEP",
        widget=forms.TextInput(
            attrs={
                "class": INPUT_CSS,
                "placeholder": "00000-000",
                "autocomplete": "postal-code",
                "inputmode": "numeric",
                "data-cep-input": "true",
                "id": "lp_zip_code",
            }
        ),
    )
    address = forms.CharField(
        required=False,
        max_length=200,
        label="Logradouro",
        widget=forms.TextInput(
            attrs={
                "class": INPUT_CSS,
                "placeholder": "Rua / Av. (preenchido pelo CEP)",
                "data-cep-field": "address",
                "data-cep-overwrite": "true",
                "id": "lp_address",
            }
        ),
    )
    neighborhood = forms.CharField(
        required=False,
        max_length=100,
        label="Bairro",
        widget=forms.TextInput(
            attrs={
                "class": INPUT_CSS,
                "placeholder": "Bairro",
                "data-cep-field": "neighborhood",
                "data-cep-overwrite": "true",
                "id": "lp_neighborhood",
            }
        ),
    )
    address_number = forms.CharField(
        required=False,
        max_length=20,
        label="Número",
        widget=forms.TextInput(
            attrs={
                "class": INPUT_CSS,
                "placeholder": "Nº",
                "id": "lp_address_number",
            }
        ),
    )
    state = forms.CharField(
        required=False,
        max_length=2,
        widget=forms.HiddenInput(attrs={"data-cep-field": "state", "id": "lp_state"}),
    )

    class Meta:
        model = Lead
        fields = ["name", "phone", "email", "city", "monthly_energy_cost"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Seu nome completo",
                    "autocomplete": "name",
                    "data-capitalize": "true",
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "(63) 99999-9999",
                    "autocomplete": "tel",
                    "data-phone-mask": "true",
                    "inputmode": "tel",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "seu@email.com",
                    "autocomplete": "email",
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Cidade (preenchida pelo CEP)",
                    "autocomplete": "address-level2",
                    "data-cep-field": "city",
                    "data-cep-overwrite": "true",
                    "id": "lp_city",
                }
            ),
            "monthly_energy_cost": forms.NumberInput(
                attrs={
                    "class": INPUT_CSS,
                    "step": "0.01",
                    "placeholder": "Ex: 450.00",
                    "id": "landing-energy-cost",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = True
        self.fields["phone"].required = True
        self.fields["email"].required = False
        self.fields["city"].required = False
        self.fields["monthly_energy_cost"].required = False

    def clean_name(self):
        return _title_case(self.cleaned_data["name"])

    def clean_zip_code(self):
        value = self.cleaned_data.get("zip_code", "").strip()
        digits = re.sub(r"\D", "", value)
        if value and len(digits) != 8:
            raise forms.ValidationError("CEP inválido. Informe os 8 dígitos.")
        return value


class ClientProfileForm(forms.ModelForm):
    """Dados cadastrais do cliente — obrigatórios para contrato e faturamento."""

    class Meta:
        model = ClientProfile
        fields = [
            "person_type",
            "legal_name",
            "cpf_cnpj",
            "birth_date",
            "nationality",
            "zip_code",
            "address",
            "address_number",
            "address_complement",
            "neighborhood",
            "city",
            "state",
        ]
        widgets = {
            "person_type": forms.Select(
                attrs={"class": SELECT_CSS, "data-person-type": "true"}
            ),
            "legal_name": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Nome completo ou razão social",
                    "data-capitalize": "true",
                }
            ),
            "cpf_cnpj": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "000.000.000-00 ou 00.000.000/0000-00",
                    "data-cpf-cnpj": "true",
                }
            ),
            "birth_date": forms.DateInput(
                attrs={"class": INPUT_CSS, "type": "date"}, format="%Y-%m-%d"
            ),
            "nationality": forms.TextInput(attrs={"class": INPUT_CSS}),
            "zip_code": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "00000-000",
                    "data-cep-input": "true",
                }
            ),
            "address": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Rua / Av.",
                    "data-cep-field": "address",
                    "data-cep-overwrite": "true",
                }
            ),
            "address_number": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Nº",
                    "data-cep-field": "address_number",
                }
            ),
            "address_complement": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "Apto, Bloco... (opcional)"}
            ),
            "neighborhood": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Bairro",
                    "data-cep-field": "neighborhood",
                    "data-cep-overwrite": "true",
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "Cidade",
                    "data-cep-field": "city",
                    "data-cep-overwrite": "true",
                }
            ),
            "state": forms.TextInput(
                attrs={
                    "class": INPUT_CSS,
                    "placeholder": "TO",
                    "maxlength": "2",
                    "data-cep-field": "state",
                    "data-cep-overwrite": "true",
                }
            ),
        }

    def clean_legal_name(self):
        return _title_case(self.cleaned_data["legal_name"])

    def clean_cpf_cnpj(self):
        """Remove formatação e infere person_type pelo tamanho do documento."""
        value = self.cleaned_data.get("cpf_cnpj", "")
        digits = re.sub(r"\D", "", value)
        if digits and len(digits) not in (11, 14):
            raise forms.ValidationError(
                "CPF deve ter 11 dígitos e CNPJ 14 dígitos. Verifique o valor informado."
            )
        return value
