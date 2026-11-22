import numpy as np
import pandas as pd
import pytest

from bc_libranza import metrics, survival


def test_gini_perfect_and_inverted():
    bad = pd.Series([1, 1, 0, 0])
    score = pd.Series([300, 400, 800, 900])  # mayor score = mejor
    assert metrics.gini(bad, score) == pytest.approx(1.0)
    assert metrics.gini(bad, score, higher_is_riskier=True) == pytest.approx(-1.0)
    assert metrics.ks(bad, score) == pytest.approx(1.0)


def test_woe_iv_detects_signal():
    rng = np.random.default_rng(0)
    x = rng.normal(size=2000)
    bad = (rng.random(2000) < 1 / (1 + np.exp(-2 * x))).astype(int)
    _, iv_signal = metrics.woe_iv(pd.DataFrame({"x": x, "bad": bad}), "x", "bad")
    _, iv_noise = metrics.woe_iv(pd.DataFrame({"x": rng.normal(size=2000), "bad": bad}), "x", "bad")
    assert iv_signal > 0.3 > iv_noise


def test_woe_iv_keeps_nulls_as_bin():
    df = pd.DataFrame({"x": ["a", "b", None, "a"], "bad": [1, 0, 1, 0]})
    table, _ = metrics.woe_iv(df, "x", "bad")
    assert "NULO" in set(table["bin"])


def test_lorenz_and_hhi():
    _, g_equal = metrics.lorenz(pd.Series([10, 10, 10, 10]))
    _, g_conc = metrics.lorenz(pd.Series([0, 0, 0, 100]))
    assert g_equal == pytest.approx(0.0)
    assert g_conc == pytest.approx(0.75)
    assert metrics.hhi(pd.Series([100])) == pytest.approx(10_000)


def test_durations_censoring():
    panel = pd.DataFrame(
        {
            "loan": ["a"] * 4 + ["b"] * 3,
            "mob": [1, 2, 3, 4, 1, 2, 3],
            "bad": [0, 0, 1, 1, 0, 0, 0],
        }
    )
    d = survival.durations(panel, "loan", "mob", "bad").set_index("loan")
    assert (d.loc["a", "duration"], d.loc["a", "event"]) == (3, True)
    assert (d.loc["b", "duration"], d.loc["b", "event"]) == (3, False)


def test_life_table_kaplan_meier():
    table = survival.life_table(pd.Series([1, 2, 2, 3]), pd.Series([1, 1, 0, 0])).set_index("t")
    assert table.loc[1, "hazard"] == pytest.approx(1 / 4)
    assert table.loc[2, "hazard"] == pytest.approx(1 / 3)  # 3 en riesgo, 1 evento, 1 censura
    assert table.loc[3, "survival"] == pytest.approx(0.75 * (2 / 3))
    assert table.loc[3, "cumulative_default"] == pytest.approx(1 - 0.5)
