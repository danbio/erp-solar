"""
Management command: import_products_from_pdf
============================================

Importa produtos do catálogo a partir de datasheets PDF organizados em subpastas.

Estrutura esperada:
    <base_dir>/
        inversores/    → cria produtos com category=INVERTER
        modulos/       → cria produtos com category=PANEL

Uso:
    # Visualizar sem salvar (dry-run):
    python manage.py import_products_from_pdf --dry-run

    # Importar da pasta padrão (produtos/):
    python manage.py import_products_from_pdf

    # Importar de pasta personalizada:
    python manage.py import_products_from_pdf --path /caminho/para/pasta

Dependências:
    pypdf (já incluso no requirements.txt ou instale: pip install pypdf)
"""

import json
import os  # noqa: F401  (mantido para compatibilidade)
import re
import time
from pathlib import Path

from decouple import config as env_config
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    from google import genai as google_genai
    from google.genai import types as genai_types
except ImportError:
    google_genai = None
    genai_types = None


# ---------------------------------------------------------------------------
# Mapeamento de regex por tipo de campo
# ---------------------------------------------------------------------------

# Cada padrão retorna o primeiro grupo capturado.
# Para datasheets com duas colunas (dois modelos), pega o primeiro valor.

INVERTER_PATTERNS = {
    # Potência de saída CA em Watts (ex: "5000 W @ 40ºC" ou "(CA) 3000 W @")
    "power_w": re.compile(
        r"Potência(?:\s+máxima)?(?:\s+nominal)?\s+de\s+saída\s+(?:\(?CA\)?\s+)?"
        r"(\d[\d\s.]*?)\s*(?:W|VA)\s*@",
        re.IGNORECASE,
    ),
    # Potência máx. de entrada CC em kWp
    "max_dc_input_kwp": re.compile(
        r"Potência\s+máxima\s+de\s+entrada\s+(?:recomendada\s+)?(?:\(CC\)\s+)?(\d[\d.]*)\s*kWp",
        re.IGNORECASE,
    ),
    # Número de rastreadores/entradas MPPT
    "mppt_count": re.compile(
        r"(?:Número|Quantidade)\s+de\s+(?:rastreadores\s+|entradas\s+)?MPPT\s+(\d+)",
        re.IGNORECASE,
    ),
    # Faixa de tensão MPPT (ex: "40 - 560 V" ou "40-560 Vcc" ou "(CC) 40-560")
    "mppt_voltage": re.compile(
        r"Faixa\s+de\s+tensão\s+(?:do\s+)?MPPT\s+(?:\(?(?:Vcc|CC)\)?\s+)?(\d+)\s*[-–]\s*(\d+)",
        re.IGNORECASE,
    ),
    # Corrente máxima de entrada CC (primeiro valor, ex: "32 A")
    "max_input_current_a": re.compile(
        r"Corrente\s+(?:de\s+entrada\s+|máxima\s+de\s+entrada\s+)(?:máxima\s+)?(?:\(CC\)\s+)?(\d[\d.]*)\s*A",
        re.IGNORECASE,
    ),
    # Tensão nominal de saída CA (ex: "220 V / 240 V" ou "220 Vca")
    "output_voltage_v": re.compile(
        r"Tensão\s+nominal\s+de\s+saída\s+(?:CA\s+)?(\d+)\s*(?:Vca|V\b)",
        re.IGNORECASE,
    ),
    # Máxima eficiência (ex: "97.9 %" ou "98,1%")
    "efficiency": re.compile(
        r"Máxima\s+eficiência\s+([\d.,]+)\s*%",
        re.IGNORECASE,
    ),
    # Proteção IP (ex: "IP65" ou "IP65, IP66")
    "ip_protection": re.compile(
        r"(?:Índice de proteção|proteção|grau de proteção)\s+(IP\d+)",
        re.IGNORECASE,
    ),
    # Garantia (ex: "10 (dez) anos")
    "warranty_years": re.compile(
        r"Garantia.*?(\d+)\s*(?:\([^)]+\)\s*)?anos",
        re.IGNORECASE,
    ),
    # INMETRO
    "inmetro_registry": re.compile(
        r"(?:Número.*?INMETRO|INMETRO)\s+([\d/]+)",
        re.IGNORECASE,
    ),
    # Fase (detectada por texto descritivo)
    "_phase": re.compile(
        r"Inversor\s+solar\s+(monofásico|bifásico|trifásico|three[- ]phase)",
        re.IGNORECASE,
    ),
}

