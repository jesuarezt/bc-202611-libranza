import numpy as np
import pandas as pd
import pytest

from bc_libranza.multivariate import mca


@pytest.fixture
def associated() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    a = rng.choice(["x", "y"], 400)
    b = np.where(rng.random(400) < 0.9, np.where(a == "x", "p", "q"), np.where(a == "x", "q", "p"))
    noise = rng.choice(["m", "n", "o"], 400)
    outcome = np.where(a == "x", "malo", "bueno")
    return pd.DataFrame({"a": a, "b": b, "ruido": noise, "desenlace": outcome})


def test_mca_first_dimension_separates_associated_categories(associated):
    res = mca(associated, ["a", "b", "ruido"], supplementary=["desenlace"])
    d1 = res.categories["dim1"]
    assert np.sign(d1["a: x"]) == np.sign(d1["b: p"]) != np.sign(d1["a: y"])
    assert abs(d1["ruido: m"]) < abs(d1["a: x"])


def test_supplementary_follows_its_profile_without_building_axes(associated):
    res = mca(associated, ["a", "b", "ruido"], supplementary=["desenlace"])
    cats = res.categories
    assert (
        cats.loc[cats["tipo"] == "suplementaria"].index == ["desenlace: bueno", "desenlace: malo"]
    ).all()
    assert np.sign(cats.loc["desenlace: malo", "dim1"]) == np.sign(cats.loc["a: x", "dim1"])
    assert res.inertia.sum() == pytest.approx(1.0)
    assert len(res.rows) == len(associated)
