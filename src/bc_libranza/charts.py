"""Tema visual corporativo para Plotly, constructores de gráficos y exportación para el deck.

Colores tomados de la app de Kala (azul de acción, azul marino de titulares,
fondo azul claro y rojo de alertas). Tipografía de la app: Poppins.
Todas las funciones reciben DataFrames ordenados ("tidy") y devuelven una figura.
"""

import json
from pathlib import Path

import numpy as np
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
SCALE_DIVERGING = [[0, BRAND["negative"]], [0.5, "#FFFFFF"], [1, BRAND["primary"]]]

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
    sort: bool = True,
) -> go.Figure:
    """Barras horizontales (ordenadas por valor o, con `sort=False`, en el orden del df de arriba
    abajo); `highlight` pinta en rojo las categorías clave."""
    data = df.sort_values(value) if sort else df.iloc[::-1]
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
    fig.update_layout(
        title=title, barmode="stack", bargap=0.15, uniformtext_minsize=10, uniformtext_mode="hide"
    )
    fig.update_xaxes(type="category")
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return fig


def stacked_bars(
    df: pd.DataFrame,
    x: str,
    stack: str,
    value: str,
    title: str,
    y_title: str = "",
    total_format: str = ",.0f",
) -> go.Figure:
    """Columnas apiladas en valores absolutos con el total escrito sobre cada columna."""
    fig = go.Figure()
    for i, level in enumerate(sorted(df[stack].unique())):
        part = df[df[stack] == level]
        fig.add_bar(x=part[x], y=part[value], name=str(level), marker_color=SERIES[i % len(SERIES)])
    totals = df.groupby(x, sort=False)[value].sum()
    fig.add_scatter(
        x=totals.index,
        y=totals.values,
        mode="text",
        texttemplate=f"%{{y:{total_format}}}",
        textposition="top center",
        textfont={"size": 10, "color": BRAND["navy"]},
        showlegend=False,
        hoverinfo="skip",
        cliponaxis=False,
    )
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
    diverging: bool = False,
) -> go.Figure:
    """Matriz anotada (cosecha × MOB, pagaduría × causa, roll rates). Índice = filas.

    `diverging` usa rojo–blanco–azul centrado en 0 (correlaciones, cargas de PCA).
    """
    scale = SCALE_DIVERGING if diverging else SCALE_RISK if risk else SCALE_VOLUME
    fig = go.Figure(
        go.Heatmap(
            z=matrix.values,
            x=[str(c) for c in matrix.columns],
            y=[str(i) for i in matrix.index],
            colorscale=scale,
            zmid=0 if diverging else None,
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
    end_labels: bool = True,
    label_format: str | None = None,
    order: list[str] | None = None,
) -> go.Figure:
    """Una línea por serie (curvas S, hazard por MOB); `highlight` resalta series en rojo.

    Con más series que la paleta base usa un degradado (antiguas claras → recientes oscuras),
    natural para cosechas. `end_labels` escribe el último valor de cada serie al final de la línea.
    """
    groups = list(df.sort_values(x).groupby(series, sort=True))
    if order:  # orden explícito de las series (p. ej. cronológico)
        groups.sort(key=lambda g: order.index(g[0]))
    palette = (
        SERIES
        if len(groups) <= len(SERIES)
        else sample_colorscale([[0, "#B9D7F7"], [1, BRAND["navy"]]], len(groups))
    )
    fig = go.Figure()
    for i, (name, part) in enumerate(groups):
        is_hot = highlight is not None and str(name) in highlight
        color = BRAND["negative"] if is_hot else palette[i]
        label = (
            [""] * (len(part) - 1) + [f"%{{y:{label_format or y_format}}}"] if end_labels else None
        )
        fig.add_scatter(
            x=part[x],
            y=part[y],
            name=str(name),
            mode="lines+text" if end_labels else "lines",
            line={"color": color, "width": 3 if is_hot else 2},
            texttemplate=label,
            textposition="middle right",
            textfont={"color": color, "size": 11},
            cliponaxis=False,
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
            texttemplate=f"%{{customdata:{value_format}}}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=f"%{{y}}: %{{customdata:{value_format}}}<extra>{name}</extra>",
        )
    fig.add_vline(x=base, line_color=BRAND["navy"], line_width=1)
    fig.update_layout(title=title, barmode="overlay")
    fig.update_xaxes(tickformat=value_format, showgrid=True, gridcolor=BRAND["grid"])
    fig.update_yaxes(showgrid=False, ticksuffix="        ")
    return fig


def dumbbell(
    df: pd.DataFrame,
    category: str,
    series: str,
    low: str,
    high: str,
    title: str,
    colors: dict[str, str],
    value_format: str = ".1%",
) -> go.Figure:
    """Rango mínimo–máximo por categoría y serie: una línea con un punto en cada extremo."""
    categories = list(dict.fromkeys(df[category]))[::-1]
    offsets = np.linspace(0.18, -0.18, len(colors))
    fig = go.Figure()
    for (name, color), offset in zip(colors.items(), offsets, strict=True):
        sub = df[df[series] == name].set_index(category).reindex(categories)
        y = [categories.index(c) + offset for c in categories]
        for x0, x1, yy in zip(sub[low], sub[high], y, strict=True):
            fig.add_scatter(
                x=[x0, x1],
                y=[yy, yy],
                mode="lines",
                line={"color": color, "width": 6},
                showlegend=False,
                hoverinfo="skip",
            )
        for col, position in ((low, "middle left"), (high, "middle right")):
            fig.add_scatter(
                x=sub[col],
                y=y,
                mode="markers+text",
                name=name,
                legendgroup=name,
                showlegend=col == high,
                marker={"color": color, "size": 12},
                text=[f"{v:{value_format}}".replace(".", ",") for v in sub[col]],
                textposition=position,
                textfont={"size": 11, "color": color},
                cliponaxis=False,
            )
    fig.update_layout(title=title)
    fig.update_yaxes(
        tickvals=list(range(len(categories))),
        ticktext=categories,
        showgrid=False,
        range=[-0.6, len(categories) - 0.4],
    )
    fig.update_xaxes(tickformat=".0%", showgrid=True, gridcolor=BRAND["grid"])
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


def scatter_labeled(
    df: pd.DataFrame,
    x: str,
    y: str,
    label: str,
    title: str,
    x_title: str,
    y_title: str,
    x_format: str = ".0%",
    y_format: str = ".0%",
    size: str | None = None,
) -> go.Figure:
    """Dispersión con etiqueta por punto (p. ej. cosechas); `size` escala el tamaño del punto."""
    sizes = 12 if size is None else (df[size] / df[size].max() * 38 + 8)
    fig = go.Figure(
        go.Scatter(
            x=df[x],
            y=df[y],
            mode="markers+text",
            text=df[label],
            textposition=[
                "top center" if i % 2 == 0 else "bottom center"
                for i in df[y].rank(method="first").astype(int)
            ],
            marker={
                "size": sizes,
                "color": BRAND["primary"],
                "opacity": 0.85,
                "line": {"color": "white", "width": 1},
            },
        )
    )
    fig.update_layout(title=title, showlegend=False)
    fig.update_xaxes(
        title_text=x_title, tickformat=x_format, showgrid=True, gridcolor=BRAND["grid"]
    )
    fig.update_yaxes(title_text=y_title, tickformat=y_format)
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
    """Mapa por departamento; `dept_code` = código DANE de 2 dígitos (texto).

    Todos los departamentos se dibujan como croquis (gris claro, borde oscuro); los que traen
    dato en `df` se colorean encima. Así ningún departamento desaparece del mapa.
    """
    geojson = json.loads(GEOJSON_DEPARTMENTS.read_text(encoding="latin-1"))
    all_codes = [feature["properties"]["DPTO"] for feature in geojson["features"]]
    border = {"marker_line_color": "#4A5361", "marker_line_width": 0.5}
    fig = go.Figure(
        go.Choropleth(
            geojson=geojson,
            featureidkey="properties.DPTO",
            locations=all_codes,
            z=[0] * len(all_codes),
            colorscale=[[0, "#F1F3F6"], [1, "#F1F3F6"]],
            showscale=False,
            hoverinfo="skip",
            **border,
        )
    )
    fig.add_choropleth(
        geojson=geojson,
        featureidkey="properties.DPTO",
        locations=df[dept_code],
        z=df[value],
        colorscale=SCALE_RISK if risk else SCALE_VOLUME,
        colorbar={"thickness": 12, "outlinewidth": 0, "tickformat": value_format},
        **border,
    )
    # Encuadre de Colombia continental: San Andrés queda fuera para no encoger el mapa.
    fig.update_geos(visible=False, lonaxis_range=[-79.5, -66.5], lataxis_range=[-4.4, 12.7])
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


# Tamaños en px igual al espacio que ocupa la figura en el slide (1280×720), para que las
# fuentes se vean del mismo tamaño en todas las figuras.
SIZES = {
    "full": (SLIDE_WIDTH, SLIDE_HEIGHT),
    "half": (570, 370),
    "stack": (690, 234),
    "tall": (690, 490),
    "wide": (1168, 415),
}


def save_figure(
    fig: go.Figure,
    name: str,
    formats: tuple[str, ...] = ("svg", "png"),
    out_dir: Path = FIGURES_DIR,
    size: str = "full",
) -> list[Path]:
    """Exporta la figura en vectorial (svg) y raster a alta resolución (png).

    `size`: "full" (un gráfico por slide), "half" (dos lado a lado), "stack" (dos apilados)
    o "tall" (uno solo junto a texto).
    """
    width, height = SIZES[size]
    if size != "full":
        compact = {"l": 50, "r": 15, "t": 62, "b": 35}
        own = fig.layout.margin  # respeta los márgenes que el gráfico ya definió
        fig.update_layout(
            font_size=11,
            title_font_size=13,
            legend_font_size=10,
            margin={
                k: getattr(own, k) if getattr(own, k) is not None else v for k, v in compact.items()
            },
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        path = out_dir / f"{name}.{fmt}"
        scale = 3 if fmt == "png" else 1
        fig.write_image(path, width=width, height=height, scale=scale)
        paths.append(path)
    return paths
