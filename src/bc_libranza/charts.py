"""Tema visual corporativo para Plotly, constructores de gráficos y exportación para el deck.

Colores tomados de la app de Kala (azul de acción, azul marino de titulares,
fondo azul claro y rojo de alertas). Tipografía de la app: Poppins.
Todas las funciones reciben DataFrames ordenados ("tidy") y devuelven una figura.
"""

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.colors import sample_colorscale

from bc_libranza.config import FIGURES_DIR, ROOT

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
# Buckets de mora de menor a mayor severidad: de azul (sano) a rojo (default).
BUCKET_COLORS = ["#B9D7F7", "#6FA8E8", "#F9B4A6", "#F7826F", BRAND["negative"]]
SCALE_VOLUME = [[0, "#F3F8FE"], [1, BRAND["navy"]]]
SCALE_RISK = [[0, "#FFF5F4"], [1, BRAND["negative"]]]

SLIDE_WIDTH, SLIDE_HEIGHT = 1200, 560
GEOJSON_DEPARTMENTS = ROOT / "assets" / "geo" / "departamentos.geo.json"


def _build_template() -> go.layout.Template:
    axis = {
        "showgrid": False,
        "zeroline": False,
        "linecolor": BRAND["grid"],
        "ticks": "",
        "automargin": True,  # evita etiquetas largas cortadas (pagadurías, factores)
        "title": {"font": {"size": 13, "color": BRAND["neutral"]}},
    }
    return go.layout.Template(
        layout={
            "font": {"family": FONT_FAMILY, "size": 14, "color": BRAND["text"]},
            "separators": ",.",  # convención colombiana: coma decimal, punto de miles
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
                "traceorder": "normal",
            },
            "margin": {"l": 70, "r": 30, "t": 100, "b": 90},
            "hoverlabel": {"font": {"family": FONT_FAMILY}},
        }
    )


pio.templates["kala"] = _build_template()
pio.templates.default = "kala"