PANEL_PATTERNS = {
    # Potência máxima em STC (ex: "585 W")
    "power_w": re.compile(
        r"Potência\s+máxima\s+([\d.,]+)\s*W(?!\s*p)",
        re.IGNORECASE,
    ),
    # Tensão circuito aberto Voc
    "voc_v": re.compile(
        r"Tensão\s+(?:de\s+)?circuito\s+aberto\s+([\d.,]+)\s*V",
        re.IGNORECASE,
    ),
    # Tensão máxima de operação Vmp (STC, linha antes do NMOT)
    "vmp_v": re.compile(
        r"Tensão\s+máxima\s+de\s+operação\s+([\d.,]+)\s*V",
        re.IGNORECASE,
    ),
    # Corrente de curto-circuito Isc
    "isc_a": re.compile(
        r"Corrente\s+de\s+curto[-\s]?circuito\s+([\d.,]+)\s*A",
        re.IGNORECASE,
    ),
    # Corrente máxima de operação Imp
    "imp_a": re.compile(
        r"Corrente\s+máxima\s+de\s+operação\s+([\d.,]+)\s*A",
        re.IGNORECASE,
    ),
    # Eficiência do módulo
    "efficiency": re.compile(
        r"Eficiência\s+do\s+módulo\s+([\d.,]+)\s*%",
        re.IGNORECASE,
    ),
    # Coeficiente temperatura Pmax
    "temp_coeff_pmax": re.compile(
        r"Coeficiente\s+de\s+temperatura.*?Pmax\s*\)\s*(-[\d.,]+)\s*%",
        re.IGNORECASE,
    ),
    # Coeficiente temperatura Voc
    "temp_coeff_voc": re.compile(
        r"Coeficiente\s+de\s+temperatura\s+\(Voc\)\s*(-[\d.,]+)\s*%",
        re.IGNORECASE,
    ),
    # Coeficiente temperatura Isc
    "temp_coeff_isc": re.compile(
        r"Coeficiente\s+de\s+temperatura\s+\(Isc\)\s*\+?([\d.,]+)\s*%",
        re.IGNORECASE,
    ),
    # NMOT
    "nmot_c": re.compile(
        r"Temperatura\s+nominal\s+do\s+módulo\s+\(NMOT\)\s*(\d+)",
        re.IGNORECASE,
    ),
    # Tensão máxima do sistema
    "max_system_voltage_v": re.compile(
        r"Tensão\s+máxima\s+do\s+Sistema\s+(\d+)\s*Vcc",
        re.IGNORECASE,
    ),
    # Tipo de célula
    "cell_type": re.compile(
        r"Tipo\s+de\s+célula\s+(.+?)[\n\r]",
        re.IGNORECASE,
    ),
    # Número de células
    "cell_count": re.compile(
        r"Número\s+de\s+células\s+(\d+)",
        re.IGNORECASE,
    ),
    # Dimensões (ex: "2278 x 1134 x 30 mm")
    "dimensions_mm": re.compile(
        r"Dimensões\s+do\s+modul[oo]\s+\([^)]+\)\s*([\d]+\s*[xX×]\s*[\d]+\s*[xX×]\s*[\d]+)\s*mm",
        re.IGNORECASE,
    ),
    # Peso
    "weight_kg": re.compile(
        r"Peso\s+([\d.,]+)\s*kg",
        re.IGNORECASE,
    ),
    # Garantia de produto (ex: "15 anos")
    "warranty_years": re.compile(
        r"Garantia\s+de\s+produto\s+(\d+)\s*anos",
        re.IGNORECASE,
    ),
    # Garantia de desempenho (ex: "30 anos")
    "warranty_performance_years": re.compile(
        r"Garantia\s+de\s+desempenho.*?(\d+)\s*anos",
        re.IGNORECASE,
    ),
    # INMETRO
    "inmetro_registry": re.compile(
        r"(?:Certificado|Número.*?INMETRO|INMETRO)\s+([\d/]+)",
        re.IGNORECASE,
    ),
}


