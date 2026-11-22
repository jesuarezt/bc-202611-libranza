from dataclasses import replace

import pytest

from bc_libranza import cleaning, local_db


@pytest.fixture
def con(raw_parquet):
    return local_db.connect(raw_parquet)


def test_views_have_expected_grain(con):
    assert local_db.grain_check(con, "loans", ["loan_number"])["duplicates"] == 0
    balances = local_db.grain_check(con, "balances", ["loan_number"])
    assert balances == {"rows": 9, "unique_keys": 3, "duplicates": 6}  # 3 cortes por crédito
    assert con.execute("SELECT COUNT(*) FROM bureau").fetchone()[0] == 3


def test_balances_expose_nested_fields(con):
    latest = con.execute(
        "SELECT COUNT(*) FROM balances WHERE balance_type_v2 = 'LATEST_MONTH_END'"
    ).fetchone()[0]
    assert latest == 3


def test_missing_parquet_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        local_db.connect(tmp_path / "missing.parquet")


def test_audit_counts_each_rule(con):
    report = cleaning.audit(con).set_index("rule")["loans"]
    assert report["edad_atipica"] == 1
    assert report["cuota_supera_tope_legal"] == 2  # 900k/1,3M y cuota con mesada 0
    assert report["mesada_no_positiva"] == 1
    assert report["score_no_calificable"] == 2  # "1" y "abc"
    assert report["fecha_desembolso_invalida"] == 0


def test_exclusion_where_only_uses_excluding_rules():
    assert cleaning.exclusion_where() == "TRUE"
    rules = (replace(cleaning.CANDIDATE_RULES[0], action="exclude"),)
    assert cleaning.exclusion_where(rules).startswith("NOT COALESCE(SAFE_CAST(origination_date")


def test_flags_sql_uses_bigquery_dialect():
    assert "SAFE_CAST(buro_risk_score AS INT64)" in cleaning.flags_sql()
