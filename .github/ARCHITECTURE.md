# Arquitetura — ERP Solar (Optimus)

## Visão geral

```
┌─────────────────────────────────────────────────────────────────┐
│                        Navegador                                │
│  HTML renderizado no servidor + HTMX 2.x para ações parciais   │
│  Estilização: Tailwind CSS 4 (utility-first, CLI standalone)   │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP (hx-get / hx-post / form submit)
┌──────────────────────────▼──────────────────────────────────────┐
│                    Django 6 (Templates-First)                   │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐   │
│  │  Views   │→ │  Forms   │→ │  Models  │→ │  Templates   │   │
│  │  (CBV)   │  │ (server) │  │ (ORM)    │  │ + Partials   │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘   │
│                                                                 │
│  Middleware: WhiteNoise · CSRF · Session · Security             │
│  Auth: django.contrib.auth (sessão) · User customizado          │
└──────────────────────────┬──────────────────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
    │ PostgreSQL  │ │    Redis    │ │ Mercado Pago │
    │ (banco)     │ │ (cache/fila)│ │ (webhook)    │
    └─────────────┘ └─────────────┘ └─────────────┘
```

---

## Camadas e responsabilidades

| Camada         | Responsabilidade                               | Tecnologia                                 |
| -------------- | ---------------------------------------------- | ------------------------------------------ |
| Apresentação   | Renderização HTML, interatividade parcial      | Django Templates, HTMX 2.x, Tailwind CSS 4 |
| Aplicação      | Orquestração de views, validação, forms        | Django Views (CBV), Django Forms           |
| Domínio        | Regras de negócio, transições de estado, gates | Model methods, Services                    |
| Persistência   | Mapeamento objeto-relacional, migrations       | Django ORM, PostgreSQL                     |
| Infraestrutura | Cache, filas, estáticos, pagamentos            | Redis, WhiteNoise, Mercado Pago            |

---

## Mapa de apps e dependências

```
core (base, healthcheck)
  └── users (autenticação, roles, permissões)
        └── crm (leads, pipeline, origens)
              └── sales (oportunidades, propostas, contratos)
                    └── engineering (vistoria, projeto, homologação)
                          └── billing (cobrança entrada, webhook, conciliação)
                                └── installation (OS, execução, comissionamento)
                                      └── support_om (chamados, manutenção, leituras)
```

> **Regra:** cada app pode importar apenas de apps anteriores na cadeia.
> Não há imports circulares. `installation` não importa de `support_om`.

---

## Estrutura padrão de cada app

```
apps/<app_name>/
├── __init__.py
├── apps.py                 # AppConfig com verbose_name em pt-br
├── models.py               # Modelos com AuditMixin
├── views.py                # Class-based views
├── urls.py                 # Rotas com app_name namespace
├── forms.py                # Django Forms para validação server-side
├── admin.py                # Registro no Django Admin
├── services.py             # Lógica de negócio complexa (quando necessário)
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_views.py
│   └── test_services.py    # (quando houver services.py)
└── templates/<app_name>/
    ├── <entity>_list.html
    ├── <entity>_detail.html
    ├── <entity>_form.html
    └── partials/            # Fragmentos HTMX
        ├── <entity>_row.html
        ├── <entity>_card.html
        └── status_badge.html
```

---

## Convenções de código

### Models

- Herdar de `AuditModelMixin` para campos de auditoria (`created_at`, `updated_at`, `created_by`)
- Usar `TextChoices` para enums de status
- Sempre definir `__str__`, `Meta.verbose_name`, `Meta.verbose_name_plural`, `Meta.ordering`
- `verbose_name` dos campos em português brasileiro
- Nomes de campos em inglês
- `on_delete=models.PROTECT` como padrão para FKs de negócio (nunca CASCADE sem justificativa)

### Views

- Preferir CBV: `ListView`, `CreateView`, `UpdateView`, `DetailView`
- Toda view que altera estado deve verificar permissão (`LoginRequiredMixin`, `PermissionRequiredMixin`)
- Views HTMX: checar `request.headers.get('HX-Request')` e retornar partial vs. full page
- Não misturar lógica de negócio na view — delegar para model methods ou services

### URLs

- Sempre usar `app_name` para namespace
- Padrão: `<app>:<entity>-<action>` (ex: `crm:lead-list`, `crm:lead-detail`, `crm:lead-create`)

### Templates

- Templates globais em `templates/` (base.html, includes, erros 404/500)
- Templates de app em `apps/<app>/templates/<app>/`
- Partials HTMX em `partials/` dentro do diretório do app
- Classes Tailwind diretamente nos templates (paleta definida em `static/css/input.css`)
- `{% csrf_token %}` obrigatório em todo `<form>`

### Forms

- Sempre usar Django Forms (nunca construir validação manual em views)
- Widgets customizados com classes Tailwind via `attrs`

### Testes

- `django.test.TestCase` como base
- Nomenclatura: `test_<ação>_<cenário>_<resultado_esperado>`
- Testar obrigatoriamente: gates de workflow, transições de status, webhooks

---

## Diagrama de estados do workflow

```
                    ┌─────────┐
                    │  Lead   │
                    └────┬────┘
                         │ qualificação
                    ┌────▼─────┐
                    │Qualified │
                    └────┬─────┘
                         │ proposta enviada
                 ┌───────▼────────┐
                 │ ProposalSent   │
                 └───────┬────────┘
                         │ negociação aceita
                    ┌────▼────┐
                    │   Won   │
                    └────┬────┘
                         │ vistoria + projeto
                 ┌───────▼────────┐
                 │  Engineering   │
                 └───────┬────────┘
                         │ cobrança emitida
                  ┌──────▼──────┐
                  │  Invoiced   │
                  └──────┬──────┘
                         │
                    ══════╧══════
                    ║  GATE:     ║
                    ║  entrada   ║
                    ║  paga?     ║
                    ══════╤══════
                         │ payment_entry_status = confirmed
              ┌──────────▼───────────┐
              │   ReadyToInstall     │
              └──────────┬───────────┘
                         │ execução + comissionamento
                  ┌──────▼──────┐
                  │  Installed  │
                  └──────┬──────┘
                         │ ativação O&M
                  ┌──────▼──────┐
                  │  OMActive   │
                  └─────────────┘
```

---

## Padrão de auditoria

```python
class AuditModelMixin(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="%(class)s_created",
    )

    class Meta:
        abstract = True
```

Toda entidade de negócio (Lead, Opportunity, Contract, Invoice, WorkOrder, Ticket) **deve** herdar deste mixin.

---

## Fluxo de resposta HTMX

```
1. Usuário clica/submete → hx-post="/crm/lead/42/qualify/"
2. Django View recebe request
3. View checa HX-Request header
4. Se HTMX: retorna partial (ex: lead_row.html atualizado)
5. Se navegação normal: retorna página completa
6. HTMX injeta partial no hx-target via hx-swap
```

---

## Segurança

- CSRF: token no `<body hx-headers>` + `{% csrf_token %}` em forms
- Sessões: `SESSION_COOKIE_SECURE`, `HTTPONLY`, `SAMESITE=Lax`
- HSTS: 1 ano com preload em produção
- Permissões: role-based via `User.role` + Django permissions
- Auditoria: log de todas as transições de status de negócio
- LGPD: minimização de dados, base legal documentada, retenção definida
