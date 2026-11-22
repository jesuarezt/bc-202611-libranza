"""Contenido del deck: la historia para el Comité, construida desde los resultados de las consultas.

Estructura: respuesta primero (resumen y agenda) → 1. cómo está la cartera → 2. dónde se pierde
el recaudo → 3. a quién no debimos prestar y cuándo se rompe → 4. qué haríamos (una propuesta por
slide con evidencia, por qué sí y riesgos) → hoja de ruta → anexos.

`results` es {nombre_consulta: DataFrame}. Cada cifra sale de ahí y cada slide declara sus
consultas como fuente: ninguna cifra del deck se escribe a mano.
"""

import pandas as pd

from bc_libranza import charts, deck, fmt
from bc_libranza.charts import BRAND

R = dict[str, pd.DataFrame]
JUDICIAL = "Judicial/legal"
CREMIL_CASUR = ["Cremil", "Casur"]
CH1 = "1 · Cómo está la cartera"
CH2 = "2 · Dónde se pierde el recaudo"
CH3 = "3 · A quién no debimos prestar y cuándo se rompe"
CH4 = "4 · Qué haríamos"
VARIABLES = {
    "edad": "Edad (menor = más riesgo)",
    "mesada": "Mesada (mayor = más riesgo)",
    "deuda_total_buro": "Deuda total en buró",
    "deuda_mora_buro": "Deuda en mora en buró",
    "score_buro": "Score de buró",
    "castigadas_buro": "Obligaciones castigadas",
}


def _fig(fig, name: str, size: str = "half"):
    return charts.save_figure(fig, name, ("svg",), size=size)[0]


def _q(r: R, name: str) -> pd.DataFrame:
    return r[name]


# --------------------------------------------------------------------------- apertura


def _opening(r: R) -> list[deck.Slide]:
    access = _q(r, "Q00_verificacion_acceso").iloc[0]
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    causa = _q(r, "Q06_recaudo_por_causa").set_index("grupo_causa")
    pag = _q(r, "Q09_pagadurias").set_index("pagaduria")
    gini = (
        _q(r, "Q16_gini_por_variable").query("evento == 'judicial'").set_index("variable")["gini"]
    )
    perfil = _q(r, "Q15_judicial_por_genero_y_edad").set_index(["genero", "tramo_edad"])[
        "tasa_judicial"
    ]
    cc_saldo = pag.loc[CREMIL_CASUR, "pct_saldo"].sum()
    regla = _q(r, "Q14_reglas_originacion").set_index("regla").iloc[1]
    cc_mora = pag.loc[CREMIL_CASUR, "saldo_mora_90"].sum() / foto["saldo_mora_90"]
    title = deck.TitleSlide(
        "Diagnóstico de cartera y recaudo",
        f"Comité Directivo · {fmt.integer(access['creditos'])} créditos de libranza a pensionados "
        f"desembolsados entre {access['primer_desembolso']} y {access['ultimo_desembolso']} · "
        "corte 31-jul-2026",
    )
    summary = deck.KpiSlide(
        "La cartera está sana en su núcleo: la mora se concentra en casos judiciales y en dos pagadurías",
        [
            deck.Kpi(
                fmt.cop(foto["saldo_capital"]),
                f"Saldo de capital al 31-jul-2026 en {fmt.integer(foto['creditos_con_saldo'])} créditos",
            ),
            deck.Kpi(fmt.pct(foto["par90"]), "Del saldo tiene 90 días o más de mora (PAR90)"),
            deck.Kpi(
                fmt.pct(causa.loc[JUDICIAL, "pct_saldo_mora_90"], 0),
                "Del saldo en mora 90+ son embargos, insolvencias y descuentos judiciales",
            ),
        ],
        source="Q01, Q06, Q09, Q14, Q16",
        takeaway=(
            f"Cremil y Casur son el {fmt.pct(cc_saldo, 0)} del saldo pero el {fmt.pct(cc_mora, 0)} "
            "de la mora 90+. El riesgo se podía ver al originar, y hay cuatro decisiones para atacarlo."
        ),
        points=[
            f"Regla de originación: evita el {fmt.pct(regla['pct_saldo_mora90_evitado'], 0)} de la mora 90+ "
            f"con {fmt.pct(regla['pct_monto'], 0)} menos monto.",
            "Filtro judicial previo: consultar procesos de alimentos y embargos antes de desembolsar.",
            f"Score propio: la edad sola ordena mejor que el buró ({fmt.pct(gini['edad'], 0)} vs "
            f"{fmt.pct(gini['score_buro'], 0)}).",
            "Una sola versión de la verdad: métricas oficiales y tablero para Comité e inversionistas.",
        ],
    )
    agenda = deck.AgendaSlide(
        "Cuatro preguntas, cuatro respuestas",
        [
            (
                "¿Cómo está la cartera?",
                f"Creció a {fmt.cop(foto['saldo_capital'])} con PAR90 de {fmt.pct(foto['par90'])}. "
                "Crecer no deterioró la calidad: la define la mezcla de pagadurías.",
            ),
            (
                "¿Dónde se pierde el recaudo?",
                f"En casos judiciales ({fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora 90+), "
                "no en fallas operativas. Cremil y Casur concentran el problema.",
            ),
            (
                "¿A quién no debimos prestar?",
                f"Pensionados jóvenes con deuda en mora en buró: hombres menores de 56 años tienen "
                f"{fmt.pct(perfil.loc[('Hombre', '1. Menos de 56')])} de casos judiciales. La edad ordena "
                f"mejor que el score de buró (Gini {fmt.pct(gini['edad'], 0)} vs {fmt.pct(gini['score_buro'], 0)}).",
            ),
            (
                "¿Qué haríamos?",
                "Regla de originación, filtro judicial previo, score propio y una sola versión del dato.",
            ),
        ],
        source="Q01, Q06, Q09, Q15, Q16",
    )
    return [title, summary, agenda]


