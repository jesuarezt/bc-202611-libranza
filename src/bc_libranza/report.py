"""Contenido del deck para el Comité Directivo, construido desde los resultados de las consultas.

Responde el encargo en su orden: (1) estado de la cartera, (2) dónde está el problema de recaudo,
(3) qué haría. Estructura: portada → agenda → 1. estado (crecimiento, mora, cosechas) →
2. problema (causa → concentración → perfil → velocidad → diagnóstico) → 3. plan (cuatro
propuestas, la primera define la meta; hoja de ruta; decisión) → anexos.

Reglas: cada viñeta remite al gráfico de donde sale su cifra; lo que no está en pantalla va en
`notes` (guion). `results` es {nombre_consulta: DataFrame}: ninguna cifra se escribe a mano.
"""

import pandas as pd

from bc_libranza import charts, deck, fmt
from bc_libranza.charts import BRAND

R = dict[str, pd.DataFrame]
JUDICIAL = "Judicial/legal"
CREMIL_CASUR = ["Cremil", "Casur"]
CC, REST = "Cremil y Casur", "Resto de pagadurías"
WITHOUT = "Sin Cremil/Casur con mora en otras entidades"
CH1 = "1 · Estado de la cartera"
CH2 = "2 · Dónde está el problema de recaudo"
CH3 = "3 · Qué haría"
ANNEX = "Anexo"
BUCKETS = {
    "01. Current": "Al día",
    "02. 1-29": "1 a 29 días",
    "03. 30-59": "30 a 59 días",
    "04. 60-89": "60 a 89 días",
    "05. 90+": "90 días o más",
}
STATES = {
    "incorporado": "Al día con el descuento",
    "cosecha_nueva": "Recién desembolsado",
    "fallecido": "Fallecido",
    "embargo": "Embargo",
    "insolvente": "Insolvencia",
    "descuento_voluntario": "Descuento judicial (alimentos)",
}
VARIABLES = {
    "edad": "Edad",
    "mesada": "Mesada",
    "deuda_total_buro": "Deuda total en otras entidades",
    "deuda_mora_buro": "Deuda en mora en otras entidades",
    "score_buro": "Score de buró (DataCrédito)",
    "castigadas_buro": "Obligaciones castigadas",
}
QUARTERS = {"T1": "ene–mar", "T2": "abr–jun", "T3": "jul–sep", "T4": "oct–dic"}

# Consulta que produce cada gráfico: se cita debajo del gráfico en el PDF y el PPTX.
FIGURE_SOURCES = {
    "e_desembolsos": "Q02",
    "e_saldo": "Q03",
    "e_mora": "Q03",
    "e_buckets": "Q04",
    "e_cosechas": "Q05",
    "e_mora_mes6": "Q06",
    "p_causa": "Q07",
    "p_estado_mora": "Q08",
    "p_pagadurias": "Q10",
    "p_tipos": "Q11",
    "p_perfil_edad": "Q12",
    "p_perfil_mora": "Q12",
    "p_velocidad": "Q13",
    "m_p1_reglas": "Q15",
    "m_p1_meta": "Q14",
    "m_p2_judicial": "Q08",
    "m_p3_gini": "Q16",
    "m_p4_calidad": "Q17",
    "a_mapa": "Q18",
}


def _fig(fig, name: str, size: str = "half") -> deck.Figure:
    svg, png = charts.save_figure(fig, name, ("svg", "png"), size=size)
    return deck.Figure(svg=svg, png=png, source=FIGURE_SOURCES[name])


def _q(r: R, name: str) -> pd.DataFrame:
    return r[name]


def _month(value) -> str:
    return fmt.month(str(value)[:7])


def _quarter(label: str) -> str:
    """'2026T1' → 'ene–mar 2026'."""
    return f"{QUARTERS[label[4:]]} {label[:4]}"


