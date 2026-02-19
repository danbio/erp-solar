---
description: "Roda todas as verificações de qualidade: check, testes, migrations e lint."
mode: agent
---

# Verificação Completa do Projeto

Execute todas as verificações de qualidade do projeto ERP Solar.

## Comandos a executar (em ordem)

### 1. Django System Check
```bash
python manage.py check --deploy
```
Deve retornar 0 erros. Alertas são aceitáveis mas devem ser listados.

### 2. Migrations
```bash
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
```
Todas as migrations aplicadas? Nenhuma migration pendente?

### 3. Testes
```bash
python manage.py test --verbosity=2
```
Todos os testes devem passar. Listar cobertura por app.

### 4. Compilação Tailwind
```bash
.\tailwindcss.exe -i static/css/input.css -o static/css/output.css --minify
```
Deve compilar sem erros.

### 5. Verificações manuais
- [ ] `INSTALLED_APPS` inclui todas as apps em `apps/`?
- [ ] `config/urls.py` inclui todas as URLs?
- [ ] `.env` tem todas as variáveis do `.env.example`?
- [ ] `requirements.txt` está atualizado?

## Formato de saída

```
✅ Django check: 0 erros
✅ Migrations: todas aplicadas, nenhuma pendente
✅ Testes: X passaram, 0 falharam
✅ Tailwind: compilado (XXkb)
⚠️ Alertas: [listar se houver]
```