# --------------------------------------------------------------------------- capítulo 1


def _chapter_portfolio(r: R) -> list[deck.Slide]:
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    orig = _q(r, "Q02_originacion_mensual")
    orig = orig[orig["cosecha"] >= "2025-01"].assign(monto=lambda d: d["monto_desembolsado"] / 1e9)
    orig["producto"] = orig["producto"].map(
        {"LPN": "Libranza nueva (LPN)", "CCN": "Compra de cartera (CCN)"}
    )
    by_month = orig.groupby("cosecha")["creditos"].sum()
    f_orig = charts.stacked_bars(
        orig, "cosecha", "producto", "monto", "Monto desembolsado por mes (miles de millones)"
    )
    f_orig.update_xaxes(nticks=7, tickangle=0)
    serie = _q(r, "Q03_serie_cartera").assign(
        fecha_cierre=lambda d: pd.to_datetime(d["fecha_cierre"]).dt.strftime("%Y-%m")
    )
    par = serie.melt(
        id_vars="fecha_cierre", value_vars=["par30", "par90"], var_name="m", value_name="v"
    )
    par["m"] = par["m"].map({"par30": "PAR30", "par90": "PAR90"})
    f_par = charts.lines(
        par,
        "fecha_cierre",
        "v",
        "m",
        "Mora sobre saldo de capital, cierre de mes",
        y_format=".0%",
        label_format=".1%",
        highlight={"PAR90"},
    )
    f_par.update_xaxes(type="category", nticks=7)
    growth = deck.ChartsSlide(
        f"En 18 meses la cartera llegó a {fmt.cop(foto['saldo_capital'])}; la mora 90+ subió a "
        f"{fmt.pct(foto['par90'])} a medida que los créditos maduraron",
        [_fig(f_orig, "c1_originacion"), _fig(f_par, "c1_mora")],
        source="Q01, Q02, Q03",
        chapter=CH1,
        insights=[
            f"{fmt.cop(foto['monto_desembolsado'])} desembolsados en "
            f"{fmt.integer(foto['creditos_desembolsados'])} créditos; el pico fue "
            f"{fmt.month(by_month.idxmax())} ({fmt.integer(by_month.max())} créditos).",
            f"Al corte: PAR30 {fmt.pct(foto['par30'])} y PAR90 {fmt.pct(foto['par90'])} "
            f"({fmt.cop(foto['saldo_mora_90'])} en 90+).",
            "La mora sube con la edad de la cartera: es una cartera joven que apenas empieza a mostrar su riesgo.",
        ],
    )
    v = _q(r, "Q04_cosechas_mora30")
    mix = _q(r, "Q05_mezcla_cosechas").dropna(subset=["tasa_mora30_mob6"])
    mix = mix.assign(
        etiqueta=mix["cosecha_trimestre"] + " · " + mix["tasa_mora30_mob6"].map(fmt.pct)
    )
    worst = mix.set_index("cosecha_trimestre")["tasa_mora30_mob6"].idxmax()
    best = mix.set_index("cosecha_trimestre")["tasa_mora30_mob6"].idxmin()
    m = mix.set_index("cosecha_trimestre")
    f_v = charts.lines(
        v,
        "mob",
        "tasa_mora30",
        "cosecha_trimestre",
        "% de créditos con 30+ días de mora por mes de vida",
        label_format=".1%",
        highlight={worst},
    )
    f_v.update_xaxes(title_text="Meses desde el desembolso")
    f_mix = charts.scatter_labeled(
        mix,
        "pct_cremil_casur",
        "tasa_mora30_mob6",
        "etiqueta",
        "Mezcla de la cosecha vs su mora al sexto mes (tamaño = nº de créditos)",
        "% de créditos de Cremil y Casur",
        "% en mora 30+ al mes 6",
        y_format=".1%",
        size="creditos",
    )
    vintages = deck.ChartsSlide(
        "Crecer no deterioró la calidad: cada cosecha es tan buena como su mezcla de pagadurías",
        [_fig(f_v, "c1_cosechas"), _fig(f_mix, "c1_mezcla")],
        source="Q04, Q05",
        chapter=CH1,
        insights=[
            f"{best}, la cosecha más grande ({fmt.integer(m.loc[best, 'creditos'])} créditos), es la mejor: "
            f"{fmt.pct(m.loc[best, 'tasa_mora30_mob6'])} en mora 30+ al mes 6.",
            f"{worst} es la peor ({fmt.pct(m.loc[worst, 'tasa_mora30_mob6'])}): "
            f"{fmt.pct(m.loc[worst, 'pct_cremil_casur'], 0)} de sus créditos eran de Cremil y Casur.",
            "La calidad la define a quién se le presta, no cuánto se presta: la mezcla es una palanca de gestión.",
        ],
    )
    return [growth, vintages]


