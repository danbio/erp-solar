---
applyTo: "**/test*.py"
---

# Instruções para Testes Django

## Framework

- Usar `django.test.TestCase` como base (banco transacional por teste)
- Nomenclatura: `test_<ação>_<cenário>_<resultado_esperado>`
- Exemplo: `test_qualify_lead_without_phone_raises_error`

## Organização

- Testes em `apps/<app>/tests/` com `__init__.py`
- Separar por camada: `test_models.py`, `test_views.py`, `test_services.py`
- Um `setUp()` por classe de teste — criar objetos mínimos necessários

## O que testar obrigatoriamente

1. **Gates de workflow**: transição sem entrada paga deve ser bloqueada
2. **Transições de status**: `can_transition_to()` deve rejeitar transições inválidas
3. **Permissões**: usuário sem role adequado não acessa views restritas
4. **Validação de forms**: campos obrigatórios, formatos, limites
5. **Webhooks**: assinatura inválida deve retornar 400, idempotência deve evitar duplicação

## Padrão de criação de objetos

Usar helpers ou factories no `setUp()`:

```python
def setUp(self):
    self.user = User.objects.create_user(
        username="vendedor1",
        password="testpass123",
        role=User.Role.SALES,
    )
    self.client.login(username="vendedor1", password="testpass123")
```

## Testes HTMX

Verificar que views retornam partial quando `HX-Request` está presente:

```python
def test_htmx_request_returns_partial(self):
    response = self.client.get(
        reverse("crm:lead-list"),
        HTTP_HX_REQUEST="true",
    )
    self.assertTemplateUsed(response, "crm/partials/lead_table.html")
```

## Anti-padrões

- ❌ Não testar implementação interna — testar comportamento
- ❌ Não depender de ordem de execução entre testes
- ❌ Não usar `print()` para debug — usar `self.assert*`
- ❌ Não criar fixtures globais — cada teste deve ser independente
