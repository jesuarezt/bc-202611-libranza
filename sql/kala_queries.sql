-- =============================================================================
-- Caso Head of Data — Kala Tech
-- Consultas que sustentan cada cifra de la presentación.
-- Tabla: kalaplatform-reporting.external_share.test_head_of_data
-- Cada bloque: qué responde, numerador, denominador, filtros y corte temporal.
-- =============================================================================

-- name: Q00_verificacion_acceso
-- Responde: ¿el usuario puede leer la tabla? (se corre ANTES de arrancar el reloj)
-- Métrica: número de créditos (filas) y rango de fechas de desembolso.
SELECT
  COUNT(*)                                        AS creditos,
  COUNT(DISTINCT loan_number)                     AS creditos_unicos,
  MIN(DATE(TIMESTAMP(origination_date)))          AS primer_desembolso,
  MAX(DATE(TIMESTAMP(origination_date)))          AS ultimo_desembolso
FROM `kalaplatform-reporting.external_share.test_head_of_data`;
