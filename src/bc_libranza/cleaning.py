"""Reglas de calidad sobre el encabezado del crédito: auditar, marcar y (si se decide) excluir.

Cada regla es una condición SQL escrita en dialecto BigQuery. La misma regla se audita en local
(DuckDB, traducida) y se pega en el .sql entregable, así la exclusión es rastreable.
Por defecto todas marcan ("flag"); excluir es una decisión del análisis y se declara en el deck.
"""

from dataclasses import dataclass
from typing import Literal

import duckdb
import pandas as pd


@dataclass(frozen=True)
class Rule:
    name: str
    condition: str  # SQL booleana (BigQuery) sobre columnas del encabezado
    rationale: str
    action: Literal["flag", "exclude"] = "flag"


CANDIDATE_RULES: tuple[Rule, ...] = (
    Rule(
        "fecha_desembolso_invalida",
        "SAFE_CAST(origination_date AS TIMESTAMP) IS NULL",
        "Sin fecha no hay cosecha ni MOB.",
    ),
    Rule(
        "monto_no_positivo",
        "loan_amount IS NULL OR loan_amount <= 0",
        "Un desembolso debe ser positivo.",
    ),
    Rule(
        "plazo_invalido",
        "loan_term IS NULL OR loan_term <= 0",
        "Plazo pactado en meses debe ser positivo.",
    ),
    Rule(
        "mesada_no_positiva",
        "applicant_pension_income IS NULL OR applicant_pension_income <= 0",
        "Sin mesada no hay capacidad de pago medible.",
    ),
    Rule(
        "edad_atipica",
        "applicant_age IS NULL OR applicant_age < 18 OR applicant_age > 100",
        "Revisar: sobrevivencia admite menores, pero un crédito a un menor es atípico.",
    ),
    Rule(
        "cuota_supera_tope_legal",
        "loan_instalment > 0.5 * applicant_pension_income",
        "Ley 1527 art. 3 num. 5: el pensionado debe recibir al menos el 50% del neto "
        "(el neto es menor que la mesada, así que esta regla es conservadora).",
    ),
    Rule(
        "score_no_calificable",
        "SAFE_CAST(buro_risk_score AS INT64) IS NULL OR SAFE_CAST(buro_risk_score AS INT64) < 150",
        "Scores DataCrédito van de 150 a 950; valores menores o no numéricos son códigos.",
    ),
)


def to_duckdb(condition: str) -> str:
    """Traduce las funciones BigQuery usadas en las reglas a su equivalente DuckDB."""
    return condition.replace("SAFE_CAST(", "TRY_CAST(").replace(" AS INT64)", " AS BIGINT)")


def audit(
    con: duckdb.DuckDBPyConnection,
    rules: tuple[Rule, ...] = CANDIDATE_RULES,
    relation: str = "loans",
) -> pd.DataFrame:
    """Cuántos créditos y qué % del monto desembolsado toca cada regla."""
    total_n, total_amount = con.execute(
        f"SELECT COUNT(*), SUM(loan_amount) FROM {relation}"
    ).fetchone()
    rows = []
    for rule in rules:
        n, amount = con.execute(
            f"SELECT COUNT(*), COALESCE(SUM(loan_amount), 0) FROM {relation} "
            f"WHERE COALESCE({to_duckdb(rule.condition)}, FALSE)"
        ).fetchone()
        rows.append(
            {
                "rule": rule.name,
                "action": rule.action,
                "loans": n,
                "pct_loans": n / total_n if total_n else 0.0,
                "pct_amount": amount / total_amount if total_amount else 0.0,
                "rationale": rule.rationale,
            }
        )
    return pd.DataFrame(rows)


def flags_sql(rules: tuple[Rule, ...] = CANDIDATE_RULES) -> str:
    """Columnas booleanas `flag_<regla>` para el SELECT de una consulta BigQuery."""
    return ",\n".join(f"  COALESCE({r.condition}, FALSE) AS flag_{r.name}" for r in rules)


def exclusion_where(rules: tuple[Rule, ...] = CANDIDATE_RULES) -> str:
    """Condición WHERE (BigQuery) que deja fuera los créditos de las reglas con action='exclude'."""
    excluded = [r for r in rules if r.action == "exclude"]
    if not excluded:
        return "TRUE"
    return "\n  AND ".join(f"NOT COALESCE({r.condition}, FALSE)" for r in excluded)
