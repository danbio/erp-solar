"""Template filters utilitários para o projeto."""

from django import template

register = template.Library()

# Mapeamento centralizado de todos os status da aplicação para labels legíveis.
# Mantido aqui para evitar dependência circular com os models de cada app.
_STATUS_LABELS: dict[str, str] = {
    # CRM – Lead
    "lead": "Lead",
    "qualified": "Qualificado",
    "proposal_sent": "Proposta Enviada",
    "won": "Ganho",
    "lost": "Perdido",
    # Sales – Proposta
    "draft": "Rascunho",
    "awaiting_approval": "Aguardando Aprovação",
    "sent": "Enviada",
    "accepted": "Aceita",
    "rejected": "Rejeitada",
    "expired": "Expirada",
    # Sales – Contrato
    "engineering": "Engenharia",
    "invoiced": "Faturado",
    "ready_to_install": "Pronto p/ Instalação",
    "installed": "Instalado",
    "cancelled": "Cancelado",
    # Installation – OS
    "scheduled": "Agendada",
    "in_progress": "Em Execução",
    "commissioned": "Comissionada",
    "completed": "Concluída",
    # Billing – Fatura
    "paid": "Paga",
    "overdue": "Vencida",
    # Pagamento de entrada
    "pending": "Pendente",
    "confirmed": "Confirmado",
    "failed": "Falhou",
}


@register.filter
def status_label(value: str) -> str:
    """Converte um valor bruto de status no label legível em português.

    Uso: {{ log.from_status|status_label }}
    Fallback: retorna o próprio valor se não houver mapeamento.
    """
    if not value:
        return value
    return _STATUS_LABELS.get(str(value), str(value).replace("_", " ").title())


@register.filter
def split(value, delimiter=","):
    """Divide uma string pelo delimitador especificado.

    Uso: {{ "a,b,c"|split:"," }}
    """
    if not value:
        return []
    return [item.strip() for item in str(value).split(delimiter)]