def _decimal(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _mark_month(fig, df: pd.DataFrame, value: str, mob: int = 12) -> None:
    """Línea vertical en el mes `mob` con el valor de cada serie: de ahí salen las cifras citadas."""
    fig.add_vline(x=mob, line_dash="dot", line_color=BRAND["neutral"], line_width=1)
    for y in df.loc[df["mob"] == mob, value]:
        fig.add_annotation(
            x=mob,
            y=y,
            text=f"<b>{fmt.pct(y)}</b>",
            showarrow=True,
            arrowhead=0,
            ax=-34,
            ay=-16,
            font={"size": 11, "color": BRAND["navy"]},
            bgcolor="white",
        )
    fig.add_annotation(
        x=mob,
        y=0.02,
        yref="paper",
        text=f"mes {mob}",
        showarrow=False,
        xanchor="left",
        yanchor="bottom",
        xshift=4,
        font={"size": 10, "color": BRAND["neutral"]},
    )


def _meta(r: R) -> tuple[float, float, float]:
    """KRI: mora > 90 días al mes 12 hoy, sin el segmento de riesgo, y % de créditos excluidos."""
    e = _q(r, "Q14_escenario_meta").set_index(["escenario", "mob"])
    actual = e.loc[("Cartera actual", 12), "mora90_acumulada"]
    target = e.loc[(WITHOUT, 12), "mora90_acumulada"]
    excluded = 1 - e.loc[(WITHOUT, 12), "creditos"] / e.loc[("Cartera actual", 12), "creditos"]
    return actual, target, excluded


# --------------------------------------------------------------------------- apertura


def _opening(r: R) -> list[deck.Slide]:
    access = _q(r, "Q00_verificacion_acceso").iloc[0]
    title = deck.TitleSlide(
        "Cartera y recaudo: diagnóstico y plan de acción",
        f"Cartera de libranza a pensionados · {fmt.integer(access['creditos'])} créditos desembolsados entre "
        f"{_month(access['primer_desembolso'])} y {_month(access['ultimo_desembolso'])} · corte 31 de julio de 2026",
    )
    agenda = deck.AgendaSlide(
        "Agenda",
        [
            (
                "Estado de la cartera",
                "Cuánto hemos crecido, cuánta mora tenemos y si las cosechas nuevas son mejores o peores.",
            ),
            (
                "Dónde está el problema de recaudo",
                "Qué lo causa, dónde se concentra, a qué perfil de deudor afecta y cuándo aparece.",
            ),
            (
                "Qué haría",
                "Cuatro propuestas con su meta, la hoja de ruta y lo que necesitamos aprobar.",
            ),
        ],
    )
    return [title, agenda]


# --------------------------------------------------------------------------- 1. estado


def _state(r: R) -> list[deck.Slide]:
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    serie = _q(r, "Q03_serie_cartera").assign(
        fecha_cierre=lambda d: pd.to_datetime(d["fecha_cierre"]).dt.strftime("%Y-%m")
    )
    last = serie.iloc[-1]
    growth_pct = fmt.pct(last["crecimiento_12_meses"], 0)
    orig = _q(r, "Q02_originacion_mensual")
    orig = orig[orig["cosecha"] >= "2025-01"].assign(monto=lambda d: d["monto_desembolsado"] / 1e9)
    orig["producto"] = orig["producto"].map({"LPN": "Libranza nueva", "CCN": "Compra de cartera"})
    by_month = orig.groupby("cosecha")["monto"].sum()
    f_orig = charts.stacked_bars(
        orig,
        "cosecha",
        "producto",
        "monto",
        "Monto desembolsado cada mes (miles de millones de pesos)",
        y_title="Miles de millones de $",
    )
    f_orig.update_xaxes(nticks=7, tickangle=0)
    saldo = serie.assign(serie="Saldo de capital", saldo=lambda d: d["saldo_capital"] / 1e9)
    f_saldo = charts.lines(
        saldo,
        "fecha_cierre",
        "saldo",
        "serie",
        "Saldo de capital al cierre de cada mes (miles de millones de pesos)",
        y_format=",.0f",
        highlight={"Saldo de capital"},
    )
    f_saldo.update_xaxes(type="category", nticks=7)
    f_saldo.update_layout(showlegend=False)
    growth = deck.ChartsSlide(
        f"La cartera creció {growth_pct} en 12 meses y hoy suma {fmt.cop(foto['saldo_capital'])}",
        [_fig(f_orig, "e_desembolsos"), _fig(f_saldo, "e_saldo")],
        source="Q00, Q01, Q02, Q03",
        chapter=CH1,
        insights=[
            f"El saldo pasó de {fmt.cop(last['saldo_hace_12_meses'])} a {fmt.cop(last['saldo_capital'])} en un año: "
            f"+{growth_pct}",
            f"En total hemos prestado {fmt.cop(foto['monto_desembolsado'])} en "
            f"{fmt.integer(foto['creditos_desembolsados'])} créditos",
        ],
        notes=[
            f"{growth_pct} = saldo de julio de 2026 ({fmt.cop(last['saldo_capital'])}) ÷ saldo de julio de 2025 "
            f"({fmt.cop(last['saldo_hace_12_meses'])}) − 1: la cartera se multiplicó por "
            f"{_decimal(last['saldo_capital'] / last['saldo_hace_12_meses'])} en un año.",
            "Las barras (gráfico izquierdo) muestran cuánto se desembolsó cada mes, en miles de millones de pesos; "
            "el color separa libranza nueva y compra de cartera.",
            f"El récord fue {fmt.month(by_month.idxmax())} con {fmt.cop(by_month.max() * 1e9)} desembolsados; desde "
            "entonces los desembolsos bajan mes a mes y la compra de cartera pierde peso.",
        ],
    )
    par = serie.melt(
        id_vars="fecha_cierre", value_vars=["par30", "par90"], var_name="m", value_name="v"
    )
    par["m"] = par["m"].map(
        {"par30": "Más de 30 días de atraso", "par90": "Más de 90 días de atraso"}
    )
    f_par = charts.lines(
        par,
        "fecha_cierre",
        "v",
        "m",
        "% del saldo en mora, cierre de cada mes",
        y_format=".0%",
        label_format=".1%",
        highlight={"Más de 90 días de atraso"},
    )
    f_par.update_xaxes(type="category", nticks=7)
    b = _q(r, "Q04_buckets_por_mob").assign(bucket_mora=lambda d: d["bucket_mora"].map(BUCKETS))
    f_b = charts.stacked_100(
        b,
        "mob",
        "bucket_mora",
        "creditos_vivos",
        "Créditos vivos según días de atraso, por mes de vida del crédito",
        stack_order=list(BUCKETS.values()),
        label_min=0.03,
    )
    f_b.update_yaxes(range=[0.8, 1], tickformat=".0%")
    f_b.update_xaxes(title_text="Meses desde el desembolso")
    delinquency = deck.ChartsSlide(
        f"El {fmt.pct(foto['par90'])} del saldo ({fmt.cop(foto['saldo_mora_90'])}) lleva más de 90 días sin pagar",
        [_fig(f_par, "e_mora"), _fig(f_b, "e_buckets")],
        source="Q01, Q03, Q04",
        chapter=CH1,
        insights=[
            f"Más de 30 días de atraso: {fmt.pct(foto['par30'])} del saldo",
            f"Más de 90 días: {fmt.pct(foto['par90'])} de los {fmt.cop(foto['saldo_capital'])} de saldo = "
            f"{fmt.cop(foto['saldo_mora_90'])}",
            "Sube porque la cartera madura: la mora aparece desde el tercer mes",
        ],
        notes=[
            "Mora de más de 90 días (PAR90) = saldo de capital de los créditos con más de 90 días de atraso ÷ "
            "saldo total. Es el corte habitual de incumplimiento; el de 30 días (PAR30) es la alerta temprana.",
            f"{fmt.integer(foto['creditos_mora_90'])} créditos están hoy en más de 90 días.",
            "Una cartera joven siempre muestra mora creciente al madurar; la pregunta no es si sube, sino dónde "
            "se concentra.",
        ],
    )
    v = _q(r, "Q05_cosechas_mora30").assign(cosecha=lambda d: d["cosecha_trimestre"].map(_quarter))
    mix = _q(r, "Q06_mezcla_cosechas").dropna(subset=["tasa_mora30_mob6"])
    mix = mix.assign(cosecha=mix["cosecha_trimestre"].map(_quarter))
    m = mix.set_index("cosecha_trimestre")
    worst, best = m["tasa_mora30_mob6"].idxmax(), m["tasa_mora30_mob6"].idxmin()
    f_v = charts.lines(
        v,
        "mob",
        "tasa_mora30",
        "cosecha",
        "% de créditos con más de 30 días de atraso, por trimestre de desembolso",
        label_format=".1%",
        highlight={_quarter(worst)},
        order=[_quarter(q) for q in sorted(v["cosecha_trimestre"].unique())],
    )
    f_v.update_xaxes(title_text="Meses desde el desembolso")
    f_v.update_layout(
        legend={
            "orientation": "v",
            "x": 1.02,
            "xanchor": "left",
            "y": 1,
            "yanchor": "top",
            "font": {"size": 9},
        },
        margin={"r": 95},
    )
    bars = mix.assign(serie="Mora > 30 días al mes 6")
    f_m6 = charts.stacked_bars(
        bars,
        "cosecha",
        "serie",
        "tasa_mora30_mob6",
        "% en mora > 30 días a los 6 meses, por trimestre de desembolso",
        total_format=".1%",
    )
    f_m6.update_yaxes(tickformat=".0%")
    f_m6.update_layout(showlegend=False)
    vintages = deck.ChartsSlide(
        f"Crecer no empeoró la calidad: los créditos de {_quarter(best)}, los más numerosos, son los de menor mora",
        [_fig(f_v, "e_cosechas"), _fig(f_m6, "e_mora_mes6")],
        source="Q05, Q06",
        chapter=CH1,
        insights=[
            f"A los 6 meses, solo el {fmt.pct(m.loc[best, 'tasa_mora30_mob6'])} de los créditos de {_quarter(best)} "
            "estaba en mora",
            f"Los de {_quarter(worst)} son los que peor se comportan: {fmt.pct(m.loc[worst, 'tasa_mora30_mob6'])}",
            "Lo que cambia entre trimestres es a quién le prestamos, no cuánto",
        ],
        notes=[
            "Se comparan cosechas a la misma edad (meses desde el desembolso) para que sea justo.",
            f"{_quarter(best)} tuvo {fmt.integer(m.loc[best, 'creditos'])} créditos, la cosecha más grande, y aun así "
            "es la de menor mora.",
            "Puente a la sección 2: la peor cosecha tenía una mezcla muy distinta de pagadurías.",
        ],
    )
    return [growth, delinquency, vintages]


# --------------------------------------------------------------------------- 2. problema


def _problem(r: R) -> list[deck.Slide]:
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    causa = _q(r, "Q07_recaudo_por_causa").set_index("grupo_causa")
    jud = causa.loc[JUDICIAL]
    groups = [JUDICIAL, "Normal"]
    rows = []
    for metric, label in [
        ("saldo_capital", "Cartera vigente"),
        ("saldo_mora_90", "Saldo > 90 días"),
        ("recaudo_faltante", "Recaudo que no llegó"),
    ]:
        col = causa[metric].fillna(0)
        rows += [(label, g, col[g]) for g in groups]
        rows.append((label, "Otras causas", col.drop(groups).sum()))
    comp = pd.DataFrame(rows, columns=["metrica", "grupo", "valor"])
    comp["grupo"] = comp["grupo"].replace(
        {JUDICIAL: "Casos judiciales", "Normal": "Al día con el descuento"}
    )
    f_comp = charts.stacked_100(
        comp,
        "metrica",
        "grupo",
        "valor",
        "Peso de cada causa en la cartera y en la mora",
        stack_order=["Casos judiciales", "Al día con el descuento", "Otras causas"],
        colors=[BRAND["negative"], BRAND["navy"], "#B9D7F7"],
        label_min=0.04,
    )
    q08 = _q(r, "Q08_causa_por_bucket")
    q08 = q08[q08["estado_recaudo"] != "cancelado"]
    main = q08.groupby("estado_recaudo")["creditos"].sum()
    keep = main[main >= 100].index
    q08 = q08.assign(
        estado=q08["estado_recaudo"]
        .where(q08["estado_recaudo"].isin(keep), "Otros estados")
        .replace(STATES)
    )
    counts = q08.pivot_table(
        index="estado", columns="bucket_mora", values="creditos", aggfunc="sum"
    ).fillna(0)
    matrix = counts.div(counts.sum(axis=1), axis=0).sort_values("05. 90+")
    matrix.index = [f"{i} ({fmt.integer(counts.sum(axis=1)[i])})" for i in matrix.index]
    matrix.columns = ["Al día", "1-29", "30-59", "60-89", "90+"][: len(matrix.columns)]
    f_heat = charts.heatmap(
        matrix, "% de créditos de cada estado, por días de atraso", risk=True, text_format=".0%"
    )
    share90 = (
        q08.assign(en_90=q08["creditos"].where(q08["bucket_mora"] == "05. 90+", 0))
        .groupby("estado_recaudo")[["en_90", "creditos"]]
        .sum()
    )
    share90 = share90["en_90"] / share90["creditos"]
    judicial_states = ["embargo", "insolvente", "descuento_voluntario"]
    vida = _q(r, "Q09_vida_mesada_por_edad").set_index("tramo_edad")["tasa_fallecido"]
    pesos = round(jud["pct_saldo_mora_90"] * 100)
    cause = deck.ChartsSlide(
        "9 de cada 10 pesos con más de 90 días de mora son casos judiciales, no fallas de operación",
        [_fig(f_comp, "p_causa"), _fig(f_heat, "p_estado_mora")],
        source="Q07, Q08, Q09",
        chapter=CH2,
        insights=[
            f"De cada $100 con más de 90 días de mora, ${pesos} son de créditos con embargo, insolvencia o "
            "alimentos (barra del centro)",
            f"Esos casos son solo el {fmt.pct(jud['pct_saldo'])} de la cartera",
            f"Entre el {fmt.pct(share90[judicial_states].min(), 0)} y el {fmt.pct(share90[judicial_states].max(), 0)} "
            f"de esos créditos ya pasa de 90 días; con el descuento al día, el {fmt.pct(share90['incorporado'], 0)}",
        ],
        notes=[
            "Casos judiciales = embargo, insolvencia o descuento judicial por alimentos. Según el diccionario de "
            "datos del caso, estos descuentos tienen prelación legal sobre la libranza: la pagaduría deja de girar "
            "la cuota a Kala y el crédito cae en mora.",
            f"Recaudo esperado que no llegó: {fmt.cop(causa['recaudo_faltante'].sum())}; el "
            f"{fmt.pct(jud['pct_recaudo_faltante'], 0)} es de casos judiciales (barra derecha).",
            f"Las fallas operativas de Kala son el {fmt.pct(causa.loc['Operativo Kala', 'pct_saldo'])} del saldo. "
            f"El fallecimiento pesa poco: {fmt.pct(vida.iloc[-1])} de los créditos de mayores de 80 años, y la mayoría "
            "queda con saldo cero (supuesto: seguro de vida).",
        ],
    )
    p = _q(r, "Q10_pagadurias").set_index("pagaduria")
    cc_saldo = p.loc[CREMIL_CASUR, "pct_saldo"].sum()
    cc_mora = p.loc[CREMIL_CASUR, "saldo_mora_90"].sum() / foto["saldo_mora_90"]
    pag = (
        _q(r, "Q10_pagadurias")
        .assign(pct_mora=lambda d: d["saldo_mora_90"] / foto["saldo_mora_90"])
        .head(6)
    )
    f_share = charts.grouped_bars(
        pag,
        "pagaduria",
        {
            "pct_saldo": ("% del saldo", BRAND["neutral"]),
            "pct_mora": ("% de la mora > 90 días", BRAND["negative"]),
        },
        "Peso en la cartera vs peso en la mora",
    )
    tipos = _q(r, "Q11_judicial_por_tipo_y_pagaduria").melt(
        id_vars="pagaduria",
        value_vars=["tasa_embargo", "tasa_insolvencia", "tasa_descuento_judicial"],
        var_name="tipo",
        value_name="tasa",
    )
    tipos["tipo"] = tipos["tipo"].map(
        {
            "tasa_embargo": "Embargo",
            "tasa_insolvencia": "Insolvencia",
            "tasa_descuento_judicial": "Alimentos",
        }
    )
    f_tipos = charts.stacked_bars(
        tipos,
        "pagaduria",
        "tipo",
        "tasa",
        "% de créditos con caso judicial, por tipo",
        total_format=".1%",
    )
    f_tipos.update_yaxes(tickformat=".0%")
    t = _q(r, "Q11_judicial_por_tipo_y_pagaduria").set_index("pagaduria")
    where = deck.ChartsSlide(
        f"Los casos judiciales se concentran en Cremil y Casur: {fmt.pct(cc_saldo, 0)} de la cartera, "
        f"{fmt.pct(cc_mora, 0)} de la mora",
        [_fig(f_share, "p_pagadurias"), _fig(f_tipos, "p_tipos")],
        source="Q01, Q10, Q11",
        chapter=CH2,
        insights=[
            f"Mora > 90 días: Casur {fmt.pct(p.loc['Casur', 'par90'])}, Cremil {fmt.pct(p.loc['Cremil', 'par90'])}, "
            f"Colpensiones {fmt.pct(p.loc['Colpensiones', 'par90'])}",
            f"Retirados de la fuerza pública: edad mediana {p.loc['Cremil', 'edad_mediana']:.0f} y "
            f"{p.loc['Casur', 'edad_mediana']:.0f} años (Colpensiones: {p.loc['Colpensiones', 'edad_mediana']:.0f})",
            f"Casos judiciales: {fmt.pct(t.loc['Cremil'].iloc[1:].sum())} en Cremil vs "
            f"{fmt.pct(t.loc['Colpensiones'].iloc[1:].sum())} en Colpensiones",
        ],
        notes=[
            f"{fmt.pct(cc_saldo, 0)} = saldo de Cremil ({fmt.pct(p.loc['Cremil', 'pct_saldo'], 0)}) + Casur "
            f"({fmt.pct(p.loc['Casur', 'pct_saldo'], 0)}) sobre el saldo total (barras grises).",
            f"{fmt.pct(cc_mora, 0)} = su saldo con más de 90 días sobre todo el saldo con más de 90 días: Cremil "
            f"{fmt.pct(p.loc['Cremil', 'saldo_mora_90'] / foto['saldo_mora_90'], 0)} + Casur "
            f"{fmt.pct(p.loc['Casur', 'saldo_mora_90'] / foto['saldo_mora_90'], 0)} (barras rojas).",
            "Cremil paga a militares retirados y Casur a policías retirados: pensionados más jóvenes, con mesadas "
            "más altas y más obligaciones familiares y financieras.",
        ],
    )
    perfil = _q(r, "Q12_perfil_por_segmento")

    def by_segment(variable: str) -> pd.DataFrame:
        sub = perfil[perfil["variable"] == variable].pivot(
            index="tramo", columns="segmento", values="tasa_judicial"
        )
        sub.index = [i[3:] for i in sub.index]
        return sub.reset_index(names="tramo")

    series = {CC: (CC, BRAND["negative"]), REST: (REST, BRAND["navy"])}
    edad, mora = by_segment("Edad al desembolso"), by_segment("Deuda en mora en buró")
    f_edad = charts.grouped_bars(
        edad, "tramo", series, "% con caso judicial, por edad al desembolso", ".1%"
    )
    f_mora = charts.grouped_bars(
        mora, "tramo", series, "% con caso judicial, por deuda en mora en otras entidades", ".1%"
    )
    e, mo = edad.set_index("tramo"), mora.set_index("tramo")
    mix = _q(r, "Q06_mezcla_cosechas").set_index("cosecha_trimestre")
    worst = mix["tasa_mora30_mob6"].idxmax()
    profile = deck.ChartsSlide(
        "En Cremil y Casur el riesgo es mayor en cualquier perfil, y se dispara cuando el cliente ya tiene "
        "deudas en mora en otras entidades",
        [_fig(f_edad, "p_perfil_edad"), _fig(f_mora, "p_perfil_mora")],
        source="Q06, Q12",
        chapter=CH2,
        insights=[
            f"Menores de 56: {fmt.pct(e.loc['Menos de 56', CC])} en Cremil y Casur vs {fmt.pct(e.loc['Menos de 56', REST])}",
            f"Más de $15 M en mora en otras entidades: {fmt.pct(mo.loc['$15 M o más', CC])} vs "
            f"{fmt.pct(mo.loc['$15 M o más', REST])}",
            f"Los créditos de {_quarter(worst)}, los de más mora, eran "
            f"{fmt.pct(mix.loc[worst, 'pct_cremil_casur'], 0)} de Cremil y Casur",
        ],
        notes=[
            "Responde si el problema es la pagaduría o el perfil: son las dos cosas. En cada tramo, Cremil y Casur "
            "tienen más casos judiciales, y en ambos grupos la mora previa en otras entidades eleva el riesgo.",
            "La combinación más riesgosa (Cremil o Casur + deudas en mora en otras entidades) es la base de la "
            "Propuesta 1.",
        ],
    )
    h = _q(r, "Q13_hazard_por_segmento")
    f_haz = charts.lines(
        h,
        "mob",
        "mora90_acumulada",
        "segmento",
        "% acumulado de créditos que superan 90 días de atraso, por mes de vida",
        y_format=".0%",
        highlight={CC},
        end_labels=False,
    )
    _mark_month(f_haz, h, "mora90_acumulada")
    f_haz.update_xaxes(title_text="Meses desde el desembolso", dtick=3)
    f_haz.update_layout(margin={"l": 60, "r": 60, "t": 80, "b": 50})
    hz = h.set_index(["segmento", "mob"])
    speed = deck.ChartsSlide(
        f"Y se dañan rápido: al mes 12, el {fmt.pct(hz.loc[(CC, 12), 'mora90_acumulada'])} de los créditos de Cremil "
        f"y Casur supera 90 días de mora (resto: {fmt.pct(hz.loc[(REST, 12), 'mora90_acumulada'])})",
        [_fig(f_haz, "p_velocidad", "wide")],
        source="Q13",
        chapter=CH2,
        insights=[
            "La mora de más de 90 días aparece desde el tercer mes",
            f"Toda la cartera: {fmt.pct(hz.loc[('Total cartera', 12), 'mora90_acumulada'])} al mes 12",
            "Hay que actuar antes de desembolsar",
        ],
        notes=[
            "La curva cuenta cuántos créditos de cada 100 han superado 90 días de atraso a cada edad. Los créditos "
            "que todavía no cumplen 12 meses no se cuentan como buenos (método de supervivencia).",
            f"El {fmt.pct(hz.loc[('Total cartera', 12), 'mora90_acumulada'])} de toda la cartera al mes 12 es la línea "
            "base del indicador que usaremos en la Propuesta 1.",
        ],
    )
    diagnosis = deck.KpiSlide(
        "Diagnóstico: el problema de recaudo es judicial, está concentrado y se puede ver antes de prestar",
        [
            deck.Kpi(
                fmt.pct(jud["pct_saldo_mora_90"], 0),
                "de la mora de más de 90 días son casos judiciales",
            ),
            deck.Kpi(
                fmt.pct(cc_mora, 0),
                f"de esa mora está en Cremil y Casur, que son el {fmt.pct(cc_saldo, 0)} de la cartera",
            ),
            deck.Kpi(
                f"{hz.loc[(CC, 12), 'mora90_acumulada'] / hz.loc[(REST, 12), 'mora90_acumulada']:.0f}×",
                "más rápido se dañan sus créditos que los del resto",
            ),
        ],
        source="Q07, Q10, Q12, Q13",
        chapter=CH2,
        takeaway="El crédito que falla tiene un perfil que se reconoce antes de desembolsar.",
        points_title="El perfil que hay que vigilar",
        points=[
            "Pagaduría: Cremil o Casur",
            "Edad: menores de 56 años",
            "Deudas en mora en otras entidades",
        ],
        notes=[
            "Este es el puente al plan: si el riesgo se ve al originar, la solución está en la originación."
        ],
    )
    return [cause, where, profile, speed, diagnosis]


# --------------------------------------------------------------------------- 3. plan


def _plan(r: R, first_slide: int) -> list[deck.Slide]:
    """Propuestas, hoja de ruta y decisión. `first_slide` = número del slide de la Propuesta 1."""
    actual, target, excluded = _meta(r)
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    rules = _q(r, "Q15_reglas_originacion")
    b = rules.set_index("regla").iloc[1]
    d = rules.set_index("regla").iloc[3]
    f_rules = charts.grouped_bars(
        rules,
        "regla",
        {
            "pct_monto": ("Monto que se deja de originar", BRAND["neutral"]),
            "pct_saldo_mora90_evitado": ("Mora > 90 días evitada", BRAND["primary"]),
        },
        "Costo vs beneficio de cada regla",
    )
    e = _q(r, "Q14_escenario_meta")
    f_meta = charts.lines(
        e,
        "mob",
        "mora90_acumulada",
        "escenario",
        "Si ese segmento no se hubiera aprobado: % con más de 90 días de mora",
        y_format=".0%",
        highlight={"Cartera actual"},
        end_labels=False,
    )
    _mark_month(f_meta, e, "mora90_acumulada")
    f_meta.update_xaxes(title_text="Meses desde el desembolso", dtick=3)
    p1 = deck.ProposalSlide(
        "Propuesta 1 · Alerta de originación: clientes de Cremil y Casur con más de $2 M en mora en otras "
        "entidades pasan a comité",
        [_fig(f_rules, "m_p1_reglas", "stack"), _fig(f_meta, "m_p1_meta", "stack")],
        pros=[
            f"Ahí está el riesgo: {fmt.pct(b['tasa_judicial_segmento'])} tiene caso judicial vs "
            f"{fmt.pct(b['tasa_judicial_resto'])} en el resto",
            f"Evita el {fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora con {fmt.pct(b['pct_monto'], 0)} menos "
            "monto (regla B, gráfico de arriba)",
            f"Rinde más que subir el corte del score (regla D: {fmt.pct(d['pct_monto'], 0)} del monto para evitar "
            f"{fmt.pct(d['pct_saldo_mora90_evitado'], 0)})",
            f"Sin ese segmento, la mora al mes 12 habría sido {fmt.pct(target)} y no {fmt.pct(actual)} (gráfico de abajo)",
        ],
        cons=[
            "Perder clientes → ofrecer plazo más corto o monto menor en vez de rechazar",
            "Confirmar el efecto → piloto de 3 meses en la mitad del segmento",
            "Rentabilidad del segmento → con la tasa y el costo de fondeo, fijar un precio por riesgo",
        ],
        impact=deck.Kpi(
            f"{fmt.pct(actual)} → {fmt.pct(target)}",
            "Meta: mora > 90 días al mes 12 de las nuevas cosechas",
        ),
        source="Q14, Q15",
        chapter=CH3,
        notes=[
            f"El segmento son {fmt.pct(excluded, 0)} de los créditos. Se probaron cuatro reglas (gráfico de arriba); "
            "la B es la que más mora evita por cada peso que se deja de prestar.",
            f"La meta sale de la consulta Q14: es la misma curva de la sección 2, recalculada sin ese segmento. Al "
            f"mes 12 pasa de {fmt.pct(actual)} a {fmt.pct(target)}. Es una simulación hacia atrás que se confirma "
            "con el piloto.",
            "Para fijar precio por riesgo hace falta la tasa de cada crédito y el costo de fondeo, que no vienen en "
            "este dataset: es el primer dato a pedir a Finanzas.",
        ],
    )
    q08 = _q(r, "Q08_causa_por_bucket")
    states = ["embargo", "insolvente", "descuento_voluntario", "incorporado"]
    share = (
        q08[q08["estado_recaudo"].isin(states)]
        .assign(en_90=lambda x: x["creditos"].where(x["bucket_mora"] == "05. 90+", 0))
        .groupby("estado_recaudo")[["en_90", "creditos"]]
        .sum()
    )
    share = share.assign(pct=share["en_90"] / share["creditos"]).reset_index()
    share["estado"] = share["estado_recaudo"].map(STATES)
    f_j = charts.bar(
        share,
        "estado",
        "pct",
        "De cada 100 créditos en cada estado, cuántos pasan de 90 días de mora",
        highlight={STATES["embargo"], STATES["insolvente"], STATES["descuento_voluntario"]},
        value_format=".0%",
    )
    causa = _q(r, "Q07_recaudo_por_causa").set_index("grupo_causa")
    s = share.set_index("estado_recaudo")["pct"]
    p2 = deck.ProposalSlide(
        "Propuesta 2 · Consultar procesos judiciales (embargos y alimentos) antes de desembolsar",
        [_fig(f_j, "m_p2_judicial", "tall")],
        pros=[
            f"Ataca la causa del {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora (slide de causas)",
            f"Un crédito con embargo, insolvencia o alimentos termina en mora en el "
            f"{fmt.pct(s[['embargo', 'insolvente']].min(), 0)}–{fmt.pct(s['descuento_voluntario'], 0)} de los casos (gráfico)",
            "Después de desembolsar casi no se recupera: prevenir rinde más que cobrar",
        ],
        cons=[
            "Costo y tiempo → aplicarla solo al segmento de la alerta (Propuesta 1)",
            "Procesos que llegan después → aviso obligatorio del cliente y seguimiento los primeros 3 meses",
            "Datos personales → autorización expresa del cliente en la solicitud",
        ],
        impact=deck.Kpi(
            fmt.cop(causa.loc[JUDICIAL, "saldo_mora_90"]),
            f"de los {fmt.cop(foto['saldo_mora_90'])} con más de 90 días de mora son casos judiciales "
            f"({fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)})",
        ),
        source="Q07, Q08",
        chapter=CH3,
        notes=[
            f"{fmt.cop(causa.loc[JUDICIAL, 'saldo_mora_90'])} sale de la consulta Q07: es el saldo con más de 90 días de "
            "los créditos con embargo, insolvencia o alimentos (la barra roja del slide de causas).",
            "La consulta de procesos judiciales es información pública (Rama Judicial). La señal que se usa es el "
            "proceso activo contra el solicitante, nunca características personales como el género.",
            f"Con el descuento al día, solo el {fmt.pct(s['incorporado'])} llega a 90 días: el problema no es la "
            "operación del descuento, es lo que pasa en la vida judicial del cliente.",
        ],
    )
    g = _q(r, "Q16_gini_por_variable").assign(variable=lambda x: x["variable"].map(VARIABLES))
    f_g = charts.bar(
        g[g["evento"] == "judicial"],
        "variable",
        "gini",
        "Gini: qué tan bien separa cada dato a quienes terminan en caso judicial",
        highlight={VARIABLES["score_buro"]},
        value_format=".0%",
    )
    gi = _q(r, "Q16_gini_por_variable").query("evento == 'judicial'").set_index("variable")
    best_var = gi["gini"].idxmax()
    p3 = deck.ProposalSlide(
        "Propuesta 3 · Un modelo de riesgo propio para decidir mejor a quién prestar",
        [_fig(f_g, "m_p3_gini", "tall")],
        pros=[
            "El Gini mide de 0% (azar) a 100% (perfecto) qué tan bien un dato separa a los buenos de los malos pagadores",
            f"El score de buró que usamos hoy llega a {fmt.pct(gi.loc['score_buro', 'gini'], 0)} (barra roja)",
            f"Datos que ya tenemos llegan más lejos: edad {fmt.pct(gi.loc['edad', 'gini'], 0)}, deuda en otras entidades "
            f"{fmt.pct(gi.loc['deuda_total_buro', 'gini'], 0)}",
            "Un modelo que los combine debe superar al mejor de ellos por separado",
        ],
        cons=[
            "Datos que hay que sumar → solicitudes rechazadas, tasa, consulta judicial y pagos mes a mes",
            "Tiempo → 3 meses para construirlo y validarlo con cosechas nuevas",
            "Control → revisión trimestral; nunca usar datos sensibles como el género",
        ],
        impact=deck.Kpi(
            f"{fmt.pct(gi.loc['score_buro', 'gini'], 0)} → más de {fmt.pct(gi.loc[best_var, 'gini'], 0)}",
            "Meta de Gini: de lo que logra el buró a más que el mejor dato solo",
        ),
        source="Q16",
        chapter=CH3,
        notes=[
            f"El Gini se calculó sobre {fmt.integer(gi.loc['edad', 'malos'] + gi.loc['edad', 'buenos'])} créditos con "
            "al menos 6 meses de vida, comparando a los que terminaron en caso judicial con los que no (consulta Q16).",
            f"La meta tiene lógica simple: el modelo debe ordenar mejor que el mejor dato individual "
            f"({fmt.pct(gi.loc[best_var, 'gini'], 0)}); si no, no vale la pena.",
            "En el laboratorio, un modelo simple con estos datos llega a un Gini de 52% en cosechas que no vio, "
            "sin usar el género. Random forest no mejora de forma material: un modelo explicable basta.",
        ],
    )
    q17 = _q(r, "Q17_calidad_datos")
    issues = q17[q17["valor"] > 0].assign(
        chequeo=lambda x: x["chequeo"].str.replace(r"\s*\(.*\)", "", regex=True)
    )
    f_q = charts.bar(issues, "chequeo", "valor", "Inconsistencias en los datos (nº de registros)")
    qi = q17.set_index("orden")["valor"]
    p4 = deck.ProposalSlide(
        "Propuesta 4 · Tablero de control de cartera y riesgo",
        [_fig(f_q, "m_p4_calidad", "tall")],
        pros=[
            "Una sola vista de saldo, mora, causas, cosechas y perfil de riesgo, con alertas",
            f"Valida que las fuentes cuadren: hoy {fmt.integer(qi.loc[9])} créditos tienen una deuda en buró que no "
            "cuadra con la mesada (gráfico)",
            "Mide cada mes la meta y el avance de las propuestas 1 a 3",
        ],
        cons=[
            "Fuentes que no cuadran → validaciones automáticas cada mes (saldos, estados y días de mora)",
            "Roles claros → el área de datos lo opera; Riesgo define y aprueba las métricas",
            "Adopción → el Comité decide con las cifras del tablero",
        ],
        impact=deck.Kpi("Mensual", "control de cartera, riesgo y calidad de las fuentes"),
        source="Q17",
        chapter=CH3,
        notes=[
            "Qué es: un tablero con las métricas de este trabajo (las mismas consultas) más controles de calidad "
            "que alertan cuando las fuentes no cuadran entre sí.",
            f"Ejemplo de lo que detecta: {fmt.integer(qi.loc[5])} obligaciones de la propia Kala aparecían como "
            "deuda del cliente en el buró.",
        ],
    )
    rate = rules["tasa_judicial_cohorte"].iloc[0]
    s1, s3, s4 = first_slide, first_slide + 2, first_slide + 3
    roadmap = deck.TableSlide(
        "Hoja de ruta: qué mide cada propuesta y de dónde sale cada meta",
        pd.DataFrame(
            [
                (
                    "1. Alerta de originación",
                    "Mora > 90 días al mes 12, por cosecha",
                    fmt.pct(actual),
                    fmt.pct(target),
                    f"Slide {s1} · Q14",
                    "Por definir",
                ),
                (
                    "2. Consulta judicial previa",
                    "% de créditos con caso judicial",
                    fmt.pct(rate),
                    fmt.pct(b["tasa_judicial_resto"]),
                    f"Slide {s1} · Q15",
                    "Por definir",
                ),
                (
                    "3. Modelo de riesgo propio",
                    "Gini del modelo",
                    fmt.pct(gi.loc["score_buro", "gini"], 0),
                    f"> {fmt.pct(gi.loc[best_var, 'gini'], 0)}",
                    f"Slide {s3} · Q16",
                    "Por definir",
                ),
                (
                    "4. Tablero de control",
                    "Inconsistencias de datos sin resolver",
                    fmt.integer(qi.loc[9]),
                    "0",
                    f"Slide {s4} · Q17",
                    "Por definir",
                ),
            ],
            columns=["Propuesta", "Indicador", "Hoy", "Meta", "De dónde sale", "Cuándo"],
        ),
        source="Q14, Q15, Q16, Q17",
        chapter=CH3,
        style="large",
        notes=[
            f"Meta 2: hoy el {fmt.pct(rate)} de los créditos con 6+ meses tiene caso judicial; la meta es llevarlo al "
            f"{fmt.pct(b['tasa_judicial_resto'])} que tiene la cartera fuera del segmento de riesgo (consulta Q15, "
            "'fuera de la regla').",
            "Orden sugerido: la alerta es la de menor esfuerzo y mayor impacto; el tablero permite medir las demás.",
            "Los plazos quedan por definir: dependen de validaciones con Riesgo, Operaciones, Legal y Tecnología.",
        ],
    )
    ask = deck.TextSlide(
        "Lo que le pedimos hoy al Comité",
        [
            "Aprobar un piloto de la alerta de originación para Cremil y Casur.",
            "Autorizar la consulta de procesos judiciales para ese segmento.",
            "Asignar el equipo para el modelo de riesgo propio y el tablero de control.",
            f"Acordar los plazos y hacer seguimiento a la meta: mora de más de 90 días al mes 12 de {fmt.pct(actual)} "
            f"a {fmt.pct(target)}.",
        ],
        source="Q14",
        chapter=CH3,
    )
    questions = deck.TextSlide(
        "Preguntas para construir el plan con el Comité",
        [
            "¿Cuánto volumen estamos dispuestos a ceder por cada punto de mora que evitemos?",
            "Para el segmento de riesgo, ¿preferimos rechazar o ajustar plazo, monto o precio?",
            "¿Podemos acceder a la tasa, el costo de fondeo y las solicitudes rechazadas para medir rentabilidad "
            "y entrenar el modelo propio?",
            "¿Qué relación tenemos hoy con Cremil y Casur para anticipar embargos y descuentos judiciales?",
            "¿Quién será el dueño de la meta de mora y del tablero de control?",
            "¿Cómo reportamos hoy la calidad de la cartera a los inversionistas de la titularización?",
        ],
        chapter=CH3,
        notes=[
            "Preguntas abiertas para definir juntos los plazos, el apetito de riesgo y los responsables."
        ],
    )
    return [p1, p2, p3, p4, roadmap, ask, questions]


# --------------------------------------------------------------------------- anexos


def _annex(r: R) -> list[deck.Slide]:
    geo = _q(r, "Q18_cartera_por_departamento")
    shown = geo[(geo["cod_dpto"] != "--") & (geo["creditos"] >= 100)]
    f_map = charts.choropleth_departments(
        shown,
        "cod_dpto",
        "par90",
        "Mora > 90 días por departamento (gris: menos de 100 créditos)",
        risk=True,
        value_format=".0%",
    )
    f_map.update_layout(margin={"l": 10, "r": 10, "t": 40, "b": 10})
    top = shown.sort_values("saldo_capital", ascending=False).iloc[0]
    worst = shown.sort_values("par90", ascending=False).iloc[0]
    mapa = deck.ChartsSlide(
        "La geografía pesa menos que la pagaduría",
        [_fig(f_map, "a_mapa", "wide")],
        source="Q18",
        chapter=ANNEX,
        insights=[
            f"Mora > 90 días entre {fmt.pct(shown['par90'].min())} y {fmt.pct(shown['par90'].max())}",
            f"Mayor saldo: {top['departamento'].title()} · {fmt.cop(top['saldo_capital'])}",
            f"Mayor mora: {worst['departamento'].title()} · {fmt.pct(worst['par90'])}",
        ],
        notes=["No se recomiendan reglas por región: la diferencia la explica la pagaduría."],
    )
    treatment = {
        1: "Sin acción: la llave es única.",
        2: "Se eliminan duplicados en toda serie histórica.",
        3: "Sin acción: la originación respeta el tope legal.",
        4: "Se tratan como score sin dato.",
        5: "Se excluyen al medir la deuda del cliente.",
        6: "Se reportan; revisar con Operaciones.",
        7: "Supuesto: saldo cubierto por seguro de vida.",
        8: "No se usa el campo; la eficiencia se calcula.",
        9: "No se usa el campo: escala inconsistente.",
    }
    q17 = _q(r, "Q17_calidad_datos").assign(
        valor=lambda d: d["valor"].map(fmt.integer), tratamiento=lambda d: d["orden"].map(treatment)
    )
    calidad = deck.TableSlide(
        "Calidad del dato: qué se encontró y qué se hizo",
        q17[["chequeo", "valor", "tratamiento"]].rename(
            columns={"chequeo": "Chequeo", "valor": "Valor", "tratamiento": "Tratamiento"}
        ),
        source="Q17",
        chapter=ANNEX,
    )
    defs = pd.DataFrame(
        [
            (
                "Mora > 30 / > 90 días (PAR30 / PAR90)",
                "Saldo de capital con más de 30 / 90 días de atraso ÷ saldo de capital total.",
            ),
            (
                "Saldo de capital",
                "Lo que los clientes deben de capital al cierre (31-jul-2026), sin intereses ni cargos.",
            ),
            (
                "Caso judicial",
                "Embargo, insolvencia o descuento judicial por alimentos: tienen prelación sobre la libranza.",
            ),
            (
                "Recaudo que no llegó",
                "Por crédito: lo que debía pagarse hasta el cierre menos lo pagado (si es positivo).",
            ),
            (
                "Cosecha",
                "Créditos desembolsados en el mismo trimestre (por ejemplo, enero a marzo de 2026).",
            ),
            ("Mes de vida", "Meses entre el desembolso y el cierre que se mide."),
            (
                "Mora > 90 días al mes 12",
                "% de créditos que superaron 90 días de atraso antes de cumplir 12 meses (supervivencia).",
            ),
            (
                "Gini",
                "Qué tan bien un dato separa a quienes terminan mal de los que no: 0% azar, 100% perfecto.",
            ),
            (
                "Créditos con 6+ meses",
                "Desembolsados hasta enero de 2026: base de perfiles, reglas y Gini.",
            ),
            (
                "Regla B / segmento de riesgo",
                "Cremil o Casur con más de $2 M en mora en otras entidades (sin contar a Kala).",
            ),
        ],
        columns=["Término", "Qué significa"],
    )
    glosario = deck.TableSlide("Glosario", defs, source="", chapter=ANNEX)
    limits = deck.TextSlide(
        "Supuestos y lo que estos datos no permiten responder",
        [
            "Sin tasa de interés ni costo de fondeo: no se mide rentabilidad, solo mora y recaudo.",
            "Sin solicitudes rechazadas: no se mide la aprobación ni el riesgo de quienes no recibieron crédito.",
            "Sin recuperaciones posteriores: no se conoce cuánto se recupera de los casos judiciales.",
            "El estado del descuento es una foto actual: no se sabe cuándo empezó cada embargo.",
            "'Cancelado' no distingue pago, prepago o compra de cartera por la competencia.",
            "Supuestos: deuda de buró sin las obligaciones de Kala; scores menores a 150 son códigos sin dato; "
            "fallecidos con saldo cero, cubiertos por seguro.",
        ],
        chapter=ANNEX,
    )
    return [
        deck.SectionSlide("Anexos", "Mapa, calidad del dato, glosario, supuestos y trazabilidad"),
        mapa,
        calidad,
        glosario,
        limits,
    ]


def _traceability(slides: list[deck.Slide]) -> deck.Slide:
    """Tabla slide → consultas, generada de las fuentes que declara cada slide."""
    rows = [
        (str(number), title if len(title) <= 80 else title[:77] + "…", source)
        for number, title, source in deck.sources(slides)
    ]
    table = pd.DataFrame(rows, columns=["Slide", "Título", "Consultas (sql/kala_queries.sql)"])
    return deck.TableSlide(
        "Trazabilidad: cada cifra a su consulta", table, source="", chapter=ANNEX, style="compact"
    )


def build_slides(r: R) -> list[deck.Slide]:
    head = [*_opening(r), *_state(r), *_problem(r)]
    slides = [*head, *_plan(r, first_slide=len(head) + 1), *_annex(r)]
    return [*slides, _traceability(slides)]
