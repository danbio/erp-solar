"""
Management command: seed_prices
================================

Atualiza ``cost_price``, ``sale_price`` e ``last_price_update`` para os produtos
do catálogo com base em pesquisa de mercado (julho/2025).

Fontes de referência por grupo:
  • Módulos Astronergy N-type
      - Astronergy 575W bifacial (loja oficial SOLAR BRASIL no ML):
        R$ 737,50 – R$ 799,00/unidade
      - Hanersun 585W N-type TOPCon: R$ 720,00/unidade (ML)
      - Escalonamento +1,5 % por cada 5 W de potência extra
  • Inversores Intelbras on-grid
      - IONS Ongrid 5kW: R$ 2.900,00 (ML, anúncio "Ions Intelbraz")
      - EGT 2500 Pro 2,5 kW: R$ 2.534,00 (ML, Intelbras oficial)
      - EGT 3600 Pro 3,6 kW: R$ 2.131,00 (ML, revendedor)
      - Escalonamento linear para IONS e RGT com base nessas âncoras

cost_price   = preço que a empresa paga ao distribuidor (≈ 75 % do varejo ML)
sale_price   = preço de tabela sugerido para o cliente final (= valor de varejo)
Margem bruta implícita: ≈ 25 %

Uso:
    python manage.py seed_prices              # aplica as atualizações
    python manage.py seed_prices --dry-run    # apenas exibe, não salva
    python manage.py seed_prices --force      # sobrescreve preços já existentes
"""

from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.catalog.models import Product

# ---------------------------------------------------------------------------
# Tabela de precificação  (brand, fragmento do model_name, power_w mínimo,
#                          cost_price, sale_price)
# Regra de match:  brand (icontains)  +  model_fragment (icontains)
#                  +  power_w exato (se fornecido)
# ---------------------------------------------------------------------------

PRICE_MAP = [
    # ── Módulos solares ───────────────────────────────────────────────────
    # EMSS-585B NTYPE 585W – Intelbras (brand no BD = 'Intelbras')
    # Ref.: Hanersun 585W N-type TOPCon @ R$720/un (ML jul/2025)
    {
        "brand": "Intelbras",
        "model_fragment": "EMSS-585B",
        "power_w": 585,
        "cost_price": Decimal("555.00"),
        "sale_price": Decimal("740.00"),
        "note": "Ref.: Hanersun 585W N-type TOPCon @ R$720 ML jul/2025",
    },
    # ASTRONERGY CHSM66RN(DG)/F-BH 630W (2 variantes no BD, mesma potência)
    # Ref.: Astronergy 575W @ R$737-780 ML + escalonamento +8 % p/ 630W
    {
        "brand": "ASTRONERGY",
        "model_fragment": "CHSM66RN",
        "power_w": 630,
        "cost_price": Decimal("645.00"),
        "sale_price": Decimal("860.00"),
        "note": "Ref.: Astronergy 575W @ R$737-780 ML + escalonamento para 630W",
    },
    # ── Inversores Intelbras IONS ─────────────────────────────────────────
    # IONS-5K M5 (5000W) – on-grid monofásico
    # Ref.: ML "Inversor Solar Ongrid 5.000w Ions Intelbraz" R$2.900
    {
        "brand": "Intelbras",
        "model_fragment": "IONS-5K",
        "power_w": None,
        "cost_price": Decimal("2175.00"),
        "sale_price": Decimal("2900.00"),
        "note": "Ref.: ML anúncio IONS 5K on-grid R$2.900 (revendedor)",
    },
    # IONS-6K M5 AFCI (6000W)
    {
        "brand": "Intelbras",
        "model_fragment": "IONS-6K",
        "power_w": None,
        "cost_price": Decimal("2475.00"),
        "sale_price": Decimal("3300.00"),
        "note": "Ref.: escalonamento IONS-5K (+13 %); estimativa de mercado",
    },
    # IONS-8K M7 (8000W) – sem AFCI
    # exclude_fragment evita colisão com 'IONS-8K M7 AFCI' (substring idêntica)
    {
        "brand": "Intelbras",
        "model_fragment": "IONS-8K M7",
        "exclude_fragment": "AFCI",
        "power_w": None,
        "cost_price": Decimal("2925.00"),
        "sale_price": Decimal("3900.00"),
        "note": "Ref.: escalonamento IONS-5K (+34 %); estimativa de mercado",
    },
    # IONS-8K M7 AFCI (8000W) – com AFCI
    {
        "brand": "Intelbras",
        "model_fragment": "IONS-8K M7 AFCI",
        "power_w": None,
        "cost_price": Decimal("3075.00"),
        "sale_price": Decimal("4100.00"),
        "note": "Ref.: IONS-8K M7 +5 % premium AFCI",
    },
    # IONS-10K M7 AFCI (10000W)
    {
        "brand": "Intelbras",
        "model_fragment": "IONS-10K",
        "power_w": None,
        "cost_price": Decimal("3525.00"),
        "sale_price": Decimal("4700.00"),
        "note": "Ref.: escalonamento IONS-5K (+62 %); estimativa de mercado",
    },
    # ── Inversores Intelbras EGT ──────────────────────────────────────────
    # EGT-10000-PRO-G2 (10000W) – on-grid EGT série Pro G2
    # Ref.: EGT 2500 Pro R$2.534; EGT 3600 Pro R$2.131 → 10kW estimado
    {
        "brand": "Intelbras",
        "model_fragment": "EGT-10000",
        "power_w": None,
        "cost_price": Decimal("3900.00"),
        "sale_price": Decimal("5200.00"),
        "note": "Ref.: EGT 2500 Pro R$2.534 ML; escalonamento para 10kW",
    },
    # ── Inversores Intelbras RGT ──────────────────────────────────────────
    # RGT 3K 220V (3000W)
    {
        "brand": "Intelbras",
        "model_fragment": "RGT 3K",
        "power_w": None,
        "cost_price": Decimal("1575.00"),
        "sale_price": Decimal("2100.00"),
        "note": "Ref.: estimativa baseada em EGT 2500 Pro R$2.534; RGT<EGT nesse range",
    },
    # RGT 6K 220V (6000W)
    {
        "brand": "Intelbras",
        "model_fragment": "RGT 6K",
        "power_w": None,
        "cost_price": Decimal("2550.00"),
        "sale_price": Decimal("3400.00"),
        "note": "Ref.: escalonamento RGT-3K; estimativa de mercado",
    },
    # RGT 8K 220V (8000W)
    {
        "brand": "Intelbras",
        "model_fragment": "RGT 8K",
        "power_w": None,
        "cost_price": Decimal("3225.00"),
        "sale_price": Decimal("4300.00"),
        "note": "Ref.: escalonamento RGT-6K; estimativa de mercado",
    },
    # RGT-M 5K 220V AFCI (5000W)
    {
        "brand": "Intelbras",
        "model_fragment": "RGT-M 5K",
        "power_w": None,
        "cost_price": Decimal("2213.00"),
        "sale_price": Decimal("2950.00"),
        "note": "Ref.: entre RGT-3K e RGT-6K; +AFCI premium",
    },
    # RGT-M 10K 220V AFCI (10000W)
    {
        "brand": "Intelbras",
        "model_fragment": "RGT-M 10K",
        "power_w": None,
        "cost_price": Decimal("3825.00"),
        "sale_price": Decimal("5100.00"),
        "note": "Ref.: escalonamento RGT-8K; +AFCI premium",
    },
]


