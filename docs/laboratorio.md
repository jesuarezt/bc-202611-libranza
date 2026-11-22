# Laboratorio: análisis que respaldan el deck (y lo que no va en él)

Este documento resume los análisis exploratorios hechos sobre el extracto local (DuckDB). Las
cifras **del deck** salen siempre de `sql/kala_queries.sql`; las de aquí sirven para decidir qué
contar, contrastar y preparar la sustentación.

| Dónde verlo | Qué contiene |
|---|---|
| [notebooks/01_perfilado_calidad.ipynb](../notebooks/01_perfilado_calidad.ipynb) | Grano, tipos de corte, productos, estados, reglas de calidad, escalas, eficiencia de recaudo |
| [notebooks/04_riesgo_originacion.ipynb](../notebooks/04_riesgo_originacion.ipynb) | IV y Gini por variable, tasas por quintil, control dentro de Colpensiones, modelo logístico |
| [notebooks/07_modelos_explicativos.ipynb](../notebooks/07_modelos_explicativos.ipynb) | Odds ratios ajustados, Cremil/Casur crudo vs ajustado, random forest y gradient boosting con validación temporal, importancia, dependencia parcial, curva de rechazo |
| [notebooks/08_validacion_supuestos.ipynb](../notebooks/08_validacion_supuestos.ipynb) | Supuestos de la logística (independencia, linealidad del logit, VIF, EPV, influyentes, Hosmer-Lemeshow) y del random forest (sobreajuste, estabilidad, correlación, calibración, deriva) |
| [notebooks/09_pca_mca.ipynb](../notebooks/09_pca_mca.ipynb) | Correlaciones, PCA sobre variables numéricas y MCA sobre categóricas (gráficos en `reports/figures/lab/`) |
| `src/bc_libranza/features.py` | Variables de originación y matriz del modelo (una sola definición para los notebooks 04, 07 y 08) |
| `src/bc_libranza/multivariate.py` | MCA con variables suplementarias |
| `data/raw/test_head_of_data.parquet` (fuera de git) | Extracto completo; se regenera con `python -m bc_libranza.extract` |

Todos los notebooks están ejecutados (con resultados guardados) y solo muestran agregados.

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

## 3. Modelo logístico de referencia (notebook 04, NO va al deck)

- Train/test 70/30 estratificado, semilla 42, estandarización con estadísticos del train.
- **Gini en test: 0,527 (KS 0,40)** frente a **0,260** del score de buró en el mismo test.
- **Sin género: Gini 0,517** → el género casi no aporta; un score propio puede prescindir de variables sensibles.
- Coeficientes más fuertes: mesada (+), género masculino (+), Casur (+), Fiduprevisora (+), edad (−), score (−).

Por qué no está en el deck: el caso exige que cada cifra se reproduzca con una consulta SQL; un
modelo entrenado en Python no cumple esa condición. En el deck aparece su traducción reproducible:
reglas (Q15) y Gini por variable (Q16). En la sustentación se puede mencionar como evidencia de la
Propuesta 3.

## 4. Modelos explicativos y predictivos (notebook 07)

Datos observacionales: los modelos muestran asociaciones **ajustadas**, no causalidad. La prueba
causal de una política es un piloto controlado (por ejemplo, aplicar la regla B a la mitad de las
solicitudes del segmento durante 3 meses y comparar la mora 30+ al mes 6).

**A · Qué explica el riesgo judicial controlando por todo lo demás** (logística, odds ratios, IC 95%):

| Variable | OR | Lectura de negocio |
|---|---|---|
| Mesada (por cada ×2,7) | 1,99 (1,70–2,34) | Mesadas altas = más exposición judicial (más que embargar, más obligaciones familiares) |
| Cremil o Casur | 1,79 (1,44–2,24) | Riesgo propio de la pagaduría que no explica el perfil |
| Deuda en mora en buró > $2 M | 1,25 (1,01–1,56) | Mora previa anticipa embargos e insolvencia |
| Plazo (por año) | 1,17 (1,09–1,26) | **Plazos largos aumentan el riesgo**: palanca de condiciones, no solo de rechazo |
| Cuota / mesada (por 10 pp) | 1,12 (1,05–1,21) | Efecto real pero moderado |
| Deuda total en buró (log) | 1,09 (1,02–1,16) | Efecto de umbral (ver C) |
| Score de buró (por 100 pts) | 0,91 (0,85–0,98) | Ayuda poco una vez controlado lo demás |
| Edad (por década) | 0,82 (0,76–0,89) | Cada década más de edad reduce la chance ~18% |
| Compra de cartera (CCN), castigadas | ~1,0 (no significativos) | No aportan una vez controlado lo demás |

