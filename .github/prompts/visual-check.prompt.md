---
description: "Validação visual de uma página do ERP Solar usando Playwright no browser."
mode: agent
---

# Validação Visual com Playwright

Valide visualmente a página `${{url}}` do ERP Solar.

## Pré-requisitos

O servidor de desenvolvimento deve estar rodando:

```bash
python manage.py runserver
```

## Passos

1. **Navegar** para `${{url}}` (default: `http://localhost:8000/`)
2. **Snapshot** acessível da página (`browser_snapshot`)
3. **Validar** contra os padrões visuais do projeto:

### Checklist visual

- [ ] Navbar presente com logo/brand `solar-500`?
- [ ] Estrutura de layout: header + content + footer?
- [ ] Paleta correta: `solar-*` para ações primárias, `night-*` para texto?
- [ ] Tabelas/cards com bordas `rounded-xl`, `shadow-sm`?
- [ ] Badges de status com cores semânticas (green/gray/red/yellow)?
- [ ] Formulários com labels, validação e botão de submit estilizado?
- [ ] Responsividade: testar em viewport mobile (375px) e desktop (1280px)?
- [ ] HTMX: interações dinâmicas funcionando (click, submit, swap)?
- [ ] Acessibilidade: labels em inputs, aria-labels em ícones, focus rings?
- [ ] Flash messages visíveis e estilizadas?

### Se encontrar problemas

4. **Documentar** o problema: elemento, estado esperado vs. encontrado
5. **Sugerir** correção com classes Tailwind ou atributos HTMX específicos

## Formato de saída

```
✅ [Critério] — OK
⚠️ [Critério] — Problema encontrado: descrição
   Correção: ...
```
