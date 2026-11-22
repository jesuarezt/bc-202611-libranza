"""Presentación 16:9 con identidad Kala: se arma en HTML y Chrome la imprime a PDF.

Cada gráfico cita la consulta del .sql que lo produce y cada slide declara sus consultas
(`source`), que alimentan el anexo de trazabilidad. La versión editable .pptx está en deck_pptx.py.
Las cifras se pasan ya formateadas desde los resultados de las consultas (ver fmt.py).
`chapter` es la línea de capítulo sobre el título: guía al lector por la historia.
"""

import base64
import html
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from bc_libranza.charts import BRAND
from bc_libranza.config import DECK_DIR, ROOT

CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
LOGO = ROOT / "assets" / "brand" / "kala_wordmark.svg"
LOGO_WHITE = ROOT / "assets" / "brand" / "kala_wordmark_blanco.svg"
SQL_NAME = "sql/kala_queries.sql"
FOOTER = "Kala · Cartera y recaudo"


@dataclass
class Figure:
    """Gráfico exportado en SVG (PDF) y PNG (PPTX), con la consulta que lo produce."""

    svg: Path
    png: Path
    source: str

    @property
    def caption(self) -> str:
        return f"Fuente: {self.source} · {SQL_NAME}"


@dataclass
class TitleSlide:
    title: str
    subtitle: str = ""


@dataclass
class SectionSlide:
    title: str
    subtitle: str = ""


@dataclass
class AgendaSlide:
    title: str
    items: list[tuple[str, str]]  # (pregunta, respuesta corta)
    source: str = ""
    notes: list[str] = field(default_factory=list)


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
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador
    points: list[str] = field(default_factory=list)  # decisiones, en tarjetas
    points_title: str = "Qué proponemos"


@dataclass
class ChartsSlide:
    """Uno o dos gráficos que cierran una idea, con su lectura en tarjetas al pie."""

    title: str  # la conclusión, no la descripción del gráfico
    figures: list[Figure]
    source: str
    insights: list[str] = field(default_factory=list)
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador


@dataclass
class ProposalSlide:
    """Propuesta con su evidencia (gráficos), por qué sí, riesgos y el impacto esperado."""

    title: str
    figures: list[Figure]
    pros: list[str]
    cons: list[str]
    source: str
    impact: Kpi | None = None
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador


@dataclass
class TextSlide:
    title: str
    bullets: list[str]
    source: str = ""
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador


@dataclass
class DecisionSlide:
    """Cierre: cada pedido al Comité junto a la pregunta que hay que responder para lograrlo."""

    title: str
    rows: list[tuple[str, str]]  # (pedido, pregunta)
    source: str = ""
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador
    left_title: str = "Lo que pedimos"
    right_title: str = "Lo que debemos responder juntos"


@dataclass
class TableSlide:
    title: str
    table: pd.DataFrame
    source: str
    chapter: str = ""
    notes: list[str] = field(default_factory=list)  # guion del presentador
    style: str = ""  # "" normal · "compact" para tablas largas · "large" para pocas filas


Slide = (
    TitleSlide
    | SectionSlide
    | AgendaSlide
    | KpiSlide
    | ChartsSlide
    | ProposalSlide
    | TextSlide
    | DecisionSlide
    | TableSlide
)

_CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');
@page {{ size: 1280px 720px; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: Poppins, 'Segoe UI', Arial, sans-serif; color: {BRAND["navy"]}; }}
.slide {{ width: 1280px; height: 720px; padding: 40px 56px 44px; position: relative;
  overflow: hidden; page-break-after: always; background: white; }}
.logo {{ position: absolute; top: 36px; right: 56px; height: 22px; }}
.kicker {{ font-size: 12px; font-weight: 600; letter-spacing: 1.6px; text-transform: uppercase;
  color: {BRAND["primary"]}; margin-bottom: 8px; }}
.slide h1 {{ font-size: 25px; font-weight: 600; line-height: 1.25; max-width: 1040px; }}
.slide h1::after {{ content: ''; display: block; width: 48px; height: 4px; margin-top: 12px;
  background: {BRAND["primary"]}; border-radius: 2px; }}
.cover {{ background: {BRAND["navy"]}; color: white; display: flex; flex-direction: column;
  justify-content: center; padding-left: 80px; }}
