"""Los constructores de gráficos producen figuras válidas con datos sintéticos."""

import numpy as np
import pandas as pd
import pytest

from bc_libranza import charts

RNG = np.random.default_rng(42)
BUCKETS = ["01. Current", "02. 1-29", "03. 30-59", "04. 60-89", "05. 90+"]


@pytest.fixture
def categories() -> pd.DataFrame:
    return pd.DataFrame(
        {"pagaduria": ["Colpensiones", "Fopep", "Casur"], "saldo": [50.0, 30.0, 20.0]}
    )


def test_bar_highlights_requested_category(categories):
    fig = charts.bar(categories, "pagaduria", "saldo", "t", highlight={"Casur"})
    colors = dict(zip(fig.data[0].y, fig.data[0].marker.color, strict=True))
    assert colors["Casur"] == charts.BRAND["negative"]


def test_stacked_100_shares_sum_to_one():
    df = pd.DataFrame(
        [(mob, b, RNG.integers(1, 100)) for mob in range(1, 7) for b in BUCKETS],
        columns=["mob", "bucket", "creditos"],
    )
    fig = charts.stacked_100(df, "mob", "bucket", "creditos", "t", stack_order=BUCKETS)
    totals = np.sum([np.asarray(trace.y, dtype=float) for trace in fig.data], axis=0)
    assert np.allclose(totals, 1.0)


def test_waterfall_measures():
    steps = pd.DataFrame(
        {
            "paso": ["Esperado", "Embargo", "Pendiente listado", "Recaudado"],
            "valor": [100.0, -10.0, -15.0, 75.0],
        }
    )
    fig = charts.waterfall(steps, "paso", "valor", "t")
    assert list(fig.data[0].measure) == ["absolute", "relative", "relative", "total"]


def test_tornado_orders_by_span():
    df = pd.DataFrame(
        {
            "factor": ["Edad", "Score", "Carga"],
            "bajo": [0.05, 0.02, 0.06],
            "alto": [0.09, 0.15, 0.08],
        }
    )
    fig = charts.tornado(df, "factor", "bajo", "alto", base=0.07, title="t")
    assert list(fig.data[0].y)[-1] == "Score"  # mayor amplitud arriba


def test_sankey_maps_nodes():
    flows = pd.DataFrame(
        {
            "origen": ["Desembolsado", "Desembolsado"],
            "destino": ["Incorporado", "Mora 90+"],
            "creditos": [80, 20],
        }
    )
    fig = charts.sankey(flows, "origen", "destino", "creditos", "t")
    assert list(fig.data[0].node.label) == ["Desembolsado", "Incorporado", "Mora 90+"]


def test_choropleth_uses_dane_codes():
    df = pd.DataFrame({"cod_dpto": ["05", "11", "76"], "saldo": [3.0, 5.0, 2.0]})
    fig = charts.choropleth_departments(df, "cod_dpto", "saldo", "t")
    assert fig.data[0].featureidkey == "properties.DPTO"


def test_remaining_builders_return_figures():
    panel = pd.DataFrame(
        {
            "cosecha": ["2024-01"] * 3 + ["2024-02"] * 3,
            "mob": [1, 2, 3] * 2,
            "tasa": [0.01, 0.02, 0.04, 0.02, 0.05, 0.08],
        }
    )
    matrix = panel.pivot(index="cosecha", columns="mob", values="tasa")
    sample = pd.DataFrame({"pagaduria": RNG.choice(["A", "B"], 50), "edad": RNG.normal(70, 6, 50)})
    curve = pd.DataFrame({"fpr": [0, 0.3, 1], "tpr": [0, 0.6, 1]})
    figures = [
        charts.lines(panel, "mob", "tasa", "cosecha", "t", highlight={"2024-02"}),
        charts.heatmap(matrix, "t", risk=True),
        charts.histogram(sample, "edad", "t"),
        charts.box(sample, "pagaduria", "edad", "t"),
        charts.gain_curve(curve, "fpr", "tpr", "t", gini=0.4),
    ]
    assert all(len(f.data) >= 1 for f in figures)


def test_dumbbell_draws_one_range_per_category_and_series():
    df = pd.DataFrame(
        {
            "factor": ["Edad", "Edad", "Score", "Score"],
            "grupo": ["A", "B", "A", "B"],
            "bajo": [0.01, 0.02, 0.03, 0.01],
            "alto": [0.10, 0.05, 0.08, 0.04],
        }
    )
    fig = charts.dumbbell(df, "factor", "grupo", "bajo", "alto", "t", {"A": "#f00", "B": "#00f"})
    lines = [tr for tr in fig.data if tr.mode == "lines"]
    assert len(lines) == 4
    assert sum(tr.showlegend for tr in fig.data if tr.mode == "markers+text") == 2
