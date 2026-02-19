---
name: workflow-gate
description: "Implementa um gate de negócio para transição de status com validação, auditoria e bloqueio."
---

# Skill: Workflow Gate (Transição de Status com Validação)

Implementa uma transição de status controlada por regras de negócio, com validação, auditoria e gate obrigatório.

## Parâmetros

- `model`: model que contém o campo de status
- `from_status`: status de origem
- `to_status`: status de destino
- `gate_condition`: condição que deve ser verdadeira para a transição
- `gate_error_message`: mensagem quando a condição falha

## Exemplo concreto: Gate Financeiro (Invoiced → ReadyToInstall)

### 1. Model — método de transição (em `models.py`)

```python
class Contract(AuditModelMixin, models.Model):
    class Status(models.TextChoices):
        ENGINEERING = "engineering", "Engenharia"
        INVOICED = "invoiced", "Faturado"
        READY_TO_INSTALL = "ready_to_install", "Pronto p/ Instalação"
        INSTALLED = "installed", "Instalado"

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.ENGINEERING,
    )
    payment_entry_status = models.CharField(
        max_length=20,
        choices=[
            ("pending", "Pendente"),
            ("confirmed", "Confirmado"),
            ("failed", "Falhou"),
        ],
        default="pending",
    )

    # Mapa de transições válidas
    VALID_TRANSITIONS = {
        Status.ENGINEERING: [Status.INVOICED],
        Status.INVOICED: [Status.READY_TO_INSTALL],
        Status.READY_TO_INSTALL: [Status.INSTALLED],
    }

    # Gates obrigatórios
    TRANSITION_GATES = {
        (Status.INVOICED, Status.READY_TO_INSTALL): {
            "check": lambda self: self.payment_entry_status == "confirmed",
            "error": "Instalação só pode iniciar com entrada paga confirmada.",
        },
    }

    def can_transition_to(self, new_status):
        """Verifica se a transição é válida e se o gate é atendido."""
        allowed = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            return False, f"Transição de {self.status} para {new_status} não permitida."

        gate = self.TRANSITION_GATES.get((self.status, new_status))
        if gate:
            check_fn = gate["check"]
            if not check_fn(self):
                return False, gate["error"]

        return True, ""

    def transition_to(self, new_status, user=None):
        """Executa a transição com auditoria."""
        can, error = self.can_transition_to(new_status)
        if not can:
            raise ValueError(error)

        old_status = self.status
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])

        # Log de auditoria
        StatusTransitionLog.objects.create(
            content_type=ContentType.objects.get_for_model(self),
            object_id=self.pk,
            from_status=old_status,
            to_status=new_status,
            user=user,
        )
```

### 2. View — execução controlada (em `views.py`)

```python
class ContractTransitionView(LoginRequiredMixin, View):
    def post(self, request, pk, new_status):
        contract = get_object_or_404(Contract, pk=pk)

        try:
            contract.transition_to(new_status, user=request.user)
        except ValueError as e:
            return TemplateResponse(
                request,
                "billing/partials/_gate_error.html",
                {"error": str(e)},
                status=422,
            )

        return TemplateResponse(
            request,
            "billing/partials/_contract_row.html",
            {"contract": contract},
        )
```

### 3. Template — feedback de gate bloqueado

```html
{# billing/partials/_gate_error.html #}
<div class="rounded-lg border border-danger bg-red-50 p-4" role="alert">
  <div class="flex items-center gap-2">
    <svg class="h-5 w-5 text-danger" fill="currentColor" viewBox="0 0 20 20">
      <path
        fill-rule="evenodd"
        d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z"
        clip-rule="evenodd"
      />
    </svg>
    <p class="text-sm font-medium text-danger">{{ error }}</p>
  </div>
</div>
```

### 4. Teste — gate obrigatório (em `tests/test_models.py`)

```python
class TestFinancialGate(TestCase):
    def test_cannot_transition_to_ready_without_payment(self):
        """Gate financeiro bloqueia transição sem entrada paga."""
        contract = ContractFactory(
            status=Contract.Status.INVOICED,
            payment_entry_status="pending",
        )
        can, error = contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertFalse(can)
        self.assertIn("entrada paga", error)

    def test_can_transition_to_ready_with_confirmed_payment(self):
        """Gate financeiro permite transição com entrada confirmada."""
        contract = ContractFactory(
            status=Contract.Status.INVOICED,
            payment_entry_status="confirmed",
        )
        can, error = contract.can_transition_to(Contract.Status.READY_TO_INSTALL)
        self.assertTrue(can)
```

## Checklist

- [ ] Mapa de transições (`VALID_TRANSITIONS`) definido no model
- [ ] Gate com condição + mensagem de erro (`TRANSITION_GATES`)
- [ ] Método `can_transition_to()` retorna tupla `(bool, str)`
- [ ] Método `transition_to()` loga a transição em `StatusTransitionLog`
- [ ] View retorna status 422 quando gate falha
- [ ] Teste cobre cenário bloqueado E cenário permitido
- [ ] Regra: **NUNCA** permitir `ReadyToInstall` sem `payment_entry_status = confirmed`
