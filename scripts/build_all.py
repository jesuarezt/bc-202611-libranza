"""Punta a punta: corre cada consulta de sql/kala_queries.sql en BigQuery y arma los entregables.

Deja en reports/entrega/: el deck en PDF y PPTX, el .sql, el índice de consultas (qué pregunta
responde cada una y en qué slides se usa) y el guion del presentador.

Uso:
    uv run python scripts/build_all.py            # usa caché de data/processed
    uv run python scripts/build_all.py --refresh  # vuelve a consultar BigQuery (reproducibilidad)
"""

import argparse
import re
import shutil

from bc_libranza import deck, deck_pptx, report
from bc_libranza.bq import run_query
from bc_libranza.config import DECK_DIR, ROOT, SQL_FILE
from bc_libranza.sql_catalog import load_queries, question

DELIVERY_DIR = ROOT / "reports" / "entrega"


def query_index(slides: list[deck.Slide]) -> str:
    """Markdown con cada consulta, la pregunta que responde y los slides que la usan."""
    used: dict[str, list[str]] = {}
    for number, _, source in deck.sources(slides):
        for code in re.findall(r"Q\d{2}", source):
            used.setdefault(code, []).append(str(number))
    lines = [
        "# Consultas de la presentación",
        "",
        f"Archivo: `{SQL_FILE.name}` (BigQuery). Cada consulta corre sin edición contra "
        "`kalaplatform-reporting.external_share.test_head_of_data`.",
        "",
        "| Consulta | Qué responde | Slides |",
        "|---|---|---|",
    ]
    for name, sql in load_queries().items():
        code = name[:3]
        lines.append(f"| `{name}` | {question(sql)} | {', '.join(used.get(code, [])) or '—'} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="Ignora la caché local")
    args = parser.parse_args()

    results = {}
    for name in load_queries():
        results[name] = run_query(name, refresh=args.refresh)
        print(f"{name:<40} {len(results[name]):>8} filas")
    slides = report.build_slides(results)
    pdf = deck.build(slides)
    pptx = deck_pptx.build_pptx(slides, DECK_DIR / "kala_diagnostico.pptx")

    DELIVERY_DIR.mkdir(parents=True, exist_ok=True)
    for path in (pdf, pptx, DECK_DIR / "notas_presentador.md", SQL_FILE):
        shutil.copy2(path, DELIVERY_DIR / path.name)
    (DELIVERY_DIR / "consultas.md").write_text(query_index(slides), encoding="utf-8")
    print(f"Entregables en: {DELIVERY_DIR}")


if __name__ == "__main__":
    main()