# ---------------------------------------------------------------------------
# Helpers de parse
# ---------------------------------------------------------------------------


def _to_decimal(value: str) -> float | None:
    """Normaliza separadores decimais e converte para float."""
    if not value:
        return None
    try:
        return float(value.strip().replace(",", "."))
    except ValueError:
        return None


def _detect_brand(text: str, filename: str) -> str:
    """Detecta a marca a partir do texto ou nome do arquivo."""
    text_lower = text.lower()
    filename_lower = filename.lower()
    if "astronergy" in filename_lower or "astronergy" in text_lower:
        return "Astronergy"
    if "intelbras" in text_lower or "renovigi" in text_lower:
        return "Intelbras"
    return "Intelbras"  # fallback


def _detect_model_from_text(text: str, filename_stem: str) -> str:
    """
    Usa o nome do arquivo (sem prefixo 'datasheet-') como identificador do modelo.
    Isso garante unicidade mesmo quando um PDF contém dois modelos.
    Remove sufixos de cópia como ' (1)', ' (2)' gerados por downloads duplicados.
    """
    stem = re.sub(r"^datasheet[-\s]*", "", filename_stem, flags=re.IGNORECASE).strip()
    # Remove sufixos de arquivo duplicado: " (1)", " (2)", etc.
    stem = re.sub(r"\s*\(\d+\)\s*$", "", stem).strip()
    return stem


def _power_from_filename(filename: str) -> int | None:
    """
    Extrai a potência nominal (W) do nome do arquivo do inversor.
    Mais confiável que o regex no PDF quando o datasheet é multi-modelo.

    Exemplos:
        'datasheet-IONS-10K M7 AFCI.pdf' → 10000
        'datasheet-RGT 3K 220V.pdf'       → 3000
        'datasheet-EGT-10000-PRO-G2.pdf'  → 10000
    """
    # Padrão "NK" ou "NKW" (ex: "5K", "10K", "5k", "10kW")
    m = re.search(r"[-\s_](\d+)[Kk][Ww]?\b", filename, re.IGNORECASE)
    if m:
        return int(m.group(1)) * 1000
    # Potência direta de 4-5 dígitos separada por hífen (ex: "EGT-10000-")
    m = re.search(r"-(\d{4,5})-", filename)
    if m:
        return int(m.group(1))
    return None


def _parse_inverter(text: str, filename: str) -> dict:
    """Extrai campos de especificação de um inversor."""
    data: dict = {}

    for field, pattern in INVERTER_PATTERNS.items():
        if field == "_phase":
            m = pattern.search(text)
            if m:
                phase_str = m.group(1).lower()
                if "mono" in phase_str:
                    data["phase_type"] = "single"
                elif "bi" in phase_str:
                    data["phase_type"] = "bi"
                else:
                    data["phase_type"] = "three"
            continue

        if field == "mppt_voltage":
            m = pattern.search(text)
            if m:
                data["mppt_voltage_min_v"] = int(m.group(1))
                data["mppt_voltage_max_v"] = int(m.group(2))
            continue

        m = pattern.search(text)
        if not m:
            continue

        raw = m.group(1).strip()

        if field in ("power_w",):
            val = _to_decimal(raw)
            if val is not None:
                data[field] = int(val)
        elif field in ("mppt_count", "output_voltage_v", "warranty_years"):
            val = _to_decimal(raw)
            if val is not None:
                data[field] = int(val)
        elif field in ("max_dc_input_kwp", "max_input_current_a", "efficiency"):
            data[field] = _to_decimal(raw)
        else:
            data[field] = raw

    # Sobrescrever power_w com valor do nome do arquivo — mais confiável
    # para datasheets que cobrem dois modelos (ex: IONS-5K M5 + IONS-6K M5).
    filename_power = _power_from_filename(filename)
    if filename_power is not None:
        data["power_w"] = filename_power

    return data


