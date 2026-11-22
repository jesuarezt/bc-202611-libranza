-- =============================================================================
-- Caso Head of Data — Kala Tech · Diagnóstico de cartera y recaudo
-- Consultas que sustentan cada cifra de la presentación (BigQuery Standard SQL),
-- numeradas en el orden en que aparecen en la presentación.
-- Tabla: kalaplatform-reporting.external_share.test_head_of_data
--
-- Convenciones comunes (se repiten dentro de cada consulta para que corra sola):
--   * Corte de reporte: cierre de mes 2026-07-31 = balance_type_v2 'LATEST_MONTH_END'
--     (es la misma fecha para todos los créditos que lo tienen; los 202 créditos sin ese
--     corte se desembolsaron en agosto de 2026).
--   * Serie histórica: balance_type_v2 IN ('MONTH_END','LATEST_MONTH_END'), con SELECT DISTINCT
--     porque el panel trae 2 filas duplicadas exactas (1 crédito, abr y may 2026).
--     Nunca se usa 'CURRENT_MONTH' (corte intramensual no comparable).
--   * Cosecha: mes de DATE(TIMESTAMP(origination_date)). MOB: meses entre el mes de
--     desembolso y el mes del corte.
--   * Mora: pdp_daysPastDue. PAR30/PAR90 = saldo de capital con mora >= 30/90 días
--     ÷ saldo de capital total, en el corte.
--   * Grupo de causa (agrupación propia de reason_for_delinquency):
--       Normal: incorporado, nulo · Cerrado: cancelado · En curso: cosecha_nueva
--       Judicial/legal: embargo, insolvente, descuento_voluntario
--       Vida de la mesada: fallecido, suspension_pension_permanente
--       Margen/capacidad: endeudamiento_simultaneo, descuento_priorizado, aumento_de_ley,
--                         disminucion_por_salario
--       Pagaduría: error_pagaduria, restriccion_de_descuentos · Fraude: fraude
--       Operativo Kala: pendiente_listado, pendiente_baja_de_tercero, error_operativo,
--                       error_simulador, credito_incompleto, sin_identificar
--   * Cohorte madura (perfil de riesgo y reglas): desembolsos hasta 2026-01-31, es decir
--     al menos 6 meses en libros al corte, para no premiar a las cosechas jóvenes.
--   * Buró: se excluyen las obligaciones cuyo acreedor es la propia Kala ('KALA COLOMBIA SAS').
--   * Producto: prefijo de loan_number. LPN = libranza pensionados; CCN = compra de cartera
--     (el 100% de 'pendiente_baja_de_tercero' es CCN).
-- =============================================================================


-- name: Q00_verificacion_acceso
-- Responde: ¿se puede leer la tabla? Alcance del extracto.
-- Métrica: créditos (filas) y créditos únicos; primera y última fecha de desembolso.
-- Filtros: ninguno. Corte: toda la tabla.
SELECT
  COUNT(*)                                        AS creditos,
  COUNT(DISTINCT loan_number)                     AS creditos_unicos,
  MIN(DATE(TIMESTAMP(origination_date)))          AS primer_desembolso,
  MAX(DATE(TIMESTAMP(origination_date)))          AS ultimo_desembolso
FROM `kalaplatform-reporting.external_share.test_head_of_data`;


-- name: Q01_foto_cartera
-- Responde: ¿cómo está la cartera hoy?
-- Métricas al corte 2026-07-31 (LATEST_MONTH_END):
--   creditos_desembolsados = todos los créditos de la tabla.
--   creditos_con_saldo     = créditos con bal_principal > 0 en el corte.
--   saldo_capital          = Σ bal_principal.
--   par30 / par90          = Σ bal_principal con pdp_daysPastDue >= 30 / >= 90 ÷ saldo_capital.
--   saldo_mora_90          = Σ bal_principal con pdp_daysPastDue >= 90.
--   monto_desembolsado     = Σ loan_amount de todos los créditos.
WITH corte AS (
  SELECT t.loan_number, b.bal_date, b.bal_principal, b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
)
SELECT
  (SELECT COUNT(*) FROM `kalaplatform-reporting.external_share.test_head_of_data`)   AS creditos_desembolsados,
  (SELECT SUM(loan_amount) FROM `kalaplatform-reporting.external_share.test_head_of_data`) AS monto_desembolsado,
  MAX(bal_date)                                                              AS fecha_corte,
  COUNT(DISTINCT bal_date)                                                   AS fechas_de_corte_distintas,
  COUNTIF(bal_principal > 0)                                                 AS creditos_con_saldo,
  SUM(bal_principal)                                                         AS saldo_capital,
  SUM(IF(pdp_daysPastDue >= 30, bal_principal, 0)) / SUM(bal_principal)      AS par30,
  SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0)) / SUM(bal_principal)      AS par90,
  SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0))                           AS saldo_mora_90,
  COUNTIF(pdp_daysPastDue >= 90)                                             AS creditos_mora_90
FROM corte;


-- name: Q02_originacion_mensual
-- Responde: ¿cuánto y qué se origina cada mes?
-- Métricas por mes de desembolso y producto: créditos = COUNT(*), monto = Σ loan_amount.
-- Filtros: ninguno. Corte: toda la tabla.
SELECT
  FORMAT_DATE('%Y-%m', DATE(TIMESTAMP(origination_date)))   AS cosecha,
  SPLIT(loan_number, '-')[OFFSET(0)]                        AS producto,
  COUNT(*)                                                  AS creditos,
  SUM(loan_amount)                                          AS monto_desembolsado
FROM `kalaplatform-reporting.external_share.test_head_of_data`
GROUP BY cosecha, producto
ORDER BY cosecha, producto;


-- name: Q03_serie_cartera
-- Responde: ¿cómo han evolucionado el saldo y la mora mes a mes, y cuánto creció la cartera?
-- Métricas por cierre de mes (MONTH_END + LATEST_MONTH_END, sin duplicados):
--   saldo_capital = Σ bal_principal; par30 / par90 como en Q01;
--   saldo_hace_12_meses = saldo_capital del cierre 12 meses antes;
--   crecimiento_12_meses = saldo_capital ÷ saldo_hace_12_meses − 1.
-- Filtro: cierres desde 2025-01-31 (antes hay menos de 30 créditos).
WITH panel AS (
  SELECT DISTINCT t.loan_number, b.bal_date, b.bal_principal, b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
),
mensual AS (
  SELECT
    bal_date                                                                   AS fecha_cierre,
    COUNTIF(bal_principal > 0)                                                 AS creditos_con_saldo,
    SUM(bal_principal)                                                         AS saldo_capital,
    SUM(IF(pdp_daysPastDue >= 30, bal_principal, 0)) / SUM(bal_principal)      AS par30,
    SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0)) / SUM(bal_principal)      AS par90
  FROM panel
  WHERE bal_date >= DATE '2025-01-31'
  GROUP BY bal_date
)
SELECT
  *,
  LAG(saldo_capital, 12) OVER (ORDER BY fecha_cierre)                          AS saldo_hace_12_meses,
  SAFE_DIVIDE(saldo_capital, LAG(saldo_capital, 12) OVER (ORDER BY fecha_cierre)) - 1 AS crecimiento_12_meses
FROM mensual
ORDER BY fecha_cierre;


