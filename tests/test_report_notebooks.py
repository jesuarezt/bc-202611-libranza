from pathlib import Path

import nbformat
import pandas as pd
import pytest

from bc_libranza import deck, report
from bc_libranza.config import ROOT


def test_title_slide_uses_query_dates():
    results = {
        "Q00_verificacion_acceso": pd.DataFrame(
            {
                "creditos": [10],
                "primer_desembolso": ["2024-01-02"],
                "ultimo_desembolso": ["2026-10-30"],
            }
        )
    }
    title = report._title(results)
    assert isinstance(title, deck.TitleSlide)
    assert "2024-01-02" in title.subtitle and "2026-10-30" in title.subtitle


@pytest.mark.parametrize("path", sorted((ROOT / "notebooks").glob("*.ipynb")), ids=lambda p: p.stem)
def test_notebook_code_compiles(path: Path):
    nb = nbformat.read(path, as_version=4)
    for cell in nb.cells:
        if cell.cell_type == "code":
            compile(cell.source, str(path), "exec")