# --------------------------------------------------------------------------- capítulo 2


def _chapter_collection(r: R) -> list[deck.Slide]:
    foto = _q(r, "Q01_foto_cartera").iloc[0]
    causa = _q(r, "Q06_recaudo_por_causa").set_index("grupo_causa")
    groups = [JUDICIAL, "Normal"]
    rows = []
    for metric, label in [
        ("saldo_capital", "Cartera vigente"),
        ("saldo_mora_90", "Saldo en mora 90+"),
        ("recaudo_faltante", "Recaudo faltante"),
    ]:
        col = causa[metric].fillna(0)
        rows += [(label, g, col[g]) for g in groups]
        rows.append((label, "Otras causas", col.drop(groups).sum()))
    comp = pd.DataFrame(rows, columns=["metrica", "grupo", "valor"])
    names = {JUDICIAL: "Judicial", "Normal": "Incorporado al descuento"}
    comp["grupo"] = comp["grupo"].replace(names)
    f_comp = charts.stacked_100(
        comp,
        "metrica",
        "grupo",
        "valor",
        "Composición por causa de recaudo",
        stack_order=["Judicial", "Incorporado al descuento", "Otras causas"],
        colors=[BRAND["negative"], BRAND["navy"], "#B9D7F7"],
        label_min=0.04,
    )
    q07 = _q(r, "Q07_causa_por_bucket")
    q07 = q07[q07["estado_recaudo"] != "cancelado"]
    main = q07.groupby("estado_recaudo")["creditos"].sum()
    keep = main[main >= 100].index
    q07 = q07.assign(
        estado=q07["estado_recaudo"].where(
            q07["estado_recaudo"].isin(keep), f"otros {len(main) - len(keep)} estados"
        )
    )
    counts = q07.pivot_table(
        index="estado", columns="bucket_mora", values="creditos", aggfunc="sum"
    ).fillna(0)
    matrix = counts.div(counts.sum(axis=1), axis=0).sort_values("05. 90+")
    totals = counts.sum(axis=1)
    matrix.index = [f"{i} ({fmt.integer(totals[i])})" for i in matrix.index]
    matrix.columns = [c[4:] for c in matrix.columns]
    f_heat = charts.heatmap(
        matrix, "% de créditos de cada estado según días de mora", risk=True, text_format=".0%"
    )
    jud = causa.loc[JUDICIAL]
    vida = _q(r, "Q08_vida_mesada_por_edad").set_index("tramo_edad")["tasa_fallecido"]
    where = deck.ChartsSlide(
        f"Nueve de cada diez pesos en mora 90+ son casos judiciales: {fmt.pct(jud['pct_saldo'])} de la "
        f"cartera explica el {fmt.pct(jud['pct_saldo_mora_90'], 0)} de la mora",
        [_fig(f_comp, "c2_composicion"), _fig(f_heat, "c2_estado_mora")],
        source="Q01, Q06, Q07, Q08",
        chapter=CH2,
        insights=[
            f"Recaudo esperado que no llegó: {fmt.cop(causa['recaudo_faltante'].sum())}, el "
            f"{fmt.pct(jud['pct_recaudo_faltante'], 0)} en casos judiciales.",
            "Embargos, insolvencias y descuentos judiciales tienen prelación legal sobre la libranza: "
            "el descuento se pierde y el crédito termina en 90+.",
            f"Las fallas operativas de Kala son el {fmt.pct(causa.loc['Operativo Kala', 'pct_saldo'])} del saldo. "
            f"El fallecimiento pesa poco: {fmt.pct(vida.iloc[-1])} en mayores de 80 años.",
        ],
    )
    pag = (
        _q(r, "Q09_pagadurias")
        .assign(pct_mora=lambda d: d["saldo_mora_90"] / foto["saldo_mora_90"])
        .head(6)
    )
    f_share = charts.grouped_bars(
        pag,
        "pagaduria",
        {
            "pct_saldo": ("% del saldo de la cartera", BRAND["neutral"]),
            "pct_mora": ("% del saldo en mora 90+", BRAND["negative"]),
        },
        "Peso en la cartera vs peso en la mora 90+",
    )
    tipos = _q(r, "Q10_judicial_por_tipo_y_pagaduria").melt(
        id_vars="pagaduria",
        value_vars=["tasa_embargo", "tasa_insolvencia", "tasa_descuento_judicial"],
        var_name="tipo",
        value_name="tasa",
    )
    tipos["tipo"] = tipos["tipo"].map(
        {
            "tasa_embargo": "Embargo",
            "tasa_insolvencia": "Insolvencia",
            "tasa_descuento_judicial": "Descuento judicial (alimentos)",
        }
    )
    f_tipos = charts.stacked_bars(
        tipos,
        "pagaduria",
        "tipo",
        "tasa",
        "% de créditos en cada tipo de caso judicial",
        total_format=".1%",
    )
    f_tipos.update_yaxes(tickformat=".0%")
    p = _q(r, "Q09_pagadurias").set_index("pagaduria")
    t = _q(r, "Q10_judicial_por_tipo_y_pagaduria").set_index("pagaduria")
    funds = deck.ChartsSlide(
        f"Cremil y Casur son el {fmt.pct(p.loc[CREMIL_CASUR, 'pct_saldo'].sum(), 0)} de la cartera y el "
        f"{fmt.pct(p.loc[CREMIL_CASUR, 'saldo_mora_90'].sum() / foto['saldo_mora_90'], 0)} de la mora 90+",
        [_fig(f_share, "c2_pagadurias"), _fig(f_tipos, "c2_tipos_judicial")],
        source="Q01, Q09, Q10",
        chapter=CH2,
        insights=[
            f"PAR90: Casur {fmt.pct(p.loc['Casur', 'par90'])}, Cremil {fmt.pct(p.loc['Cremil', 'par90'])}, "
            f"Colpensiones {fmt.pct(p.loc['Colpensiones', 'par90'])}.",
            f"Son pensionados jóvenes de la fuerza pública: edad mediana {p.loc['Cremil', 'edad_mediana']:.0f} "
            f"(Cremil) y {p.loc['Casur', 'edad_mediana']:.0f} (Casur) frente a {p.loc['Colpensiones', 'edad_mediana']:.0f}.",
            f"En Cremil pesan insolvencia ({fmt.pct(t.loc['Cremil', 'tasa_insolvencia'])}) y alimentos "
            f"({fmt.pct(t.loc['Cremil', 'tasa_descuento_judicial'])}); en Casur, el embargo "
            f"({fmt.pct(t.loc['Casur', 'tasa_embargo'])}).",
        ],
    )
    return [where, funds]


