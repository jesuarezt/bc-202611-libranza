"""Variables de originación por crédito para el laboratorio (DuckDB sobre el extracto local).

Una fila por crédito con lo que se sabía al desembolso (perfil, condiciones, buró sin las
obligaciones de la propia Kala) y los desenlaces al corte 2026-07-31 (caso judicial, mora 90+).
"""

import duckdb
import numpy as np
import pandas as pd

CUTOFF = pd.Timestamp("2026-07-31")
MATURE_UNTIL = pd.Timestamp("2026-01-31")  # >= 6 meses en libros al corte

_SQL = r"""
WITH bur AS (
  SELECT loan_number,
    COUNT(*)                                                     AS n_oblig,
    COUNT(*) FILTER (WHERE is_libranza)                          AS n_libranzas,
    COUNT(*) FILTER (WHERE account_status = '06' OR is_charged_off) AS n_castigadas,
    SUM(total_debt)                                              AS deuda_total,
    SUM(total_delinquent_debt)                                   AS deuda_mora
  FROM bureau WHERE lender_name NOT ILIKE '%KALA%' GROUP BY 1),
snap AS (
  SELECT loan_number, pdp_daysPastDue AS dpd
  FROM balances WHERE balance_type_v2 = 'LATEST_MONTH_END')
SELECT
  l.loan_number,
  SPLIT_PART(l.loan_number, '-', 1)                               AS producto,
  l.applicant_pension_fund                                        AS pagaduria,
  NULLIF(l.applicant_gender, '')                                  AS genero,
  l.applicant_age                                                 AS edad,
  l.loan_term                                                     AS plazo,
  l.loan_amount                                                   AS monto,
  l.applicant_pension_income                                      AS mesada,
  l.loan_instalment / l.applicant_pension_income                  AS cuota_mesada,
  CASE WHEN TRY_CAST(l.buro_risk_score AS INT) >= 150
       THEN TRY_CAST(l.buro_risk_score AS INT) END                AS score,
  b.* EXCLUDE (loan_number),
  CASE WHEN l.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario')
       THEN 1 ELSE 0 END                                          AS judicial,
  CASE WHEN s.dpd >= 90 THEN 1 ELSE 0 END                         AS mora90,
  CAST(TRY_CAST(l.origination_date AS TIMESTAMP) AS DATE)         AS fecha
FROM loans l
LEFT JOIN bur b USING (loan_number)
LEFT JOIN snap s USING (loan_number)
"""


def origination_features(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Tabla de variables de originación y desenlaces, con meses en libros al corte."""
    df = con.execute(_SQL).df()
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["meses_en_libros"] = (CUTOFF.year - df["fecha"].dt.year) * 12 + (
        CUTOFF.month - df["fecha"].dt.month
    )
    df["cremil_casur"] = df["pagaduria"].isin(["Cremil", "Casur"]).astype(int)
    return df


def mature(df: pd.DataFrame) -> pd.DataFrame:
    """Cohorte madura: desembolsos hasta ene-2026 (mismo criterio que el .sql)."""
    return df[df["fecha"] <= MATURE_UNTIL].copy()


def model_matrix(df: pd.DataFrame, with_gender: bool = False) -> pd.DataFrame:
    """Variables del modelo en unidades legibles para negocio.

    Edad en décadas, montos en logaritmo (efectos multiplicativos), mora en buró como indicador
    > $2 M, score en centenas (faltante = mediana), plazo en años. Sin buró = deuda 0.
    `meses_en_libros` controla el tiempo de exposición; no se conoce al originar, así que se
    excluye en los modelos predictivos. El género solo se usa como diagnóstico.
    """
    x = pd.DataFrame(index=df.index)
    x["cremil_casur"] = df["cremil_casur"]
    x["edad_decadas"] = df["edad"] / 10
    x["log_mesada"] = np.log(df["mesada"])
    x["log_deuda_total"] = np.log1p(df["deuda_total"].fillna(0).clip(lower=0))
    x["mora_buro_mas_2M"] = (df["deuda_mora"].fillna(0) > 2_000_000).astype(int)
    x["castigadas"] = df["n_castigadas"].fillna(0).clip(upper=5)
    x["score_centenas"] = df["score"].fillna(df["score"].median()) / 100
    x["cuota_mesada_10pp"] = df["cuota_mesada"] * 10
    x["plazo_anios"] = df["plazo"] / 12
    x["compra_cartera"] = (df["producto"] == "CCN").astype(int)
    x["meses_en_libros"] = df["meses_en_libros"]
    if with_gender:
        x["hombre"] = (df["genero"] == "M").astype(int)
    return x
