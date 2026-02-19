---
applyTo: "static/css/**"
---

# Instruções para arquivos CSS (Tailwind 4)

## Regra principal

- **Nunca editar `output.css`** — é gerado automaticamente pelo CLI do Tailwind.
- Toda customização vai no **`input.css`** usando a sintaxe CSS-first do Tailwind 4.

## Compilação

```bash
./tailwindcss -i static/css/input.css -o static/css/output.css --watch --minify
```

## Customização via `@theme`

Adicionar novas variáveis de design **apenas** dentro do bloco `@theme`:

```css
@theme {
    --color-nome: #hex;
    --font-nome: "Fonte", sans-serif;
    --breakpoint-nome: 1024px;
}
```

## `@source` — Detecção de classes

Manter atualizado quando criar novos diretórios de templates:

```css
@source "../../templates";
@source "../../apps/**/templates";
```

Se criar um diretório de templates fora do padrão, adicionar novo `@source`.

## `@utility` — Componentes reutilizáveis

Criar `@utility` **apenas** quando um padrão se repete 3+ vezes nos templates:

```css
@utility btn-primary {
    @apply rounded-lg bg-solar-500 px-4 py-2 text-sm font-semibold
           text-night-900 hover:bg-solar-600 transition;
}
```

## Anti-padrões

- ❌ Nunca escrever CSS "vanilla" puro neste projeto
- ❌ Nunca importar bibliotecas CSS externas sem ADR
- ❌ Nunca usar `!important` — reestruturar as classes Tailwind
- ❌ Nunca criar `@variant` sem documentar o caso de uso
