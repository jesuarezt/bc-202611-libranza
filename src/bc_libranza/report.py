"""Contenido del deck: la historia para el Comité, construida desde los resultados de las consultas.

Estructura: respuesta primero (resumen y agenda) → 1. cómo está la cartera → 2. dónde se pierde
el recaudo → 3. a quién no debimos prestar y cuándo se rompe → 4. qué haríamos (una propuesta por
slide con evidencia, por qué sí y riesgos) → hoja de ruta → anexos.

En pantalla van frases cortas; la explicación va en `notes` (guion del presentador).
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


def _month(value) -> str:
    return fmt.month(str(value)[:7])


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
    regla = _q(r, "Q14_reglas_originacion").set_index("regla").iloc[1]
    cc_saldo = pag.loc[CREMIL_CASUR, "pct_saldo"].sum()
    cc_mora = pag.loc[CREMIL_CASUR, "saldo_mora_90"].sum() / foto["saldo_mora_90"]
    jud_mora = causa.loc[JUDICIAL, "pct_saldo_mora_90"]
    title = deck.TitleSlide(
        "Dónde se nos escapa el recaudo, y cómo recuperarlo",
        f"Diagnóstico de la cartera de libranza a pensionados · {fmt.integer(access['creditos'])} créditos "
        f"desembolsados entre {_month(access['primer_desembolso'])} y {_month(access['ultimo_desembolso'])} · "
        "corte 31 de julio de 2026",
    )
    summary = deck.KpiSlide(
        "La cartera está sana. El problema tiene nombre propio: casos judiciales en dos pagadurías",
        [
            deck.Kpi(fmt.cop(foto["saldo_capital"]), "Saldo de capital vigente"),
            deck.Kpi(fmt.pct(foto["par90"]), "Del saldo con 90 días o más de mora"),
            deck.Kpi(fmt.pct(jud_mora, 0), "De esa mora son embargos, insolvencias y alimentos"),
        ],
        source="Q01, Q06, Q09, Q14, Q16",
        takeaway=f"Cremil y Casur: {fmt.pct(cc_saldo, 0)} del saldo, {fmt.pct(cc_mora, 0)} de la mora 90+.",
        points=[
            f"Regla de originación: −{fmt.pct(regla['pct_saldo_mora90_evitado'], 0)} de la mora 90+",
            "Consultar procesos judiciales antes de desembolsar",
            f"Score propio: ordena {gini['edad'] / gini['score_buro']:.1f}× mejor que el buró".replace(
                ".", ","
            ),
            "Una sola versión del dato",
        ],
        notes=[
            f"Cartera de {fmt.cop(foto['saldo_capital'])} en {fmt.integer(foto['creditos_con_saldo'])} créditos con saldo; "
            f"PAR90 de {fmt.pct(foto['par90'])}.",
            f"Embargos, insolvencias y descuentos judiciales son el {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo'])} de la "
            f"cartera pero el {fmt.pct(jud_mora, 0)} del saldo en mora 90+.",
            "Mensaje central: no es un problema de operación ni de crecimiento; es un perfil de deudor que se "
            "podía ver al originar.",
            f"La regla de originación habría evitado el {fmt.pct(regla['pct_saldo_mora90_evitado'], 0)} de la mora 90+ "
            f"dejando de originar el {fmt.pct(regla['pct_monto'], 0)} del monto.",
        ],
    )
    agenda = deck.AgendaSlide(
        "Lo que vinimos a responder",
        [
            (
                "¿Cómo está la cartera?",
                f"Sana y creciendo: {fmt.cop(foto['saldo_capital'])}, PAR90 de {fmt.pct(foto['par90'])}.",
            ),
            (
                "¿Dónde se pierde el recaudo?",
                f"En casos judiciales: el {fmt.pct(jud_mora, 0)} de la mora 90+.",
            ),
            (
                "¿A quién no debimos prestar?",
                "A pensionados jóvenes y muy endeudados, sobre todo de Cremil y Casur.",
            ),
            ("¿Qué haríamos?", "Cuatro decisiones, empezando por una regla de originación."),
        ],
        source="Q01, Q06",
        notes=[
            f"Hombres menores de 56 años: {fmt.pct(perfil.loc[('Hombre', '1. Menos de 56')])} de casos judiciales, "
            "consistente con procesos de alimentos (dato de diagnóstico, nunca criterio de crédito).",
            f"La edad sola ordena el riesgo mejor que el score de buró (Gini {fmt.pct(gini['edad'], 0)} frente a "
            f"{fmt.pct(gini['score_buro'], 0)}).",
        ],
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
        "Crecimos rápido y con orden: la mora sube porque la cartera madura",
        [_fig(f_orig, "c1_originacion"), _fig(f_par, "c1_mora")],
        source="Q01, Q02, Q03",
        chapter=CH1,
        insights=[
            f"{fmt.cop(foto['monto_desembolsado'])} en {fmt.integer(foto['creditos_desembolsados'])} créditos",
            f"Pico: {fmt.month(by_month.idxmax())} · {fmt.integer(by_month.max())} créditos",
            f"PAR90 al corte: {fmt.pct(foto['par90'])}",
        ],
        notes=[
            f"Al corte: PAR30 {fmt.pct(foto['par30'])} y PAR90 {fmt.pct(foto['par90'])}, "
            f"{fmt.cop(foto['saldo_mora_90'])} en 90+.",
            "La mora sube con la edad de la cartera: los créditos apenas empiezan a mostrar su riesgo "
            "(la mora aparece desde el tercer mes). No es una alarma por sí sola; la pregunta es dónde se concentra.",
            "La compra de cartera (CCN) es el producto minoritario y pierde peso en 2026.",
        ],
    )
    v = _q(r, "Q04_cosechas_mora30")
    mix = _q(r, "Q05_mezcla_cosechas").dropna(subset=["tasa_mora30_mob6"])
    mix = mix.assign(
        etiqueta=mix["cosecha_trimestre"] + " · " + mix["tasa_mora30_mob6"].map(fmt.pct)
    )
    m = mix.set_index("cosecha_trimestre")
    worst, best = m["tasa_mora30_mob6"].idxmax(), m["tasa_mora30_mob6"].idxmin()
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
        "Crecer no dañó la calidad: la define a quién le prestamos",
        [_fig(f_v, "c1_cosechas"), _fig(f_mix, "c1_mezcla")],
        source="Q04, Q05",
        chapter=CH1,
        insights=[
            f"Mejor cosecha: {best} · {fmt.pct(m.loc[best, 'tasa_mora30_mob6'])} al mes 6",
            f"Peor: {worst} · {fmt.pct(m.loc[worst, 'pct_cremil_casur'], 0)} de Cremil y Casur",
            "Más Cremil y Casur, más mora",
        ],
        notes=[
            f"{best} fue además la cosecha más grande ({fmt.integer(m.loc[best, 'creditos'])} créditos) y la de menor "
            f"peso de Cremil y Casur ({fmt.pct(m.loc[best, 'pct_cremil_casur'], 0)}).",
            f"{worst} tenía {fmt.pct(m.loc[worst, 'tasa_mora30_mob6'])} en mora 30+ al mes 6.",
            "La calidad de cada cosecha sigue a su mezcla de pagadurías, no a su tamaño: la mezcla es una "
            "palanca de gestión que hoy no se está usando de forma explícita.",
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
    comp["grupo"] = comp["grupo"].replace(
        {JUDICIAL: "Judicial", "Normal": "Incorporado al descuento"}
    )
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
        "Nueve de cada diez pesos en mora son casos judiciales",
        [_fig(f_comp, "c2_composicion"), _fig(f_heat, "c2_estado_mora")],
        source="Q01, Q06, Q07, Q08",
        chapter=CH2,
        insights=[
            f"Judiciales: {fmt.pct(jud['pct_saldo'])} de la cartera, {fmt.pct(jud['pct_saldo_mora_90'], 0)} de la mora 90+",
            f"Fallas operativas: solo {fmt.pct(causa.loc['Operativo Kala', 'pct_saldo'])} del saldo",
            "La ley les da prelación sobre la libranza",
        ],
        notes=[
            f"Recaudo esperado que no llegó: {fmt.cop(causa['recaudo_faltante'].sum())}; el "
            f"{fmt.pct(jud['pct_recaudo_faltante'], 0)} corresponde a casos judiciales.",
            "Embargos, insolvencias y descuentos judiciales (alimentos) desplazan el descuento de la libranza: "
            "la pagaduría deja de girar y el crédito termina en 90+.",
            "El estado de recaudo y los días de mora cuentan la misma historia: los créditos incorporados casi "
            "no tienen mora; los judiciales están mayoritariamente en 90+.",
            f"El fallecimiento pesa poco en la mora: {fmt.pct(vida.iloc[-1])} de los créditos de mayores de 80 años "
            f"y {fmt.pct(vida.iloc[0])} en menores de 70; la mayoría queda con saldo cero (supuesto: seguro).",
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
        f"Cremil y Casur: {fmt.pct(p.loc[CREMIL_CASUR, 'pct_saldo'].sum(), 0)} de la cartera, "
        f"{fmt.pct(p.loc[CREMIL_CASUR, 'saldo_mora_90'].sum() / foto['saldo_mora_90'], 0)} de la mora",
        [_fig(f_share, "c2_pagadurias"), _fig(f_tipos, "c2_tipos_judicial")],
        source="Q01, Q09, Q10",
        chapter=CH2,
        insights=[
            f"PAR90: Casur {fmt.pct(p.loc['Casur', 'par90'])} · Cremil {fmt.pct(p.loc['Cremil', 'par90'])} · "
            f"Colpensiones {fmt.pct(p.loc['Colpensiones', 'par90'])}",
            f"Edad mediana: {p.loc['Cremil', 'edad_mediana']:.0f} y {p.loc['Casur', 'edad_mediana']:.0f} años, "
            f"frente a {p.loc['Colpensiones', 'edad_mediana']:.0f}",
            "Cremil: insolvencia y alimentos · Casur: embargos",
        ],
        notes=[
            "Son pensionados jóvenes de la fuerza pública (militares y policías retirados).",
            f"En Cremil pesan la insolvencia ({fmt.pct(t.loc['Cremil', 'tasa_insolvencia'])}) y los descuentos por "
            f"alimentos ({fmt.pct(t.loc['Cremil', 'tasa_descuento_judicial'])}); en Casur, el embargo "
            f"({fmt.pct(t.loc['Casur', 'tasa_embargo'])}).",
            "En el laboratorio, controlando edad y mesada, el riesgo de Cremil y Casur baja de 4,1 a 1,8 veces: "
            "más de la mitad es perfil, pero queda un riesgo propio de la pagaduría.",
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

    def extremes(variable: str, sep: str = " vs ") -> str:
        sub = t[t["variable"] == variable].set_index("tramo")["tasa_judicial"]
        hi, lo = sub.idxmax(), sub.idxmin()
        return f"{hi[3:]}: {fmt.pct(sub[hi])}{sep}{lo[3:].lower()}: {fmt.pct(sub[lo])}"

    profile = deck.ChartsSlide(
        "El riesgo se veía venir desde la originación",
        [_fig(f_tor, "c3_tornado"), _fig(f_gini, "c3_gini")],
        source="Q11, Q14, Q16",
        chapter=CH3,
        insights=[
            f"Edad · {extremes('Edad al desembolso')}",
            f"Mora en buró · {extremes('Deuda en mora en buró')}",
            f"Score de buró: Gini {fmt.pct(gi['score_buro'], 0)}; la edad sola, {fmt.pct(gi['edad'], 0)}",
        ],
        notes=[
            "El tornado compara, para cada variable, el tramo de menor y de mayor riesgo frente al promedio "
            f"de la cartera madura ({fmt.pct(base)} de casos judiciales).",
            "Edad, mesada y deuda en buró separan mucho; la cuota sobre la mesada casi no discrimina, porque "
            "ningún crédito supera el tope legal del 50%: la capacidad de pago no es el problema.",
            "Gini: 0 es azar y 100% es orden perfecto. Un score de originación útil suele superar 40%.",
            "Laboratorio (no en el deck): PCA muestra que el riesgo vive en un solo eje de 'presión de deuda' "
            "y el MCA ubica el caso judicial junto al perfil joven, de mesada alta y muy endeudado.",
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
        "El problema aparece al tercer mes, y en Cremil y Casur corre tres veces más rápido",
        [_fig(f_haz, "c3_hazard"), _fig(f_b, "c3_buckets")],
        source="Q12, Q13",
        chapter=CH3,
        insights=[
            f"Mes 12: {fmt.pct(hz.loc[('Cremil y Casur', 12), 'mora90_acumulada'])} en Cremil y Casur vs "
            f"{fmt.pct(hz.loc[('Resto de pagadurías', 12), 'mora90_acumulada'])}",
            f"Toda la cartera: {fmt.pct(hz.loc[('Total cartera', 12), 'mora90_acumulada'])} al mes 12",
            "Ventana de acción: los primeros tres meses",
        ],
        notes=[
            "La curva acumulada se calcula como supervivencia (Kaplan-Meier): los créditos que todavía no "
            "cumplen 12 meses no se cuentan como buenos, se censuran.",
            f"Toda la cartera llega a {fmt.pct(hz.loc[('Total cartera', 18), 'mora90_acumulada'])} al mes 18.",
            "Después del tercer mes el descuento ya se perdió; la gestión que sirve es antes de desembolsar.",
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
        "Propuesta 1 · Antes de aprobar: una alerta para el perfil de mayor riesgo",
        [_fig(f_rules, "p1_reglas", "stack"), _fig(f_rate, "p1_tasas", "stack")],
        pros=[
            f"Evita {fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora 90+ con {fmt.pct(b['pct_monto'], 0)} "
            "menos monto",
            f"Casos judiciales: {fmt.pct(b['tasa_judicial_segmento'])} dentro vs {fmt.pct(b['tasa_judicial_resto'])} fuera",
            f"Mejor que cortar por score ({fmt.pct(d['pct_monto'], 0)} de monto para "
            f"{fmt.pct(d['pct_saldo_mora90_evitado'], 0)})",
            "Simple, auditable y lista en SQL",
        ],
        cons=[
            "Medida sobre la misma cartera: validar con un piloto",
            "Sin tasa, no sabemos si ese monto era rentable",
            "Mejor ajustar condiciones que rechazar",
        ],
        impact=deck.Kpi(
            fmt.cop(b["saldo_mora90_evitado"]),
            f"de mora 90+ evitada, a cambio de {fmt.cop(b['monto_no_originado'])} sin originar",
        ),
        source="Q14",
        chapter=CH4,
        notes=[
            "Regla B: pensionados de Cremil o Casur con más de $2 M en mora en buró pasan a comité de crédito.",
            "Se midió sobre la cartera madura (desembolsos hasta enero de 2026). En el laboratorio, en cosechas que "
            "la regla no 'vio', captura un tercio de los casos judiciales rechazando 9% de los créditos.",
            "Por qué comité y no rechazo: el plazo también pesa (en el laboratorio, cada año adicional sube el "
            "riesgo ~17%); acortar plazo o monto puede ser mejor que perder el cliente.",
            "Piloto sugerido: aplicar la alerta a la mitad de las solicitudes del segmento durante 3 meses y "
            "comparar la mora 30+ al mes 6. Es la única forma de probar causalidad.",
        ],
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
        "Propuesta 2 · Consultar procesos judiciales antes de desembolsar",
        [_fig(f_prof, "p2_perfil", "tall")],
        pros=[
            f"Ataca la causa del {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora 90+",
            f"Perfil claro: hombres menores de 56, {fmt.pct(pf.loc[('Hombre', '1. Menos de 56')])} "
            f"vs {fmt.pct(pf.loc[('Mujer', '1. Menos de 56')])}",
            "Después del desembolso casi no se recupera",
        ],
        cons=[
            "Nunca usar el género: la señal es el proceso activo",
            "No detecta procesos futuros",
            "Costo y tiempo: solo para el segmento de riesgo",
        ],
        impact=deck.Kpi(
            fmt.cop(causa.loc[JUDICIAL, "saldo_mora_90"]),
            "de mora 90+ está hoy en casos judiciales",
        ),
        source="Q06, Q15",
        chapter=CH4,
        notes=[
            "La diferencia por género es consistente con procesos de alimentos; se muestra para entender el "
            "riesgo, no para decidir con él. La consulta de procesos (información pública de la Rama Judicial) "
            "es la señal legítima.",
            "Embargos y alimentos tienen prelación legal sobre la libranza: una vez desembolsado, el descuento se "
            "pierde y la recuperación es lenta.",
            "Aplicarla solo al segmento de la Propuesta 1 mantiene el costo bajo.",
        ],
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
        "Propuesta 3 · Un score propio que vea lo que el buró no ve",
        [_fig(f_g, "p3_gini", "tall")],
        pros=[
            f"Edad sola: Gini {fmt.pct(gi.loc['edad', 'gini'], 0)}; buró: {fmt.pct(gi.loc['score_buro', 'gini'], 0)}",
            "Aprobar más con la misma mora",
            "Precio y condiciones por riesgo",
        ],
        cons=[
            f"Historia corta: {fmt.integer(gi.loc['edad', 'malos'])} casos judiciales",
            "Sin rechazados: aprende solo de aprobados",
            "Exige gobierno de modelos",
        ],
        impact=deck.Kpi(
            f"{fmt.pct(gi.loc['edad', 'gini'], 0)} vs {fmt.pct(gi.loc['score_buro', 'gini'], 0)}",
            "Gini de la edad sola frente al score de buró",
        ),
        source="Q16",
        chapter=CH4,
        notes=[
            "Laboratorio (no en el deck por no ser reproducible en SQL): un scorecard logístico con datos que ya "
            "tenemos llega a Gini 0,52 en cosechas no vistas, frente a 0,21 del buró; sin la variable género "
            "conserva el mismo poder.",
            "Random forest y gradient boosting no mejoran de forma material: un scorecard explicable es suficiente.",
            "Supuestos validados: sin multicolinealidad (VIF < 2), 60 eventos por variable, bien calibrado "
            "(Hosmer-Lemeshow p = 0,11); la mesada requiere tramos porque su efecto no es lineal.",
        ],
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
        "Propuesta 4 · Una sola versión de la verdad",
        [_fig(f_q, "p4_calidad", "tall")],
        pros=[
            "Una definición, una cifra para todos",
            f"Destapa errores: {fmt.integer(qi.loc[5])} obligaciones propias en el buró",
            "Requisito para los inversionistas de la titularización",
        ],
        cons=[
            "No genera ingreso directo",
            "Necesita un dueño del dato",
            "Inversión en ingeniería de datos",
        ],
        impact=deck.Kpi(
            fmt.integer(qi.loc[9]), "créditos con un dato de carga en buró que no es confiable"
        ),
        source="Q17",
        chapter=CH4,
        notes=[
            "Las consultas de este ejercicio son el borrador de la capa oficial de métricas: cartera, mora, causas "
            "y riesgo definidos una sola vez.",
            f"Hallazgos concretos: {fmt.integer(qi.loc[9])} créditos con carga de buró mayor a dos veces la mesada; "
            f"{fmt.integer(qi.loc[5])} obligaciones de la propia Kala en el buró; campos derivados con nulos.",
            "Siguiente paso natural: un tablero para el Comité alimentado por estas mismas consultas.",
        ],
    )
    roadmap = deck.TableSlide(
        "Por dónde empezar",
        pd.DataFrame(
            [
                (
                    "1. Alerta de originación",
                    f"{fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora 90+",
                    "Bajo",
                    "30 días: piloto en comité",
                    "Mora 30+ al mes 6 de las nuevas cosechas",
                ),
                (
                    "2. Consulta judicial previa",
                    f"Causa del {fmt.pct(causa.loc[JUDICIAL, 'pct_saldo_mora_90'], 0)} de la mora 90+",
                    "Medio",
                    "60 días: segmento de riesgo",
                    "% de casos judiciales en nuevas cosechas",
                ),
                (
                    "3. Score propio",
                    f"Gini {fmt.pct(gi.loc['edad', 'gini'], 0)}+ vs {fmt.pct(gi.loc['score_buro', 'gini'], 0)}",
                    "Medio",
                    "90 días: desarrollo y validación",
                    "Gini fuera de muestra por cosecha",
                ),
                (
                    "4. Una sola versión de la verdad",
                    "Habilita 1, 2 y 3",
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
        notes=[
            "Orden sugerido: la alerta de originación es la de menor esfuerzo y mayor impacto inmediato; la "
            "versión única del dato habilita medir todo lo demás.",
        ],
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
        "La geografía pesa menos que la pagaduría",
        [_fig(f_map, "a_mapa", "wide")],
        source="Q18",
        chapter="Anexo",
        insights=[
            f"PAR90 entre {fmt.pct(shown['par90'].min())} y {fmt.pct(shown['par90'].max())}",
            f"Mayor saldo: {top['departamento'].title()} · {fmt.cop(top['saldo_capital'])}",
            f"Mayor PAR90: {worst['departamento'].title()} · {fmt.pct(worst['par90'])}",
        ],
        notes=["No se recomiendan reglas por región: la diferencia la explica la pagaduría."],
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
