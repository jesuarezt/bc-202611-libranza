"""Contenido del deck: figuras y slides construidas a partir de los resultados de las consultas.

`results` es {nombre_consulta: DataFrame}. Cada cifra sale de ahí y cada slide declara su
consulta como fuente: ninguna cifra del deck se escribe a mano.
"""

import pandas as pd

from bc_libranza import charts, deck, fmt
from bc_libranza.charts import BRAND

R = dict[str, pd.DataFrame]
JUDICIAL = "Judicial/legal"
CREMIL_CASUR = ["Cremil", "Casur"]


def _fig(fig, name: str):
    return charts.save_figure(fig, name, ("svg",))[0]


def _title(r: R) -> deck.Slide:
    access = r["Q00_verificacion_acceso"].iloc[0]
    return deck.TitleSlide(
        "Diagnóstico de cartera y recaudo",
        f"Comité Directivo · {fmt.integer(access['creditos'])} créditos desembolsados entre "
        f"{access['primer_desembolso']} y {access['ultimo_desembolso']} · corte 31-jul-2026",
    )


def _summary(r: R) -> list[deck.Slide]:
    foto = r["Q01_foto_cartera"].iloc[0]
    causa = r["Q06_recaudo_por_causa"].set_index("grupo_causa")
    pag = r["Q08_pagadurias"].set_index("pagaduria")
    regla = r["Q11_reglas_originacion"].set_index("regla").iloc[1]  # regla B
    cc_mora = pag.loc[CREMIL_CASUR, "saldo_mora_90"].sum() / foto["saldo_mora_90"]
    cc_saldo = pag.loc[CREMIL_CASUR, "pct_saldo"].sum()
    kpis = deck.KpiSlide(
        "La cartera está sana en su núcleo: la mora se concentra en casos judiciales",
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
        source="Q01, Q06, Q08",
        takeaway=(
            f"Cremil y Casur son el {fmt.pct(cc_saldo, 0)} del saldo pero el "
            f"{fmt.pct(cc_mora, 0)} del saldo en mora 90+."
        ),
    )
    decisions = deck.TextSlide(
        "Tres decisiones para el Comité",
        [
            "1. Ajustar la originación: una regla simple (Cremil/Casur con deuda en mora en buró "
            f"> $2 M) habría evitado el {fmt.pct(regla['pct_saldo_mora90_evitado'], 0)} del saldo "
            f"en mora 90+ de la cartera madura ({fmt.cop(regla['saldo_mora90_evitado'])}) "
            f"dejando de originar el {fmt.pct(regla['pct_monto'], 0)} del monto.",
            "2. Gestionar el riesgo judicial antes y después del desembolso: verificar procesos "
            "de alimentos y embargos en la originación, y hacerse parte en insolvencias y embargos "
            "para defender la prelación del descuento.",
            "3. Una sola versión de la verdad: estas consultas como capa oficial de métricas, con "
            "un tablero para el Comité y para el reporte a inversionistas de la titularización.",
        ],
        source="Q08, Q11",
    )
    return [kpis, decisions]


def _portfolio(r: R) -> list[deck.Slide]:
    foto = r["Q01_foto_cartera"].iloc[0]
    serie = r["Q02_serie_cartera"].assign(
        fecha_cierre=lambda d: pd.to_datetime(d["fecha_cierre"]).dt.strftime("%Y-%m")
    )
    lines = serie.melt(
        id_vars="fecha_cierre", value_vars=["par30", "par90"], var_name="m", value_name="v"
    )
    lines["m"] = lines["m"].map({"par30": "PAR30", "par90": "PAR90"})
    fig = charts.lines(
        lines,
        "fecha_cierre",
        "v",
        "m",
        "Mora sobre saldo de capital, cierre de cada mes",
        y_format=".1%",
        highlight={"PAR90"},
    )
    fig.update_xaxes(type="category", nticks=10)
    first = serie.iloc[0]
    trend = deck.ChartSlide(
        f"La cartera creció a {fmt.cop(foto['saldo_capital'])} y la mora 90+ llegó a "
        f"{fmt.pct(foto['par90'])}",
        _fig(fig, "01_serie_mora"),
        source="Q01, Q02",
        bullets=[
            f"Saldo de capital: de {fmt.cop(first['saldo_capital'])} (ene-2025) a "
            f"{fmt.cop(foto['saldo_capital'])} (jul-2026).",
            f"PAR30 {fmt.pct(foto['par30'])} y PAR90 {fmt.pct(foto['par90'])} al corte.",
            "Parte del aumento es maduración natural: la cartera es joven y la mora aparece "
            "desde el tercer mes de vida.",
        ],
    )
    orig = r["Q03_originacion_mensual"]
    orig = orig[orig["cosecha"] >= "2025-01"].assign(
        monto_mm=lambda d: d["monto_desembolsado"] / 1e9
    )
    orig["producto"] = orig["producto"].map(
        {"LPN": "Libranza nueva (LPN)", "CCN": "Compra de cartera (CCN)"}
    )
    by_month = orig.groupby("cosecha")["creditos"].sum()
    fig = charts.stacked_bars(
        orig,
        "cosecha",
        "producto",
        "monto_mm",
        "Monto desembolsado por mes (miles de millones de pesos)",
    )
    growth = deck.ChartSlide(
        f"{fmt.month(by_month.idxmax()).capitalize()} fue el mes récord: "
        f"{fmt.integer(by_month.max())} créditos desembolsados",
        _fig(fig, "02_originacion"),
        source="Q03",
        bullets=[
            f"Total desembolsado: {fmt.cop(foto['monto_desembolsado'])} en "
            f"{fmt.integer(foto['creditos_desembolsados'])} créditos.",
            "La compra de cartera (CCN) es el producto minoritario y pierde peso en 2026.",
        ],
    )
    return [trend, growth]


