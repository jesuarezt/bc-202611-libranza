import pytest

from bc_libranza import geo


def test_normalize_strips_accents_and_punctuation():
    assert geo.normalize("  Bogotá, D.C. ") == "BOGOTA D C"
    assert geo.normalize("SAN JOSÉ DE CÚCUTA") == "SAN JOSE DE CUCUTA"
    assert geo.normalize(None) == ""


@pytest.mark.parametrize("target", sorted(set(geo.ALIASES.values())))
def test_alias_targets_exist_in_divipola(target):
    assert target in set(geo.divipola()["name_norm"])


def test_match_cities_resolution_types():
    result = geo.match_cities(["MEDELLÍN", "bogota", "ARMENIA", "LA UNION", "XYZ", "MEDELLÍN"])
    m = result.set_index("city_raw")
    assert len(result) == 5  # valores distintos
    assert (m.loc["MEDELLÍN", "match"], m.loc["MEDELLÍN", "cod_dpto"]) == ("unico", "05")
    assert m.loc["bogota", "cod_dpto"] == "11"
    assert (m.loc["ARMENIA", "match"], m.loc["ARMENIA", "cod_dpto"]) == ("capital", "63")
    assert m.loc["LA UNION", "match"] == "ambiguo"
    assert m.loc["XYZ", "match"] == "sin_match"


def test_bigquery_cte_escapes_and_skips_unmatched():
    cte = geo.to_bigquery_cte(geo.match_cities(["MEDELLÍN", "XYZ", "O'HIGGINS"]))
    assert "STRUCT('MEDELLÍN' AS ciudad_original, '05' AS cod_dpto" in cte
    assert "XYZ" not in cte and "O\\'HIGGINS" not in cte  # sin match no entra
