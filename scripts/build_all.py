"""Punta a punta: corre cada consulta de sql/kala_queries.sql en BigQuery y arma los entregables.

Deja en reports/entrega/: el deck en PDF y PPTX, el .sql, el índice de consultas (qué pregunta
responde cada una y en qué slides se usa) y el guion del presentador. En reports/entrega/drive/
deja la versión para compartir: PDF, PPTX y un .sql compacto solo con las consultas de los slides
principales (sin anexos), una línea de descripción cada una.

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
from bc_libranza.sql_catalog import load_queries, question, strip_comments

DELIVERY_DIR = ROOT / "reports" / "entrega"
DRIVE_DIR = DELIVERY_DIR / "drive"
COMPACT_SQL = "kala_queries_presentacion.sql"

# Qué significa cada consulta, en una línea, para el .sql compacto.
SUMMARIES = {
    "Q01": "Foto al corte: saldo, mora a 30 y 90 días, desembolsos.",
    "Q02": "Monto y créditos desembolsados cada mes, por producto.",
    "Q03": "Saldo y mora mes a mes, con crecimiento a 12 meses.",
    "Q04": "Créditos vivos por días de atraso según sus meses de vida.",
    "Q05": "Mora mayor a 30 días por cosecha trimestral y mes de vida.",
    "Q06": "Mezcla de cada cosecha (Cremil/Casur) y su mora al mes 6.",
    "Q07": "Saldo, mora mayor a 90 días y recaudo perdido por causa.",
    "Q08": "Créditos por estado del descuento y días de atraso.",
    "Q09": "Tasa de fallecimiento de deudores por tramo de edad.",
    "Q10": "Saldo, mora y casos judiciales de cada pagaduría.",
    "Q11": "Embargos, insolvencias y alimentos como porcentaje por pagaduría.",
    "Q12": "Casos judiciales por edad y deuda en mora, por segmento.",
    "Q13": "Mejor y peor tramo de riesgo judicial, por dato y segmento.",
    "Q14": "Curva acumulada de mora mayor a 90 días por segmento.",
    "Q15": "Esa misma curva sin el segmento de la alerta: la meta.",
    "Q16": "Costo y beneficio de cuatro reglas de originación posibles.",
    "Q17": "Gini: qué tan bien ordena cada dato a los malos pagadores.",
    "Q18": "Chequeos de calidad del dato y cuántos registros fallan.",
}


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


def compact_sql(slides: list[deck.Slide]) -> str:
    """Consultas de los slides principales (sin anexos), sin comentarios, una línea cada una."""
    used = {
        code
        for slide in slides
        if getattr(slide, "chapter", "") != report.ANNEX
        for code in re.findall(r"Q\d{2}", getattr(slide, "source", ""))
    }
    blocks = ["-- Consultas de la presentación (BigQuery). Versión documentada: kala_queries.sql"]
    for name, sql in load_queries().items():
        if name[:3] in used:
            blocks.append(f"-- {name}: {SUMMARIES[name[:3]]}\n{strip_comments(sql)}")
    return "\n\n".join(blocks) + "\n"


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
    DRIVE_DIR.mkdir(exist_ok=True)
    for path in (pdf, pptx):
        shutil.copy2(path, DRIVE_DIR / path.name)
    (DRIVE_DIR / COMPACT_SQL).write_text(compact_sql(slides), encoding="utf-8")
    print(f"Entregables en: {DELIVERY_DIR}")


if __name__ == "__main__":
    main()
