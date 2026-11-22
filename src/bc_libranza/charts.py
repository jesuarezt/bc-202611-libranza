"""Tema visual corporativo para Plotly y exportación de figuras para el deck.

La paleta es provisional (neutra): se reemplaza por los colores de Kala en BRAND.
"""

from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

from bc_libranza.config import FIGURES_DIR

BRAND = {
    "primary": "#1B3A5C",
    "accent": "#E07A1F",
    "positive": "#2E8B57",
    "negative": "#C0392B",
    "neutral": "#8C96A3",
    "text": "#1F2933",
    "grid": "#E5E8EC",
}
FONT_FAMILY = "Arial"
SERIES = [BRAND["primary"], BRAND["accent"], "#4F7CAC", "#9BB7D4", BRAND["neutral"]]

# Tamaño de una figura a ancho completo de slide 16:9.
SLIDE_WIDTH, SLIDE_HEIGHT = 1200, 560


def _build_template() -> go.layout.Template:
    axis = {
        "showgrid": False,
        "zeroline": False,
        "linecolor": BRAND["grid"],
        "ticks": "",
        "title": {"font": {"size": 13, "color": BRAND["neutral"]}},
    }
    return go.layout.Template(
        layout={
            "font": {"family": FONT_FAMILY, "size": 14, "color": BRAND["text"]},
            "colorway": SERIES,
            "paper_bgcolor": "white",
            "plot_bgcolor": "white",
            "title": {"x": 0, "xref": "paper", "xanchor": "left", "font": {"size": 20}},
            "xaxis": axis,
            "yaxis": {**axis, "showgrid": True, "gridcolor": BRAND["grid"], "linecolor": "white"},
            "legend": {
                "orientation": "h",
                "x": 0,
                "y": 1.02,
                "yanchor": "bottom",
                "title": {"text": ""},
            },
            "margin": {"l": 70, "r": 30, "t": 100, "b": 90},
            "hoverlabel": {"font": {"family": FONT_FAMILY}},
        }
    )


pio.templates["kala"] = _build_template()
pio.templates.default = "kala"


def add_source(fig: go.Figure, query_name: str) -> go.Figure:
    """Anota al pie la consulta que sustenta la figura (trazabilidad cifra -> .sql)."""
    fig.add_annotation(
        text=f"Fuente: {query_name} (kala_queries.sql)",
        xref="paper",
        yref="paper",
        x=0,
        y=0,
        yshift=-55,
        showarrow=False,
        xanchor="left",
        yanchor="top",
        font={"size": 11, "color": BRAND["neutral"]},
    )
    return fig


def save_figure(fig: go.Figure, name: str, formats: tuple[str, ...] = ("svg", "png")) -> list[Path]:
    """Exporta la figura en formatos vectorial (svg/pdf) y raster a alta resolución (png)."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        path = FIGURES_DIR / f"{name}.{fmt}"
        fig.write_image(
            path, width=SLIDE_WIDTH, height=SLIDE_HEIGHT, scale=3 if fmt == "png" else 1
        )
        paths.append(path)
    return paths