def _vintages(r: R) -> deck.Slide:
    v = r["Q04_cosechas_mora30"]
    mix = r["Q05_mezcla_cosechas"].set_index("cosecha_trimestre")
    worst = mix["tasa_mora30_mob6"].idxmax()
    best = mix["tasa_mora30_mob6"].idxmin()
    fig = charts.lines(
        v,
        "mob",
        "tasa_mora30",
        "cosecha_trimestre",
        "% de créditos con 30+ días de mora, por trimestre de desembolso y mes de vida",
        y_format=".0%",
        highlight={worst},
    )
    fig.update_xaxes(title_text="Meses desde el desembolso")
    return deck.ChartSlide(
        f"El crecimiento no deterioró la calidad: la peor cosecha ({worst}) tenía "
        f"{fmt.pct(mix.loc[worst, 'pct_cremil_casur'], 0)} de Cremil y Casur",
        _fig(fig, "03_cosechas"),
        source="Q04, Q05",
        bullets=[
            f"Al sexto mes, {worst}: {fmt.pct(mix.loc[worst, 'tasa_mora30_mob6'])} en mora 30+; "
            f"{best}: {fmt.pct(mix.loc[best, 'tasa_mora30_mob6'])}.",
            f"{best} fue la cosecha más grande ({fmt.integer(mix.loc[best, 'creditos'])} créditos) "
            f"y la de menor peso de Cremil y Casur ({fmt.pct(mix.loc[best, 'pct_cremil_casur'], 0)}).",
            "La calidad de cada cosecha sigue a su mezcla de pagadurías, no a su tamaño.",
        ],
    )


