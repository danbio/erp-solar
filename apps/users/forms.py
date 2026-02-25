from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User

INPUT_CSS = (
    "mt-1 block w-full rounded-lg border border-slate-border px-3 py-2 text-sm "
    "text-slate-text shadow-sm focus:border-solar-500 focus:ring-2 focus:ring-solar-500 "
    "focus:outline-none"
)
CHECKBOX_CSS = "h-4 w-4 rounded border-slate-border text-solar-500"


class UserCreateForm(UserCreationForm):
    """Formulário para criar novo usuário com campos do ERP."""

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "phone",
            "is_active",
        ]
        widgets = {
            "username": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "login do usuário"}
            ),
            "first_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "last_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "email": forms.EmailInput(attrs={"class": INPUT_CSS}),
            "role": forms.Select(attrs={"class": INPUT_CSS}),
            "phone": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "(63) 99999-0000"}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": CHECKBOX_CSS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Estiliza os campos de senha gerados pelo UserCreationForm
        for field_name in ("password1", "password2"):
            self.fields[field_name].widget.attrs.update({"class": INPUT_CSS})


class UserUpdateForm(forms.ModelForm):
    """Formulário para editar usuário (sem redefinir senha)."""

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "phone",
            "is_active",
        ]
        widgets = {
            "username": forms.TextInput(attrs={"class": INPUT_CSS}),
            "first_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "last_name": forms.TextInput(attrs={"class": INPUT_CSS}),
            "email": forms.EmailInput(attrs={"class": INPUT_CSS}),
            "role": forms.Select(attrs={"class": INPUT_CSS}),
            "phone": forms.TextInput(
                attrs={"class": INPUT_CSS, "placeholder": "(63) 99999-0000"}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": CHECKBOX_CSS}),
        }


class SetPasswordForm(forms.Form):
    """Formulário para redefinir senha de um usuário (pelo admin)."""

    password1 = forms.CharField(
        label="Nova senha",
        widget=forms.PasswordInput(attrs={"class": INPUT_CSS}),
    )
    password2 = forms.CharField(
        label="Confirmar nova senha",
        widget=forms.PasswordInput(attrs={"class": INPUT_CSS}),
    )

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("As senhas não coincidem.")
        return cleaned