**B · ¿Cremil y Casur por sí mismos o por su perfil?**

| Modelo | OR Cremil/Casur |
|---|---|
| Solo Cremil/Casur | 4,12 |
| + edad | 2,52 |
| + mesada | 1,76 |
| Modelo completo | 1,79 |

Más de la mitad del exceso de riesgo se explica por el perfil (pensionados jóvenes y con mesada
alta), pero queda un riesgo propio de la pagaduría (×1,8). **Implicación:** la política debe
combinar perfil y pagaduría; una regla solo por pagaduría castiga a los de buen perfil, y una solo
por perfil deja sin cubrir el riesgo específico de Cremil/Casur. El género tiene un OR de 1,45 aun
controlado, pero **no se usa** en ninguna política (sensibilidad solo de diagnóstico).

**C · ¿Un modelo no lineal ordena mejor?** Validación temporal: entrenado con cosechas hasta
sep-2025 (8.648 créditos, 497 casos), probado en oct-2025 a ene-2026 (7.370, 161 casos), sin género.

| Modelo | Gini prueba | KS prueba |
|---|---|---|
| Regresión logística | 0,524 | 0,41 |
| Random forest | 0,529 | 0,44 |
| Gradient boosting | 0,511 | 0,43 |
| Score de buró | 0,208 | 0,20 |

Los modelos de árboles **no superan de forma material** a la logística: un scorecard logístico,
explicable y auditable, es suficiente. Lo que el random forest más usa (importancia por
permutación): mesada, edad, deuda total en buró y Cremil/Casur. La dependencia parcial muestra un
**efecto de umbral** en la deuda total: el riesgo es plano hasta ~$40 M y salta a 6–8% por encima
de ~$90 M (la logística lo aproxima con un efecto suave).

**D · Valor para la decisión, con el mismo volumen rechazado** (cosechas de prueba):

| Rechazar el más riesgoso | Logística | Random forest | Score de buró | Regla B |
|---|---|---|---|---|
| 9% (= volumen de la regla B) | 35% de los casos | 37% | 12% | 34% |
| 20% | 58% | 59% | 32% | — |

A igual volumen, un score propio evita **tres veces más casos judiciales** que el score de buró. La
regla B, siendo una sola condición, captura casi lo mismo que el modelo en su punto: es el primer
paso correcto y el modelo es la evolución natural (Propuesta 3).

## 5. Validación de supuestos (notebook 08)

**Por qué no se prueban normalidad ni homocedasticidad:** son supuestos de la regresión lineal
(OLS). En la logística la respuesta es 0/1, los residuos no son normales y la varianza es p(1−p)
por construcción. Lo que se valida es lo que sí puede invalidar sus conclusiones:

| Supuesto (logística) | Resultado | Veredicto |
|---|---|---|
| Independencia | 34% de los créditos comparten perfil con otro (posible mismo pensionado). Con errores agrupados por perfil, nada cambia; agrupando por **mes de desembolso**, deuda total y mora en buró dejan de ser significativas al 5% | Efectos centrales robustos; los de buró, **menos sólidos** |
| Linealidad del logit (Box-Tidwell) | Lineales: edad, plazo, score. **No lineales: mesada** (p < 0,001) y cuota/mesada (p = 0,04) | Usar mesada por tramos o spline (coincide con el salto en $2 M de los tramos de mesada) |
| Multicolinealidad | VIF máximo 1,9 | Sin problema |
| Eventos por variable | 658 / 11 = 60 (mínimo 10) | Suficiente |
| Observaciones influyentes | 4,2% con Cook > 4/n. Sin el 1% más influyente, la **dirección** de edad, Cremil/Casur, mesada, plazo y score se mantiene, pero las **magnitudes** cambian (p. ej. mesada 2,0 → 1,4; plazo 1,2 → 1,7) | Leer los odds ratios como orden de magnitud, no como cifra exacta |
| Calibración (Hosmer-Lemeshow) | χ² = 13,0; p = 0,11 | Bien calibrado |

