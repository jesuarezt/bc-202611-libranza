"""Descarga de la tabla del caso a parquet local (data/raw, fuera de git).

Usa lectura directa de la tabla (tabledata.list), que no ejecuta consultas ni cobra escaneo,
y conserva los arreglos anidados. Escribe un manifiesto con conteos para validar la copia.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq

from bc_libranza.bq import get_client
from bc_libranza.config import BQ_TABLE, RAW_PARQUET


def download_table(table: str = BQ_TABLE, out: Path = RAW_PARQUET) -> Path:
    """Descarga `table` completa a `out` y valida que el número de filas coincida."""
    client = get_client()
    meta = client.get_table(table)
    arrow = client.list_rows(meta).to_arrow(create_bqstorage_client=False)
    if arrow.num_rows != meta.num_rows:
        raise RuntimeError(
            f"Filas descargadas {arrow.num_rows} ≠ filas en la tabla {meta.num_rows}"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(arrow, out)
    manifest = {
        "table": table,
        "downloaded_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "table_last_modified_utc": meta.modified.isoformat() if meta.modified else None,
        "rows": arrow.num_rows,
        "table_bytes": meta.num_bytes,
        "columns": arrow.schema.names,
    }
    out.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    print(f"Extracto guardado en {download_table()}")
