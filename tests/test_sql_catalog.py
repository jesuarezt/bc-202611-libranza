import pytest

from bc_libranza.sql_catalog import load_queries


def test_load_queries_splits_named_blocks(tmp_path):
    sql = tmp_path / "q.sql"
    sql.write_text(
        "-- encabezado\n-- name: Q01_a\nSELECT 1;\n\n-- name: Q02_b\n-- comentario\nSELECT 2;\n",
        encoding="utf-8",
    )
    queries = load_queries(sql)
    assert list(queries) == ["Q01_a", "Q02_b"]
    assert queries["Q02_b"].endswith("SELECT 2;")
    assert "SELECT 2" not in queries["Q01_a"]


def test_load_queries_rejects_duplicates(tmp_path):
    sql = tmp_path / "q.sql"
    sql.write_text("-- name: Q01\nSELECT 1;\n-- name: Q01\nSELECT 2;\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_queries(sql)


def test_deliverable_sql_parses():
    assert "Q00_verificacion_acceso" in load_queries()


def test_question_reads_header():
    from bc_libranza.sql_catalog import question

    assert question("-- name: Q01\n-- Responde: ¿cómo está la cartera?\nSELECT 1") == (
        "¿cómo está la cartera?"
    )
    assert question("SELECT 1") == ""


def test_every_deliverable_query_declares_its_question():
    from bc_libranza.sql_catalog import question

    assert all(question(sql) for sql in load_queries().values())


def test_strip_comments_keeps_strings_and_code():
    from bc_libranza.sql_catalog import strip_comments

    sql = "-- encabezado\nSELECT 'a--b' AS x,  -- comentario\n  1\n\n-- fin\nFROM t;"
    assert strip_comments(sql) == "SELECT 'a--b' AS x,\n  1\nFROM t;"
