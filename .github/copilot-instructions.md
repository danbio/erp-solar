# Instruções para agentes de IA

## Visão geral do projeto

ERP para empresa de energia solar, cobrindo operação ponta a ponta.

Fluxo oficial do negócio:

`Lead → Venda → Engenharia → Faturamento → Instalação → Pós-venda/O&M`

> Importante: **instalação só começa após confirmação da entrada paga**.

Plano completo: [.github/project-plan.md](.github/project-plan.md)

---

## Regras não negociáveis

1. Arquitetura do MVP é **templates-first** com Django + HTMX.
2. Não avançar para `ReadyToInstall` sem `payment_entry_status = confirmed`.
3. Não sugerir SPA/DRF/Celery como obrigatórios sem ADR aprovado.
4. Toda mudança de status crítica deve ser auditável.

---

## Arquitetura escolhida

- Backend: Django 6 (templates, forms nativos, auth por sessão).
- Interatividade: HTMX 2.x para ações parciais.
- Estilo: Tailwind CSS 4 via CLI standalone (sem Node/npm).
- Banco: PostgreSQL.
- Cache/filas leves: Redis + Django Tasks.
- Pagamentos: gateway com suporte a webhook e conciliação de entrada.

Stack essencial (MVP): Django, gunicorn, psycopg, decouple, whitenoise, redis, mercadopago, Pillow, tailwindcss (CLI standalone).

---

## Domínio e nomenclatura obrigatória

Use nomes consistentes em código e documentação:

- `lead`, `opportunity`, `proposal`, `contract`
- `site_survey`, `engineering_project`, `homologation`
- `invoice`, `payment_entry_status`
- `work_order`, `ready_to_install`, `commissioning`
- `ticket`, `maintenance_plan`, `generation_reading`

Estados recomendados:

- `Lead`, `Qualified`, `ProposalSent`, `Won`
- `Engineering`, `Invoiced`, `ReadyToInstall`, `Installed`, `OMActive`

---

## Fluxo de desenvolvimento

### Prioridade de implementação

1. `core` + `users`
2. `crm` + `sales`
3. `engineering`
4. `billing` (**gate da entrada paga**)
5. `installation`
6. `support_om`

### Diretrizes técnicas

- Preferir views baseadas em classe onde fizer sentido.
- Preferir Django Forms para validação server-side.
- Usar HTMX para atualizar tabelas/cards/status sem SPA.
- Evitar JavaScript custom fora do necessário para UX.

---

## Tailwind CSS 4 — Convenções obrigatórias

### Setup

- Binário standalone: `tailwindcss.exe` (Windows) na raiz ou em `bin/`.
- Sem Node.js, sem npm, sem `tailwind.config.js`.
- Compilação: `./tailwindcss -i static/css/input.css -o static/css/output.css --watch --minify`.
- Nunca editar `output.css` manualmente — é gerado automaticamente.

### Arquivo `input.css` (CSS-first config)

```css
@import "tailwindcss";
@source "../../templates"; /* scan de classes nos templates Django */

@theme {
  --color-solar-500: #f59e0b; /* âmbar — cor primária da marca */
  --color-solar-600: #d97706;
  --color-solar-700: #b45309;
  --color-night-900: #111827; /* fundo escuro para backoffice */
  --color-success: #10b981;
  --color-danger: #ef4444;
  --color-warning: #f59e0b;
  --font-sans: "Inter", sans-serif;
}
```

### Regras de uso em templates

- Usar utilities nativas do Tailwind (`bg-solar-500`, `text-night-900`, etc.).
- Criar componentes reutilizáveis com `@utility` apenas se repetir 3+ vezes.
- Dark mode com `@variant dark { ... }` quando necessário.
- Responsividade com breakpoints padrão (`sm:`, `md:`, `lg:`, `xl:`).
- Nunca misturar CSS custom inline com Tailwind sem justificativa.

### `@source` — Detecção de classes

Tailwind 4 varre automaticamente arquivos listados em `@source`.
Para Django, apontar para a pasta de templates:

```css
@source "../../templates"; /* templates globais */
@source "../../apps/**/templates"; /* templates por app */
```

---

## HTMX 2.x — Convenções obrigatórias

### Setup

- HTMX servido como static file local: `static/js/htmx.min.js` (14kb).
- Incluir no `base.html` com `{% static 'js/htmx.min.js' %}`.
- Não usar CDN em produção.

### Padrões de uso com Django

- `hx-get` / `hx-post` para ações parciais sem reload de página.
- `hx-target` para definir onde o fragmento HTML será inserido.
- `hx-swap="innerHTML"` (padrão) ou `outerHTML` para substituição completa.
- `hx-trigger` para eventos customizados (ex: `change`, `submit`, `revealed`).
- `hx-confirm` para ações destrutivas (ex: excluir, cancelar contrato).
- `hx-boost="true"` em `<body>` ou `<main>` para navegação AJAX transparente.

### CSRF com HTMX

Incluir no `base.html`:

```html
<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'></body>
```

### Partials (fragmentos)

- Views HTMX retornam fragmentos HTML (sem `base.html`).
- Organizar em `templates/<app>/partials/` (ex: `lead_row.html`, `status_badge.html`).
- Usar `request.headers.get('HX-Request')` para detectar chamada HTMX na view.

### Anti-padrões

- ❌ Não usar HTMX para orquestrar lógica de negócio complexa no frontend.
- ❌ Não duplicar validação — manter server-side com Django Forms.
- ❌ Não usar `hx-vals` para dados sensíveis (tokens, IDs críticos).

---

## Segurança e LGPD

- Minimização de dados pessoais e retenção definida.
- Registro de base legal e finalidade para dados sensíveis.
- Sessões seguras, CSRF habilitado e HTTPS obrigatório em produção.
- Trilhas de auditoria para alteração de status de negócio.

---

## Onde começar

1. Validar que fluxo e estados estão iguais ao [project-plan](.github/project-plan.md).
2. Implementar primeiro o caminho crítico até `ReadyToInstall` com bloqueio por entrada paga.
3. Só depois evoluir telas de instalação e pós-venda.

---

## Checklist para mudanças

- [ ] Respeita o fluxo oficial?
- [ ] Bloqueia instalação sem entrada paga confirmada?
- [ ] Mantém arquitetura templates-first + HTMX?
- [ ] Evita dependências fora do MVP sem ADR?
- [ ] Inclui impacto em segurança/LGPD quando aplicável?
