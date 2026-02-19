# ☀ ERP Solar

ERP para empresa de energia solar — gestão ponta a ponta da operação.

**Fluxo oficial:**
`Lead → Venda → Engenharia → Faturamento → Instalação → Pós-venda/O&M`

## Stack

| Camada     | Tecnologia                 |
| ---------- | -------------------------- |
| Backend    | Django 6 (templates-first) |
| Frontend   | HTMX 2.x + Tailwind CSS 4  |
| Banco      | PostgreSQL (SQLite em dev) |
| Cache      | Redis                      |
| Pagamentos | Mercado Pago               |
| Deploy     | Gunicorn + WhiteNoise      |

## Setup rápido

```bash
# 1. Clonar e criar venv
git clone <repo> && cd ERP
python -m venv .venv
.venv\Scripts\activate      # Windows
source .venv/bin/activate    # Linux/macOS

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Configurar variáveis
cp .env.example .env
# Edite .env com suas credenciais

# 4. Rodar migrations
python manage.py migrate

# 5. Criar superusuário
python manage.py createsuperuser

# 6. Compilar Tailwind CSS (em outro terminal)
./tailwindcss -i static/css/input.css -o static/css/output.css --watch

# 7. Rodar servidor
python manage.py runserver
```

## Estrutura

```
ERP/
├── config/              # Configuração Django (settings, urls, wsgi)
├── apps/
│   ├── core/            # Home, institucional, healthcheck
│   ├── users/           # Autenticação, perfil, permissões
│   ├── crm/             # Lead, origem, funil (a implementar)
│   ├── sales/           # Oportunidade, proposta, contrato (a implementar)
│   ├── engineering/     # Vistoria, projeto, homologação (a implementar)
│   ├── billing/         # Cobrança, webhook, conciliação (a implementar)
│   ├── installation/    # Ordem de serviço, comissionamento (a implementar)
│   └── support_om/      # Chamados, SLA, manutenção (a implementar)
├── templates/           # Templates Django globais
├── static/              # CSS, JS, imagens, fontes
├── media/               # Uploads
└── manage.py
```

## Documentação

- [Plano do projeto](.github/project-plan.md)
- [Instruções para IA](.github/copilot-instructions.md)
