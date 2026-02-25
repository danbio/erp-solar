"""
Management command: expire_proposals

Marca como EXPIRED todas as propostas com valid_until anterior a hoje
que ainda estejam em status ativo (DRAFT, AWAITING_APPROVAL ou SENT).

Uso:
    python manage.py expire_proposals

Ideal para execução diária via cron ou agendador de tarefas:
    0 3 * * * /caminho/para/venv/bin/python manage.py expire_proposals
"""

from django.core.management.base import BaseCommand

from apps.sales.models import Proposal


class Command(BaseCommand):
    help = "Expira propostas com valid_until anterior a hoje."

    def handle(self, *args, **options):
        count = Proposal.check_and_expire()
        if count:
            self.stdout.write(
                self.style.SUCCESS(f"{count} proposta(s) expirada(s) com sucesso.")
            )
        else:
            self.stdout.write("Nenhuma proposta expirada.")
