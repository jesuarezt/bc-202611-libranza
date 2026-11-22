"""Contenido del deck: slides construidas a partir de los resultados de las consultas.

`results` es {nombre_consulta: DataFrame}. Cada slide toma sus cifras de ahí y declara la
consulta como fuente, de modo que ninguna cifra del deck se escribe a mano.
"""

import pandas as pd

from bc_libranza import deck


def build_slides(results: dict[str, pd.DataFrame]) -> list[deck.Slide]:
    access = results["Q00_verificacion_acceso"].iloc[0]
    period = f"Desembolsos {access['primer_desembolso']} a {access['ultimo_desembolso']}"
    return [deck.TitleSlide("Diagnóstico de cartera y recaudo", f"Comité Directivo · {period}")]