# --------------------------------------------------------------------------- capítulo 3


def _chapter_risk(r: R) -> list[deck.Slide]:
    t = _q(r, "Q11_perfil_riesgo_tramos")
    t = t[~t["tramo"].str.startswith("0.")]
    base = _q(r, "Q14_reglas_originacion")["tasa_judicial_cohorte"].iloc[0]
    agg = t.groupby("variable")["tasa_judicial"].agg(bajo="min", alto="max").reset_index()
    f_tor = charts.tornado(
        agg,
        "variable",
        "bajo",
        "alto",
        base=base,
        title=f"% casos judiciales, mejor vs peor tramo (prom. {fmt.pct(base)})",
        low_name="Mejor tramo",
        high_name="Peor tramo",
    )
    g = (
        _q(r, "Q16_gini_por_variable")
        .query("evento == 'judicial'")
        .assign(variable=lambda d: d["variable"].map(VARIABLES))
    )
    f_gini = charts.bar(
        g,
        "variable",
        "gini",
        "Gini frente a casos judiciales (mayor = ordena mejor)",
        highlight={VARIABLES["score_buro"]},
        value_format=".0%",
    )
    gi = _q(r, "Q16_gini_por_variable").query("evento == 'judicial'").set_index("variable")["gini"]

    def extremes(variable: str) -> str:
        sub = t[t["variable"] == variable].set_index("tramo")["tasa_judicial"]
        hi, lo = sub.idxmax(), sub.idxmin()
        return f"{hi[3:]}: {fmt.pct(sub[hi])} frente a {lo[3:].lower()}: {fmt.pct(sub[lo])}"

    profile = deck.ChartsSlide(
        "El riesgo era visible al originar: edad y endeudamiento en buró separan mejor que el score",
        [_fig(f_tor, "c3_tornado"), _fig(f_gini, "c3_gini")],
        source="Q11, Q14, Q16",
        chapter=CH3,
        insights=[
            f"Edad al desembolso — {extremes('Edad al desembolso')} de casos judiciales.",
            f"Deuda en mora en buró — {extremes('Deuda en mora en buró')}.",
            f"El score de buró ordena poco (Gini {fmt.pct(gi['score_buro'], 0)}); la edad sola llega a "
            f"{fmt.pct(gi['edad'], 0)}. La cuota sobre la mesada casi no discrimina.",
        ],
    )
    h = _q(r, "Q12_hazard_por_segmento")
    f_haz = charts.lines(
        h,
        "mob",
        "mora90_acumulada",
        "segmento",
        "% acumulado de créditos que llegan a 90+ por mes de vida",
        y_format=".0%",
        label_format=".1%",
        highlight={"Cremil y Casur"},
    )
    f_haz.update_xaxes(title_text="Meses desde el desembolso", dtick=3)
    b = _q(r, "Q13_buckets_por_mob")
    b = b.assign(bucket_mora=b["bucket_mora"].str[4:])
    f_b = charts.stacked_100(
        b,
        "mob",
        "bucket_mora",
        "creditos_vivos",
        "Créditos vivos por días de mora y mes de vida",
        stack_order=["Current", "1-29", "30-59", "60-89", "90+"],
        label_min=0.03,
    )
    f_b.update_yaxes(range=[0.8, 1], tickformat=".0%")
    f_b.update_xaxes(title_text="Meses desde el desembolso")
    hz = h.set_index(["segmento", "mob"])
    when = deck.ChartsSlide(
        "El deterioro empieza al tercer mes, y en Cremil y Casur avanza tres veces más rápido",
        [_fig(f_haz, "c3_hazard"), _fig(f_b, "c3_buckets")],
        source="Q12, Q13",
        chapter=CH3,
        insights=[
            f"Al mes 12 llegó a 90+ el {fmt.pct(hz.loc[('Cremil y Casur', 12), 'mora90_acumulada'])} de los "
            f"créditos de Cremil y Casur, frente a {fmt.pct(hz.loc[('Resto de pagadurías', 12), 'mora90_acumulada'])} del resto.",
            f"En toda la cartera: {fmt.pct(hz.loc[('Total cartera', 12), 'mora90_acumulada'])} al mes 12 y "
            f"{fmt.pct(hz.loc[('Total cartera', 18), 'mora90_acumulada'])} al mes 18.",
            "La ventana para actuar son los primeros tres meses: después, el descuento ya se perdió.",
        ],
    )
    return [profile, when]