def _parse_panel(text: str, filename: str) -> dict:
    """Extrai campos de especificação de um módulo fotovoltaico."""
    data: dict = {}

    for field, pattern in PANEL_PATTERNS.items():
        m = pattern.search(text)
        if not m:
            continue

        raw = m.group(1).strip()

        if field == "power_w":
            val = _to_decimal(raw)
            if val is not None:
                data[field] = int(val)
        elif field in (
            "warranty_years",
            "warranty_performance_years",
            "cell_count",
            "nmot_c",
            "max_system_voltage_v",
        ):
            val = _to_decimal(raw)
            if val is not None:
                data[field] = int(val)
        elif field in ("voc_v", "vmp_v", "isc_a", "imp_a", "efficiency", "weight_kg"):
            data[field] = _to_decimal(raw)
        elif field in ("temp_coeff_pmax", "temp_coeff_voc"):
            val = _to_decimal(raw)
            if val is not None:
                # Converter de %/°C para decimal (ex: -0.29 → -0.0029)
                data[field] = round(val / 100, 6)
        elif field == "temp_coeff_isc":
            val = _to_decimal(raw)
            if val is not None:
                data[field] = round(val / 100, 6)
        elif field == "dimensions_mm":
            # Normalizar separadores para ×
            data[field] = re.sub(r"\s*[xX×]\s*", "×", raw)
        elif field == "cell_type":
            data[field] = raw.strip()
        else:
            data[field] = raw

    return data


def _extract_text(pdf_path: Path) -> str:
    """Extrai texto de todas as páginas do PDF. Retorna string vazia se falhar."""
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception:
        return ""


def _build_gemini_prompt(model_class) -> str:
    """Monta o prompt JSON para o Gemini extrair specs do datasheet."""
    from apps.catalog.models import Inverter

    if model_class is Inverter:
        fields = """
{
  "brand": "nome da marca (ex: Intelbras, Astronergy)",
  "model_name": "código/modelo do produto",
  "power_w": <int, potência nominal CA em Watts>,
  "max_dc_input_kwp": <float, potência máx. entrada CC em kWp>,
  "mppt_count": <int, número de rastreadores MPPT>,
  "mppt_voltage_min_v": <int, tensão mínima MPPT em V>,
  "mppt_voltage_max_v": <int, tensão máxima MPPT em V>,
  "max_input_current_a": <float, corrente máx. entrada CC em A>,
  "output_voltage_v": <int, tensão nominal saída CA em V>,
  "phase_type": "single | bi | three",
  "efficiency": <float, eficiência máxima em %>,
  "ip_protection": "IPxx",
  "warranty_years": <int, anos de garantia de produto>,
  "inmetro_registry": "número INMETRO"
}"""
    else:
        fields = """
{
  "brand": "nome da marca",
  "model_name": "código/modelo do produto",
  "power_w": <int, potência máxima STC em Watts>,
  "voc_v": <float, tensão circuito aberto Voc em V>,
  "vmp_v": <float, tensão máxima operação Vmp em V>,
  "isc_a": <float, corrente curto-circuito Isc em A>,
  "imp_a": <float, corrente máxima operação Imp em A>,
  "efficiency": <float, eficiência do módulo em %>,
  "temp_coeff_pmax": <float, coef. temperatura Pmax em %/°C, ex: -0.29>,
  "temp_coeff_voc": <float, coef. temperatura Voc em %/°C, ex: -0.24>,
  "temp_coeff_isc": <float, coef. temperatura Isc em %/°C, ex: 0.048>,
  "nmot_c": <int, NMOT em °C>,
  "max_system_voltage_v": <int, tensão máxima do sistema em V>,
  "cell_type": "tipo da célula (ex: Monocristalino PERC, TOPCon N-Type)",
  "cell_count": <int, número de células>,
  "dimensions_mm": "L×W×H em mm (ex: 2278×1134×30)",
  "weight_kg": <float, peso em kg>,
  "warranty_years": <int, garantia de produto em anos>,
  "warranty_performance_years": <int, garantia de desempenho em anos>,
  "inmetro_registry": "número INMETRO ou certificado"
}"""

    return (
        "Você é um extrator de dados técnicos de datasheets fotovoltaicos.\n"
        "Analise o PDF e retorne SOMENTE um objeto JSON válido com os campos abaixo.\n"
        "Use null para campos não encontrados. Não inclua texto fora do JSON.\n\n"
        f"Campos esperados:{fields}"
    )


