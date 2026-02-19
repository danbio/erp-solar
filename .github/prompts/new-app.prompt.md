---
description: "Cria uma nova app Django completa com models, views, URLs, templates e testes."
---

# Nova App Django

Crie uma nova app Django chamada `${{app_name}}` no diretório `apps/`.

## Requisitos de contexto

Leia antes de começar:

- [ARCHITECTURE.md](../ARCHITECTURE.md) para estrutura e convenções
- [PRODUCT.md](../PRODUCT.md) para regras de negócio
- [copilot-instructions.md](../copilot-instructions.md) para regras gerais

## O que criar

Use a skill [django-app-scaffold](../skills/django-app-scaffold/SKILL.md) como guia.

### Entidade principal: `${{model_name}}`

Campos: ${{fields_description}}

### Checklist

1. [ ] Criar `apps/${{app_name}}/` com toda a estrutura
2. [ ] Models com `AuditModelMixin`, `TextChoices` para status, `Meta` em pt-br
3. [ ] Admin registrado com `list_display`, `list_filter`, `search_fields`
4. [ ] Forms para criar/editar
5. [ ] Views CBV com `LoginRequiredMixin` + suporte HTMX
6. [ ] URLs com `app_name` namespace
7. [ ] Templates: list, detail, form + partials
8. [ ] Registrar em `INSTALLED_APPS` e `config/urls.py`
9. [ ] `makemigrations` + `migrate`
10. [ ] `manage.py check` — 0 erros
11. [ ] Testes para models e views
