"""Base local DuckDB sobre el extracto parquet: consultas en dialecto BigQuery sin usar BigQuery.

La tabla se registra con su nombre de BigQuery, de modo que una consulta escrita para BigQuery
(incluidas las de sql/kala_queries.sql) corre aquí sin edición: `query` la traduce con sqlglot
a DuckDB. Lo que se prueba en local se puede pegar después en BigQuery tal cual.

Vistas de apoyo para explorar en DuckDB directo:
- raw: la tabla tal cual (con arreglos anidados).
- loans: encabezado, 1 fila por crédito.
- balances: monthly_balances desanidado, 1 fila por crédito × corte (incluye todos los tipos
  de corte: filtrar por balance_type_v2 antes de agregar).
- bureau: outstanding_loans desanidado, 1 fila por crédito × obligación en buró.

Diferencia conocida: APPROX_QUANTILES es aproximado en BigQuery y exacto aquí (p. ej. la edad
mediana de una pagaduría puede variar en 1).

Uso por terminal:
    uv run python -m bc_libranza.local_db Q16_reglas_originacion   # consulta del .sql
    uv run python -m bc_libranza.local_db --file mi_consulta.sql     # cualquier archivo
"""

import argparse
from pathlib import Path

import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

from bc_libranza.config import RAW_PARQUET
from bc_libranza.sql_catalog import load_queries

_ARRAYS = ("outstanding_loans", "monthly_balances")
BQ_PROJECT, BQ_DATASET, BQ_TABLE = "kalaplatform-reporting", "external_share", "test_head_of_data"


def connect(parquet: Path = RAW_PARQUET) -> duckdb.DuckDBPyConnection:
    """Conexión en memoria con la tabla bajo su nombre de BigQuery y las vistas de apoyo."""
    if not parquet.exists():
        raise FileNotFoundError(
            f"No existe {parquet}. Corre primero: python -m bc_libranza.extract"
        )
    source = parquet.resolve().as_posix().replace("'", "''")
    con = duckdb.connect()
    con.execute(f"CREATE VIEW raw AS SELECT * FROM read_parquet('{source}')")
    con.execute(f"ATTACH ':memory:' AS \"{BQ_PROJECT}\"")
    con.execute(f'CREATE SCHEMA "{BQ_PROJECT}".{BQ_DATASET}')
    con.execute(
        f'CREATE VIEW "{BQ_PROJECT}".{BQ_DATASET}.{BQ_TABLE} AS '
        f"SELECT * FROM read_parquet('{source}')"
    )
    con.execute(f"CREATE VIEW loans AS SELECT * EXCLUDE ({', '.join(_ARRAYS)}) FROM raw")
    con.execute(
        "CREATE VIEW balances AS SELECT loan_number, b.* "
        "FROM (SELECT loan_number, UNNEST(monthly_balances) AS b FROM raw)"
    )
    con.execute(
        "CREATE VIEW bureau AS SELECT loan_number, o.* "
        "FROM (SELECT loan_number, UNNEST(outstanding_loans) AS o FROM raw)"
    )
    return con


def _bigquery_format_to_printf(node: exp.Expression) -> exp.Expression:
    """FORMAT de BigQuery admite %t (texto de cualquier tipo); printf de DuckDB usa %s."""
    if isinstance(node, exp.Format) and isinstance(node.this, exp.Literal):
        node.this.replace(exp.Literal.string(node.this.this.replace("%t", "%s")))
    return node


def to_duckdb(sql: str) -> str:
    """Traduce una consulta de BigQuery al dialecto DuckDB."""
    tree = sqlglot.parse_one(sql, read="bigquery").transform(_bigquery_format_to_printf)
    return tree.sql(dialect="duckdb")


def query(sql: str, con: duckdb.DuckDBPyConnection | None = None) -> pd.DataFrame:
    """Corre en local una consulta escrita para BigQuery y devuelve un DataFrame."""
    return (con or connect()).execute(to_duckdb(sql)).df()


def grain_check(con: duckdb.DuckDBPyConnection, relation: str, keys: list[str]) -> dict[str, int]:
    """Filas totales vs combinaciones únicas de `keys`: si difieren, hay duplicados en ese grano."""
    key_list = ", ".join(keys)
    total, unique = con.execute(
        f"SELECT COUNT(*), (SELECT COUNT(*) FROM (SELECT DISTINCT {key_list} FROM {relation})) "
        f"FROM {relation}"
    ).fetchone()
    return {"rows": total, "unique_keys": unique, "duplicates": total - unique}


def main() -> None:
    parser = argparse.ArgumentParser(description="Corre en local una consulta de BigQuery")
    parser.add_argument("name", nargs="?", help="Consulta de sql/kala_queries.sql (p. ej. Q16_...)")
    parser.add_argument("--file", type=Path, help="Archivo .sql con una consulta de BigQuery")
    args = parser.parse_args()
    if not (args.name or args.file):
        parser.error("Indica el nombre de una consulta o --file")
    sql = args.file.read_text(encoding="utf-8") if args.file else load_queries()[args.name]
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(query(sql))


if __name__ == "__main__":
    main()