.cover .big-logo {{ height: 48px; margin-bottom: 56px; align-self: flex-start; }}
.cover h1 {{ font-size: 44px; max-width: 900px; }}
.cover h1::after {{ background: {BRAND["light"]}; }}
.cover p {{ font-size: 18px; margin-top: 18px; opacity: .85; max-width: 900px; }}
.section {{ background: {BRAND["light"]}; display: flex; flex-direction: column;
  justify-content: center; padding-left: 80px; }}
.section h1 {{ font-size: 36px; }}
.section p {{ font-size: 18px; margin-top: 16px; max-width: 860px; }}
.agenda {{ margin-top: 34px; display: flex; flex-direction: column; gap: 18px; }}
.agenda .item {{ display: flex; align-items: center; gap: 30px; border: 1px solid #E6ECF2;
  border-left: 6px solid {BRAND["primary"]}; border-radius: 14px; padding: 24px 30px; }}
.agenda .n {{ font-size: 42px; font-weight: 700; color: {BRAND["primary"]}; min-width: 70px; }}
.agenda .q {{ font-size: 23px; font-weight: 600; margin-bottom: 6px; }}
.agenda .a {{ font-size: 16px; line-height: 1.45; color: #34465A; }}
.kpis {{ display: flex; gap: 22px; margin-top: 40px; }}
.kpi {{ flex: 1; background: {BRAND["light"]}; border-radius: 16px; padding: 28px 26px; }}
.kpi .v {{ font-size: 38px; font-weight: 700; color: {BRAND["primary"]}; }}
.kpi .l {{ font-size: 15px; margin-top: 8px; line-height: 1.4; }}
.takeaway {{ margin-top: 26px; font-size: 19px; font-weight: 500; line-height: 1.45; }}
.points-title {{ margin-top: 30px; font-size: 13px; font-weight: 700; letter-spacing: 1.4px;
  text-transform: uppercase; color: {BRAND["primary"]}; }}
.points {{ display: flex; gap: 16px; margin-top: 10px; }}
.point {{ flex: 1; border: 1px solid #E6ECF2; border-left: 4px solid {BRAND["primary"]};
  border-radius: 10px; padding: 12px 14px; font-size: 14px; line-height: 1.42; }}
.figs {{ display: flex; gap: 24px; margin-top: 18px; justify-content: space-between; }}
.figs img {{ width: 570px; height: 370px; display: block; }}
.figs.one .fig {{ width: 100%; }}
.figs.one img {{ width: 100%; height: 415px; object-fit: contain; }}
.cap {{ font-size: 10px; color: {BRAND["neutral"]}; margin-top: 2px; }}
.insights {{ display: flex; gap: 16px; margin-top: 18px; }}
.insight {{ flex: 1; background: {BRAND["light"]}; border-radius: 12px; padding: 13px 16px;
  font-size: 14px; line-height: 1.42; }}
.proposal {{ display: grid; grid-template-columns: 690px 1fr; gap: 26px; margin-top: 16px; }}
.proposal .stack img {{ width: 690px; height: 234px; display: block; }}
.proposal .stack .fig {{ margin-bottom: 6px; }}
.proposal .stack.one img {{ height: 490px; }}
.impact {{ background: {BRAND["navy"]}; color: white; border-radius: 12px; padding: 14px 18px;
  margin-bottom: 12px; }}
.impact .v {{ font-size: 26px; font-weight: 700; }}
.impact .l {{ font-size: 13px; opacity: .9; margin-top: 2px; line-height: 1.35; }}
.box {{ border-radius: 12px; padding: 10px 14px; margin-bottom: 10px; }}
.box h3 {{ font-size: 13px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase;
  margin-bottom: 6px; }}
.box ul {{ margin: 0; }} .box li {{ font-size: 13px; line-height: 1.38; margin-bottom: 5px; }}
.box.pro {{ background: #EAF4EE; }} .box.pro h3 {{ color: #2F7A50; }}
.box.pro li::before {{ background: {BRAND["positive"]}; }}
.box.con {{ background: #FDECEB; }} .box.con h3 {{ color: #B53432; }}
.box.con li::before {{ background: {BRAND["negative"]}; }}
ul {{ list-style: none; margin-top: 24px; }}
li {{ font-size: 18px; line-height: 1.45; margin-bottom: 12px; padding-left: 20px;
  position: relative; }}
li::before {{ content: ''; position: absolute; left: 0; top: .62em; width: 7px; height: 7px;
  border-radius: 50%; background: {BRAND["primary"]}; }}
table {{ border-collapse: collapse; margin-top: 22px; font-size: 13.5px; width: 100%; }}
th {{ background: {BRAND["navy"]}; color: white; text-align: left; padding: 9px 12px;
  font-weight: 500; }}
td {{ padding: 7px 12px; border-bottom: 1px solid #E6ECF2; vertical-align: top; }}
table.compact {{ font-size: 11.5px; margin-top: 16px; }} table.compact td {{ padding: 4px 10px; }}
table.large {{ font-size: 16px; margin-top: 30px; }} table.large td {{ padding: 16px 14px; }}
table.large th {{ padding: 12px 14px; }}
.decision {{ display: grid; grid-template-columns: 1fr 40px 1fr; gap: 12px 0; margin-top: 26px;
  align-items: stretch; }}
.decision .h {{ font-size: 13px; font-weight: 700; letter-spacing: 1.4px; text-transform: uppercase;
  color: {BRAND["primary"]}; }}
.decision .ask {{ background: {BRAND["navy"]}; color: white; border-radius: 12px;
  padding: 16px 20px; font-size: 16px; font-weight: 500; line-height: 1.4; display: flex;
  gap: 14px; align-items: center; }}
.decision .ask .n {{ font-size: 26px; font-weight: 700; color: {BRAND["light"]}; }}
.decision .arrow {{ display: flex; align-items: center; justify-content: center; font-size: 22px;
  color: {BRAND["primary"]}; }}
.decision .qst {{ background: {BRAND["light"]}; border-radius: 12px; padding: 16px 20px;
  font-size: 16px; line-height: 1.4; display: flex; align-items: center; }}
.foot {{ position: absolute; left: 56px; right: 56px; bottom: 18px; display: flex;
  justify-content: space-between; font-size: 10.5px; color: {BRAND["neutral"]}; }}
"""


def _e(text: str) -> str:
    return html.escape(text)


def _bullets(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>" if items else ""


def _src(path: Path) -> str:
    mime = "image/svg+xml" if path.suffix == ".svg" else "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _images(figures: list[Figure]) -> str:
    return "".join(
        f'<div class="fig"><img src="{_src(f.svg)}" alt="">'
        f'<div class="cap">{_e(f.caption)}</div></div>'
        for f in figures
    )


def _head(title: str, chapter: str) -> str:
    kicker = f'<div class="kicker">{_e(chapter)}</div>' if chapter else ""
    return f'<img class="logo" src="{_src(LOGO)}" alt="kala">{kicker}<h1>{_e(title)}</h1>'


def _body(slide: Slide) -> tuple[str, str, str]:
    """(clase css, contenido, fuente) de cada tipo de slide."""
    match slide:
        case TitleSlide():
            content = (
                f'<img class="big-logo" src="{_src(LOGO_WHITE)}" alt="kala">'
                f"<h1>{_e(slide.title)}</h1><p>{_e(slide.subtitle)}</p>"
            )
            return "cover", content, ""
        case SectionSlide():
            return "section", f"<h1>{_e(slide.title)}</h1><p>{_e(slide.subtitle)}</p>", ""
        case AgendaSlide():
            items = "".join(
                f'<div class="item"><div class="n">{i:02d}</div><div><div class="q">{_e(q)}</div>'
                f'<div class="a">{_e(a)}</div></div></div>'
                for i, (q, a) in enumerate(slide.items, start=1)
            )
            return "", _head(slide.title, "") + f'<div class="agenda">{items}</div>', slide.source
        case KpiSlide():
            cards = "".join(
                f'<div class="kpi"><div class="v">{_e(k.value)}</div>'
                f'<div class="l">{_e(k.label)}</div></div>'
                for k in slide.kpis
            )
            takeaway = f'<p class="takeaway">{_e(slide.takeaway)}</p>' if slide.takeaway else ""
            points = "".join(f'<div class="point">{_e(p)}</div>' for p in slide.points)
            if points:
                points = (
                    f'<div class="points-title">{_e(slide.points_title)}</div>'
                    f'<div class="points">{points}</div>'
                )
            content = (
                _head(slide.title, slide.chapter)
                + f'<div class="kpis">{cards}</div>{takeaway}{points}'
            )
            return "", content, slide.source
        case ChartsSlide():
            css = "figs one" if len(slide.figures) == 1 else "figs"
            cards = "".join(f'<div class="insight">{_e(i)}</div>' for i in slide.insights)
            content = (
                _head(slide.title, slide.chapter)
                + f'<div class="{css}">{_images(slide.figures)}</div>'
                + (f'<div class="insights">{cards}</div>' if cards else "")
            )
            return "", content, slide.source
        case ProposalSlide():
            stack = "stack one" if len(slide.figures) == 1 else "stack"
            impact = (
                f'<div class="impact"><div class="v">{_e(slide.impact.value)}</div>'
                f'<div class="l">{_e(slide.impact.label)}</div></div>'
                if slide.impact
                else ""
            )
            right = (
                impact
                + f'<div class="box pro"><h3>Por qué funciona</h3>{_bullets(slide.pros)}</div>'
                + '<div class="box con"><h3>Qué cuidar y cómo lo resolvemos</h3>'
                + f"{_bullets(slide.cons)}</div>"
            )
            content = (
                _head(slide.title, slide.chapter)
                + f'<div class="proposal"><div class="{stack}">{_images(slide.figures)}</div>'
                + f"<div>{right}</div></div>"
            )
            return "", content, slide.source
        case TextSlide():
            return "", _head(slide.title, slide.chapter) + _bullets(slide.bullets), slide.source
        case DecisionSlide():
            cells = (
                f'<div class="h">{_e(slide.left_title)}</div><div></div>'
                f'<div class="h">{_e(slide.right_title)}</div>'
            )
            for i, (ask, question) in enumerate(slide.rows, start=1):
                cells += (
                    f'<div class="ask"><span class="n">{i}</span><span>{_e(ask)}</span></div>'
                    f'<div class="arrow">→</div><div class="qst">{_e(question)}</div>'
                )
            content = _head(slide.title, slide.chapter) + f'<div class="decision">{cells}</div>'
            return "", content, slide.source
        case TableSlide():
            table = slide.table.to_html(index=False, border=0, escape=True, classes=slide.style)
            return "", _head(slide.title, slide.chapter) + table, slide.source
    raise TypeError(f"Tipo de slide no soportado: {type(slide).__name__}")


def sources(slides: list[Slide]) -> list[tuple[int, str, str]]:
    """(nº de slide, título, consultas) de cada slide con cifras: base de la trazabilidad."""
    rows = []
    for number, slide in enumerate(slides, start=1):
        source = getattr(slide, "source", "")
        if source:
            rows.append((number, slide.title, source))
    return rows


def render_html(slides: list[Slide]) -> str:
    pages = []
    for number, slide in enumerate(slides, start=1):
        css, content, _ = _body(slide)
        foot = ""
        if css not in ("cover", "section"):
            foot = f'<div class="foot"><span>{FOOTER}</span><span>{number}</span></div>'
        pages.append(f'<section class="slide {css}">{content}{foot}</section>')
    return (
        f'<!doctype html><html lang="es"><head><meta charset="utf-8"><style>{_CSS}</style>'
        f"</head><body>{''.join(pages)}</body></html>"
    )


def speaker_notes(slides: list[Slide]) -> str:
    """Guion del presentador en Markdown: lo que se dice en cada slide y no está escrito en él."""
    lines = ["# Notas del presentador", ""]
    for number, slide in enumerate(slides, start=1):
        notes = getattr(slide, "notes", [])
        if notes:
            lines += [f"## {number}. {slide.title}", "", *[f"- {n}" for n in notes], ""]
    return "\n".join(lines)


def build(slides: list[Slide], name: str = "kala_diagnostico", out_dir: Path = DECK_DIR) -> Path:
    """Escribe el HTML e imprime el PDF con Chrome headless. Devuelve la ruta del PDF."""
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{name}.html"
    pdf_path = out_dir / f"{name}.pdf"
    html_path.write_text(render_html(slides), encoding="utf-8")
    (out_dir / "notas_presentador.md").write_text(speaker_notes(slides), encoding="utf-8")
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
