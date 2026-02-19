---
name: tailwind-component
description: "Cria componentes visuais reutilizáveis com Tailwind CSS 4 para templates Django."
---

# Skill: Componente Tailwind (Template Reutilizável)

Cria um componente visual reutilizável usando Tailwind CSS 4 para uso em templates Django.

## Parâmetros

- `component_name`: nome do componente (ex: `alert`, `modal`, `stat_card`)
- `variants`: variações visuais (ex: `success`, `danger`, `warning`, `info`)
- `location`: onde criar — `templates/components/` para globais ou `templates/<app>/partials/` para app-specific

## Padrão de implementação

### 1. Template do componente (em `templates/components/`)

```html
{# templates/components/_alert.html #} {# Uso: {% include
"components/_alert.html" with type="success" message="Salvo!" %} #} {% if type
== "success" %}
<div class="rounded-lg border border-green-200 bg-green-50 p-4" role="alert">
  <div class="flex items-center gap-3">
    <svg
      class="h-5 w-5 shrink-0 text-success"
      fill="currentColor"
      viewBox="0 0 20 20"
    >
      <path
        fill-rule="evenodd"
        d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.857-9.809a.75.75 0 00-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 10-1.06 1.061l2.5 2.5a.75.75 0 001.137-.089l4-5.5z"
        clip-rule="evenodd"
      />
    </svg>
    <p class="text-sm font-medium text-green-800">{{ message }}</p>
  </div>
</div>
{% elif type == "danger" %}
<div class="rounded-lg border border-red-200 bg-red-50 p-4" role="alert">
  <div class="flex items-center gap-3">
    <svg
      class="h-5 w-5 shrink-0 text-danger"
      fill="currentColor"
      viewBox="0 0 20 20"
    >
      <path
        fill-rule="evenodd"
        d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z"
        clip-rule="evenodd"
      />
    </svg>
    <p class="text-sm font-medium text-red-800">{{ message }}</p>
  </div>
</div>
{% elif type == "warning" %}
<div class="rounded-lg border border-yellow-200 bg-yellow-50 p-4" role="alert">
  <div class="flex items-center gap-3">
    <svg
      class="h-5 w-5 shrink-0 text-warning"
      fill="currentColor"
      viewBox="0 0 20 20"
    >
      <path
        fill-rule="evenodd"
        d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 6a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 6zm0 9a1 1 0 100-2 1 1 0 000 2z"
        clip-rule="evenodd"
      />
    </svg>
    <p class="text-sm font-medium text-yellow-800">{{ message }}</p>
  </div>
</div>
{% elif type == "info" %}
<div class="rounded-lg border border-blue-200 bg-blue-50 p-4" role="alert">
  <div class="flex items-center gap-3">
    <svg
      class="h-5 w-5 shrink-0 text-blue-500"
      fill="currentColor"
      viewBox="0 0 20 20"
    >
      <path
        fill-rule="evenodd"
        d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a.75.75 0 000 1.5h.253a.25.25 0 01.244.304l-.459 2.066A1.75 1.75 0 0010.747 15H11a.75.75 0 000-1.5h-.253a.25.25 0 01-.244-.304l.459-2.066A1.75 1.75 0 009.253 9H9z"
        clip-rule="evenodd"
      />
    </svg>
    <p class="text-sm font-medium text-blue-800">{{ message }}</p>
  </div>
</div>
{% endif %}
```

### 2. Componente de Modal

```html
{# templates/components/_modal.html #} {# Uso: abrir via HTMX com
hx-target="#modal-container" #}

<div
  id="modal-overlay"
  class="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
  _="on click if event.target == me remove me"
>
  <div class="w-full max-w-lg rounded-xl bg-white p-6 shadow-2xl">
    <!-- Header -->
    <div
      class="flex items-center justify-between border-b border-gray-200 pb-4"
    >
      <h2 class="text-lg font-semibold text-slate-title">{{ modal_title }}</h2>
      <button
        hx-get="about:blank"
        hx-target="#modal-overlay"
        hx-swap="outerHTML"
        class="text-gray-400 hover:text-gray-600"
      >
        <svg
          class="h-5 w-5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M6 18L18 6M6 6l12 12"
          />
        </svg>
      </button>
    </div>

    <!-- Body -->
    <div class="py-4">{{ modal_content }}</div>

    <!-- Footer -->
    {% if modal_actions %}
    <div class="flex justify-end gap-3 border-t border-gray-200 pt-4">
      {{ modal_actions }}
    </div>
    {% endif %}
  </div>
</div>
```

### 3. Componente de Stat Card

```html
{# templates/components/_stat_card.html #} {# Uso: {% include
"components/_stat_card.html" with label="Leads" value=42 trend="+12%"
trend_up=True %} #}

<div class="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
  <p class="text-sm font-medium text-gray-500">{{ label }}</p>
  <div class="mt-2 flex items-baseline gap-2">
    <p class="text-3xl font-bold text-slate-title">{{ value }}</p>
    {% if trend %}
    <span
      class="text-sm font-medium {% if trend_up %}text-success{% else %}text-danger{% endif %}"
    >
      {{ trend }}
    </span>
    {% endif %}
  </div>
</div>
```

### 4. Componente de Empty State

```html
{# templates/components/_empty_state.html #} {# Uso: {% include
"components/_empty_state.html" with icon="inbox" title="Nenhum lead"
description="..." action_url="..." action_label="+ Novo Lead" %} #}

<div
  class="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-gray-300 p-12 text-center"
>
  <svg
    class="mx-auto h-12 w-12 text-gray-400"
    fill="none"
    stroke="currentColor"
    viewBox="0 0 24 24"
  >
    {% if icon == "inbox" %}
    <path
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="1.5"
      d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-2.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"
    />
    {% elif icon == "document" %}
    <path
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="1.5"
      d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
    />
    {% endif %}
  </svg>
  <h3 class="mt-4 text-sm font-semibold text-slate-title">{{ title }}</h3>
  <p class="mt-1 text-sm text-gray-500">{{ description }}</p>
  {% if action_url %}
  <a
    href="{{ action_url }}"
    class="mt-4 rounded-lg bg-solar-500 px-4 py-2 text-sm font-semibold text-white
              hover:bg-solar-600 transition"
  >
    {{ action_label }}
  </a>
  {% endif %}
</div>
```

## Regras

- Componentes `_` prefix (underscore) indica partial/include
- Usar `{% include %}` com `with` para passar contexto
- Nunca hardcodar cores — sempre classes da paleta do projeto
- Acessibilidade: `role="alert"` em feedbacks, `aria-label` em botões ícone
- Após criar componente, recompilar Tailwind:
  ```bash
  .\tailwindcss.exe -i static/css/input.css -o static/css/output.css --minify
  ```
