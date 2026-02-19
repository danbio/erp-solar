---
applyTo: "**/views.py"
---

# Instruções para Views Django

## Estilo de views

- **Preferir Class-Based Views (CBV)**: `ListView`, `CreateView`, `UpdateView`, `DetailView`
- Views funcionais apenas para ações simples ou endpoints HTMX pontuais
- Sempre usar mixins de autenticação: `LoginRequiredMixin`, `PermissionRequiredMixin`

## Padrão HTMX

Toda view que serve tanto navegação normal quanto HTMX deve implementar:

```python
def get_template_names(self):
    if self.request.headers.get("HX-Request"):
        return ["<app>/partials/<partial>.html"]
    return ["<app>/<full_page>.html"]
```

Ou retornar partial diretamente para views exclusivamente HTMX:

```python
def post(self, request, *args, **kwargs):
    # processar ação
    return render(request, "<app>/partials/<result>.html", context)
```

## Validação e lógica

- Usar Django Forms para **toda** validação de entrada — nunca validar manualmente no `post()`
- Lógica de negócio complexa deve estar em `services.py` ou model methods — não na view
- Views são orquestradores: recebem request → validam form → chamam lógica → retornam response

## Transições de status

Para ações que alteram status de negócio:

1. Verificar permissão do usuário
2. Chamar `model.can_transition_to(new_status)` 
3. Se válido, executar transição e registrar auditoria
4. Retornar partial atualizado (HTMX) ou redirect (navegação normal)

## Anti-padrões

- ❌ Não retornar JsonResponse (sem DRF no MVP) — retornar HTML sempre
- ❌ Não fazer queries no template — preparar tudo no context da view
- ❌ Não misturar lógica de múltiplas entidades numa única view
- ❌ Não acessar `request.POST` diretamente — usar form.cleaned_data
