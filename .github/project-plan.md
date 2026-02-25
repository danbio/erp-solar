# Plano do Produto: ERP Solar com Django 6 + HTMX (Templates-First)

## 1) Objetivo do Projeto

Centralizar ponta a ponta da operação de uma empresa de energia solar em um único sistema:

`Lead → Venda → Engenharia → Faturamento → Instalação → Pós-venda/O&M`

> Regra mandatória: **instalação só pode começar após confirmação da entrada paga**.

---

## 2) Estratégia Técnica (Aprovada)

### Arquitetura oficial do MVP

- **Django 6 templates-first** para backoffice e portais.
- **HTMX 2.x** para interações incrementais (sem SPA no MVP).
- **Tailwind CSS 4** via CLI standalone (sem Node/npm) para estilização.
- **Session-based auth** (django.contrib.auth).
- **PostgreSQL** como banco principal.
- **Redis** para cache e filas leves com Django Tasks.

### Princípios de implementação

1. **Sem complexidade desnecessária no MVP**: evitar DRF/SPA/Celery como dependência obrigatória.
2. **Progressive enhancement**: o fluxo crítico deve funcionar sem JavaScript.
3. **Fluxo de negócio acima de tudo**: gates financeiros e de engenharia governam transições.
4. **Rastreabilidade**: eventos de status e auditoria por etapa.

---

## 3) Fluxo Oficial e Gates de Negócio

## Fluxo canônico

1. `Lead` (captação e qualificação)
2. `Venda` (proposta, negociação, contrato)
3. `Engenharia` (vistoria, dimensionamento, documentação)
4. `Faturamento` (emissão e cobrança da entrada)
5. `Instalação` (execução e comissionamento)
6. `Pós-venda/O&M` (monitoramento, suporte e manutenção)

## Gate financeiro obrigatório (entrada paga)

- Status de referência: `payment_entry_status`.
- Valores possíveis: `pending`, `confirmed`, `failed`, `reversed`.

### Regra de transição

- `Engineering -> Invoiced`: permitido após documentação mínima.
- `Invoiced -> ReadyToInstall`: **permitido somente com `payment_entry_status = confirmed`**.
- `ReadyToInstall -> Installed`: permitido após alocação de equipe e materiais.

Sem confirmação da entrada paga, o sistema **deve bloquear** agendamento e execução de instalação.

---

## 4) Estrutura de Apps (MVP)

```text
erp-solar/
├── config/
│   ├── settings/base.py
│   ├── settings/development.py
│   ├── settings/production.py
│   └── urls.py
├── apps/
│   ├── core/            # home, institucional, healthcheck
│   ├── users/           # autenticação, perfil, permissões
│   ├── crm/             # lead, origem, funil comercial
│   ├── catalog/         # fornecedores, catálogo de produtos, config solar
│   ├── sales/           # propostas, contratos, dimensionamento, precificação
│   ├── engineering/     # vistoria, projeto, homologação
│   ├── billing/         # cobrança da entrada, webhook, conciliação
│   ├── installation/    # ordem de serviço, execução, comissionamento
│   ├── support_om/      # chamados, SLA, manutenção
│   ├── inventory/       # kits, módulos, inversores, estoque
│   └── analytics/       # dashboards e indicadores
├── templates/
├── static/
└── media/
```

---

## 5) Modelagem de Domínio (resumo)

## `crm`

- `Lead`
- `LeadActivity`
- `LeadSource`

## `catalog` (NOVO — ADR-001)

- `Supplier` — Fornecedor de equipamentos (Intelbras, Soollar, etc.)
- `Product` — Item do catálogo (painel, inversor, estrutura, acessórios)
- `SolarConfig` — Configurações dinâmicas (tarifa, HSP, markup, taxas de financiamento)
- `SolarSizingService` — Motor de dimensionamento e precificação

## `sales`

- `Proposal` (refatorada: vincula ao catálogo, campos de serviço, geração estimada)
- `ProposalItem` (FK opcional para `Product`, sugestão automática de kit)
- `Contract`

## `engineering`

- `SiteSurvey`
- `EngineeringProject`
- `HomologationRequest`

## `billing`

- `Invoice`
- `PaymentEntry`
- `PaymentEvent` (idempotência + auditoria)

## `installation`

- `WorkOrder`
- `InstallationChecklist`
- `CommissioningReport`

## `support_om`

- `Ticket`
- `MaintenancePlan`
- `GenerationReading`

---

## 6) Regras Críticas de Workflow

1. `WorkOrder` só é criada para negócio com `payment_entry_status = confirmed`.
2. Não é permitido mudar para `ReadyToInstall` sem vínculo com `PaymentEntry` confirmada.
3. Webhook de pagamento deve validar assinatura e usar chave de idempotência.
4. Toda troca de status relevante deve registrar auditoria (`quem`, `quando`, `de`, `para`, `motivo`).

---

## 7) Stack Tecnológica (MVP)

### Backend (requirements.txt)

```txt
Django==6.0.1
gunicorn==21.2.0
psycopg[binary]==3.1.18
python-decouple==3.8
whitenoise==6.6.0
redis==5.0.1
mercadopago==2.2.1
Pillow==10.2.0
```

