"""Normalización de `applicant_city` (texto libre) a municipio y departamento DIVIPOLA.

Reglas de cruce, en orden:
1. Texto normalizado (sin tildes, mayúsculas, sin puntuación) + alias conocidos.
2. Nombre único en DIVIPOLA → "unico".
3. Nombre repetido en varios departamentos → se asume la capital departamental (código
   terminado en 001) si es una de ellas → "capital"; si no, "ambiguo" (no se asigna).
4. Sin coincidencia → "sin_match".

El mapeo resultante se exporta como CTE BigQuery (`to_bigquery_cte`) para que el mapa del
deck sea rastreable a una consulta del .sql, cruzando por el texto original exacto.
"""

import re
import unicodedata
from collections.abc import Iterable
from functools import cache

import pandas as pd

from bc_libranza.config import GEO_DIR

DIVIPOLA_CSV = GEO_DIR / "divipola_municipios.csv"

# Formas frecuentes → nombre normalizado oficial en DIVIPOLA (validado en tests).
ALIASES = {
    "BOGOTA": "BOGOTA D C",
    "BOGOTA DC": "BOGOTA D C",
    "SANTAFE DE BOGOTA": "BOGOTA D C",
    "SANTA FE DE BOGOTA": "BOGOTA D C",
    "CARTAGENA": "CARTAGENA DE INDIAS",
    "CUCUTA": "SAN JOSE DE CUCUTA",
    "CALI": "SANTIAGO DE CALI",
    "MOMPOS": "SANTA CRUZ DE MOMPOX",
    "MARIQUITA": "SAN SEBASTIAN DE MARIQUITA",
    "TOLU VIEJO": "SAN JOSE DE TOLUVIEJO",
    "SAN ANDRES SOTAVENTO": "SAN ANDRES DE SOTAVENTO",
    "SANTAFE DE ANTIOQUIA": "SANTA FE DE ANTIOQUIA",
    "DON MATIAS": "DONMATIAS",
    "PIENDAMO": "PIENDAMO TUNIA",
    "PURISIMA": "PURISIMA DE LA CONCEPCION",
    "LEGUIZAMO": "PUERTO LEGUIZAMO",
}


def normalize(text: str | None) -> str:
    """Mayúsculas, sin tildes ni puntuación, espacios simples."""
    if text is None or pd.isna(text):
        return ""
    decomposed = unicodedata.normalize("NFD", str(text).upper())
    no_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", no_marks)).strip()


@cache
def divipola() -> pd.DataFrame:
    df = pd.read_csv(DIVIPOLA_CSV, dtype=str, encoding="utf-8")
    df["name_norm"] = df["nom_mpio"].map(normalize)
    df["is_capital"] = df["cod_mpio"].str.endswith("001")
    return df


def match_cities(cities: Iterable[str]) -> pd.DataFrame:
    """Una fila por valor distinto de ciudad con su municipio, departamento y tipo de cruce."""
    ref = divipola()
    by_name = {name: group for name, group in ref.groupby("name_norm")}
    rows = []
    for raw in pd.unique(pd.Series(list(cities), dtype=object)):
        norm = normalize(raw)
        candidates = by_name.get(ALIASES.get(norm, norm))
        row = {
            "city_raw": raw,
            "city_norm": norm,
            "cod_mpio": None,
            "cod_dpto": None,
            "departamento": None,
            "match": "sin_match",
        }
        if candidates is not None:
            if len(candidates) == 1:
                chosen, row["match"] = candidates.iloc[0], "unico"
            elif candidates["is_capital"].sum() == 1:
                chosen, row["match"] = candidates[candidates["is_capital"]].iloc[0], "capital"
            else:
                chosen, row["match"] = None, "ambiguo"
            if chosen is not None:
                row.update(
                    cod_mpio=chosen["cod_mpio"],
                    cod_dpto=chosen["cod_dpto"],
                    departamento=chosen["dpto"],
                )
        rows.append(row)
    return pd.DataFrame(rows)


def to_bigquery_cte(matches: pd.DataFrame, name: str = "mapa_ciudades") -> str:
    """CTE BigQuery `name AS (SELECT * FROM UNNEST([STRUCT(...)]))` con ciudad original → depto."""

    def quote(value: str) -> str:
        return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"

    ok = matches.dropna(subset=["cod_dpto"])
    structs = ",\n    ".join(
        f"STRUCT({quote(r.city_raw)} AS ciudad_original, {quote(r.cod_dpto)} AS cod_dpto, "
        f"{quote(r.departamento)} AS departamento)"
        for r in ok.itertuples()
    )
    return f"{name} AS (\n  SELECT * FROM UNNEST([\n    {structs}\n  ])\n)"
