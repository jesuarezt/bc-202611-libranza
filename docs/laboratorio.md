# Laboratorio: análisis que respaldan el deck (y lo que no va en él)

Este documento resume los análisis exploratorios hechos sobre el extracto local (DuckDB). Las
cifras **del deck** salen siempre de `sql/kala_queries.sql`; las de aquí sirven para decidir qué
contar, contrastar y preparar la sustentación.

| Dónde verlo | Qué contiene |
|---|---|
| [notebooks/01_perfilado_calidad.ipynb](../notebooks/01_perfilado_calidad.ipynb) | Grano, tipos de corte, productos, estados, reglas de calidad, escalas, eficiencia de recaudo |
| [notebooks/04_riesgo_originacion.ipynb](../notebooks/04_riesgo_originacion.ipynb) | IV y Gini por variable, tasas por quintil, control dentro de Colpensiones, modelo logístico |
| `data/raw/test_head_of_data.parquet` (fuera de git) | Extracto completo; se regenera con `python -m bc_libranza.extract` |

Ambos notebooks están ejecutados (con resultados guardados) y solo muestran agregados.

## 1. Perfilado y calidad (notebook 01)

- 29.048 créditos únicos; 2 productos: LPN (26.411) y CCN = compra de cartera (2.637).
- `LATEST_MONTH_END` = 31-jul-2026 para todos los créditos que lo tienen (202 sin él: originados en agosto).
- Panel con 2 filas duplicadas exactas (1 crédito) → `SELECT DISTINCT` en series.
- Ningún crédito supera el tope legal del 50% de la mesada; 212 scores con códigos 0–4 (no calificable).
- `monthlyInstallment` no es usable: mediana igual a la de la mesada y p99 de $175 M.
- `pdp_totalCollectionEfficiency`: correlación 0,999 con la razón calculada, pero 3.096 nulos y máximo de 28,9 → se calcula la razón propia.
- La eficiencia agregada da ~100% porque los prepagos compensan faltantes: la brecha se mide por crédito (`max(esperado − pagado, 0)`).

## 2. Poder predictivo univariado (notebook 04, cohorte madura: 16.018 créditos)

| Variable | IV judicial | Gini judicial | Lectura |
|---|---|---|---|
| Mesada | 0,59 | 0,37 | Mesada alta = más riesgo (es Cremil/Casur, pero se mantiene dentro de Colpensiones) |
| Pagaduría | 0,56 | — | Cremil y Casur |
| Deuda total en buró | 0,52 | 0,36 | Quintil alto 8,8% vs 1,9% |
| Edad | 0,44 | 0,37 | Menores de 56: 9,2% vs 1,5% en 83+ |
| Deuda en mora en buró | 0,40 | 0,31 | Quintil alto 8,2% vs 2,3% |
| Score de buró | 0,26 | 0,24 | Ordena, pero menos que variables simples |
| Cuota / mesada | 0,19 | 0,07 | Casi no discrimina: la capacidad legal no es el problema |
| Plazo, nº de libranzas, producto | < 0,1 | < 0,06 | Débiles |

Control de confusión: dentro de Colpensiones se mantiene la dirección (mesada alta 4,2% vs 1,0%;
deuda en mora alta 4,6% vs 1,3%), así que no es solo efecto de la pagaduría.

## 3. Modelo logístico (NO va al deck)

- Train/test 70/30 estratificado, semilla 42, estandarización con estadísticos del train.
- **Gini en test: 0,527 (KS 0,40)** frente a **0,260** del score de buró en el mismo test.
- **Sin género: Gini 0,517** → el género casi no aporta; un score propio puede prescindir de variables sensibles.
- Coeficientes más fuertes: mesada (+), género masculino (+), Casur (+), Fiduprevisora (+), edad (−), score (−).

Por qué no está en el deck: el caso exige que cada cifra se reproduzca con una consulta SQL; un
modelo entrenado en Python no cumple esa condición. En el deck aparece su traducción reproducible:
reglas (Q14) y Gini por variable (Q16). En la sustentación se puede mencionar como evidencia de la
Propuesta 3.

## 4. Hallazgos que cambiaron la historia

- Se descartó H1 (pérdida operativa): las causas operativas son el 1% del saldo; las judiciales, el 89% de la mora 90+.
- Se descartó H3 (el crecimiento deterioró la calidad): la cosecha más grande (2026T1) es la mejor; la calidad sigue a la mezcla de pagadurías.
- Se confirmó H10 (el score de buró discrimina poco) y apareció un perfil claro: pensionados jóvenes de la fuerza pública con deuda en mora en buró.

## 5. Para profundizar después de la entrega

- Validar la regla B fuera de muestra (por ejemplo, entrenar con cosechas 2025 y probar en 2026T1).
- Modelo con monotonía (scorecard WoE) y validación temporal; curva de aprobación vs mora.
- Supervivencia por segmento con covariables (Cox) para separar efecto de pagaduría y edad.
- Cruzar con datos que hoy no están: tasa, rechazados, recuperaciones y fecha de la novedad.