def _collection(r: R) -> list[deck.Slide]:
    causa = r["Q06_recaudo_por_causa"].set_index("grupo_causa")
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
        {
            JUDICIAL: "Judicial (embargo, insolvencia, descuento judicial)",
            "Normal": "Incorporado al descuento",
        }
    )
    order = [
        "Judicial (embargo, insolvencia, descuento judicial)",
        "Incorporado al descuento",
        "Otras causas",
    ]
    fig = charts.stacked_100(
        comp,
        "metrica",
        "grupo",
        "valor",
        "Composición por causa de recaudo",
        stack_order=order,
        colors=[BRAND["negative"], BRAND["navy"], "#B9D7F7"],
        label_min=0.04,
    )
    jud = causa.loc[JUDICIAL]
    vida = r["Q14_vida_mesada_por_edad"].set_index("tramo_edad")["tasa_fallecido"]
    where = deck.ChartSlide(
        "Los casos judiciales son el "
        f"{fmt.pct(jud['pct_saldo'])} de la cartera, pero el {fmt.pct(jud['pct_saldo_mora_90'], 0)} "
        "de la mora 90+",
        _fig(fig, "04_recaudo_causa"),
        source="Q06, Q14",
        bullets=[
            f"Recaudo esperado que no llegó: {fmt.cop(causa['recaudo_faltante'].sum())}; "
            f"el {fmt.pct(jud['pct_recaudo_faltante'], 0)} en casos judiciales.",
            "Las fallas operativas de Kala son el "
            f"{fmt.pct(causa.loc['Operativo Kala', 'pct_saldo'])} del saldo: no son el problema.",
            f"Fallecimiento: {fmt.pct(vida.iloc[-1])} de los créditos de mayores de 80 años, "
            f"frente a {fmt.pct(vida.iloc[0])} en menores de 70.",
        ],
    )
    q07 = r["Q07_causa_por_bucket"]
    q07 = q07[q07["estado_recaudo"] != "cancelado"]
    main = q07.groupby("estado_recaudo")["creditos"].sum()
    keep = main[main >= 100].index
    others = f"otros {len(main) - len(keep)} estados"
    q07 = q07.assign(estado=q07["estado_recaudo"].where(q07["estado_recaudo"].isin(keep), others))
    counts = q07.pivot_table(
        index="estado", columns="bucket_mora", values="creditos", aggfunc="sum"
    ).fillna(0)
    matrix = counts.div(counts.sum(axis=1), axis=0).sort_values("05. 90+")
    totals = counts.sum(axis=1)
    matrix.index = [f"{i} ({fmt.integer(totals[i])})" for i in matrix.index]
    fig = charts.heatmap(
        matrix,
        "% de créditos de cada estado por días de mora (nº de créditos)",
        risk=True,
        text_format=".0%",
    )
    calidad = r["Q13_calidad_datos"].set_index("chequeo")["valor"]
    state = deck.ChartSlide(
        "El estado de recaudo y los días de mora cuentan la misma historia",
        _fig(fig, "05_estado_vs_mora"),
        source="Q07, Q13",
        bullets=[
            "Embargo, insolvencia y descuento judicial terminan mayoritariamente en 90+.",
            f"Solo {fmt.integer(calidad['Créditos "incorporado" con mora >= 30 días al corte'])} "
            "créditos incorporados tienen mora de 30 días o más.",
            f"{fmt.integer(calidad['Créditos "fallecido" con saldo de capital en cero al corte'])} de "
            "los fallecidos tienen saldo cero (supuesto: cubiertos por seguro).",
        ],
    )
    return [where, state]


def _funds(r: R) -> deck.Slide:
    pag = r["Q08_pagadurias"]
    fig = charts.bar(
        pag,
        "pagaduria",
        "par90",
        "PAR90 por pagaduría (pagadurías con 50 créditos o más)",
        highlight=set(CREMIL_CASUR),
        value_format=".1%",
    )
    p = pag.set_index("pagaduria")
    return deck.ChartSlide(
        "Cremil y Casur concentran la mora: pensionados jóvenes de la fuerza pública",
        _fig(fig, "06_pagadurias"),
        source="Q08",
        bullets=[
            f"PAR90: Casur {fmt.pct(p.loc['Casur', 'par90'])}, Cremil {fmt.pct(p.loc['Cremil', 'par90'])}, "
            f"Colpensiones {fmt.pct(p.loc['Colpensiones', 'par90'])}.",
            f"Edad mediana: Cremil {p.loc['Cremil', 'edad_mediana']:.0f} y Casur "
            f"{p.loc['Casur', 'edad_mediana']:.0f} años, frente a {p.loc['Colpensiones', 'edad_mediana']:.0f} "
            "en Colpensiones.",
            f"Casos judiciales: {fmt.pct(p.loc['Cremil', 'tasa_judicial'])} en Cremil frente a "
            f"{fmt.pct(p.loc['Colpensiones', 'tasa_judicial'])} en Colpensiones.",
        ],
    )


def _risk_profile(r: R) -> deck.Slide:
    t = r["Q09_perfil_riesgo_tramos"]
    t = t[~t["tramo"].str.startswith("0.")]
    base = r["Q11_reglas_originacion"]["tasa_judicial_cohorte"].iloc[0]
    agg = t.groupby("variable")["tasa_judicial"].agg(bajo="min", alto="max").reset_index()
    fig = charts.tornado(
        agg,
        "variable",
        "bajo",
        "alto",
        base=base,
        title=f"% de casos judiciales: mejor vs peor tramo (promedio {fmt.pct(base)})",
        low_name="Mejor tramo",
        high_name="Peor tramo",
    )
    gini = r["Q10_gini_score_buro"].set_index("evento")["gini"]

    def extremes(variable: str) -> str:
        sub = t[t["variable"] == variable].set_index("tramo")["tasa_judicial"]
        hi, lo = sub.idxmax(), sub.idxmin()
        return f"{hi[3:]}: {fmt.pct(sub[hi])} frente a {lo[3:].lower()}: {fmt.pct(sub[lo])}"

    return deck.ChartSlide(
        "El riesgo se veía al originar: edad, endeudamiento y mora previa en buró",
        _fig(fig, "07_tornado_riesgo"),
        source="Q09, Q10, Q11",
        bullets=[
            f"Edad — {extremes('Edad al desembolso')}.",
            f"Deuda en mora en buró — {extremes('Deuda en mora en buró')}.",
            f"El score de buró ordena poco: Gini {fmt.pct(gini['judicial'], 0)} frente a casos "
            "judiciales (un score útil supera 40%).",
            "La cuota sobre la mesada no discrimina: ningún crédito supera el tope legal del 50%.",
        ],
    )


