"""
Template tag para ícones SVG Intelbras.

Uso:
    {% load icons %}
    {% icon "editar" %}
    {% icon "confirmacao" css_class="h-6 w-6 text-success" %}
    {% icon "alerta" css_class="h-5 w-5 text-warning" aria_label="Atenção" %}

Os ícones ficam em static/fonts/icons/<nome>.svg.
Variantes disponíveis: sem sufixo (filled) e _linha (outline).
O fill="currentColor" é injetado automaticamente — use text-* do Tailwind para colorir.
"""

import re
from pathlib import Path

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def icon(name: str, css_class: str = "h-5 w-5", aria_label: str = "") -> str:
    """
    Renderiza um ícone SVG Intelbras inline.

    Args:
        name: Nome do arquivo SVG sem extensão (ex: "editar", "confirmacao_linha").
        css_class: Classes Tailwind aplicadas ao <svg>. Padrão: "h-5 w-5".
        aria_label: Texto acessível. Se vazio, aplica aria-hidden="true".

    Returns:
        SVG inline seguro como mark_safe.
    """
    svg_path = Path(settings.BASE_DIR) / "static" / "fonts" / "icons" / f"{name}.svg"

    try:
        content = svg_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return mark_safe(
            f'<!-- icon "{name}" não encontrado em static/fonts/icons/ -->'
        )

    aria_attrs = (
        f' aria-label="{aria_label}" role="img"'
        if aria_label
        else ' aria-hidden="true"'
    )

    # Injeta class, fill e acessibilidade no elemento <svg> raiz
    content = re.sub(
        r"<svg\b",
        f'<svg class="{css_class}" fill="currentColor"{aria_attrs}',
        content,
        count=1,
    )

    return mark_safe(content)
