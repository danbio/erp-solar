---
applyTo: "**/templates/**/*.html"
---

# Instruções para Templates Django

## Estrutura

- Templates de página estendem `base.html` via `{% extends "base.html" %}`
- Templates de app ficam em `apps/<app>/templates/<app>/`
- Partials HTMX ficam em `partials/` dentro do diretório do app
- Partials **nunca** estendem `base.html` — são fragmentos HTML puros

## Tailwind CSS 4

- Usar utilities nativas do Tailwind diretamente nas classes HTML
- Cores do projeto: definidas em `static/css/input.css` (bloco `@theme`)
- Tokens primários: `solar-300`, `solar-500`, `solar-600`, `solar-700`
- Tokens neutros: `slate-title`, `slate-text`, `slate-border`, `slate-muted`
- Tokens semânticos: `success`, `danger`, `info`, `warning`
- Nunca hardcode hex — sempre consulte `input.css` para valores atuais
- Responsividade com breakpoints: `sm:`, `md:`, `lg:`, `xl:`
- Nunca usar `style=""` inline — sempre classes Tailwind

## Padrões visuais reutilizáveis

Cards:

```html
<div class="rounded-xl border border-gray-200 bg-white p-6 shadow-sm"></div>
```

Badges de status:

```html
<span
  class="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium
             bg-green-100 text-green-800"
  >Confirmado</span
>
```

Botões primários:

```html
<button
  class="rounded-lg bg-solar-500 px-4 py-2 text-sm font-semibold
               text-white hover:bg-solar-600 transition"
></button>
```

Botões destrutivos:

```html
<button
  class="rounded-lg bg-danger px-4 py-2 text-sm font-semibold
               text-white hover:bg-red-600 transition"
  hx-confirm="Tem certeza?"
></button>
```

## HTMX nos templates

- `hx-get` / `hx-post` para ações parciais
- `hx-target="#id"` para definir onde inserir o fragmento
- `hx-swap="innerHTML"` (padrão) ou `outerHTML` para substituição completa
- `hx-confirm="Tem certeza?"` para ações destrutivas
- `hx-indicator` para feedback de loading
- Sempre incluir `{% csrf_token %}` dentro de `<form>`

## Anti-padrões

- ❌ Nunca usar `<script>` inline — apenas atributos HTMX e `main.js`
- ❌ Nunca duplicar markup da navbar/footer — já está no `base.html`
- ❌ Nunca usar `{% load static %}` em partials — carregar apenas em templates de página
- ❌ Nunca hardcodar URLs — usar `{% url 'app:view-name' %}`
