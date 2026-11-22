"""Métricas de discriminación y concentración (laboratorio; las del deck se replican en SQL).

- Gini = 2·AUC − 1: qué tan bien ordena una variable a buenos y malos (0 azar, 1 perfecto).
- KS: máxima separación entre las distribuciones acumuladas de buenos y malos.
- WoE/IV: poder predictivo por tramo de una variable (base del scorecard).
- Lorenz/Gini de concentración y HHI: qué tan concentrada está la cartera.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve


def _risk_score(score: pd.Series, higher_is_riskier: bool) -> pd.Series:
    return score if higher_is_riskier else -score


def gini(bad: pd.Series, score: pd.Series, higher_is_riskier: bool = False) -> float:
    """Gini de `score` para separar `bad` (1 = malo). El score de buró es mayor = mejor."""
    return 2 * roc_auc_score(bad, _risk_score(score, higher_is_riskier)) - 1


def ks(bad: pd.Series, score: pd.Series, higher_is_riskier: bool = False) -> float:
    fpr, tpr, _ = roc_curve(bad, _risk_score(score, higher_is_riskier))
    return float(np.max(tpr - fpr))


def roc_points(bad: pd.Series, score: pd.Series, higher_is_riskier: bool = False) -> pd.DataFrame:
    fpr, tpr, _ = roc_curve(bad, _risk_score(score, higher_is_riskier))
    return pd.DataFrame({"fpr": fpr, "tpr": tpr})


def woe_iv(df: pd.DataFrame, feature: str, bad: str, bins: int = 10) -> tuple[pd.DataFrame, float]:
    """Tabla WoE por tramo y su IV. Numéricas por cuantiles; nulos en su propio tramo.

    WoE = ln(% buenos / % malos); se suaviza con 0,5 para tramos sin buenos o sin malos.
    IV < 0,02 inútil · 0,02–0,1 débil · 0,1–0,3 medio · > 0,3 fuerte.
    """
    values = df[feature]
    if pd.api.types.is_numeric_dtype(values) and values.nunique() > bins:
        groups = pd.qcut(values, q=bins, duplicates="drop").astype(str)
    else:
        groups = values.astype(str)
    groups = groups.where(values.notna(), "NULO")
    table = (
        pd.DataFrame({"bin": groups, "bad": df[bad]})
        .groupby("bin", observed=True)["bad"]
        .agg(n="count", bads="sum")
        .reset_index()
    )
    table["goods"] = table["n"] - table["bads"]
    pct_good = (table["goods"] + 0.5) / table["goods"].sum()
    pct_bad = (table["bads"] + 0.5) / table["bads"].sum()
    table["bad_rate"] = table["bads"] / table["n"]
    table["woe"] = np.log(pct_good / pct_bad)
    table["iv"] = (pct_good - pct_bad) * table["woe"]
    return table, float(table["iv"].sum())


def lorenz(values: pd.Series) -> tuple[pd.DataFrame, float]:
    """Curva de Lorenz (participantes ordenados de menor a mayor) y su Gini de concentración."""
    v = np.sort(values.to_numpy(dtype=float))
    cum_value = np.concatenate([[0.0], np.cumsum(v) / v.sum()])
    cum_items = np.linspace(0, 1, len(v) + 1)
    area = np.trapezoid(cum_value, cum_items)
    return pd.DataFrame({"share_items": cum_items, "share_value": cum_value}), float(1 - 2 * area)


def hhi(values: pd.Series) -> float:
    """Herfindahl-Hirschman (0–10.000). > 2.500 = alta concentración."""
    shares = values / values.sum() * 100
    return float((shares**2).sum())
