---
name: django-app-scaffold
description: "Cria uma nova app Django completa com todas as convenções do projeto ERP Solar."
---

# Skill: Scaffold de App Django

Cria uma nova app Django seguindo todas as convenções do projeto.

## Parâmetros

- `app_name`: nome da app (singular, snake_case)
- `models`: lista de models a criar (opcional)
- `needs_htmx`: se precisa de partials HTMX (default: true)

## Passos

1. Criar estrutura de diretórios:

   ```
   apps/<app_name>/
   ├── __init__.py
   ├── admin.py
   ├── apps.py
   ├── forms.py
   ├── models.py
   ├── services.py      (se lógica complexa)
   ├── urls.py
   ├── views.py
   ├── tests/
   │   ├── __init__.py
   │   ├── test_models.py
   │   ├── test_views.py
   │   └── test_forms.py
   └── templates/
       └── <app_name>/
           ├── list.html
           ├── detail.html
           ├── form.html
           └── partials/
               ├── _row.html
               └── _card.html
   ```

2. Gerar `apps.py`:

   ```python
   from django.apps import AppConfig


   class <AppName>Config(AppConfig):
       default_auto_field = "django.db.models.BigAutoField"
       name = "apps.<app_name>"
       verbose_name = "<Nome em Português>"
   ```

3. Gerar `models.py` com `AuditModelMixin`:

   ```python
   from django.db import models
   from apps.core.models import AuditModelMixin


   class <ModelName>(AuditModelMixin, models.Model):
       # campos...

       class Meta:
           verbose_name = "<nome em pt-br>"
           verbose_name_plural = "<nome plural em pt-br>"
           ordering = ["-created_at"]

       def __str__(self):
           return self.name
   ```

4. Gerar `urls.py` com namespace:

   ```python
   from django.urls import path
   from . import views

   app_name = "<app_name>"

   urlpatterns = [
       path("", views.<Model>ListView.as_view(), name="list"),
       path("<int:pk>/", views.<Model>DetailView.as_view(), name="detail"),
       path("novo/", views.<Model>CreateView.as_view(), name="create"),
       path("<int:pk>/editar/", views.<Model>UpdateView.as_view(), name="update"),
   ]
   ```

5. Gerar `views.py` com CBV e suporte HTMX:

   ```python
   from django.contrib.auth.mixins import LoginRequiredMixin
   from django.views.generic import ListView, DetailView, CreateView, UpdateView

   class <Model>ListView(LoginRequiredMixin, ListView):
       model = <Model>
       paginate_by = 20

       def get_template_names(self):
           if self.request.headers.get("HX-Request"):
               return ["<app_name>/partials/_list.html"]
           return ["<app_name>/list.html"]
   ```

6. Registrar em `config/settings/base.py` → `INSTALLED_APPS`:

   ```python
   "apps.<app_name>",
   ```

7. Adicionar em `config/urls.py`:

   ```python
   path("<app_name>/", include("apps.<app_name>.urls")),
   ```

8. Rodar:
   ```bash
   python manage.py makemigrations <app_name>
   python manage.py migrate
   python manage.py check
   ```