def _hazard(r: R) -> deck.Slide:
    h = r["Q12_hazard_mora90"].assign(serie="Mora 90+ acumulada")
    fig = charts.lines(
        h,
        "mob",
        "mora90_acumulada",
        "serie",
        "% acumulado de créditos que llegan a 90+ días de mora, por mes de vida",
        y_format=".1%",
        highlight={"Mora 90+ acumulada"},
    )
    fig.update_xaxes(title_text="Meses desde el desembolso", dtick=1)
    hi = h.set_index("mob")
    monthly = hi.loc[5:12, "hazard"].mean()
    return deck.ChartSlide(
        f"La mora 90+ aparece desde el tercer mes: {fmt.pct(hi.loc[12, 'mora90_acumulada'])} de los "
        "créditos ya llegó a 90+ al mes 12",
        _fig(fig, "08_hazard"),
        source="Q12",
        bullets=[
            f"Entre los meses 5 y 12, cada mes entra a 90+ en promedio el {fmt.pct(monthly, 2)} "
            "de los créditos que seguían sanos.",
            "Ventana de acción: los primeros 3 meses, antes de que el descuento se pierda.",
        ],
    )


def _rules(r: R) -> deck.Slide:
    rules = r["Q11_reglas_originacion"]
    fig = charts.grouped_bars(
        rules,
        "regla",
        {
            "pct_monto": ("Monto que se deja de originar", BRAND["neutral"]),
            "pct_saldo_mora90_evitado": ("Saldo en mora 90+ evitado", BRAND["primary"]),
        },
        "Efecto de cada regla sobre la cartera madura (desembolsos hasta ene-2026)",
    )
    b = rules.set_index("regla").iloc[1]
    d = rules.set_index("regla").iloc[3]
    return deck.ChartSlide(
        f"Una regla simple evita el {fmt.pct(b['pct_saldo_mora90_evitado'], 0)} de la mora 90+ "
        f"dejando de originar el {fmt.pct(b['pct_monto'], 0)} del monto",
        _fig(fig, "09_reglas"),
        source="Q11",
        bullets=[
            f"Regla B: {fmt.cop(b['saldo_mora90_evitado'])} de saldo en mora evitado frente a "
            f"{fmt.cop(b['monto_no_originado'])} sin originar.",
            f"Usar solo el score (regla D) sacrifica más monto ({fmt.pct(d['pct_monto'], 0)}) "
            f"y evita menos mora ({fmt.pct(d['pct_saldo_mora90_evitado'], 0)}).",
            "No es rechazo automático: el segmento puede ir a condiciones (plazo, monto, garantías).",
        ],
    )


def _plan() -> deck.Slide:
    return deck.TextSlide(
        "Plan de acción: 30, 60 y 90 días",
        [
            "30 días · Política: aplicar la regla B como alerta de comité de crédito para Cremil y "
            "Casur; excluir las obligaciones de Kala al medir deuda en buró.",
            "30 días · Datos: definición única de cartera, mora y causas (estas consultas) y "
            "corrección de duplicados del panel.",
            "60 días · Riesgo judicial: consulta de procesos de alimentos y embargos antes de "
            "desembolsar; seguimiento jurídico a embargos e insolvencias vigentes.",
            "60 días · Producto: condiciones diferenciadas por pagaduría (plazo y monto) en lugar "
            "de rechazo uniforme; revisar cobertura de seguro de vida en mayores de 80.",
            "90 días · Score propio: buró + variables de libranza (pagaduría, edad, mora previa), "
            "validado fuera de muestra y monitoreado por cosecha.",
            "90 días · Tablero único para Comité e inversionistas, alimentado por las mismas consultas.",
        ],
    )