def bar(
    df: pd.DataFrame,
    category: str,
    value: str,
    title: str,
    highlight: set[str] | None = None,
    value_format: str = ",.0f",
) -> go.Figure:
    """Barras horizontales ordenadas; `highlight` pinta en rojo las categorías clave."""
    data = df.sort_values(value)
    colors = [
        BRAND["negative"] if highlight and c in highlight else BRAND["navy"] for c in data[category]
    ]
    fig = go.Figure(
        go.Bar(
            x=data[value],
            y=data[category],
            orientation="h",
            marker_color=colors,
            texttemplate=f"%{{x:{value_format}}}",
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.update_layout(title=title)
    fig.update_xaxes(showticklabels=False)
    fig.update_yaxes(showgrid=False, ticksuffix="  ")
    return fig


def stacked_100(
    df: pd.DataFrame,
    x: str,
    stack: str,
    value: str,
    title: str,
    stack_order: list[str] | None = None,
    colors: list[str] | None = None,
    label_min: float | None = None,
) -> go.Figure:
    """Barras apiladas al 100%: composición de `stack` en cada `x` (p. ej. buckets por MOB).

    `label_min` muestra el % dentro de los segmentos que superen ese peso.
    """
    order = stack_order or sorted(df[stack].unique())
    palette = colors or BUCKET_COLORS
    shares = df.assign(share=df[value] / df.groupby(x)[value].transform("sum"))
    fig = go.Figure()
    for i, level in enumerate(order):
        part = shares[shares[stack] == level]
        labels = (
            [f"{s:.0%}" if s >= label_min else "" for s in part["share"]]
            if label_min is not None
            else None
        )
        fig.add_bar(
            x=part[x],
            y=part["share"],
            name=str(level),
            marker_color=palette[i % len(palette)],
            text=labels,
            textposition="inside",
            insidetextanchor="middle",
            hovertemplate="%{x}: %{y:.1%}<extra>" + str(level) + "</extra>",
        )
    fig.update_layout(title=title, barmode="stack", bargap=0.15, uniformtext_minsize=11)
    fig.update_xaxes(type="category")
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return fig


def stacked_bars(
    df: pd.DataFrame, x: str, stack: str, value: str, title: str, y_title: str = ""
) -> go.Figure:
    """Columnas apiladas en valores absolutos (p. ej. desembolsos por mes y producto)."""
    fig = go.Figure()
    for i, level in enumerate(sorted(df[stack].unique())):
        part = df[df[stack] == level]
        fig.add_bar(x=part[x], y=part[value], name=str(level), marker_color=SERIES[i % len(SERIES)])
    fig.update_layout(title=title, barmode="stack", bargap=0.2)
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text=y_title)
    return fig


def grouped_bars(
    df: pd.DataFrame,
    category: str,
    series: dict[str, tuple[str, str]],
    title: str,
    value_format: str = ".0%",
) -> go.Figure:
    """Barras horizontales agrupadas. `series` = {columna: (nombre en leyenda, color)}."""
    fig = go.Figure()
    for column, (name, color) in series.items():
        fig.add_bar(
            y=df[category],
            x=df[column],
            name=name,
            orientation="h",
            marker_color=color,
            texttemplate=f"%{{x:{value_format}}}",
            textposition="outside",
            cliponaxis=False,
        )
    fig.update_layout(title=title, barmode="group", bargap=0.25, bargroupgap=0.05)
    fig.update_xaxes(tickformat=value_format, showgrid=True, gridcolor=BRAND["grid"])
    fig.update_yaxes(autorange="reversed", showgrid=False, ticksuffix="  ")
    return fig


def histogram(df: pd.DataFrame, x: str, title: str, nbins: int = 40) -> go.Figure:
    fig = go.Figure(go.Histogram(x=df[x], nbinsx=nbins, marker_color=BRAND["primary"]))
    fig.update_layout(title=title, bargap=0.05)
    return fig


def box(df: pd.DataFrame, category: str, value: str, title: str) -> go.Figure:
    """Boxplot por categoría, ordenado por mediana."""
    order = df.groupby(category)[value].median().sort_values().index
    fig = go.Figure()
    for cat in order:
        fig.add_box(
            y=df.loc[df[category] == cat, value],
            name=str(cat),
            marker_color=BRAND["navy"],
            fillcolor=BRAND["light"],
            boxpoints="outliers",
            line_width=1.5,
        )
    fig.update_layout(title=title, showlegend=False)
    return fig


def heatmap(
    matrix: pd.DataFrame,
    title: str,
    risk: bool = False,
    text_format: str = ".1%",
) -> go.Figure:
    """Matriz anotada (cosecha × MOB, pagaduría × causa, roll rates). Índice = filas."""
    fig = go.Figure(
        go.Heatmap(
            z=matrix.values,
            x=[str(c) for c in matrix.columns],
            y=[str(i) for i in matrix.index],
            colorscale=SCALE_RISK if risk else SCALE_VOLUME,
            texttemplate=f"%{{z:{text_format}}}",
            textfont={"size": 11},
            xgap=2,
            ygap=2,
            colorbar={"thickness": 12, "outlinewidth": 0, "tickformat": text_format},
        )
    )
    fig.update_layout(title=title)
    # Categóricos: evita que "2025-01" se interprete como fecha o que se salten etiquetas.
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False)
    fig.update_xaxes(type="category", side="top")
    return fig


def lines(
    df: pd.DataFrame,
    x: str,
    y: str,
    series: str,
    title: str,
    y_format: str = ".0%",
    highlight: set[str] | None = None,
) -> go.Figure:
    """Una línea por serie (curvas S, hazard por MOB); `highlight` resalta series en rojo.

    Con más series que la paleta base usa un degradado (antiguas claras → recientes oscuras),
    natural para cosechas.
    """
    groups = list(df.sort_values(x).groupby(series, sort=True))
    palette = (
        SERIES
        if len(groups) <= len(SERIES)
        else sample_colorscale([[0, "#B9D7F7"], [1, BRAND["navy"]]], len(groups))
    )
    fig = go.Figure()
    for i, (name, part) in enumerate(groups):
        is_hot = highlight is not None and str(name) in highlight
        color = BRAND["negative"] if is_hot else palette[i]
        fig.add_scatter(
            x=part[x],
            y=part[y],
            name=str(name),
            mode="lines",
            line={"color": color, "width": 3 if is_hot else 2},
        )
    fig.update_layout(title=title)
    fig.update_yaxes(tickformat=y_format)
    return fig


def waterfall(steps: pd.DataFrame, label: str, value: str, title: str) -> go.Figure:
    """Cascada: primera fila = total inicial, intermedias = variaciones, última = total."""
    measures = ["absolute"] + ["relative"] * (len(steps) - 2) + ["total"]
    fig = go.Figure(
        go.Waterfall(
            x=steps[label],
            y=steps[value],
            measure=measures,
            increasing={"marker": {"color": BRAND["positive"]}},
            decreasing={"marker": {"color": BRAND["negative"]}},
            totals={"marker": {"color": BRAND["navy"]}},
            connector={"line": {"color": BRAND["grid"]}},
            texttemplate="%{y:,.0f}",
            textposition="outside",
        )
    )
    fig.update_layout(title=title, showlegend=False)
    return fig