| Chequeo (random forest) | Resultado | Veredicto |
|---|---|---|
| Sobreajuste | Gini 0,74 en entrenamiento, 0,47 OOB, 0,53 en cosechas nuevas | Memoriza, pero generaliza: OOB ≈ prueba |
| Estabilidad entre semillas | Desviación del Gini de prueba 0,002 | Estable |
| Estabilidad de la importancia | Mismas 4 variables principales en todas las semillas | Estable |
| Variables correlacionadas | Mora en buró vs castigadas 0,67; mesada vs deuda total 0,66 | La mora en buró aparece con importancia ~0 porque otras la sustituyen: la importancia no es causalidad |
| Calibración | Probabilidades infladas por el balanceo de clases | Sirve para ordenar, no como probabilidad |
| Deriva temporal | Gini 0,54 (2025T4) → 0,50 (2026T1) | Deriva leve: monitorear por cosecha |

**Conclusión:** los supuestos se cumplen razonablemente; los efectos de perfil (edad, mesada,
pagaduría, plazo) son robustos y los de buró son direccionalmente correctos pero menos precisos.
Para un score productivo: mesada por tramos, regularización y monitoreo por cosecha.

## 6. Exploración multivariada (notebook 09)

- **Correlaciones:** el buró forma un bloque (mora, castigadas y score bajo entre −0,64 y 0,76); monto y
  cuota/mesada correlacionan 0,79; la edad se opone al endeudamiento (−0,3 a −0,4).
- **PCA:** 5 componentes explican el 78% de la varianza. **PC1 (29%) es "presión de deuda"**: más
  obligaciones, mora y castigos, score bajo y menor edad. El caso judicial pasa de **0,9% en el decil
  más bajo de PC1 a 10,6% en el más alto**: el riesgo vive casi entero en ese eje. PC2 (19%) es el
  tamaño del crédito (monto y cuota) y discrimina mucho menos (2,5% → 6,2%).
- **MCA:** la dimensión 1 opone dos perfiles de cartera: Colpensiones, mayores de 75, mesada < $1,5 M y
  poca deuda frente a Cremil/Casur, menores de 56, mesada alta y deuda alta. El **caso judicial**
  (suplementario) cae del lado del segundo perfil, junto a mesada $3–4 M, deuda en buró $60–110 M
  y mora en buró > $15 M. El género masculino se ubica del mismo lado, pero más cerca del centro que
  el desenlace.
- **Implicación:** el riesgo no está disperso en muchas variables; está en un perfil coherente y
  fácil de describir (joven, mesada alta, muy endeudado y con mora previa). Una regla o un score
  simple lo capturan, que es lo que muestran la regla B y el scorecard logístico.

## 7. Hallazgos que cambiaron la historia

- Se descartó H1 (pérdida operativa): las causas operativas son el 1% del saldo; las judiciales, el 89% de la mora 90+.
- Se descartó H3 (el crecimiento deterioró la calidad): la cosecha más grande (2026T1) es la mejor; la calidad sigue a la mezcla de pagadurías.
- Se confirmó H10 (el score de buró discrimina poco) y apareció un perfil claro: pensionados jóvenes de la fuerza pública con deuda en mora en buró.

## 8. Para profundizar después de la entrega

- Validar la regla B fuera de muestra (por ejemplo, entrenar con cosechas 2025 y probar en 2026T1).
- Modelo con monotonía (scorecard WoE) y validación temporal; curva de aprobación vs mora.
- Supervivencia por segmento con covariables (Cox) para separar efecto de pagaduría y edad.
- Cruzar con datos que hoy no están: tasa, rechazados, recuperaciones y fecha de la novedad.
