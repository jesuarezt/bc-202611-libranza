"""Base local DuckDB sobre el extracto parquet: vistas planas para el laboratorio.

Vistas:
- raw: la tabla tal cual (con arreglos anidados).
- loans: encabezado, 1 fila por crédito.
- balances: monthly_balances desanidado, 1 fila por crédito × corte (incluye todos los tipos
  de corte: filtrar por balance_type_v2 antes de agregar).
- bureau: outstanding_loans desanidado, 1 fila por crédito × obligación en buró.

El dialecto es DuckDB: sirve para explorar; las cifras del deck salen de BigQuery.
"""

from pathlib import Path

import duckdb

from bc_libranza.config import RAW_PARQUET

_ARRAYS = ("outstanding_loans", "monthly_balances")


def connect(parquet: Path = RAW_PARQUET) -> duckdb.DuckDBPyConnection:
    """Conexión en memoria con las vistas raw, loans, balances y bureau."""
    if not parquet.exists():
        raise FileNotFoundError(
            f"No existe {parquet}. Corre primero: python -m bc_libranza.extract"
        )
    source = parquet.resolve().as_posix().replace("'", "''")
    con = duckdb.connect()
    con.execute(f"CREATE VIEW raw AS SELECT * FROM read_parquet('{source}')")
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


def grain_check(con: duckdb.DuckDBPyConnection, relation: str, keys: list[str]) -> dict[str, int]:
    """Filas totales vs combinaciones únicas de `keys`: si difieren, hay duplicados en ese grano."""
    key_list = ", ".join(keys)
    total, unique = con.execute(
        f"SELECT COUNT(*), (SELECT COUNT(*) FROM (SELECT DISTINCT {key_list} FROM {relation})) "
        f"FROM {relation}"
    ).fetchone()
    return {"rows": total, "unique_keys": unique, "duplicates": total - unique}