def _parse_with_gemini(pdf_path: Path, model_class, stdout) -> dict | None:
    """
    Usa o Gemini 1.5 Flash para extrair specs de PDFs baseados em imagem.
    Envia o PDF como bytes inline — não usa Files API (sem quota).
    Requer GEMINI_API_KEY no .env.
    Retorna dict com 'brand', 'model_name' e 'spec', ou None em caso de falha.
    """
    api_key = env_config("GEMINI_API_KEY", default="")
    if not google_genai or not api_key:
        return None

    try:
        client = google_genai.Client(api_key=api_key)

        stdout.write("     🤖 Enviando para Gemini...")

        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()

        prompt = _build_gemini_prompt(model_class)

        max_retries = 3
        response = None
        for attempt in range(max_retries):
            try:
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=[
                        prompt,
                        genai_types.Part.from_bytes(
                            data=pdf_bytes, mime_type="application/pdf"
                        ),
                    ],
                    config={"response_mime_type": "application/json"},
                )
                break  # sucesso
            except Exception as e:
                err_str = str(e)
                # Extrair retryDelay da resposta de rate limit
                delay_match = re.search(r"retryDelay.*?(\d+)s", err_str)
                wait = int(delay_match.group(1)) + 5 if delay_match else 60
                if attempt < max_retries - 1 and (
                    "429" in err_str or "RESOURCE_EXHAUSTED" in err_str
                ):
                    stdout.write(
                        f"     ⏳ Rate limit — aguardando {wait}s antes de tentar novamente "
                        f"(tentativa {attempt + 1}/{max_retries})..."
                    )
                    time.sleep(wait)
                else:
                    raise
        if response is None:
            return None

        data = json.loads(response.text)

        # Separar brand/model_name do resto (spec fields)
        brand = data.pop("brand", None) or ""
        model_name = data.pop("model_name", None) or ""

        # Remover campos nulos
        spec = {k: v for k, v in data.items() if v is not None}

        # Coeficientes de temperatura: Gemini retorna em %/°C (ex: -0.29)
        # converter para decimal (ex: -0.0029)
        for coef_field in ("temp_coeff_pmax", "temp_coeff_voc", "temp_coeff_isc"):
            if coef_field in spec and isinstance(spec[coef_field], (int, float)):
                spec[coef_field] = round(spec[coef_field] / 100, 6)

        # Normalizar separadores em dimensions_mm
        if "dimensions_mm" in spec:
            spec["dimensions_mm"] = re.sub(
                r"\s*[xX×]\s*", "×", str(spec["dimensions_mm"])
            )

        return {"brand": brand, "model_name": model_name, "spec": spec}

    except Exception as exc:
        stdout.write(f"     ⚠ Gemini falhou: {exc}")
        return None


