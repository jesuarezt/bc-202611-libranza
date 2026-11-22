"""Punta a punta: corre cada consulta de sql/kala_queries.sql en BigQuery, arma el deck y el PDF.

Uso:
    uv run python scripts/build_all.py            # usa caché de data/processed
    uv run python scripts/build_all.py --refresh  # vuelve a consultar BigQuery (reproducibilidad)
"""

import argparse

from bc_libranza import deck, report
from bc_libranza.bq import run_query
from bc_libranza.sql_catalog import load_queries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="Ignora la caché local")
    args = parser.parse_args()

    results = {}
    for name in load_queries():
        results[name] = run_query(name, refresh=args.refresh)
        print(f"{name:<40} {len(results[name]):>8} filas")
    print(f"PDF: {deck.build(report.build_slides(results))}")


if __name__ == "__main__":
    main()
