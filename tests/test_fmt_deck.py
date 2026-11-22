from pathlib import Path

import pandas as pd

from bc_libranza import deck, fmt


def test_colombian_formats():
    assert fmt.integer(1234567) == "1.234.567"
    assert fmt.pct(0.1234) == "12,3%"
    assert fmt.cop(1_234_000_000) == "$ 1,2 mil M"
    assert fmt.cop(2_500_000_000_000) == "$ 2,50 billones"
    assert fmt.cop(45_600_000) == "$ 45,6 M"


def test_render_html_escapes_and_shows_sources(tmp_path: Path):
    figure = tmp_path / "f.svg"
    figure.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    slides = [
        deck.TitleSlide("Diagnóstico", "Comité"),
        deck.KpiSlide("Cartera <hoy>", [deck.Kpi("$ 1,2 mil M", "Saldo")], source="Q01"),
        deck.ChartSlide("Conclusión", figure, source="Q02", bullets=["a & b"]),
        deck.TableSlide("Tabla", pd.DataFrame({"x": [1]}), source="Q03"),
    ]
    page = deck.render_html(slides)
    assert page.count('class="slide') == 4
    assert "Cartera &lt;hoy&gt;" in page and "a &amp; b" in page
    assert "Fuente: Q02 (kala_queries.sql)" in page
    assert "data:image/svg+xml;base64," in page