### Frontend (sem npm)

| Ferramenta         | Versão | Entrega                            | Instalação             |
| ------------------ | ------ | ---------------------------------- | ---------------------- |
| **Tailwind CSS 4** | 4.x    | Estilização utility-first          | CLI standalone binário |
| **HTMX**           | 2.x    | Interatividade server-side (14 kb) | Static file local      |
| **Vanilla JS**     | —      | Apenas animações pontuais de UX    | Static file local      |

### Tailwind 4 — Configuração no projeto

- Binário: `tailwindcss.exe` (Windows) ou download da release oficial.
- Sem `tailwind.config.js` — configuração CSS-first via `@theme` em `static/css/input.css`.
- Build: `./tailwindcss -i static/css/input.css -o static/css/output.css --watch --minify`.
- `@source` apontando para `templates/` e `apps/**/templates/` para detecção de classes.
- Paleta do projeto definida em `@theme` (cores `--color-solar-*`, `--color-night-*`).

### Estrutura de arquivos estáticos

```text
static/
├── css/
│   ├── input.css       # Tailwind source (editar aqui)
│   └── output.css      # Tailwind compiled (não editar)
├── js/
│   ├── htmx.min.js     # HTMX 2.x local
│   └── main.js         # JS mínimo para UX
├── images/
└── fonts/
```

### Sem obrigatoriedade no MVP

- DRF
- SPA frontend
- Celery
- SendGrid
- Node.js / npm

Esses itens podem ser avaliados em **pós-MVP** por ADR.

---

## 8) Roadmap de 16 Semanas

## Semanas 1-2 — Fundação

- Setup Django 6 com settings modularizados.
- Setup de autenticação, permissões e trilha de auditoria.
- Configurar Tailwind CSS 4 CLI standalone + `input.css` com `@theme` e `@source`.
- Configurar HTMX 2.x como static file + CSRF header no `base.html`.
- Template base (`base.html`) com Tailwind + HTMX + partials.
- Definição formal do fluxo e estados do negócio.

## Semanas 3-4 — CRM + Catálogo

- `crm`: leads, origem, pipeline.
- `catalog`: fornecedores, catálogo de produtos, `SolarConfig`.
- Admin editável para parâmetros de dimensionamento e precificação.

## Semanas 5-6 — Vendas (Propostas + Dimensionamento)

- `sales`: proposta vinculada ao catálogo, dimensionamento híbrido.
- Motor de precificação com trava de margem (R$/Wp mínimo).
- Dashboard de simulação interativo (HTMX).
- Saída WhatsApp (botão "Copiar resumo") e fluxo de assinatura digital.
- Telas templates-first com HTMX.

## Semanas 7-8 — Engenharia

- vistoria técnica, dados de consumo e dimensionamento final.
- documentação de homologação.

## Semanas 9-10 — Faturamento (Gate)

- emissão de cobrança de entrada.
- integração de pagamento e webhook com idempotência.
- transição para `ReadyToInstall` condicionada a entrada paga.

## Semanas 11-12 — Instalação

- ordem de serviço e checklist de execução.
- comissionamento e aceite.

## Semanas 11-12 — Instalação

- ordem de serviço e checklist de execução.
- comissionamento e aceite.

## Semanas 13-14 — Pós-venda/O&M

- abertura e gestão de chamados.
- planos de manutenção preventiva e corretiva.

## Semanas 15-16 — Estoque + Integrações

- kits e itens críticos por obra.
- baixa e reserva de estoque por ordem de serviço.
- Integração com APIs de fornecedores (catálogo automático).
- PDF profissional de proposta (WeasyPrint).

## Semanas 17-18 — Hardening e Go-live

- segurança, testes, monitoramento e backup.
- UAT, treinamento e virada assistida.

---

## 9) Segurança e Compliance (LGPD)

- HTTPS obrigatório em produção.
- CSRF habilitado em formulários e endpoints internos.
- Proteção de sessão (`SESSION_COOKIE_SECURE`, `HTTPONLY`, `SAMESITE`).
- Minimização de dados pessoais e política de retenção.
- Auditoria de acessos e alterações sensíveis.
- Backup com teste de restauração e revisão periódica.

---

## 10) Critérios de Aceite do MVP

1. Fluxo completo operacional até `Installed` respeitando gate financeiro.
2. Bloqueio técnico comprovado para instalação sem entrada paga confirmada.
3. Dashboard com KPIs mínimos: conversão, prazo de engenharia, prazo de instalação, inadimplência de entrada, SLA de suporte.
4. Log de auditoria ativo para mudanças de status.

---

## 11) Próximos Passos Imediatos

1. Criar estrutura base de projeto Django.
2. Implementar modelos e estados de `crm`, `sales`, `engineering`, `billing`.
3. Implementar regra de `ReadyToInstall` condicionada a entrada paga.
4. Subir primeiro ciclo de telas templates-first com HTMX.
5. Iniciar testes de fluxo ponta a ponta com dados de homologação.