def _get_or_create_supplier(brand: str, stdout):
    """Busca ou cria o fornecedor correspondente à marca."""
    from apps.catalog.models import Supplier

    slug = slugify(brand)
    supplier, created = Supplier.objects.get_or_create(
        slug=slug,
        defaults={"name": brand},
    )
    if created:
        stdout.write(f"  → Fornecedor criado: {brand}")
    return supplier


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = (
        "Importa produtos do catálogo a partir de datasheets PDF. "
        "Esperado: <base_dir>/inversores/ e <base_dir>/modulos/"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default="produtos",
            help="Pasta raiz com subpastas 'inversores/' e 'modulos/'. "
            "Padrão: produtos/ (relativo à raiz do projeto).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Exibe o que seria importado sem salvar no banco.",
        )
        parser.add_argument(
            "--no-input",
            action="store_true",
            default=False,
            help="Não pede confirmação antes de salvar.",
        )

    def handle(self, *args, **options):
        if pypdf is None:
            raise CommandError("pypdf não está instalado. Execute: pip install pypdf")

        from apps.catalog.models import Inverter, SolarPanel  # import tardio

        base = Path(options["path"])
        if not base.is_absolute():
            # Relativo à pasta manage.py
            from django.conf import settings

            base = Path(settings.BASE_DIR) / options["path"]

        if not base.exists():
            raise CommandError(f"Pasta não encontrada: {base}")

        # Mapeia subpastas → modelo Django
        folder_map = {
            "inversores": Inverter,
            "modulos": SolarPanel,
        }

        results = []

        for subfolder_name, model_class in folder_map.items():
            # Busca case-insensitive
            subfolder = None
            for child in base.iterdir():
                if child.is_dir() and child.name.lower() == subfolder_name:
                    subfolder = child
                    break
            if subfolder is None:
                self.stderr.write(
                    self.style.WARNING(
                        f"Subpasta não encontrada: {base / subfolder_name}"
                    )
                )
                continue

            pdf_files = sorted(subfolder.glob("*.pdf"))
            self.stdout.write(
                self.style.SUCCESS(
                    f"\n📁 {subfolder.name}/ — {len(pdf_files)} PDFs encontrados"
                )
            )

            for pdf_path in pdf_files:
                # Ignorar manuais
                if "manual" in pdf_path.name.lower():
                    self.stdout.write(f"  ⏭  Pulando manual: {pdf_path.name}")
                    continue

                self.stdout.write(f"\n  📄 {pdf_path.name}")

                text = _extract_text(pdf_path)

                if not text.strip():
                    # Tentar extração via Gemini para PDFs baseados em imagem
                    gemini_result = _parse_with_gemini(
                        pdf_path, model_class, self.stdout
                    )
                    if gemini_result is None:
                        self.stderr.write(
                            self.style.WARNING(
                                "     ⚠ Sem texto extraível e Gemini indisponível "
                                "(defina GEMINI_API_KEY). Cadastre manualmente."
                            )
                        )
                        results.append(
                            {
                                "file": pdf_path.name,
                                "status": "skip_no_text",
                                "model_name": None,
                            }
                        )
                        continue

                    brand = gemini_result["brand"] or _detect_brand("", pdf_path.stem)
                    model_name = gemini_result["model_name"] or _detect_model_from_text(
                        "", pdf_path.stem
                    )
                    spec = gemini_result["spec"]
                    category_label = "Inversor" if model_class is Inverter else "Módulo"

                else:
                    brand = _detect_brand(text, pdf_path.stem)
                    model_name = _detect_model_from_text(text, pdf_path.stem)

                    if model_class is Inverter:
                        spec = _parse_inverter(text, pdf_path.stem)
                        category_label = "Inversor"
                    else:
                        spec = _parse_panel(text, pdf_path.stem)
                        category_label = "Módulo"

                result = {
                    "file": pdf_path.name,
                    "brand": brand,
                    "model_name": model_name,
                    "model_class": model_class,
                    "category_label": category_label,
                    "spec": spec,
                    "status": "ok",
                }
                results.append(result)

                # Exibe preview
                self._print_preview(brand, model_name, category_label, spec)

        if not results:
            self.stdout.write(self.style.WARNING("Nenhum produto encontrado."))
            return

        ok_results = [r for r in results if r["status"] == "ok"]
        skipped = [r for r in results if r["status"] != "ok"]

        self.stdout.write(
            f"\n{'=' * 60}\n"
            f"  Total: {len(results)} PDFs  |  "
            f"Para importar: {len(ok_results)}  |  "
            f"Pulados: {len(skipped)}\n"
            f"{'=' * 60}"
        )

        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING("\n⚠  Modo dry-run — nenhum dado foi salvo.")
            )
            return

        if not options["no_input"]:
            confirm = input("\nConfirmar importação? [s/N] ").strip().lower()
            if confirm != "s":
                self.stdout.write("Cancelado.")
                return

        # Salvar no banco
        created_count = 0
        updated_count = 0

        for r in ok_results:
            supplier = _get_or_create_supplier(r["brand"], self.stdout)
            spec = r["spec"].copy()
            ModelClass = r["model_class"]

            # Campos de identidade do produto
            lookup = {
                "supplier": supplier,
                "brand": r["brand"],
                "model_name": r["model_name"],
            }
            # Categoria é auto-preenchida pelo save() do modelo filho;
            # não precisamos (nem podemos) passá-la aqui.
            defaults = {**spec}

            product, created = ModelClass.objects.update_or_create(
                **lookup,
                defaults=defaults,
            )

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f"  ✅ Criado: {r['brand']} {r['model_name']}")
                )
            else:
                updated_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  🔄 Atualizado: {r['brand']} {r['model_name']}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Importação concluída: {created_count} criados, {updated_count} atualizados."
            )
        )

    def _print_preview(
        self, brand: str, model_name: str, category_label: str, spec: dict
    ):
        """Exibe os dados que seriam importados para um produto."""
        self.stdout.write(f"     Marca:    {brand}")
        self.stdout.write(f"     Modelo:   {model_name}")
        self.stdout.write(f"     Categoria:{category_label}")

        if not spec:
            self.stdout.write(
                self.style.WARNING("     ⚠ Nenhum campo técnico extraído.")
            )
            return

        field_labels = {
            "power_w": "Potência (W)",
            "max_dc_input_kwp": "Entrada máx. CC (kWp)",
            "mppt_count": "Nº MPPT",
            "mppt_voltage_min_v": "Tensão MPPT mín. (V)",
            "mppt_voltage_max_v": "Tensão MPPT máx. (V)",
            "max_input_current_a": "Corrente máx. entrada (A)",
            "output_voltage_v": "Tensão saída CA (V)",
            "phase_type": "Fase",
            "efficiency": "Eficiência (%)",
            "ip_protection": "IP",
            "warranty_years": "Garantia produto (anos)",
            "inmetro_registry": "INMETRO",
            "voc_v": "Voc (V)",
            "vmp_v": "Vmp (V)",
            "isc_a": "Isc (A)",
            "imp_a": "Imp (A)",
            "temp_coeff_pmax": "Coef. Pmax (%/°C)",
            "temp_coeff_voc": "Coef. Voc (%/°C)",
            "temp_coeff_isc": "Coef. Isc (%/°C)",
            "nmot_c": "NMOT (°C)",
            "max_system_voltage_v": "Tensão máx. sistema (V)",
            "cell_type": "Tipo célula",
            "cell_count": "Nº células",
            "dimensions_mm": "Dimensões (mm)",
            "weight_kg": "Peso (kg)",
            "warranty_performance_years": "Garantia desempenho (anos)",
        }

        for key, val in spec.items():
            label = field_labels.get(key, key)
            self.stdout.write(f"     {label:<30} {val}")