-- name: Q04_buckets_por_mob
-- Responde: ¿cómo se reparte la mora de los créditos vivos según su edad?
-- Métrica por MOB (1–18) × bucket de mora: créditos con saldo de capital > 0 en ese cierre.
--   La participación de cada bucket = créditos del bucket ÷ créditos vivos del MOB.
-- Filtros: cierres MONTH_END + LATEST_MONTH_END sin duplicados; créditos con saldo > 0.
WITH panel AS (
  SELECT DISTINCT
    t.loan_number,
    DATE_DIFF(DATE_TRUNC(b.bal_date, MONTH),
              DATE_TRUNC(DATE(TIMESTAMP(t.origination_date)), MONTH), MONTH) AS mob,
    b.Delinquency_bucket,
    b.bal_principal
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
)
SELECT
  mob,
  Delinquency_bucket AS bucket_mora,
  COUNT(*)           AS creditos_vivos
FROM panel
WHERE mob BETWEEN 1 AND 18
  AND bal_principal > 0
GROUP BY mob, bucket_mora
ORDER BY mob, bucket_mora;


-- name: Q05_cosechas_mora30
-- Responde: ¿las cosechas recientes se comportan peor a igual edad?
-- Métrica por trimestre de desembolso × MOB:
--   tasa_mora30 = créditos con pdp_daysPastDue >= 30 en ese MOB ÷ créditos de la cosecha
--                 observados en ese MOB (incluye cancelados, que siguen con fila en saldo 0).
-- Filtros: cosechas desde 2025-01; cierres MONTH_END + LATEST_MONTH_END sin duplicados; MOB 1–18.
WITH panel AS (
  SELECT DISTINCT
    t.loan_number,
    DATE(TIMESTAMP(t.origination_date)) AS fecha_desembolso,
    b.bal_date,
    b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
),
con_mob AS (
  SELECT
    FORMAT('%dT%d', EXTRACT(YEAR FROM fecha_desembolso), EXTRACT(QUARTER FROM fecha_desembolso)) AS cosecha_trimestre,
    DATE_DIFF(DATE_TRUNC(bal_date, MONTH), DATE_TRUNC(fecha_desembolso, MONTH), MONTH)          AS mob,
    pdp_daysPastDue
  FROM panel
  WHERE fecha_desembolso >= DATE '2025-01-01'
)
SELECT
  cosecha_trimestre,
  mob,
  COUNT(*)                                      AS creditos_observados,
  COUNTIF(pdp_daysPastDue >= 30) / COUNT(*)     AS tasa_mora30
FROM con_mob
WHERE mob BETWEEN 1 AND 18
GROUP BY cosecha_trimestre, mob
ORDER BY cosecha_trimestre, mob;


-- name: Q06_mezcla_cosechas
-- Responde: ¿qué explica la diferencia entre cosechas?
-- Métricas por trimestre de desembolso (cosechas desde 2025-01):
--   creditos; pct_cremil_casur = créditos de Cremil o Casur ÷ créditos de la cosecha;
--   pct_menor_60 = créditos con applicant_age < 60 ÷ créditos; pct_ccn = producto CCN ÷ créditos;
--   tasa_mora30_mob6 = créditos con mora >= 30 en MOB 6 ÷ créditos observados en MOB 6.
WITH base AS (
  SELECT
    loan_number,
    DATE(TIMESTAMP(origination_date)) AS fecha_desembolso,
    applicant_pension_fund IN ('Cremil', 'Casur') AS es_cremil_casur,
    applicant_age < 60 AS es_menor_60,
    STARTS_WITH(loan_number, 'CCN') AS es_ccn,
    monthly_balances
  FROM `kalaplatform-reporting.external_share.test_head_of_data`
  WHERE DATE(TIMESTAMP(origination_date)) >= DATE '2025-01-01'
),
mob6 AS (
  SELECT DISTINCT base.loan_number, b.pdp_daysPastDue
  FROM base, UNNEST(base.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
    AND DATE_DIFF(DATE_TRUNC(b.bal_date, MONTH), DATE_TRUNC(base.fecha_desembolso, MONTH), MONTH) = 6
)
SELECT
  FORMAT('%dT%d', EXTRACT(YEAR FROM base.fecha_desembolso), EXTRACT(QUARTER FROM base.fecha_desembolso)) AS cosecha_trimestre,
  COUNT(*)                                        AS creditos,
  AVG(IF(base.es_cremil_casur, 1, 0))             AS pct_cremil_casur,
  AVG(IF(base.es_menor_60, 1, 0))                 AS pct_menor_60,
  AVG(IF(base.es_ccn, 1, 0))                      AS pct_ccn,
  SAFE_DIVIDE(COUNTIF(mob6.pdp_daysPastDue >= 30), COUNT(mob6.loan_number)) AS tasa_mora30_mob6
FROM base
LEFT JOIN mob6 USING (loan_number)
GROUP BY cosecha_trimestre
ORDER BY cosecha_trimestre;


-- name: Q07_recaudo_por_causa
-- Responde: ¿dónde se pierde el recaudo?
-- Métricas por grupo de causa, al corte 2026-07-31:
--   creditos; saldo_capital = Σ bal_principal; pct_saldo = saldo del grupo ÷ saldo total;
--   saldo_mora_90 = Σ bal_principal con mora >= 90; pct_saldo_mora_90 = del grupo ÷ total;
--   recaudo_faltante = Σ max(pdp_expectedAmountPaid − pdp_amountPaid, 0) por crédito
--     (lo que se esperaba recibir acumulado y no llegó; los prepagos no compensan faltantes);
--   pct_recaudo_faltante = del grupo ÷ total.
WITH corte AS (
  SELECT
    CASE
      WHEN t.reason_for_delinquency = 'incorporado' OR t.reason_for_delinquency IS NULL THEN 'Normal'
      WHEN t.reason_for_delinquency = 'cancelado' THEN 'Cerrado'
      WHEN t.reason_for_delinquency = 'cosecha_nueva' THEN 'En curso'
      WHEN t.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario') THEN 'Judicial/legal'
      WHEN t.reason_for_delinquency IN ('fallecido', 'suspension_pension_permanente') THEN 'Vida de la mesada'
      WHEN t.reason_for_delinquency IN ('endeudamiento_simultaneo', 'descuento_priorizado',
                                        'aumento_de_ley', 'disminucion_por_salario') THEN 'Margen/capacidad'
      WHEN t.reason_for_delinquency IN ('error_pagaduria', 'restriccion_de_descuentos') THEN 'Pagaduría'
      WHEN t.reason_for_delinquency = 'fraude' THEN 'Fraude'
      ELSE 'Operativo Kala'
    END AS grupo_causa,
    b.bal_principal,
    b.pdp_daysPastDue,
    GREATEST(b.pdp_expectedAmountPaid - b.pdp_amountPaid, 0) AS faltante
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
)
SELECT
  grupo_causa,
  COUNT(*)                                                                         AS creditos,
  SUM(bal_principal)                                                               AS saldo_capital,
  SUM(bal_principal) / SUM(SUM(bal_principal)) OVER ()                             AS pct_saldo,
  SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0))                                 AS saldo_mora_90,
  SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0))
    / SUM(SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0))) OVER ()                AS pct_saldo_mora_90,
  SUM(faltante)                                                                    AS recaudo_faltante,
  SUM(faltante) / SUM(SUM(faltante)) OVER ()                                       AS pct_recaudo_faltante
FROM corte
GROUP BY grupo_causa
ORDER BY saldo_mora_90 DESC;