def tornado(
    df: pd.DataFrame,
    label: str,
    low: str,
    high: str,
    base: float,
    title: str,
    low_name: str = "Escenario bajo",
    high_name: str = "Escenario alto",
    value_format: str = ".1%",
) -> go.Figure:
    """Tornado: desviación de cada factor frente a `base`, ordenado por amplitud total."""
    data = df.assign(span=(df[high] - df[low]).abs()).sort_values("span")
    fig = go.Figure()
    for col, name, color in (
        (low, low_name, BRAND["primary"]),
        (high, high_name, BRAND["negative"]),
    ):
        fig.add_bar(
            y=data[label],
            x=data[col] - base,
            base=base,
            orientation="h",
            name=name,
            marker_color=color,
            customdata=data[col],
            hovertemplate=f"%{{y}}: %{{customdata:{value_format}}}<extra>{name}</extra>",
        )
    fig.add_vline(x=base, line_color=BRAND["navy"], line_width=1)
    fig.update_layout(title=title, barmode="overlay")
    fig.update_xaxes(tickformat=value_format, showgrid=True, gridcolor=BRAND["grid"])
    fig.update_yaxes(showgrid=False, ticksuffix="  ")
    return fig


def sankey(flows: pd.DataFrame, source: str, target: str, value: str, title: str) -> go.Figure:
    """Flujos entre estados (originación → estado de recaudo → bucket de mora)."""
    nodes = list(dict.fromkeys([*flows[source], *flows[target]]))
    index = {n: i for i, n in enumerate(nodes)}
    node_colors = [
        BRAND["negative"]
        if any(k in str(n).lower() for k in ("90", "mora", "default"))
        else BRAND["navy"]
        for n in nodes
    ]
    fig = go.Figure(
        go.Sankey(
            node={
                "label": nodes,
                "color": node_colors,
                "pad": 18,
                "thickness": 16,
                "line": {"width": 0},
            },
            link={
                "source": flows[source].map(index),
                "target": flows[target].map(index),
                "value": flows[value],
                "color": "rgba(22,110,214,0.18)",
            },
        )
    )
    fig.update_layout(title=title)
    return fig


def gain_curve(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str,
    gini: float | None = None,
    label: str = "Modelo",
) -> go.Figure:
    """Curva ROC/CAP o Lorenz con la diagonal de azar; muestra el Gini en la leyenda."""
    name = f"{label} (Gini {gini:.0%})" if gini is not None else label
    fig = go.Figure()
    fig.add_scatter(
        x=[0, 1],
        y=[0, 1],
        mode="lines",
        name="Azar",
        line={"color": BRAND["neutral"], "dash": "dash", "width": 1},
    )
    fig.add_scatter(
        x=df[x], y=df[y], mode="lines", name=name, line={"color": BRAND["primary"], "width": 3}
    )
    fig.update_layout(title=title)
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return fig


def choropleth_departments(
    df: pd.DataFrame,
    dept_code: str,
    value: str,
    title: str,
    risk: bool = False,
    value_format: str = ",.0f",
) -> go.Figure:
    """Mapa por departamento; `dept_code` = código DANE de 2 dígitos (texto)."""
    geojson = json.loads(GEOJSON_DEPARTMENTS.read_text(encoding="latin-1"))
    fig = go.Figure(
        go.Choropleth(
            geojson=geojson,
            featureidkey="properties.DPTO",
            locations=df[dept_code],
            z=df[value],
            colorscale=SCALE_RISK if risk else SCALE_VOLUME,
            marker_line_color="white",
            marker_line_width=0.6,
            colorbar={"thickness": 12, "outlinewidth": 0, "tickformat": value_format},
        )
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(title=title)
    return fig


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


def save_figure(
    fig: go.Figure,
    name: str,
    formats: tuple[str, ...] = ("svg", "png"),
    out_dir: Path = FIGURES_DIR,
) -> list[Path]:
    """Exporta la figura en vectorial (svg/pdf) y raster a alta resolución (png)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        path = out_dir / f"{name}.{fmt}"
        scale = 3 if fmt == "png" else 1
        fig.write_image(path, width=SLIDE_WIDTH, height=SLIDE_HEIGHT, scale=scale)
        paths.append(path)
    return paths
