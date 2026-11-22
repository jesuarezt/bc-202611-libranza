"""Tema visual corporativo para Plotly y exportación de figuras para el deck.

Colores tomados de la app de Kala (azul de acción, azul marino de titulares,
fondo azul claro y rojo de alertas). Tipografía de la app: Poppins.
"""

from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

from bc_libranza.config import FIGURES_DIR

BRAND = {
    "primary": "#166ED6",
    "navy": "#052946",
    "light": "#D6ECFF",
    "negative": "#F74C4A",
    "positive": "#5FAB7F",
    "neutral": "#8A94A3",
    "text": "#052946",
    "grid": "#E6ECF2",
}
FONT_FAMILY = "Poppins, Segoe UI, Arial"
# Secuencia azul de marca; el rojo se reserva para resaltar el problema, no como serie.
SERIES = [BRAND["navy"], BRAND["primary"], "#6FA8E8", "#B9D7F7", BRAND["neutral"]]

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
