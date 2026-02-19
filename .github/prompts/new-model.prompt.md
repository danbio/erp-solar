---
description: "Adiciona um novo model Django a uma app existente com todas as convenções do projeto."
mode: agent
---

# Novo Model Django

Adicione o model `${{model_name}}` à app `apps/${{app_name}}/`.

## Contexto obrigatório

Leia antes de começar:
- [ARCHITECTURE.md](../.github/ARCHITECTURE.md) para convenções de models
- O arquivo `apps/${{app_name}}/models.py` existente

## Especificação do model

Campos: ${{fields_description}}
Relacionamentos: ${{relationships}}

## Checklist

1. [ ] Herdar de `AuditModelMixin`
2. [ ] `TextChoices` para campos de status (se houver)
3. [ ] `__str__` implementado
4. [ ] `Meta.verbose_name` e `verbose_name_plural` em pt-br
5. [ ] `Meta.ordering` definido
6. [ ] FKs com `on_delete=PROTECT` (padrão para entidades de negócio)
7. [ ] Se possui status: implementar `can_transition_to()` e `transition_to()`
8. [ ] Registrar no Admin com `list_display`, `list_filter`, `search_fields`
9. [ ] `makemigrations` + `migrate`
10. [ ] `manage.py check` — 0 erros
11. [ ] Testes em `tests/test_models.py` para transições e validações