-- name: Q08_causa_por_bucket
-- Responde: ¿el estado de recaudo y los días de mora cuentan la misma historia?
-- Métrica: créditos por reason_for_delinquency × Delinquency_bucket al corte 2026-07-31.
-- Filtros: ninguno (nulo se muestra como '(sin novedad)').
SELECT
  COALESCE(t.reason_for_delinquency, '(sin novedad)')   AS estado_recaudo,
  b.Delinquency_bucket                                  AS bucket_mora,
  COUNT(*)                                              AS creditos,
  SUM(b.bal_principal)                                  AS saldo_capital
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
     UNNEST(t.monthly_balances) AS b
WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
GROUP BY estado_recaudo, bucket_mora
ORDER BY estado_recaudo, bucket_mora;


-- name: Q09_vida_mesada_por_edad
-- Responde: ¿el riesgo de fallecimiento se concentra por edad?
-- Métrica por tramo de edad al desembolso: tasa_fallecido = créditos 'fallecido' ÷ créditos.
-- Filtros: ninguno. Corte: estado actual de reason_for_delinquency.
SELECT
  CASE WHEN applicant_age < 70 THEN '1. Menos de 70'
       WHEN applicant_age < 80 THEN '2. 70 a 79'
       ELSE '3. 80 o más' END                                      AS tramo_edad,
  COUNT(*)                                                         AS creditos,
  AVG(IF(reason_for_delinquency = 'fallecido', 1, 0))              AS tasa_fallecido
FROM `kalaplatform-reporting.external_share.test_head_of_data`
GROUP BY tramo_edad
ORDER BY tramo_edad;


