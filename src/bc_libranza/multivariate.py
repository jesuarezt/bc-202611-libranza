"""Análisis de correspondencias múltiples (MCA) para variables categóricas.

MCA = análisis de correspondencias sobre la matriz indicadora (una columna por categoría).
Categorías cercanas en el mapa tienden a aparecer en los mismos créditos. Las variables
suplementarias (p. ej. el desenlace) no construyen los ejes: se proyectan como baricentro de los
créditos que las tienen, para ver con qué perfil se asocian sin que lo definan.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class MCAResult:
    inertia: pd.Series  # proporción de inercia por dimensión
    categories: pd.DataFrame  # coordenadas principales de categorías activas y suplementarias
    rows: pd.DataFrame  # coordenadas principales de las filas


def mca(
    data: pd.DataFrame,
    active: list[str],
    supplementary: list[str] | None = None,
    n_components: int = 2,
) -> MCAResult:
    """MCA sobre las columnas `active`; `supplementary` se proyectan sin afectar los ejes."""
    indicator = pd.get_dummies(data[active].astype(str), prefix_sep=": ", dtype=float)
    p = indicator.to_numpy() / indicator.to_numpy().sum()
    r, c = p.sum(axis=1), p.sum(axis=0)
    residuals = (p - np.outer(r, c)) / np.sqrt(np.outer(r, c))
    u, s, vt = np.linalg.svd(residuals, full_matrices=False)
    k = n_components
    dims = [f"dim{i + 1}" for i in range(k)]
    rows = pd.DataFrame(u[:, :k] * s[:k] / np.sqrt(r)[:, None], index=data.index, columns=dims)
    cols = pd.DataFrame(
        vt[:k].T * s[:k] / np.sqrt(c)[:, None], index=indicator.columns, columns=dims
    )
    cols["tipo"] = "activa"
    if supplementary:
        standard = rows / s[:k]
        for var in supplementary:
            means = standard.groupby(data[var].astype(str)).mean()
            means.index = [f"{var}: {v}" for v in means.index]
            cols = pd.concat([cols, means.assign(tipo="suplementaria")])
    inertia = pd.Series(s**2 / (s**2).sum(), index=[f"dim{i + 1}" for i in range(len(s))])
    return MCAResult(inertia=inertia, categories=cols, rows=rows)