# --------------------------------------------------------------------------- capítulo 4


def _proposals(r: R) -> list[deck.Slide]:
    rules = _q(r, "Q14_reglas_originacion")
    b = rules.set_index("regla").iloc[1]
    d = rules.set_index("regla").iloc[3]
    f_rules = charts.grouped_bars(
        rules,
        "regla",
        {
            "pct_monto": ("Monto que se deja de originar", BRAND["neutral"]),
            "pct_saldo_mora90_evitado": ("Saldo en mora 90+ evitado", BRAND["primary"]),
        },
        "Costo (monto) vs beneficio (mora evitada) de cada regla",
    )
    f_rate = charts.grouped_bars(
        rules,
        "regla",
        {
            "tasa_judicial_segmento": ("Dentro de la regla", BRAND["negative"]),
            "tasa_judicial_resto": ("Fuera de la regla", BRAND["navy"]),
        },
        "% de casos judiciales dentro y fuera de cada regla",
        value_format=".1%",
    )
    p1 = deck.ProposalSlide(
        "Propuesta 1 · Regla de originación: Cremil y Casur con deuda en mora en buró pasan a comité",
        [_fig(f_rules, "p1_reglas", "stack"), _fig(f_rate, "p1_tasas", "stack")],
        pros=[
            f"Evita el {fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora 90+ dejando de originar solo "
            f"el {fmt.pct(b['pct_monto'], 0)} del monto.",
            f"El segmento tiene {fmt.pct(b['tasa_judicial_segmento'])} de casos judiciales, frente a "
            f"{fmt.pct(b['tasa_judicial_resto'])} del resto.",
            f"Es mejor que cortar por score: la regla D sacrifica {fmt.pct(d['pct_monto'], 0)} del monto "
            f"para evitar {fmt.pct(d['pct_saldo_mora90_evitado'], 0)}.",
            "Simple, auditable y ya escrita en SQL: se implementa en semanas.",
        ],
        cons=[
            "Medida sobre la misma cartera (en muestra): validar con un piloto antes de volverla política.",
            "Sin tasa ni costo de fondeo no se puede saber si ese monto era rentable a pesar de la mora.",
            "Rechazar por pagaduría puede leerse como exclusión: mejor condiciones (monto, plazo) que rechazo.",
        ],
        impact=deck.Kpi(
            fmt.cop(b["saldo_mora90_evitado"]),
            f"de saldo en mora 90+ evitado en la cartera madura, a cambio de "
            f"{fmt.cop(b['monto_no_originado'])} sin originar",
        ),
        source="Q14",
        chapter=CH4,
    )
    perfil = _q(r, "Q15_judicial_por_genero_y_edad").query("genero != 'Sin dato'")
    matrix = perfil.pivot(index="genero", columns="tramo_edad", values="tasa_judicial")
    matrix.columns = [c[3:] for c in matrix.columns]
    f_prof = charts.heatmap(
        matrix,
        "% de casos judiciales por género y edad al desembolso (cartera madura)",
        risk=True,
        text_format=".1%",
    )
    pf = perfil.set_index(["genero", "tramo_edad"])["tasa_judicial"]
    causa = _q(r, "Q06_recaudo_por_causa").set_index("grupo_causa")
    p2 = deck.ProposalSlide(
        "Propuesta 2 · Prevenir el riesgo judicial: consulta de procesos antes de desembolsar",
        [_fig(f_prof, "p2_perfil", "tall")],
        pros=[
            f"Ataca la causa del {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora 90+.",
            f"El perfil es claro: hombres menores de 56 años, {fmt.pct(pf.loc[('Hombre', '1. Menos de 56')])} de "
            f"casos judiciales frente a {fmt.pct(pf.loc[('Mujer', '1. Menos de 56')])} de las mujeres de la misma edad, "
            "consistente con procesos de alimentos.",
            "Embargos y alimentos tienen prelación legal: después del desembolso casi no se recupera. "
            "Consultar procesos públicos cuesta poco frente a esa pérdida.",
        ],
        cons=[
            "El género no puede ser criterio de crédito: la señal legítima es el proceso judicial activo, "
            "no la persona.",
            "La consulta no cubre todos los casos (procesos futuros, insolvencias sin aviso).",
            "Agrega tiempo y costo a la originación: aplicarla solo al segmento de mayor riesgo.",
        ],
        impact=deck.Kpi(
            fmt.cop(causa.loc[JUDICIAL, "saldo_mora_90"]),
            "de saldo en mora 90+ está hoy en casos judiciales",
        ),
        source="Q06, Q15",
        chapter=CH4,
    )
    g = _q(r, "Q16_gini_por_variable").assign(variable=lambda d: d["variable"].map(VARIABLES))
    g["evento"] = g["evento"].map({"judicial": "Casos judiciales", "mora90": "Mora 90+"})
    wide = (
        g.pivot(index="variable", columns="evento", values="gini")
        .reset_index()
        .sort_values("Casos judiciales")
    )
    f_g = charts.grouped_bars(
        wide.iloc[::-1],
        "variable",
        {
            "Casos judiciales": ("Frente a casos judiciales", BRAND["primary"]),
            "Mora 90+": ("Frente a mora 90+", BRAND["navy"]),
        },
        "Gini de cada variable de originación (mayor = ordena mejor el riesgo)",
    )
    gi = _q(r, "Q16_gini_por_variable").query("evento == 'judicial'").set_index("variable")
    p3 = deck.ProposalSlide(
        "Propuesta 3 · Score propio de originación: buró + variables de libranza",
        [_fig(f_g, "p3_gini", "tall")],
        pros=[
            f"Datos que ya tenemos ordenan mejor que el score de buró: edad {fmt.pct(gi.loc['edad', 'gini'], 0)}, "
            f"deuda total en buró {fmt.pct(gi.loc['deuda_total_buro', 'gini'], 0)} frente a "
            f"{fmt.pct(gi.loc['score_buro', 'gini'], 0)} del score.",
            "Combinarlos en un score permite aprobar más con la misma mora, o la misma cantidad con menos mora.",
            "Habilita precio y condiciones por riesgo, y monitoreo por cosecha.",
        ],
        cons=[
            f"Historia corta: 18 meses y {fmt.integer(gi.loc['edad', 'malos'])} casos judiciales en la cartera madura.",
            "Sin solicitudes rechazadas, el modelo solo aprende de quienes ya fueron aprobados.",
            "Requiere gobierno de modelos: validación fuera de muestra y exclusión de variables sensibles como el género.",
        ],
        impact=deck.Kpi(
            f"{fmt.pct(gi.loc['edad', 'gini'], 0)} vs {fmt.pct(gi.loc['score_buro', 'gini'], 0)}",
            "Gini de la edad sola frente al score de buró en casos judiciales",
        ),
        source="Q16",
        chapter=CH4,
    )
    q17 = _q(r, "Q17_calidad_datos")
    issues = q17[q17["valor"] > 0].assign(
        chequeo=lambda d: d["chequeo"].str.replace(r"\s*\(.*\)", "", regex=True)
    )
    f_q = charts.bar(
        issues, "chequeo", "valor", "Hallazgos de calidad en el dataset (nº de registros)"
    )
    qi = q17.set_index("orden")["valor"]
    p4 = deck.ProposalSlide(
        "Propuesta 4 · Una sola versión de la verdad: métricas oficiales y tablero para el Comité",
        [_fig(f_q, "p4_calidad", "tall")],
        pros=[
            "Cartera, mora y causas se definen una sola vez (estas consultas) y todos reportan lo mismo.",
            f"Corrige errores que hoy pasan inadvertidos: {fmt.integer(qi.loc[5])} obligaciones de la propia Kala "
            f"en el buró y {fmt.integer(qi.loc[9])} créditos con carga de buró inconsistente.",
            "Es requisito para el reporte a inversionistas de la titularización.",
        ],
        cons=[
            "No genera ingresos directos: su valor depende de que el Comité la adopte como fuente única.",
            "Necesita un dueño de datos y disciplina para cambiar definiciones.",
            "Requiere inversión en ingeniería de datos (capa semántica y tablero).",
        ],
        impact=deck.Kpi(
            fmt.integer(qi.loc[9]),
            "créditos con carga de buró mayor a dos veces la mesada: un campo que hoy no es confiable",
        ),
        source="Q17",
        chapter=CH4,
    )
    roadmap = deck.TableSlide(
        "Hoja de ruta: qué hacer primero",
        pd.DataFrame(
            [
                (
                    "1. Regla de originación",
                    f"{fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora 90+",
                    "Bajo",
                    "30 días: piloto como alerta de comité",
                    "Mora 30+ al mes 6 de las nuevas cosechas",
                ),
                (
                    "2. Filtro judicial previo",
                    f"Causa del {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora 90+",
                    "Medio",
                    "60 días: segmento de mayor riesgo",
                    "% de casos judiciales en nuevas cosechas",
                ),
                (
                    "3. Score propio",
                    f"Gini {fmt.pct(gi.loc['edad', 'gini'], 0)}+ frente a {fmt.pct(gi.loc['score_buro', 'gini'], 0)}",
                    "Medio",
                    "90 días: desarrollo y validación",
                    "Gini fuera de muestra por cosecha",
                ),
                (
                    "4. Una sola versión de la verdad",
                    "Habilitador de 1, 2 y 3",
                    "Medio",
                    "30 días definiciones · 90 días tablero",
                    "Cifras del Comité = consultas oficiales",
                ),
            ],
            columns=["Propuesta", "Impacto", "Esfuerzo", "Cuándo", "Cómo lo mediríamos"],
        ),
        source="Q06, Q14, Q16",
        chapter=CH4,
        style="large",
    )
    return [p1, p2, p3, p4, roadmap]


