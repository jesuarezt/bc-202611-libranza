"""Presentación 16:9 con identidad Kala: se arma en HTML y Chrome la imprime a PDF.

Cada slide declara su `source` (consulta del .sql) y se muestra al pie: trazabilidad visible.
Las cifras se pasan ya formateadas desde los resultados de las consultas (ver fmt.py).
"""

import base64
import html
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from bc_libranza.charts import BRAND
from bc_libranza.config import DECK_DIR

CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
FOOTER = "Kala · Diagnóstico de cartera y recaudo"


@dataclass
class TitleSlide:
    title: str
    subtitle: str = ""


@dataclass
class SectionSlide:
    title: str
    subtitle: str = ""


@dataclass
class Kpi:
    value: str
    label: str


@dataclass
class KpiSlide:
    title: str
    kpis: list[Kpi]
    source: str
    takeaway: str = ""


@dataclass
class ChartSlide:
    title: str  # la conclusión, no la descripción del gráfico
    figure: Path
    source: str
    bullets: list[str] = field(default_factory=list)


@dataclass
class TextSlide:
    title: str
    bullets: list[str]
    source: str = ""


@dataclass
class TableSlide:
    title: str
    table: pd.DataFrame
    source: str


Slide = TitleSlide | SectionSlide | KpiSlide | ChartSlide | TextSlide | TableSlide

_CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');
@page {{ size: 1280px 720px; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: Poppins, 'Segoe UI', Arial, sans-serif; color: {BRAND["navy"]}; }}
.slide {{ width: 1280px; height: 720px; padding: 56px 64px 48px; position: relative;
  overflow: hidden; page-break-after: always; background: white; }}
.slide h1 {{ font-size: 30px; font-weight: 600; line-height: 1.25; max-width: 1100px; }}
.slide h1::after {{ content: ''; display: block; width: 56px; height: 4px; margin-top: 14px;
  background: {BRAND["primary"]}; border-radius: 2px; }}
.cover {{ background: {BRAND["navy"]}; color: white; display: flex; flex-direction: column;
  justify-content: center; }}
.cover h1 {{ font-size: 46px; max-width: 900px; }}
.cover h1::after {{ background: {BRAND["light"]}; }}
.cover p, .section p {{ font-size: 20px; margin-top: 18px; opacity: .85; }}
.section {{ background: {BRAND["light"]}; display: flex; flex-direction: column;
  justify-content: center; }}
.kpis {{ display: flex; gap: 24px; margin-top: 56px; }}
.kpi {{ flex: 1; background: {BRAND["light"]}; border-radius: 16px; padding: 32px 28px; }}
.kpi .v {{ font-size: 40px; font-weight: 700; color: {BRAND["primary"]}; }}
.kpi .l {{ font-size: 16px; margin-top: 10px; line-height: 1.4; }}
.takeaway {{ margin-top: 40px; font-size: 20px; font-weight: 500; }}
.chart {{ display: flex; gap: 32px; margin-top: 24px; align-items: center; }}
.chart img {{ width: 100%; max-height: 520px; object-fit: contain; }}
.chart.with-notes img {{ width: 72%; }}
ul {{ list-style: none; margin-top: 28px; }}
li {{ font-size: 19px; line-height: 1.45; margin-bottom: 14px; padding-left: 22px;
  position: relative; }}
li::before {{ content: ''; position: absolute; left: 0; top: 11px; width: 8px; height: 8px;
  border-radius: 50%; background: {BRAND["primary"]}; }}
.chart ul {{ margin-top: 0; }} .chart li {{ font-size: 16px; }}
table {{ border-collapse: collapse; margin-top: 28px; font-size: 15px; width: 100%; }}
th {{ background: {BRAND["navy"]}; color: white; text-align: left; padding: 10px 12px;
  font-weight: 500; }}
td {{ padding: 9px 12px; border-bottom: 1px solid #E6ECF2; }}
.foot {{ position: absolute; left: 64px; right: 64px; bottom: 22px; display: flex;
  justify-content: space-between; font-size: 11px; color: {BRAND["neutral"]}; }}
"""


def _e(text: str) -> str:
    return html.escape(text)


def _bullets(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>" if items else ""


def _image(path: Path) -> str:
    mime = "image/svg+xml" if path.suffix == ".svg" else "image/png"
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img src="data:{mime};base64,{data}" alt="">'


def _body(slide: Slide) -> tuple[str, str, str]:
    """(clase css, contenido, fuente) de cada tipo de slide."""
    match slide:
        case TitleSlide():
            return "cover", f"<h1>{_e(slide.title)}</h1><p>{_e(slide.subtitle)}</p>", ""
        case SectionSlide():
            return "section", f"<h1>{_e(slide.title)}</h1><p>{_e(slide.subtitle)}</p>", ""
        case KpiSlide():
            cards = "".join(
                f'<div class="kpi"><div class="v">{_e(k.value)}</div>'
                f'<div class="l">{_e(k.label)}</div></div>'
                for k in slide.kpis
            )
            takeaway = f'<p class="takeaway">{_e(slide.takeaway)}</p>' if slide.takeaway else ""
            return (
                "",
                f'<h1>{_e(slide.title)}</h1><div class="kpis">{cards}</div>{takeaway}',
                (slide.source),
            )
        case ChartSlide():
            css = "chart with-notes" if slide.bullets else "chart"
            content = (
                f'<h1>{_e(slide.title)}</h1><div class="{css}">'
                f"{_image(slide.figure)}{_bullets(slide.bullets)}</div>"
            )
            return "", content, slide.source
        case TextSlide():
            return "", f"<h1>{_e(slide.title)}</h1>{_bullets(slide.bullets)}", slide.source
        case TableSlide():
            table = slide.table.to_html(index=False, border=0, escape=True)
            return "", f"<h1>{_e(slide.title)}</h1>{table}", slide.source
    raise TypeError(f"Tipo de slide no soportado: {type(slide).__name__}")


def render_html(slides: list[Slide]) -> str:
    pages = []
    for number, slide in enumerate(slides, start=1):
        css, content, source = _body(slide)
        foot = ""
        if css not in ("cover", "section"):
            source_text = f"Fuente: {_e(source)} (kala_queries.sql)" if source else ""
            foot = (
                f'<div class="foot"><span>{source_text}</span>'
                f"<span>{FOOTER} · {number}</span></div>"
            )
        pages.append(f'<section class="slide {css}">{content}{foot}</section>')
    return (
        f'<!doctype html><html lang="es"><head><meta charset="utf-8"><style>{_CSS}</style>'
        f"</head><body>{''.join(pages)}</body></html>"
    )


def build(slides: list[Slide], name: str = "kala_diagnostico", out_dir: Path = DECK_DIR) -> Path:
    """Escribe el HTML e imprime el PDF con Chrome headless. Devuelve la ruta del PDF."""
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{name}.html"
    pdf_path = out_dir / f"{name}.pdf"
    html_path.write_text(render_html(slides), encoding="utf-8")
    subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--virtual-time-budget=10000",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=180,
    )
    return pdf_path
