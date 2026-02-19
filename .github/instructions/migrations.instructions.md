---
applyTo: "**/migrations/**"
---

# Instruções para Migrations Django

## Regra principal

- **Nunca editar migrations manualmente** sem necessidade absoluta.
- Migrations são geradas pelo `python manage.py makemigrations`.

## Quando sugerir alterações de modelo

- Sempre gerar o comando `makemigrations` correspondente.
- Verificar se a migration não quebra dados existentes.
- Para campos novos obrigatórios, definir `default` ou tornar nullable temporariamente.

## Padrão de nomenclatura

- Django gera nomes automáticos (`0001_initial`, `0002_alter_...`).
- Não renomear migrations sem motivo — pode quebrar a cadeia.

## Migrations de dados

Para migrações que manipulam dados (data migrations), usar `RunPython`:

```python
from django.db import migrations

def migrate_data(apps, schema_editor):
    Model = apps.get_model("app_name", "ModelName")
    # lógica de migração

class Migration(migrations.Migration):
    dependencies = [("app_name", "0001_initial")]
    operations = [migrations.RunPython(migrate_data, migrations.RunPython.noop)]
```

## Anti-padrões

- ❌ Nunca deletar migrations que já foram aplicadas em produção
- ❌ Nunca editar uma migration já commitada sem squash
- ❌ Nunca usar `migrate --fake` sem entender as consequências