def _annex(r: R) -> list[deck.Slide]:
    geo = r["Q15_cartera_por_departamento"]
    geo = geo[(geo["cod_dpto"] != "--") & (geo["creditos"] >= 200)]
    fig = charts.choropleth_departments(
        geo,
        "cod_dpto",
        "par90",
        "PAR90 por departamento (departamentos con 200 créditos o más)",
        risk=True,
        value_format=".0%",
    )
    top = geo.sort_values("saldo_capital", ascending=False).iloc[0]
    mapa = deck.ChartSlide(
        f"La mora 90+ por departamento va de {fmt.pct(geo['par90'].min())} a {fmt.pct(geo['par90'].max())}",
        _fig(fig, "10_mapa"),
        source="Q15",
        bullets=[
            f"{top['departamento'].title()} concentra el mayor saldo: {fmt.cop(top['saldo_capital'])}.",
            "La geografía pesa menos que la pagaduría: no se recomiendan reglas por región.",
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
    q13 = r["Q13_calidad_datos"].assign(
        valor=lambda d: d["valor"].map(fmt.integer),
        tratamiento=lambda d: d["orden"].map(treatment),
    )
    calidad = deck.TableSlide(
        "Calidad del dato: qué se encontró y qué se hizo",
        q13[["chequeo", "valor", "tratamiento"]].rename(
            columns={"chequeo": "Chequeo", "valor": "Valor", "tratamiento": "Tratamiento"}
        ),
        source="Q13",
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
            ("Cosecha / MOB", "Mes de desembolso / meses entre el desembolso y el cierre."),
            (
                "Mora 90+ acumulada",
                "Kaplan-Meier: 1 − Π(1 − hazard); los créditos sin evento se censuran.",
            ),
            (
                "Gini",
                "2·AUC − 1: qué tan bien ordena una variable a los créditos que terminan mal.",
            ),
        ],
        columns=["Métrica", "Definición"],
    )
    definiciones = deck.TableSlide(
        "Definiciones", defs, source="Q01–Q15 (encabezado de cada consulta)"
    )
    limits = deck.TextSlide(
        "Supuestos y lo que este dataset no permite responder",
        [
            "Supuestos: agrupación de causas declarada en el .sql; deuda de buró sin obligaciones de "
            "Kala; scores menores a 150 son códigos sin dato; fallecidos con saldo cero, cubiertos por seguro.",
            "Sin tasa de interés, costo de fondeo ni comisiones: no se mide rentabilidad, solo mora y recaudo.",
            "Sin solicitudes rechazadas: no se mide aprobación ni el riesgo de quienes no se financiaron.",
            "Sin recuperaciones posteriores: no hay pérdida dada el incumplimiento observada.",
            "El estado de recaudo es una foto actual sin fecha: no se sabe cuándo empezó el embargo.",
            "'Cancelado' no distingue pago, prepago ni compra de cartera por la competencia.",
            "Sin descuentos de ley sobre la mesada: el margen legal del 50% se aproxima con la mesada bruta.",
        ],
    )
    trace = pd.DataFrame(
        [
            ("Resumen y decisiones", "Q01, Q06, Q08, Q11"),
            ("Cartera y mora en el tiempo", "Q01, Q02"),
            ("Originación", "Q03"),
            ("Cosechas", "Q04, Q05"),
            ("Dónde se pierde el recaudo", "Q06, Q14"),
            ("Estado vs días de mora", "Q07, Q13"),
            ("Pagadurías", "Q08"),
            ("Perfil de riesgo", "Q09, Q10, Q11"),
            ("Cuándo se rompe el crédito", "Q12"),
            ("Reglas de originación", "Q11"),
            ("Mapa", "Q15"),
            ("Calidad del dato", "Q13"),
        ],
        columns=["Slide", "Consultas (sql/kala_queries.sql)"],
    )
    trazabilidad = deck.TableSlide("Trazabilidad: cada cifra a su consulta", trace, source="")
    return [mapa, calidad, definiciones, limits, trazabilidad]


def build_slides(r: R) -> list[deck.Slide]:
    return [
        _title(r),
        *_summary(r),
        deck.SectionSlide("1. Estado de la cartera"),
        *_portfolio(r),
        _vintages(r),
        deck.SectionSlide("2. Dónde se pierde el recaudo"),
        *_collection(r),
        _funds(r),
        deck.SectionSlide("3. Qué haría"),
        _risk_profile(r),
        _hazard(r),
        _rules(r),
        _plan(),
        deck.SectionSlide("Anexos"),
        *_annex(r),
    ]
