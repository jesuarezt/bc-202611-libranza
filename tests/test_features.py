from bc_libranza import features, local_db


def test_origination_features_one_row_per_loan(raw_parquet):
    df = features.origination_features(local_db.connect(raw_parquet))
    assert len(df) == df["loan_number"].nunique() == 3
    expected = {"judicial", "mora90", "deuda_total", "meses_en_libros", "cremil_casur"}
    assert expected <= set(df.columns)
    assert (df["meses_en_libros"] == 18).all()  # desembolso ene-2025, corte jul-2026
