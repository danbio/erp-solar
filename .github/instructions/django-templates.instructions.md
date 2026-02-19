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

## Ícones Intelbras

O projeto usa SVGs da Intelbras em `static/fonts/icons/`. Renderizar sempre via template tag `{% icon %}`:

```html
{% load icons %}

<!-- Tamanho padrão (h-5 w-5), colorido pelo contexto -->
{% icon "editar" %}

<!-- Tamanho e cor customizados -->
{% icon "confirmacao" css_class="h-6 w-6 text-success" %} {% icon "alerta"
css_class="h-5 w-5 text-warning" %} {% icon "excluir_linha" css_class="h-4 w-4
text-danger" %}

<!-- Com acessibilidade (botões de ícone sem texto visível) -->
{% icon "pesquisar" css_class="h-5 w-5" aria_label="Pesquisar" %}
```

### Convenção de variantes

- Sem sufixo → filled (ex: `excluir`)
- `_linha` → outline (ex: `excluir_linha`) — preferir para ações secundárias
- `_fundo` → com fundo sólido (ex: `menu_fundo`)

### Catálogo disponível

| Categoria       | Ícones                                                                                                                                                         |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ações**       | `editar`, `excluir`, `excluir_linha`, `gravar`, `download`, `upload`, `exportar`, `copiar_lista`, `atualizar`, `reiniciar`, `fechar_sair`, `expandir`, `play`  |
| **Navegação**   | `home_inicio`, `home_linha`, `seta_frente`, `seta_frente_linha`, `seta_volta`, `seta_volta_linha`, `menu`, `menu_linha`, `menu_tres_pontos`                    |
| **Feedback**    | `ajuda`, `ajuda_linha`, `alerta`, `alerta_linha`, `confirmacao`, `confirmacao_linha`, `erro`, `erro_linha`, `notificacao`, `notificacao_linha`                 |
| **Auth**        | `user`, `nome_usuario_perfil_linha`, `senha`, `senha_linha`, `bloqueio`, `cadeado_aberto`, `cadeado_aberto_linha`, `logout`, `logout_linhas`                   |
| **Dados**       | `dashboard`, `grafico`, `grafico_linha`, `lista_linha`, `arquivo`, `calendario`, `pesquisar`, `favoritos`, `favoritos_linha`, `tempo`                          |
| **Comunicação** | `chamada`, `chamada_linha`, `email`, `email_linha`, `voz`, `voz_linha`, `som`, `som_linha`, `mudo`, `mudo_linha`                                               |
| **Rede**        | `rede_global`, `rede_linha`, `roteador`, `roteador_linha`, `wi-fi`, `wifi_linha`, `sinal`, `sinal_linha`, `nuvem`, `wan_lan`                                   |
| **UI**          | `configuracao`, `configuracao_linha`, `ferramenta`, `ferramenta_linha`, `pesquisar`, `visualizar`, `visualizar_linha`, `nao_visualizar`, `zoom_in`, `zoom_out` |
