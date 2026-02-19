---
applyTo: "**/models.py"
---

# Instruções para Models Django

## Herança obrigatória

Todo modelo de negócio (Lead, Opportunity, Contract, Invoice, WorkOrder, Ticket, etc.)
**deve** herdar de `apps.core.models.AuditModelMixin` para rastreabilidade.

## Campos obrigatórios em todo model

- `__str__` — representação legível (nome, número, título)
- `Meta.verbose_name` — em português brasileiro
- `Meta.verbose_name_plural` — em português brasileiro
- `Meta.ordering` — ordenação padrão (geralmente `-created_at` ou `name`)

## Convenções de campos

- Nomes de campos em **inglês**: `name`, `status`, `phone`, `total_value`
- `verbose_name` de cada campo em **português**: `verbose_name="Telefone"`
- Usar `TextChoices` para enums de status — nunca IntegerField com magic numbers
- `on_delete=models.PROTECT` como padrão para FKs de negócio
- `on_delete=models.CASCADE` apenas para relações de composição (ex: `LeadActivity` → `Lead`)
- `on_delete=models.SET_NULL` para referências opcionais (ex: `created_by`)
- `blank=True` para campos opcionais nos forms; `null=True` apenas para tipos não-string

## Transições de status

- Implementar método `can_transition_to(new_status)` no model
- Registrar transição com `quem`, `quando`, `de_status`, `para_status`, `motivo`
- Não permitir transições inválidas (ex: `Lead` direto para `Installed`)

## Anti-padrões

- ❌ Nunca usar `CharField` para valores monetários — usar `DecimalField(max_digits=12, decimal_places=2)`
- ❌ Nunca criar model sem `Meta` class
- ❌ Nunca usar `ForeignKey` com `on_delete=CASCADE` para entidades raiz de negócio
- ❌ Nunca armazenar dados sensíveis (CPF, renda) sem justificativa e base legal LGPD