class Command(BaseCommand):
    help = (
        "Atualiza cost_price / sale_price dos produtos com base em pesquisa "
        "de mercado (ML + distribuidores, julho/2025)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Exibe o que seria atualizado sem gravar no banco.",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Sobrescreve produtos que já possuem preço cadastrado.",
        )

    def handle(self, *args, **options):
        dry_run: bool = options["dry_run"]
        force: bool = options["force"]
        today = date.today()

        if dry_run:
            self.stdout.write(
                self.style.WARNING("=== DRY-RUN — nenhuma alteração será salva ===\n")
            )

        updated = 0
        skipped = 0
        not_found = 0

        for entry in PRICE_MAP:
            brand = entry["brand"]
            fragment = entry["model_fragment"]
            power_w = entry.get("power_w")
            cost = entry["cost_price"]
            sale = entry["sale_price"]
            note = entry["note"]

            qs = Product.objects.filter(
                brand__icontains=brand,
                model_name__icontains=fragment,
            )
            if power_w is not None:
                qs = qs.filter(power_w=power_w)
            if entry.get("exclude_fragment"):
                qs = qs.exclude(model_name__icontains=entry["exclude_fragment"])

            if not qs.exists():
                self.stdout.write(
                    self.style.ERROR(
                        f"  ✗ NÃO ENCONTRADO — brand='{brand}' modelo contém '{fragment}'"
                        + (f" power_w={power_w}" if power_w else "")
                    )
                )
                not_found += 1
                continue

            for product in qs:
                has_price = product.cost_price is not None

                if has_price and not force:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  ⚠ IGNORADO  (já tem preço) — {product.brand} {product.model_name} "
                            f"[cost={product.cost_price}, sale={product.sale_price}]"
                        )
                    )
                    skipped += 1
                    continue

                action = "ATUALIZARIA" if dry_run else "ATUALIZADO "
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  ✓ {action} — {product.brand} {product.model_name} "
                        f"({product.power_w}W) → cost=R${cost}, sale=R${sale}"
                    )
                )
                self.stdout.write(f"       Fonte: {note}")

                if not dry_run:
                    product.cost_price = cost
                    product.sale_price = sale
                    product.last_price_update = today
                    product.save(
                        update_fields=["cost_price", "sale_price", "last_price_update"]
                    )

                updated += 1

        # ── Resumo ───────────────────────────────────────────────────────────
        self.stdout.write("\n" + "─" * 60)
        if dry_run:
            self.stdout.write(
                self.style.WARNING(f"  DRY-RUN — seriam atualizados: {updated}")
            )
        else:
            self.stdout.write(self.style.SUCCESS(f"  Atualizados:   {updated}"))
        self.stdout.write(
            f"  Ignorados:     {skipped}  (use --force para sobrescrever)"
        )
        self.stdout.write(f"  Não encontrados: {not_found}")
        self.stdout.write("─" * 60)
