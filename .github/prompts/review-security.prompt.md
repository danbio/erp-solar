---
description: "Executa uma auditoria de segurança e LGPD no codebase do ERP Solar."
mode: agent
---

# Revisão de Segurança e LGPD

Execute uma auditoria completa de segurança no código do ERP Solar.

## Contexto obrigatório

Leia antes de começar:
- [ARCHITECTURE.md](../.github/ARCHITECTURE.md) — seção de Segurança
- [PRODUCT.md](../.github/PRODUCT.md) — regras LGPD e gates
- [copilot-instructions.md](../.github/copilot-instructions.md) — seção de Segurança e LGPD
- `config/settings/production.py` — configurações de segurança

## Escopo da auditoria

### 1. Autenticação e autorização
- `LoginRequiredMixin` em todas as views protegidas?
- `PermissionRequiredMixin` onde necessário?
- Sessões seguras (HTTPS, HttpOnly, SameSite)?

### 2. CSRF
- Middleware ativo?
- Token em forms e `hx-headers`?
- Nenhum `@csrf_exempt` sem justificativa?

### 3. Dados pessoais (LGPD)
- Minimização de dados?
- Base legal documentada?
- Propósito de cada campo sensível?
- Retenção definida?

### 4. Injeção e XSS
- Só Django ORM (sem `raw()`, `extra()`)?
- Auto-escape ativo (sem `|safe` desnecessário)?

### 5. Configuração de produção
- `DEBUG=False`, `SECRET_KEY` via env, `ALLOWED_HOSTS`, SSL?

### 6. Gate financeiro
- `ReadyToInstall` requer `payment_entry_status=confirmed`?
- Impossível bypassar via URL direta?

## Formato de saída

Para cada item, classificar como:
- 🔴 **CRÍTICO** — deve ser corrigido imediatamente
- 🟡 **ALERTA** — deve ser corrigido antes do deploy
- 🟢 **OK** — sem problemas encontrados

Resumir ao final com contagem total.
