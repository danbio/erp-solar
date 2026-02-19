---
name: htmx-partial
description: "Cria um par view+partial HTMX para ações dinâmicas sem reload de página."
---

# Skill: HTMX Partial (View + Template)

Cria o par view Django + partial template para uma ação HTMX.

## Parâmetros

- `app_name`: nome da app
- `action`: nome da ação (ex: `qualify`, `approve`, `delete`)
- `model`: model alvo
- `method`: HTTP method (`GET`, `POST`, `DELETE`)
- `swap`: tipo de swap HTMX (`innerHTML`, `outerHTML`, `delete`)

## Padrão de implementação

### 1. View (em `views.py`)

```python
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse


class <Model><Action>View(LoginRequiredMixin, View):
    """<Descrição da ação>."""

    def post(self, request, pk):
        obj = get_object_or_404(<Model>, pk=pk)

        # Validação de negócio
        if not obj.can_transition_to("<NewStatus>"):
            return TemplateResponse(
                request,
                "<app>/partials/_error_toast.html",
                {"message": "Transição não permitida."},
            )

        # Executar ação
        obj.<action>(user=request.user)
        obj.save()

        # Retornar partial atualizado
        return TemplateResponse(
            request,
            "<app>/partials/_<entity>_row.html",
            {"obj": obj},
        )
```

### 2. URL (em `urls.py`)

```python
path("<int:pk>/<action>/", views.<Model><Action>View.as_view(), name="<model>-<action>"),
```

### 3. Partial Template (em `templates/<app>/partials/`)

```html
{# _<entity>_row.html #}
<tr id="<entity>-{{ obj.pk }}">
    <td class="px-4 py-3 text-sm text-gray-900">{{ obj.name }}</td>
    <td class="px-4 py-3">
        {% include "<app>/partials/_status_badge.html" with status=obj.status %}
    </td>
    <td class="px-4 py-3 text-right">
        {% include "<app>/partials/_row_actions.html" %}
    </td>
</tr>
```

### 4. Botão que dispara a ação (no template que contém o item)

```html
<button hx-post="{% url '<app>:<model>-<action>' obj.pk %}"
        hx-target="#<entity>-{{ obj.pk }}"
        hx-swap="outerHTML"
        {% if destructive %}hx-confirm="Deseja realmente {{ action_label }}?"{% endif %}
        class="text-sm font-medium text-solar-600 hover:text-solar-700">
    {{ action_label }}
</button>
```

## Checklist

- [ ] View valida permissão com `LoginRequiredMixin`
- [ ] View valida transição de status com `can_transition_to()`
- [ ] Partial tem `id` único para targeting HTMX
- [ ] Ações destrutivas usam `hx-confirm`
- [ ] CSRF está coberto pelo `hx-headers` no `base.html`
- [ ] Teste escrito para a view (status 200 e transição efetiva)