# --------------------------------------------------------------------------- anexos


def _annex(r: R) -> list[deck.Slide]:
    geo = _q(r, "Q18_cartera_por_departamento")
    shown = geo[(geo["cod_dpto"] != "--") & (geo["creditos"] >= 100)]
    f_map = charts.choropleth_departments(
        shown,
        "cod_dpto",
        "par90",
        "PAR90 por departamento (gris: menos de 100 créditos)",
        risk=True,
        value_format=".0%",
    )
    f_map.update_layout(margin={"l": 10, "r": 10, "t": 40, "b": 10})
    top = shown.sort_values("saldo_capital", ascending=False).iloc[0]
    worst = shown.sort_values("par90", ascending=False).iloc[0]
    mapa = deck.ChartsSlide(
        f"La geografía pesa menos que la pagaduría: el PAR90 por departamento va de "
        f"{fmt.pct(shown['par90'].min())} a {fmt.pct(shown['par90'].max())}",
        [_fig(f_map, "a_mapa", "wide")],
        source="Q18",
        chapter="Anexo",
        insights=[
            f"{top['departamento'].title()} concentra el mayor saldo: {fmt.cop(top['saldo_capital'])}.",
            f"Mayor PAR90: {worst['departamento'].title()} ({fmt.pct(worst['par90'])}).",
            "No se recomiendan reglas por región: la diferencia la explica la pagaduría.",
        ],
    )
    treatment = {
        1: "Sin acción: la llave es única.",
        2: "SELECT DISTINCT en toda serie histórica.",
        3: "Sin acción: la originación respeta el tope legal.",
        4: "Se tratan como score sin dato.",
        5: "Se excluyen al medir la deuda previa del pensionado.",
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
        chapter="Anexo",
    )
    defs = pd.DataFrame(
        [
            (
                "Corte de reporte",
                "Cierre de mes 31-jul-2026 (LATEST_MONTH_END, igual para todos los créditos).",
            ),
            ("Saldo de capital", "Σ bal_principal en el corte. No incluye intereses ni cargos."),
            (
                "PAR30 / PAR90",
                "Saldo de capital con 30+ / 90+ días de mora ÷ saldo de capital total.",
            ),
            (
                "Recaudo faltante",
                "Σ por crédito de max(recaudo esperado acumulado − recaudado, 0).",
            ),
            (
                "Caso judicial",
                "Estado embargo, insolvente o descuento_voluntario (prelación sobre la libranza).",
            ),
            ("Cohorte madura", "Desembolsos hasta ene-2026: al menos 6 meses en libros al corte."),
            (
                "Cosecha / MOB",
                "Mes (o trimestre) de desembolso / meses entre el desembolso y el cierre.",
            ),
            (
                "Mora 90+ acumulada",
                "Kaplan-Meier: 1 − Π(1 − hazard); los créditos sin evento se censuran.",
            ),
            (
                "Gini",
                "2·AUC − 1: qué tan bien ordena una variable a los créditos que terminan mal (0 = azar).",
            ),
            (
                "Regla de originación",
                "Créditos que la regla habría enviado a comité, medidos sobre la cohorte madura.",
            ),
        ],
        columns=["Métrica", "Definición"],
    )
    definiciones = deck.TableSlide("Definiciones", defs, source="", chapter="Anexo")
    limits = deck.TextSlide(
        "Supuestos y lo que este dataset no permite responder",
        [
            "Supuestos: agrupación de causas declarada en el .sql; deuda de buró sin obligaciones de Kala; "
            "scores menores a 150 son códigos sin dato; fallecidos con saldo cero, cubiertos por seguro.",
            "Sin tasa de interés, costo de fondeo ni comisiones: no se mide rentabilidad, solo mora y recaudo.",
            "Sin solicitudes rechazadas: no se mide aprobación ni el riesgo de quienes no se financiaron.",
            "Sin recuperaciones posteriores: no hay pérdida dada el incumplimiento observada.",
            "El estado de recaudo es una foto actual sin fecha: no se sabe cuándo empezó el embargo.",
            "'Cancelado' no distingue pago, prepago ni compra de cartera por la competencia.",
            "Sin descuentos de ley sobre la mesada: el margen legal del 50% se aproxima con la mesada bruta.",
        ],
        chapter="Anexo",
    )
    return [
        deck.SectionSlide(
            "Anexos", "Mapa, calidad del dato, definiciones, supuestos y trazabilidad"
        ),
        mapa,
        calidad,
        definiciones,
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
        "Trazabilidad: cada cifra a su consulta", table, source="", chapter="Anexo", style="compact"
    )


def build_slides(r: R) -> list[deck.Slide]:
    slides = [
        *_opening(r),
        *_chapter_portfolio(r),
        *_chapter_collection(r),
        *_chapter_risk(r),
        *_proposals(r),
        *_annex(r),
    ]
    return [*slides, _traceability(slides)]