-- name: Q10_pagadurias
-- Responde: ¿qué pagadurías concentran la mora?
-- Métricas por pagaduría al corte 2026-07-31 (pagadurías con >= 50 créditos en el corte):
--   creditos; saldo_capital; pct_saldo = saldo ÷ saldo total de la cartera;
--   par30 / par90 como en Q01; saldo_mora_90;
--   tasa_judicial = créditos en embargo/insolvente/descuento_voluntario ÷ créditos;
--   edad_mediana = mediana de applicant_age.
WITH corte AS (
  SELECT t.applicant_pension_fund, t.applicant_age, t.reason_for_delinquency,
         b.bal_principal, b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
)
SELECT
  applicant_pension_fund                                                         AS pagaduria,
  COUNT(*)                                                                       AS creditos,
  SUM(bal_principal)                                                             AS saldo_capital,
  SUM(bal_principal) / SUM(SUM(bal_principal)) OVER ()                           AS pct_saldo,
  SAFE_DIVIDE(SUM(IF(pdp_daysPastDue >= 30, bal_principal, 0)), SUM(bal_principal)) AS par30,
  SAFE_DIVIDE(SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0)), SUM(bal_principal)) AS par90,
  SUM(IF(pdp_daysPastDue >= 90, bal_principal, 0))                               AS saldo_mora_90,
  AVG(IF(reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario'), 1, 0)) AS tasa_judicial,
  APPROX_QUANTILES(applicant_age, 2)[OFFSET(1)]                                  AS edad_mediana
FROM corte
GROUP BY pagaduria
HAVING COUNT(*) >= 50
ORDER BY saldo_capital DESC;


-- name: Q11_judicial_por_tipo_y_pagaduria
-- Responde: ¿qué tipo de caso judicial pesa en cada pagaduría?
-- Métricas por pagaduría (las 5 con más créditos; el resto agrupado en 'Otras'), estado actual:
--   tasa_embargo / tasa_insolvencia / tasa_descuento_judicial = créditos en ese estado ÷ créditos.
-- Filtros: todos los créditos de la tabla.
SELECT
  IF(applicant_pension_fund IN ('Colpensiones', 'Cremil', 'Fopep', 'Casur', 'Fiduprevisora'),
     applicant_pension_fund, 'Otras')                                    AS pagaduria,
  COUNT(*)                                                               AS creditos,
  AVG(IF(reason_for_delinquency = 'embargo', 1, 0))                      AS tasa_embargo,
  AVG(IF(reason_for_delinquency = 'insolvente', 1, 0))                   AS tasa_insolvencia,
  AVG(IF(reason_for_delinquency = 'descuento_voluntario', 1, 0))         AS tasa_descuento_judicial
FROM `kalaplatform-reporting.external_share.test_head_of_data`
GROUP BY pagaduria
ORDER BY creditos DESC;


-- name: Q12_perfil_por_segmento
-- Responde: ¿el riesgo es de la pagaduría o del perfil del deudor?
-- Métrica por variable × tramo × segmento (Cremil y Casur / Resto de pagadurías):
--   tasa_judicial = créditos en embargo/insolvente/descuento_voluntario ÷ créditos del grupo.
-- Filtros: cohorte madura (desembolso <= 2026-01-31). Buró sin obligaciones de Kala;
--   en 'Deuda en mora en buró' se excluyen los créditos sin obligaciones en buró.
WITH madura AS (
  SELECT
    IF(t.applicant_pension_fund IN ('Cremil', 'Casur'), 'Cremil y Casur', 'Resto de pagadurías') AS segmento,
    t.applicant_age,
    IF(t.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario'), 1, 0) AS judicial,
    (SELECT COUNT(*) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                  AS obligaciones_buro,
    (SELECT SUM(o.total_delinquent_debt) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                  AS deuda_mora_buro
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t
  WHERE DATE(TIMESTAMP(t.origination_date)) <= DATE '2026-01-31'
),
tramos AS (
  SELECT segmento, judicial, 'Edad al desembolso' AS variable,
    CASE WHEN applicant_age < 56 THEN '1. Menos de 56' WHEN applicant_age < 67 THEN '2. 56 a 66'
         WHEN applicant_age < 75 THEN '3. 67 a 74' ELSE '4. 75 o más' END AS tramo
  FROM madura
  UNION ALL
  SELECT segmento, judicial, 'Deuda en mora en buró',
    CASE WHEN deuda_mora_buro <= 0 THEN '1. Sin mora' WHEN deuda_mora_buro < 2000000 THEN '2. Menos de $2 M'
         WHEN deuda_mora_buro < 15000000 THEN '3. $2 a 15 M' ELSE '4. $15 M o más' END
  FROM madura
  WHERE obligaciones_buro > 0
)
SELECT
  variable,
  tramo,
  segmento,
  COUNT(*)       AS creditos,
  AVG(judicial)  AS tasa_judicial
FROM tramos
GROUP BY variable, tramo, segmento
ORDER BY variable, tramo, segmento;


-- name: Q13_factores_riesgo
-- Responde: dentro de Cremil y Casur y dentro del resto, ¿qué dato visible al originar mueve más el
--   riesgo de caso judicial?
-- Métrica por segmento × variable × tramo (tramos fijos):
--   tasa_judicial = créditos en embargo/insolvente/descuento_voluntario ÷ créditos del tramo;
--   tasa_judicial_segmento = misma tasa sobre todo el segmento (referencia).
-- Filtros: cohorte madura (desembolso <= 2026-01-31). Buró sin obligaciones de Kala;
--   en 'Deuda en mora en otras entidades' se excluyen los créditos sin obligaciones en buró;
--   en 'Score de buró' se excluyen códigos < 150 o no numéricos (sin dato).
WITH madura AS (
  SELECT
    IF(t.applicant_pension_fund IN ('Cremil', 'Casur'), 'Cremil y Casur', 'Resto de pagadurías') AS segmento,
    t.applicant_age,
    t.applicant_pension_income,
    SAFE_CAST(t.buro_risk_score AS INT64)                             AS score,
    IF(t.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario'), 1, 0) AS judicial,
    (SELECT COUNT(*) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                  AS obligaciones_buro,
    (SELECT SUM(o.total_delinquent_debt) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                  AS deuda_mora_buro
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t
  WHERE DATE(TIMESTAMP(t.origination_date)) <= DATE '2026-01-31'
),
tramos AS (
  SELECT segmento, judicial, 'Edad al desembolso' AS variable,
    CASE WHEN applicant_age < 56 THEN '1. Menos de 56' WHEN applicant_age < 67 THEN '2. 56 a 66'
         WHEN applicant_age < 75 THEN '3. 67 a 74' ELSE '4. 75 o más' END AS tramo
  FROM madura
  UNION ALL
  SELECT segmento, judicial, 'Deuda en mora en otras entidades',
    CASE WHEN deuda_mora_buro <= 0 THEN '1. Sin mora' WHEN deuda_mora_buro < 2000000 THEN '2. Menos de $2 M'
         WHEN deuda_mora_buro < 15000000 THEN '3. $2 a 15 M' ELSE '4. $15 M o más' END
  FROM madura
  WHERE obligaciones_buro > 0
  UNION ALL
  SELECT segmento, judicial, 'Mesada',
    CASE WHEN applicant_pension_income < 2000000 THEN '1. Menos de $2 M'
         WHEN applicant_pension_income < 3000000 THEN '2. $2 a 3 M'
         WHEN applicant_pension_income < 4000000 THEN '3. $3 a 4 M'
         ELSE '4. $4 M o más' END
  FROM madura
  UNION ALL
  SELECT segmento, judicial, 'Score de buró',
    CASE WHEN score < 450 THEN '1. Menos de 450' WHEN score < 540 THEN '2. 450 a 539'
         WHEN score < 715 THEN '3. 540 a 714' ELSE '4. 715 o más' END
  FROM madura
  WHERE score >= 150
),
segmentos AS (
  SELECT segmento, AVG(judicial) AS tasa_judicial_segmento FROM madura GROUP BY segmento
)
SELECT
  t.segmento,
  t.variable,
  t.tramo,
  COUNT(*)                        AS creditos,
  AVG(t.judicial)                 AS tasa_judicial,
  ANY_VALUE(s.tasa_judicial_segmento) AS tasa_judicial_segmento
FROM tramos AS t
JOIN segmentos AS s USING (segmento)
GROUP BY t.segmento, t.variable, t.tramo
ORDER BY t.segmento, t.variable, t.tramo;


-- name: Q14_hazard_por_segmento
-- Responde: ¿cuándo se rompe un crédito, y cambia según la pagaduría?
-- Métricas por segmento (Total cartera / Cremil y Casur / Resto de pagadurías) y MOB t (1–18):
--   en_riesgo = créditos que no habían llegado a 90+ antes de t y seguían observados en t;
--   eventos = créditos que llegan por primera vez a mora >= 90 en t;
--   hazard = eventos ÷ en_riesgo; mora90_acumulada = 1 − Π(1 − hazard) (Kaplan-Meier).
-- Créditos sin evento quedan censurados en su último MOB observado.
-- Filtros: cierres MONTH_END + LATEST_MONTH_END sin duplicados; MOB >= 1.
WITH panel AS (
  SELECT DISTINCT
    t.loan_number,
    IF(t.applicant_pension_fund IN ('Cremil', 'Casur'), 'Cremil y Casur', 'Resto de pagadurías') AS segmento,
    DATE_DIFF(DATE_TRUNC(b.bal_date, MONTH),
              DATE_TRUNC(DATE(TIMESTAMP(t.origination_date)), MONTH), MONTH) AS mob,
    b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
),
duracion AS (
  SELECT
    loan_number,
    ANY_VALUE(segmento)                                            AS segmento,
    COALESCE(MIN(IF(pdp_daysPastDue >= 90, mob, NULL)), MAX(mob)) AS t_fin,
    MIN(IF(pdp_daysPastDue >= 90, mob, NULL)) IS NOT NULL          AS evento
  FROM panel
  WHERE mob >= 1
  GROUP BY loan_number
),
por_segmento AS (
  SELECT seg AS segmento, t_fin, evento
  FROM duracion, UNNEST([segmento, 'Total cartera']) AS seg
),
tabla AS (
  SELECT
    d.segmento,
    mes                                    AS mob,
    COUNTIF(d.t_fin >= mes)                AS en_riesgo,
    COUNTIF(d.t_fin = mes AND d.evento)    AS eventos
  FROM UNNEST(GENERATE_ARRAY(1, 18)) AS mes
  CROSS JOIN por_segmento AS d
  GROUP BY d.segmento, mes
)
SELECT
  segmento,
  mob,
  en_riesgo,
  eventos,
  SAFE_DIVIDE(eventos, en_riesgo)                                                       AS hazard,
  1 - EXP(SUM(LN(1 - SAFE_DIVIDE(eventos, en_riesgo)))
          OVER (PARTITION BY segmento ORDER BY mob))                                     AS mora90_acumulada
FROM tabla
ORDER BY segmento, mob;


-- name: Q15_escenario_meta
-- Responde: ¿cuánto bajaría la mora > 90 días si no se originara el segmento de mayor riesgo?
-- Métrica por escenario y MOB t (1–18): mora90_acumulada = 1 − Π(1 − hazard) (Kaplan-Meier),
--   con hazard = créditos que llegan por primera vez a mora >= 90 en t ÷ créditos en riesgo en t.
-- Escenarios: 'Cartera actual' (todos los créditos) y 'Sin Cremil/Casur con mora en otras entidades'
--   (excluye créditos de Cremil o Casur con deuda en mora en buró > $2 M, sin obligaciones de Kala;
--   es el segmento de la alerta de originación propuesta en Q16).
--   creditos = créditos del escenario. Es una simulación hacia atrás, no un pronóstico.
-- Filtros: cierres MONTH_END + LATEST_MONTH_END sin duplicados; MOB >= 1.
WITH creditos AS (
  SELECT
    t.loan_number,
    t.applicant_pension_fund IN ('Cremil', 'Casur')
      AND COALESCE((SELECT SUM(o.total_delinquent_debt) FROM UNNEST(t.outstanding_loans) AS o
                    WHERE UPPER(o.lender_name) NOT LIKE '%KALA%'), 0) > 2000000 AS segmento_alerta
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t
),
panel AS (
  SELECT DISTINCT
    t.loan_number,
    DATE_DIFF(DATE_TRUNC(b.bal_date, MONTH),
              DATE_TRUNC(DATE(TIMESTAMP(t.origination_date)), MONTH), MONTH) AS mob,
    b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
),
duracion AS (
  SELECT
    p.loan_number,
    ANY_VALUE(c.segmento_alerta)                                      AS segmento_alerta,
    COALESCE(MIN(IF(p.pdp_daysPastDue >= 90, p.mob, NULL)), MAX(p.mob)) AS t_fin,
    MIN(IF(p.pdp_daysPastDue >= 90, p.mob, NULL)) IS NOT NULL          AS evento
  FROM panel AS p
  JOIN creditos AS c USING (loan_number)
  WHERE p.mob >= 1
  GROUP BY p.loan_number
),
escenarios AS (
  SELECT 'Cartera actual' AS escenario, t_fin, evento FROM duracion
  UNION ALL
  SELECT 'Sin Cremil/Casur con mora en otras entidades', t_fin, evento FROM duracion WHERE NOT segmento_alerta
),
tabla AS (
  SELECT
    e.escenario,
    mes                                   AS mob,
    COUNTIF(e.t_fin >= mes)               AS en_riesgo,
    COUNTIF(e.t_fin = mes AND e.evento)   AS eventos
  FROM UNNEST(GENERATE_ARRAY(1, 18)) AS mes
  CROSS JOIN escenarios AS e
  GROUP BY e.escenario, mes
)
SELECT
  escenario,
  mob,
  en_riesgo,
  eventos,
  1 - EXP(SUM(LN(1 - SAFE_DIVIDE(eventos, en_riesgo)))
          OVER (PARTITION BY escenario ORDER BY mob))              AS mora90_acumulada,
  conteo.creditos
FROM tabla
JOIN (SELECT escenario, COUNT(*) AS creditos FROM escenarios GROUP BY escenario) AS conteo
  USING (escenario)
ORDER BY escenario, mob;


-- name: Q16_reglas_originacion
-- Responde: ¿qué regla de originación evita más pérdida sacrificando menos volumen?
-- Métricas por regla, sobre la cohorte madura (desembolso <= 2026-01-31):
--   pct_creditos = créditos que la regla habría rechazado ÷ créditos;
--   pct_monto = monto desembolsado de esos créditos ÷ monto total;
--   pct_judicial_evitado = casos judiciales en la regla ÷ casos judiciales totales;
--   pct_saldo_mora90_evitado = saldo con mora >= 90 al corte en la regla ÷ total;
--   tasa_judicial_segmento = casos judiciales ÷ créditos dentro de la regla;
--   tasa_judicial_resto = casos judiciales ÷ créditos fuera de la regla;
--   monto_no_originado = Σ loan_amount de los créditos que la regla habría rechazado;
--   saldo_mora90_evitado = Σ saldo de capital con mora >= 90 al corte de esos créditos.
-- 'mora' = deuda en mora en otras entidades según buró, sin obligaciones de Kala.
-- Umbrales redondos fijados de antemano (no optimizados).
-- En la regla de score, un score sin dato (código < 150 o no numérico) cuenta como score bajo.
WITH madura AS (
  SELECT
    t.loan_amount,
    t.applicant_pension_fund IN ('Cremil', 'Casur')                           AS es_cremil_casur,
    t.applicant_age,
    SAFE_CAST(t.buro_risk_score AS INT64)                                     AS score,
    IF(t.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario'), 1, 0) AS judicial,
    (SELECT SUM(IF(b.pdp_daysPastDue >= 90, b.bal_principal, 0))
       FROM UNNEST(t.monthly_balances) AS b
       WHERE b.balance_type_v2 = 'LATEST_MONTH_END')                          AS saldo_mora90,
    COALESCE((SELECT SUM(o.total_delinquent_debt) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%'), 0)                      AS deuda_mora_buro
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t
  WHERE DATE(TIMESTAMP(t.origination_date)) <= DATE '2026-01-31'
),
reglas AS (
  SELECT 1 AS orden, 'Cremil/Casur menores de 60' AS regla, *,
    (es_cremil_casur AND applicant_age < 60) AS aplica FROM madura
  UNION ALL
  SELECT 2, 'Propuesta: Cremil/Casur + mora > $2 M', *,
    (es_cremil_casur AND deuda_mora_buro > 2000000) FROM madura
  UNION ALL
  SELECT 3, 'Mora > $15 M en otras entidades', *, (deuda_mora_buro > 15000000) FROM madura
  UNION ALL
  SELECT 4, 'Score de buró < 375 (referencia)', *, (COALESCE(score, 0) < 375) FROM madura
)
SELECT
  orden,
  regla,
  COUNTIF(aplica) / COUNT(*)                                                  AS pct_creditos,
  SUM(IF(aplica, loan_amount, 0)) / SUM(loan_amount)                          AS pct_monto,
  SUM(IF(aplica, judicial, 0)) / SUM(judicial)                                AS pct_judicial_evitado,
  SUM(IF(aplica, COALESCE(saldo_mora90, 0), 0)) / SUM(COALESCE(saldo_mora90, 0)) AS pct_saldo_mora90_evitado,
  SAFE_DIVIDE(SUM(IF(aplica, judicial, 0)), COUNTIF(aplica))                  AS tasa_judicial_segmento,
  SAFE_DIVIDE(SUM(judicial) - SUM(IF(aplica, judicial, 0)), COUNT(*) - COUNTIF(aplica)) AS tasa_judicial_resto,
  SUM(judicial) / COUNT(*)                                                    AS tasa_judicial_cohorte,
  SUM(IF(aplica, loan_amount, 0))                                             AS monto_no_originado,
  SUM(IF(aplica, COALESCE(saldo_mora90, 0), 0))                               AS saldo_mora90_evitado,
  COUNT(*)                                                                    AS creditos_cohorte
FROM reglas
GROUP BY orden, regla
ORDER BY orden;


-- name: Q17_gini_por_variable
-- Responde: ¿qué tan bien ordena cada dato de originación a los créditos que terminan mal?
-- Métrica: Gini = 2·AUC − 1 (AUC de Mann-Whitney, rangos promedio en empates), por variable y
--   evento. Cada variable se orienta en su dirección de riesgo: score bajo, edad baja, mesada alta,
--   más deuda total, más deuda en mora y más castigadas = más riesgo.
--   Malo = judicial (embargo/insolvente/descuento_voluntario) o mora90 (>= 90 días al corte).
-- Filtros: cohorte madura (desembolso <= 2026-01-31). Score >= 150; buró sin obligaciones de
--   Kala; variables de buró solo para créditos con obligaciones en buró.
WITH base AS (
  SELECT
    IF(t.reason_for_delinquency IN ('embargo', 'insolvente', 'descuento_voluntario'), 1, 0) AS judicial,
    (SELECT IF(MAX(b.pdp_daysPastDue) >= 90, 1, 0)
       FROM UNNEST(t.monthly_balances) AS b
       WHERE b.balance_type_v2 = 'LATEST_MONTH_END')                       AS mora90,
    -CAST(IF(SAFE_CAST(t.buro_risk_score AS INT64) >= 150,
             SAFE_CAST(t.buro_risk_score AS INT64), NULL) AS FLOAT64)     AS score_buro,
    -CAST(t.applicant_age AS FLOAT64)                                      AS edad,
    t.applicant_pension_income                                             AS mesada,
    (SELECT CAST(SUM(o.total_debt) AS FLOAT64) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                       AS deuda_total_buro,
    (SELECT CAST(SUM(o.total_delinquent_debt) AS FLOAT64) FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                       AS deuda_mora_buro,
    (SELECT IF(COUNT(*) = 0, NULL, CAST(COUNTIF(o.account_status = '06' OR o.is_charged_off) AS FLOAT64))
       FROM UNNEST(t.outstanding_loans) AS o
       WHERE UPPER(o.lender_name) NOT LIKE '%KALA%')                       AS castigadas_buro
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t
  WHERE DATE(TIMESTAMP(t.origination_date)) <= DATE '2026-01-31'
),
largo AS (
  SELECT evento, malo, variable, riesgo
  FROM (
    SELECT 'judicial' AS evento, judicial AS malo, * EXCEPT (judicial, mora90) FROM base
    UNION ALL
    SELECT 'mora90', mora90, * EXCEPT (judicial, mora90) FROM base
  )
  UNPIVOT (riesgo FOR variable IN (score_buro, edad, mesada, deuda_total_buro, deuda_mora_buro,
                                   castigadas_buro))
),
rangos AS (
  -- Rango promedio en empates = (primer rango + último rango) / 2, con el último rango
  -- obtenido del orden inverso: n + 1 − RANK descendente.
  SELECT evento, variable, malo,
         (RANK() OVER (PARTITION BY evento, variable ORDER BY riesgo)
          + COUNT(*) OVER (PARTITION BY evento, variable) + 1
          - RANK() OVER (PARTITION BY evento, variable ORDER BY riesgo DESC)) / 2 AS rango
  FROM largo
)
SELECT
  evento,
  variable,
  COUNTIF(malo = 1)                                                         AS malos,
  COUNTIF(malo = 0)                                                         AS buenos,
  2 * ((SUM(IF(malo = 1, rango, 0)) - COUNTIF(malo = 1) * (COUNTIF(malo = 1) + 1) / 2)
       / (COUNTIF(malo = 1) * COUNTIF(malo = 0))) - 1                       AS gini
FROM rangos
GROUP BY evento, variable
ORDER BY evento, gini DESC;


-- name: Q18_calidad_datos
-- Responde: ¿qué tan confiable es la información y qué reglas de limpieza se aplican?
-- Una fila por chequeo (en orden fijo) con su conteo; denominador = 29.048 créditos salvo que se indique.
SELECT orden, chequeo, valor FROM (
SELECT 1 AS orden, 'Créditos duplicados (loan_number)' AS chequeo,
       COUNT(*) - COUNT(DISTINCT loan_number) AS valor
FROM `kalaplatform-reporting.external_share.test_head_of_data`
UNION ALL
SELECT 2, 'Filas duplicadas en el panel (crédito × fecha de cierre)',
       COUNT(*) - COUNT(DISTINCT FORMAT('%s|%t', t.loan_number, b.bal_date))
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t, UNNEST(t.monthly_balances) AS b
WHERE b.balance_type_v2 IN ('MONTH_END', 'LATEST_MONTH_END')
UNION ALL
SELECT 3, 'Créditos con cuota > 50% de la mesada (tope Ley 1527)',
       COUNTIF(loan_instalment > 0.5 * applicant_pension_income)
FROM `kalaplatform-reporting.external_share.test_head_of_data`
UNION ALL
SELECT 4, 'Scores de buró con código no calificable (< 150)',
       COUNTIF(SAFE_CAST(buro_risk_score AS INT64) < 150 OR SAFE_CAST(buro_risk_score AS INT64) IS NULL)
FROM `kalaplatform-reporting.external_share.test_head_of_data`
UNION ALL
SELECT 5, 'Obligaciones de la propia Kala en el buró (se excluyen al medir deuda)',
       COUNT(*)
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t, UNNEST(t.outstanding_loans) AS o
WHERE UPPER(o.lender_name) LIKE '%KALA%'
UNION ALL
SELECT 6, 'Créditos "incorporado" con mora >= 30 días al corte',
       COUNTIF(t.reason_for_delinquency = 'incorporado' AND b.pdp_daysPastDue >= 30)
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t, UNNEST(t.monthly_balances) AS b
WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
UNION ALL
SELECT 7, 'Créditos "fallecido" con saldo de capital en cero al corte',
       COUNTIF(t.reason_for_delinquency = 'fallecido' AND b.bal_principal = 0)
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t, UNNEST(t.monthly_balances) AS b
WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
UNION ALL
SELECT 8, 'Cortes con eficiencia de recaudo nula (campo derivado)',
       COUNTIF(b.pdp_totalCollectionEfficiency IS NULL)
FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t, UNNEST(t.monthly_balances) AS b
WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
UNION ALL
SELECT 9, 'Créditos con carga de buró (monthlyInstallment) > 2 veces la mesada',
       COUNTIF(monthlyInstallment > 2 * applicant_pension_income)
FROM `kalaplatform-reporting.external_share.test_head_of_data`
)
ORDER BY orden;


-- name: Q19_cartera_por_departamento
-- Responde: ¿dónde está la cartera y dónde está la mora?
-- Métricas por departamento al corte 2026-07-31: creditos; saldo_capital; par90 (como en Q01).
-- Ciudad → departamento: cruce exacto del texto original de applicant_city contra el mapeo
--   construido con DIVIPOLA (DANE, datos.gov.co recurso gdxc-w37w): nombre normalizado sin
--   tildes, alias de formas frecuentes (CALI → SANTIAGO DE CALI, etc.) y, si el nombre se repite
--   en varios departamentos, la capital departamental. Nombres ambiguos sin capital y sin cruce
--   quedan como 'Sin asignar'. Cobertura: 508 de 551 ciudades distintas.
WITH mapa_ciudades AS (
  SELECT * FROM UNNEST([
    STRUCT('ABEJORRAL' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('ACACIAS' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('ACEVEDO' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('ACHI' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('AGRADO' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('AGUA DE DIOS' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('AGUACHICA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('AGUADA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('AGUADAS' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('AGUAZUL' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('AGUSTIN CODAZZI' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('AIPE' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('ALCALA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('ALGARROBO' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('ALGECIRAS' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('ALTOS DEL ROSARIO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('ALVARADO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('AMAGA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('AMALFI' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('AMBALEMA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('ANAPOIMA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('ANCUYA' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('ANDALUCIA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('ANDES' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('ANSERMA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('APARTADO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('APIA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('APULO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('AQUITANIA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('ARACATACA' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('ARANZAZU' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('ARAUCA' AS ciudad_original, '81' AS cod_dpto, 'ARAUCA' AS departamento),
    STRUCT('ARAUQUITA' AS ciudad_original, '81' AS cod_dpto, 'ARAUCA' AS departamento),
    STRUCT('ARBELAEZ' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('ARBOLETES' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('ARIGUANI' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('ARJONA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('ARMENIA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('ARMERO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('ASTREA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('ATRATO' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('AYAPEL' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('BARANOA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('BARICHARA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('BARRANCA DE UPIA' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('BARRANCABERMEJA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('BARRANCAS' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('BARRANCO DE LOBA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('BARRANQUILLA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('BECERRIL' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('BELALCAZAR' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('BELEN DE UMBRIA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('BELLO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('BELTRAN' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('BOAVITA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('BOCHALEMA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('BOGOTA' AS ciudad_original, '11' AS cod_dpto, 'BOGOTÁ, D.C.' AS departamento),
    STRUCT('BOJACA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('BOSCONIA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('BUCARAMANGA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('BUENAVENTURA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('BUESACO' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('BUGALAGRANDE' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('CACERES' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CAICEDO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CAICEDONIA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('CAIMITO' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('CAJICA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CALARCA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('CALI' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('CALIMA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('CALOTO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('CAMPO DE LA CRUZ' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('CAMPOALEGRE' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('CAPITANEJO' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CAQUEZA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CAREPA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CARMEN DE APICALA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('CARTAGENA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('CARTAGENA DEL CHAIRA' AS ciudad_original, '18' AS cod_dpto, 'CAQUETÁ' AS departamento),
    STRUCT('CARTAGO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('CASTILLA LA NUEVA' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('CAUCASIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CERETE' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('CHAPARRAL' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('CHARALA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CHARTA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CHIA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CHIGORODO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CHIMICHAGUA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('CHINACOTA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('CHINCHINA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('CHINU' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('CHIPAQUE' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CHIQUINQUIRA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('CHIRIGUANA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('CHISCAS' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('CHOACHI' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CHOCONTA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('CIENAGA' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('CIENAGA DE ORO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('CIMITARRA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CIRCASIA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('CISNEROS' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('COELLO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('COGUA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('COLOMBIA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('CONFINES' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CONTRATACION' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CONVENCION' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('COPACABANA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('CORINTO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('COROZAL' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('COTA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('COTORRA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('COVEÑAS' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('COYAIMA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('CUBARRAL' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('CUCUTA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('CUCUTILLA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('CUMARAL' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('CUMBAL' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('CURILLO' AS ciudad_original, '18' AS cod_dpto, 'CAQUETÁ' AS departamento),
    STRUCT('CURITI' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('CURUMANI' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('DABEIBA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('DAGUA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('DIBULLA' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('DISTRACCION' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('DOLORES' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('DON MATIAS' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('DOSQUEBRADAS' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('DUITAMA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('EL AGUILA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('EL BAGRE' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('EL BANCO' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('EL CARMEN' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('EL CARMEN DE BOLIVAR' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('EL CARMEN DE VIBORAL' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('EL CASTILLO' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('EL CERRITO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('EL COLEGIO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('EL COPEY' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('EL DONCELLO' AS ciudad_original, '18' AS cod_dpto, 'CAQUETÁ' AS departamento),
    STRUCT('EL DOVIO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('EL GUACAMAYO' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('EL GUAMO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('EL PASO' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('EL RETEN' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('EL RETORNO' AS ciudad_original, '95' AS cod_dpto, 'GUAVIARE' AS departamento),
    STRUCT('EL ROSAL' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('EL ROSARIO' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('EL ZULIA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('ENTRERRIOS' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('ENVIGADO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('ESPINAL' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('FACATATIVA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('FILANDIA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('FIRAVITOBA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('FLANDES' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('FLORENCIA' AS ciudad_original, '18' AS cod_dpto, 'CAQUETÁ' AS departamento),
    STRUCT('FLORESTA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('FLORIAN' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('FLORIDA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('FLORIDABLANCA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('FOMEQUE' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('FONSECA' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('FREDONIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('FRESNO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('FRONTINO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('FUENTE DE ORO' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('FUNDACION' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('FUNZA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('FUSAGASUGA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GACHANCIPA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GACHETA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GALAPA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('GALERAS' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('GAMARRA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('GARAGOA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('GARZON' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('GENOVA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('GIGANTE' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('GINEBRA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('GIRARDOT' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GIRARDOTA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('GIRON' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('GUACARI' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('GUACHENE' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('GUACHUCAL' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('GUADALAJARA DE BUGA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('GUADUAS' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GUAMO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('GUAPI' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('GUAPOTA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('GUARNE' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('GUASCA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('GUATAPE' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('GUATEQUE' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('GUTIERREZ' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('HATO COROZAL' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('HATONUEVO' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('HELICONIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('HERVEO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('HISPANIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('HONDA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('IBAGUE' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('ICONONZO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('INIRIDA' AS ciudad_original, '94' AS cod_dpto, 'GUAINÍA' AS departamento),
    STRUCT('IPIALES' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('IQUIRA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('ISTMINA' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('ITAGUI' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('JAMUNDI' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('JUAN DE ACOSTA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('LA APARTADA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('LA ARGENTINA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('LA CALERA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('LA CEJA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('LA CELIA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('LA CRUZ' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('LA CUMBRE' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('LA DORADA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('LA ESTRELLA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('LA GLORIA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('LA JAGUA DE IBIRICO' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('LA MESA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('LA PALMA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('LA PINTADA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('LA PLATA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('LA TEBAIDA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('LA VIRGINIA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('LANDAZURI' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('LEBRIJA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('LEGUIZAMO' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('LEIVA' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('LERIDA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('LETICIA' AS ciudad_original, '91' AS cod_dpto, 'AMAZONAS' AS departamento),
    STRUCT('LIBANO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('LIBORINA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('LORICA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('LOS PALMITOS' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('LOS PATIOS' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('LURUACO' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('MACEO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('MADRID' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('MAGANGUE' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('MAHATES' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('MAICAO' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('MAJAGUAL' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('MALAGA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('MALAMBO' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('MANATI' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('MANAURE' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('MANI' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('MANIZALES' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('MARIA LA BAJA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('MARINILLA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('MARIQUITA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('MARQUETALIA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('MARSELLA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('MEDELLIN' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('MEDINA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('MELGAR' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('MIRANDA' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('MISTRATO' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('MITU' AS ciudad_original, '97' AS cod_dpto, 'VAUPÉS' AS departamento),
    STRUCT('MOCOA' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('MOGOTES' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('MOLAGAVITA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('MOMIL' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('MOMPOS' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('MONIQUIRA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('MONTELIBANO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('MONTENEGRO' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('MONTERIA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('MONTERREY' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('MORROA' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('MOÑITOS' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('NATAGAIMA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('NECHI' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('NECOCLI' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('NEIRA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('NEIVA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('NEMOCON' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('NILO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('NOBSA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('NOVITA' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('NUNCHIA' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('OCAÑA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('OIBA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('ORITO' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('OROCUE' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('ORTEGA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('OTANCHE' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('OVEJAS' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('PACHO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('PAILITAS' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('PAIPA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('PALERMO' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('PALMAR DE VARELA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('PALMIRA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('PALMITO' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('PALOCABILDO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('PAMPLONA' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('PARATEBUENO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('PASTO' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('PAZ DE ARIPORO' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('PELAYA' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('PENSILVANIA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('PEREIRA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('PIAMONTE' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('PIEDECUESTA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('PIEDRAS' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('PIENDAMO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('PIJAO' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('PIOJO' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('PITAL' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('PITALITO' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('PIVIJAY' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('PLANETA RICA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('PLATO' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('POLICARPA' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('POLONUEVO' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('PONEDERA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('POPAYAN' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('PORE' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('PRADERA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('PRADO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('PUEBLO NUEVO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('PUEBLORRICO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('PUEBLOVIEJO' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('PUENTE NACIONAL' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('PUERRES' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('PUERTO ASIS' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('PUERTO BERRIO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('PUERTO BOYACA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('PUERTO CARREÑO' AS ciudad_original, '99' AS cod_dpto, 'VICHADA' AS departamento),
    STRUCT('PUERTO ESCONDIDO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('PUERTO GAITAN' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('PUERTO GUZMAN' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('PUERTO LIBERTADOR' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('PUERTO LOPEZ' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('PUERTO SALGAR' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('PUERTO TEJADA' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('PUERTO WILCHES' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('PUPIALES' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('PURIFICACION' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('PURISIMA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('QUETAME' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('QUIBDO' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('QUIMBAYA' AS ciudad_original, '63' AS cod_dpto, 'QUINDÍO' AS departamento),
    STRUCT('QUINCHIA' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('RAMIRIQUI' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('REGIDOR' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('REMOLINO' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('REPELON' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('RETIRO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('RIO DE ORO' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('RIO VIEJO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('RIOFRIO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('RIOHACHA' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('RISARALDA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('RIVERA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('ROLDANILLO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('ROSAS' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('ROVIRA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('SABANA DE TORRES' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SABANAGRANDE' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('SABANETA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SABOYA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('SAHAGUN' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('SALAZAR' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('SALDAÑA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('SAMACA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('SAMANA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('SAMANIEGO' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('SAMPUES' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN ALBERTO' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('SAN ANDRES' AS ciudad_original, '88' AS cod_dpto, 'ARCHIPIÉLAGO DE SAN ANDRÉS, PROVIDENCIA Y SANTA CATALINA' AS departamento),
    STRUCT('SAN ANDRES DE TUMACO' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('SAN ANDRES SOTAVENTO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('SAN ANTERO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('SAN ANTONIO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('SAN BENITO ABAD' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN BERNARDO DEL VIENTO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('SAN DIEGO' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('SAN ESTANISLAO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SAN GIL' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SAN JACINTO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SAN JACINTO DEL CAUCA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SAN JERONIMO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SAN JOSE DEL GUAVIARE' AS ciudad_original, '95' AS cod_dpto, 'GUAVIARE' AS departamento),
    STRUCT('SAN JUAN DE BETULIA' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN JUAN DE URABA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SAN JUAN DEL CESAR' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('SAN JUAN NEPOMUCENO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SAN LUIS DE SINCE' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN MARCOS' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN ONOFRE' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SAN PEDRO DE URABA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SAN PELAYO' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('SAN VICENTE DE CHUCURI' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SAN VICENTE DEL CAGUAN' AS ciudad_original, '18' AS cod_dpto, 'CAQUETÁ' AS departamento),
    STRUCT('SAN ZENON' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('SANDONA' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('SANTA ANA' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('SANTA CATALINA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SANTA LUCIA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('SANTA MARTA' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('SANTA ROSA DE CABAL' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('SANTA ROSA DE VITERBO' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('SANTAFE DE ANTIOQUIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SANTANDER DE QUILICHAO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('SANTIAGO DE TOLU' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SANTO TOMAS' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('SANTUARIO' AS ciudad_original, '66' AS cod_dpto, 'RISARALDA' AS departamento),
    STRUCT('SARAVENA' AS ciudad_original, '81' AS cod_dpto, 'ARAUCA' AS departamento),
    STRUCT('SASAIMA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SEGOVIA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SEVILLA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('SIBATE' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SIBUNDOY' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('SILVANIA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SIMIJACA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SIMITI' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SINCELEJO' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('SOACHA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SOCHA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('SOCORRO' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SOGAMOSO' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('SOLEDAD' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('SOPETRAN' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('SOPLAVIENTO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('SOPO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SUAITA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SUAN' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('SUESCA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('SUPIA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('SURATA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('SUTAMARCHAN' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('TABIO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('TADO' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('TALAIGUA NUEVO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('TAMALAMEQUE' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('TAME' AS ciudad_original, '81' AS cod_dpto, 'ARAUCA' AS departamento),
    STRUCT('TARAZA' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('TARQUI' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('TAURAMENA' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('TELLO' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('TENA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('TENERIFE' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento),
    STRUCT('TENJO' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('TERUEL' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('TIBASOSA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('TIBU' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('TIERRALTA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('TIMBIO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('TIMBIQUI' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('TOCAIMA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('TOCANCIPA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('TOLU VIEJO' AS ciudad_original, '70' AS cod_dpto, 'SUCRE' AS departamento),
    STRUCT('TORIBIO' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('TORO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('TRINIDAD' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('TRUJILLO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('TUBARA' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('TULUA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('TUNJA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('TUQUERRES' AS ciudad_original, '52' AS cod_dpto, 'NARIÑO' AS departamento),
    STRUCT('TURBACO' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('TURBANA' AS ciudad_original, '13' AS cod_dpto, 'BOLÍVAR' AS departamento),
    STRUCT('TURBO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('TURMEQUE' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('ULLOA' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('UNGUIA' AS ciudad_original, '27' AS cod_dpto, 'CHOCÓ' AS departamento),
    STRUCT('URIBIA' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('URRAO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('URUMITA' AS ciudad_original, '44' AS cod_dpto, 'LA GUAJIRA' AS departamento),
    STRUCT('USIACURI' AS ciudad_original, '08' AS cod_dpto, 'ATLÁNTICO' AS departamento),
    STRUCT('VALENCIA' AS ciudad_original, '23' AS cod_dpto, 'CÓRDOBA' AS departamento),
    STRUCT('VALLE DEL GUAMUEZ' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('VALLEDUPAR' AS ciudad_original, '20' AS cod_dpto, 'CESAR' AS departamento),
    STRUCT('VELEZ' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('VENADILLO' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('VICTORIA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('VIJES' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('VILLA DE LEYVA' AS ciudad_original, '15' AS cod_dpto, 'BOYACÁ' AS departamento),
    STRUCT('VILLA DE SAN DIEGO DE UBATE' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('VILLA DEL ROSARIO' AS ciudad_original, '54' AS cod_dpto, 'NORTE DE SANTANDER' AS departamento),
    STRUCT('VILLA RICA' AS ciudad_original, '19' AS cod_dpto, 'CAUCA' AS departamento),
    STRUCT('VILLAGARZON' AS ciudad_original, '86' AS cod_dpto, 'PUTUMAYO' AS departamento),
    STRUCT('VILLAMARIA' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('VILLARRICA' AS ciudad_original, '73' AS cod_dpto, 'TOLIMA' AS departamento),
    STRUCT('VILLAVICENCIO' AS ciudad_original, '50' AS cod_dpto, 'META' AS departamento),
    STRUCT('VILLAVIEJA' AS ciudad_original, '41' AS cod_dpto, 'HUILA' AS departamento),
    STRUCT('VILLETA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('VITERBO' AS ciudad_original, '17' AS cod_dpto, 'CALDAS' AS departamento),
    STRUCT('YARUMAL' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('YONDO' AS ciudad_original, '05' AS cod_dpto, 'ANTIOQUIA' AS departamento),
    STRUCT('YOPAL' AS ciudad_original, '85' AS cod_dpto, 'CASANARE' AS departamento),
    STRUCT('YOTOCO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('YUMBO' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('ZAPATOCA' AS ciudad_original, '68' AS cod_dpto, 'SANTANDER' AS departamento),
    STRUCT('ZARZAL' AS ciudad_original, '76' AS cod_dpto, 'VALLE DEL CAUCA' AS departamento),
    STRUCT('ZIPACON' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('ZIPAQUIRA' AS ciudad_original, '25' AS cod_dpto, 'CUNDINAMARCA' AS departamento),
    STRUCT('ZONA BANANERA' AS ciudad_original, '47' AS cod_dpto, 'MAGDALENA' AS departamento)
  ])
),
corte AS (
  SELECT t.applicant_city, b.bal_principal, b.pdp_daysPastDue
  FROM `kalaplatform-reporting.external_share.test_head_of_data` AS t,
       UNNEST(t.monthly_balances) AS b
  WHERE b.balance_type_v2 = 'LATEST_MONTH_END'
)
SELECT
  COALESCE(m.cod_dpto, '--')                                                     AS cod_dpto,
  COALESCE(m.departamento, 'Sin asignar')                                        AS departamento,
  COUNT(*)                                                                       AS creditos,
  SUM(c.bal_principal)                                                           AS saldo_capital,
  SAFE_DIVIDE(SUM(IF(c.pdp_daysPastDue >= 90, c.bal_principal, 0)), SUM(c.bal_principal)) AS par90
FROM corte AS c
LEFT JOIN mapa_ciudades AS m ON c.applicant_city = m.ciudad_original
GROUP BY cod_dpto, departamento
ORDER BY saldo_capital DESC;
