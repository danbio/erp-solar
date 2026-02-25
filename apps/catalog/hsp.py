"""
Mapeamento de HSP (Horas de Sol Pleno) médio por estado e cidade brasileira.

Fonte: Atlas Brasileiro de Energia Solar — INPE / ABSOLAR.
Valores médios anuais conservadores para dimensionamento residencial.
"""

from decimal import Decimal

# ---------------------------------------------------------------------------
# Tabela por estado (UF)
# ---------------------------------------------------------------------------

HSP_POR_ESTADO: dict[str, Decimal] = {
    "AC": Decimal("4.60"),
    "AL": Decimal("5.50"),
    "AM": Decimal("4.50"),
    "AP": Decimal("4.50"),
    "BA": Decimal("5.50"),
    "CE": Decimal("5.70"),
    "DF": Decimal("5.55"),
    "ES": Decimal("5.00"),
    "GO": Decimal("5.40"),
    "MA": Decimal("5.20"),
    "MG": Decimal("5.30"),
    "MS": Decimal("5.40"),
    "MT": Decimal("5.45"),
    "PA": Decimal("4.80"),
    "PB": Decimal("5.60"),
    "PE": Decimal("5.50"),
    "PI": Decimal("5.70"),
    "PR": Decimal("4.80"),
    "RJ": Decimal("4.90"),
    "RN": Decimal("5.70"),
    "RO": Decimal("4.80"),
    "RR": Decimal("4.70"),
    "RS": Decimal("4.50"),
    "SC": Decimal("4.60"),
    "SE": Decimal("5.40"),
    "SP": Decimal("5.00"),
    "TO": Decimal("5.55"),
}


# ---------------------------------------------------------------------------
# Tabela refinada por cidade (ajuste fino sobre o estado)
# ---------------------------------------------------------------------------

HSP_POR_CIDADE: dict[str, Decimal] = {
    # Tocantins
    "gurupi": Decimal("5.60"),
    "palmas": Decimal("5.55"),
    "araguaina": Decimal("5.50"),
    "araguaína": Decimal("5.50"),
    "porto nacional": Decimal("5.55"),
    # Goiás / DF
    "goiania": Decimal("5.40"),
    "goiânia": Decimal("5.40"),
    "brasilia": Decimal("5.55"),
    "brasília": Decimal("5.55"),
    "anapolis": Decimal("5.38"),
    "anápolis": Decimal("5.38"),
    # Centro-Oeste
    "cuiaba": Decimal("5.45"),
    "cuiabá": Decimal("5.45"),
    "campo grande": Decimal("5.40"),
    "dourados": Decimal("5.35"),
    # Nordeste
    "fortaleza": Decimal("5.80"),
    "teresina": Decimal("5.75"),
    "natal": Decimal("5.85"),
    "joao pessoa": Decimal("5.70"),
    "joão pessoa": Decimal("5.70"),
    "recife": Decimal("5.60"),
    "maceio": Decimal("5.50"),
    "maceió": Decimal("5.50"),
    "aracaju": Decimal("5.45"),
    "salvador": Decimal("5.40"),
    "feira de santana": Decimal("5.40"),
    "imperatriz": Decimal("5.25"),
    # Norte
    "manaus": Decimal("4.50"),
    "belem": Decimal("4.80"),
    "belém": Decimal("4.80"),
    "santarem": Decimal("4.75"),
    "santarém": Decimal("4.75"),
    "macapa": Decimal("4.65"),
    "macapá": Decimal("4.65"),
    "porto velho": Decimal("4.85"),
    "rio branco": Decimal("4.65"),
    "boa vista": Decimal("4.75"),
    # Sudeste
    "sao paulo": Decimal("4.90"),
    "são paulo": Decimal("4.90"),
    "campinas": Decimal("4.95"),
    "ribeirão preto": Decimal("5.10"),
    "ribeirao preto": Decimal("5.10"),
    "sorocaba": Decimal("4.90"),
    "belo horizonte": Decimal("5.20"),
    "uberlandia": Decimal("5.30"),
    "uberlândia": Decimal("5.30"),
    "vitoria": Decimal("4.90"),
    "vitória": Decimal("4.90"),
    "rio de janeiro": Decimal("4.90"),
    "niteroi": Decimal("4.90"),
    "niterói": Decimal("4.90"),
    "campos dos goytacazes": Decimal("5.00"),
    # Sul
    "curitiba": Decimal("4.60"),
    "londrina": Decimal("4.75"),
    "maringa": Decimal("4.80"),
    "maringá": Decimal("4.80"),
    "florianopolis": Decimal("4.50"),
    "florianópolis": Decimal("4.50"),
    "joinville": Decimal("4.45"),
    "blumenau": Decimal("4.40"),
    "porto alegre": Decimal("4.30"),
    "caxias do sul": Decimal("4.20"),
    "pelotas": Decimal("4.25"),
}


def hsp_para_cidade(city_str: str) -> Decimal | None:
    """
    Retorna o HSP estimado para uma string de cidade/estado.

    Estratégia de busca (em ordem de prioridade):
    1. Normaliza a string para lowercase sem acentos (básico).
    2. Verifica match direto na tabela de cidades.
    3. Tenta extrair UF do padrão "Cidade - UF" ou "Cidade/UF".
    4. Fallback: lookup na tabela de estados pela UF extraída.

    Retorna None se não localizar nada.
    """
    if not city_str:
        return None

    text = city_str.strip()
    text_lower = text.lower()

    # 1. Match parcial em tabela de cidades
    for cidade, hsp in HSP_POR_CIDADE.items():
        if cidade in text_lower:
            return hsp

    # 2. Tentativa de extrair UF ("Gurupi - TO", "Gurupi/TO", "TO", "to")
    uf: str | None = None

    if " - " in text:
        candidate = text.split(" - ")[-1].strip().upper()
        if len(candidate) == 2:
            uf = candidate
    elif "/" in text:
        candidate = text.split("/")[-1].strip().upper()
        if len(candidate) == 2:
            uf = candidate
    else:
        # Últimos 2 caracteres podem ser UF
        candidate = text.strip()[-2:].upper()
        if candidate in HSP_POR_ESTADO:
            uf = candidate

    if uf and uf in HSP_POR_ESTADO:
        return HSP_POR_ESTADO[uf]

    return None
