# Plan de trabajo — Caso Head of Data Kala

**Encargo:** presentar al Comité Directivo el estado de la cartera, dónde se pierde recaudo y qué hacer.
**Alcance de datos:** solo `kalaplatform-reporting.external_share.test_head_of_data`.
**Entregables:** deck (.pptx → .pdf) + `sql/kala_queries.sql` (cada cifra del deck = una consulta).

## 0. Principios
1. **Dos capas.**
   - *Capa Comité* (deck): toda cifra sale de una consulta de `kala_queries.sql`, ejecutable en BigQuery sin edición.
   - *Capa Laboratorio* (notebooks + extracto local): exploración, modelos y validaciones. Si un hallazgo del laboratorio entra al deck, se reescribe como consulta SQL (p. ej. un modelo se traduce en una regla `CASE`).
2. **Reloj.** Antes: documentos, plan, herramientas, plantillas. Dentro: toda consulta a la tabla y toda conclusión.
3. **Ética de datos.** Extracto local solo en `data/raw/` (fuera de git), sin imprimir registros individuales, eliminado al cerrar el proceso.
4. **Marco legal.** Toda recomendación respeta la Ley 1527 de 2012 (tope del 50% del neto, prelación por fecha de radicación, responsabilidad solidaria de la pagaduría, libre escogencia). Detalle, citas y su traducción a reglas de análisis en [marco_normativo.md](marco_normativo.md) (R1–R10, D12–D13, H11–H12).

## 1. Preguntas de datos (estructura y calidad) — primeros 30 min
| # | Pregunta | Por qué importa |
|---|---|---|
| D1 | ¿`loan_number` es único? ¿Cuántos créditos, rango de originación? | Grano y alcance |
| D2 | ¿Qué fechas de corte existen? ¿`LATEST_MONTH_END` cae en el mismo mes para todos? | Un crédito cancelado tiene su último cierre hace meses: la foto actual se fija a un mes común |
| D3 | ¿Cuántos cortes por crédito? ¿Huecos o duplicados por `bal_date`? | Evitar doble conteo |
| D4 | Distribución de `reason_for_delinquency` (incl. nulos) | Base de la agrupación de causas |
| D5 | Cruce `reason_for_delinquency` × bucket del último cierre | Incoherencias = "no hay una sola versión de la verdad" |
| D6 | `pdp_totalCollectionEfficiency` vs `amountPaid / expectedAmountPaid` | Si el derivado falla, no se usa |
| D7 | `buro_risk_score`: códigos bajos, nulos, no numéricos | Score limpio para segmentar y medir Gini |
| D8 | `monthlyInstallment` vs `loan_instalment` vs mesada: escala | ¿Sirve para carga financiera? |
| D9 | Edad, mesada, plazo, monto: rangos y atípicos | Datos imposibles = fallas de originación |
| D10 | Prefijos de producto (`PPP`) | Única segmentación por producto |
| D11 | Pagadurías y ciudades: concentración y escritura | Concentración; viabilidad del mapa |
| D12 | % de créditos con cuota Kala / mesada > 50% | Inviables por ley (R1): falla de originación |
| D13 | ¿Kala aparece como acreedor en el buró? | Evitar contar su propia cuota en la carga previa (R8) |

## 2. Preguntas de negocio
**Estado de la cartera:** N1 desembolsos y capital vivo, crecimiento · N2 PAR30/PAR90 y tendencia · N3 cosechas recientes vs antiguas a igual MOB.
**Dónde se pierde recaudo:** N4 esperado vs recaudado y causas · N5 controlable vs no controlable · N6 pagadurías · N7 tiempo de incorporación y no-pago de primera cuota.
**A quién no prestar:** N8 perfil del que cae (edad × plazo, cuota/mesada, score, libranzas y mora previa en buró) · N9 regla simple que evita más pérdida con menos volumen sacrificado.

## 3. Agrupación de causas (propuesta, se declara en el deck)
| Grupo | Valores |
|---|---|
| Normal | incorporado, NULL |
| Cerrado | cancelado |
| En curso | cosecha_nueva |
| Operativo — controlable Kala | pendiente_listado, pendiente_baja_de_tercero, error_operativo, error_simulador, credito_incompleto, sin_identificar |
| Pagaduría | error_pagaduria, restriccion_de_descuentos |
| Margen / capacidad | endeudamiento_simultaneo, descuento_priorizado, aumento_de_ley, disminucion_por_salario |
| Judicial / legal | embargo, descuento_voluntario, insolvente |
| Vida de la mesada | fallecido, suspension_pension_permanente |
| Fraude | fraude |

## 4. Hipótesis
| # | Hipótesis | Prueba | Acción si se confirma |
|---|---|---|---|
| H1 | La mayor fuga de recaudo es operativa (incorporación), no voluntad de pago | Brecha $ por grupo de causa | Célula de incorporación, SLA por pagaduría |
| H2 | Pocas pagadurías concentran la mora | PAR30 y brecha por pagaduría | Límites/condiciones por pagaduría |
| H3 | Cosechas del crecimiento son peores a igual MOB | Curvas S por cosecha | Ajustar política/canal |
| H4 | Edad + plazo largo dispara `fallecido` | Tasa por edad al vencimiento | Tope de edad final, seguro |
| H5 | Carga alta + libranzas previas → margen tomado/priorizado | Tasa por quintil de carga y nº libranzas | Margen residual mínimo |
| H6 | Mal comportamiento en buró predice mora Kala | Mora por peor mora 12m en buró; Gini | Filtro de buró |
| H7 | Muchos créditos nunca se incorporan | % sin pago a MOB 3 | Validar incorporación antes de desembolsar |
| H8 | Estado de recaudo y días de mora no cuadran | Cruce estado × bucket | Gobierno de datos |
| H9 | Compra de cartera atrapada en `pendiente_baja_de_tercero` | Causa por producto | Desembolso condicionado a la baja |
| H10 | El score de buró discrimina poco en esta población | Gini del score vs mala | Score propio (buró + variables de libranza) |
| H11 | Originar cerca del tope legal del 50% concentra margen tomado/priorizado | Tasa de esas causas por margen residual | Margen residual mínimo como regla de originación |
| H12 | Parte de la pérdida por pagaduría es legalmente recuperable (art. 6 par. 1) | Saldo en `error_pagaduria`/`restriccion_de_descuentos` por pagaduría | Reclamación formal y gestión de convenios |

## 5. Catálogo de análisis y gráficos
Prioridad: **M** = imprescindible en las 4 h · **S** = si el tiempo da · **L** = laboratorio / post-entrega.

| Análisis | Gráfico | Capa | Prior. | Responde |
|---|---|---|---|---|
| Univariado de originación (monto, plazo, edad, mesada, cuota/mesada, score) | Histograma + boxplot por pagaduría | Lab → deck si hay hallazgo | M | D9, N8 |
| Estados de recaudo | Barras horizontales ordenadas ($ y nº) | Comité | M | N4 |
| Serie de cartera y PAR | Línea (saldo) + línea (PAR30/90) | Comité | M | N1, N2 |
| Matriz de cosechas | **Heatmap** cosecha × MOB (% 30+) | Comité | M | N3 |
| Curvas S de mora acumulada | Líneas por cosecha vs MOB | Comité | M | N3, H3 |
| Cascada esperado → recaudado | Waterfall por grupo de causa | Comité | M | N4, N5, H1 |
| Pagaduría × causa | **Heatmap** (% del saldo) | Comité | M | N6, H2 |
| Roll rates | **Heatmap** bucket(t) → bucket(t+1) | Comité | S | Severidad, curas |
| Hazard por MOB | Línea de probabilidad condicional de entrar a 90+ | Comité (SQL) | S | Cuándo se rompe el crédito |
| Poder discriminante del score | Curva ROC/CAP + **Gini** | Comité (SQL) | S | H6, H10 |
| Edad al vencimiento | Scatter edad × plazo, color = fallecido | Comité | S | H4 |
| Concentración de cartera | Curva de Lorenz + Gini/HHI por pagaduría | Comité | S | Riesgo de concentración |
| Mapa de cartera y mora | **Choropleth por departamento** (saldo, PAR30) | Comité si la normalización entra en SQL | S | Dónde crecer / dónde frenar |
| Supervivencia Kaplan-Meier | Curvas por segmento (pagaduría, edad, score) | Lab | L | Tiempo a default |
| Scorecard WoE/IV + logística | Tabla IV, ROC, regla resultante | Lab → regla SQL en el deck | L/S | N9 |
| Gradient boosting vs scorecard | ROC comparada | Lab | L | Techo de poder predictivo |
| Competencia en buró | Barras de acreedores de libranza más frecuentes | Comité | S | Estrategia comercial |
| Composición de mora por MOB / cosecha | **Barras apiladas al 100%** por bucket (la "otra cara" de la curva S) | Comité | M | N2, N3 |
| Flujo del crédito | **Sankey** desembolso → estado de recaudo → bucket de mora | Comité | S | N4, N7, H7 |
| Sensibilidad por factor | **Tornado**: mora 90+ del mejor vs peor segmento de cada variable frente al promedio | Comité | S | N8, N9 |

### Indicadores que se reportan (definiciones en el deck)
- **Corte de reporte:** último cierre de mes común (`MAX(bal_date)` en `MONTH_END`/`LATEST_MONTH_END`).
- **Cartera vigente:** Σ `bal_principal` en el corte, saldo > 0.
- **PAR30 / PAR90:** Σ capital con mora ≥ 30 / ≥ 90 ÷ cartera vigente.
- **Brecha de recaudo:** Σ (`pdp_expectedAmountPaid` − `pdp_amountPaid`) en el último cierre de cada crédito.
- **Eficiencia de recaudo:** Σ recaudado ÷ Σ esperado (calculada).
- **Mala (para Gini/hazard):** alcanzar 90+ dentro de los primeros 12 MOB; solo cosechas con ≥ 12 MOB observados (evita sesgo por censura).
- **Hazard(t):** créditos que entran a 90+ en MOB t ÷ créditos aún no malos en MOB t−1.
- **Gini = 2·AUC − 1:** qué tan bien ordena una variable a buenos y malos (0 = azar, 1 = perfecto).
- **Pérdida esperada proxy:** EAD × PD(12m por hazard) × LGD supuesta (se declara el supuesto; el dataset no trae recuperaciones).
- **Roll rate / cura:** % que pasa de un bucket al siguiente / vuelve a al día en el mes siguiente.

## 6. De los hallazgos a estrategia de negocio
| Idea | Se apoya en | Valor |
|---|---|---|
| Política de originación por reglas (edad al vencimiento, margen residual, buró) | H4, H5, H6, scorecard | Menos pérdida a costo de volumen medido |
| Condiciones por pagaduría (límites, plazo, precio) | H2, heatmap pagaduría × causa | Riesgo/precio alineado |
| Control de incorporación (SLA, alertas MOB 1–3) | H1, H7, hazard | Recaudo recuperado en $ |
| Desembolso condicionado en compra de cartera | H9 | Menos créditos atrapados |
| Defensa de cartera y retanqueo a buenos pagadores | Cancelados tempranos, comportamiento | Retener ingreso |
| Inteligencia competitiva desde buró (quién compite por el mismo pensionado) | `outstanding_loans` con `is_libranza` | Objetivos de compra de cartera |
| Seguro/fianza calibrado con mortalidad observada | H4 + tablas de mortalidad (citar) | Cubrir riesgo no controlable |
| Una sola versión de la verdad (capa semántica + tablero Looker) | H8, calidad del dato | Gobierno de datos; reporte a inversionistas de la titularización |

## 7. Estructura del repo
```
sql/kala_queries.sql          # entregable: consultas nombradas Qxx
src/bc_libranza/
  config.py, sql_catalog.py, bq.py   # (hecho) conexión y ejecución
  charts.py                    # tema Kala + funciones: barras, hist/box, heatmap,
                               #   líneas de cosecha, waterfall, choropleth, ROC/Lorenz
  extract.py                   # descarga de la tabla a parquet local
  local_db.py                  # DuckDB sobre el parquet: tablas planas loans/balances/bureau
  geo.py                       # normalización de ciudad → departamento (DIVIPOLA)
  metrics.py                   # Gini/KS/AUC, WoE/IV (laboratorio)
  survival.py                  # Kaplan-Meier / hazard (laboratorio)
  deck.py                      # arma el .pptx con python-pptx
scripts/build_all.py           # consultas → figuras → deck, de punta a punta
notebooks/
  01_perfilado_calidad.ipynb
  02_cartera_cosechas.ipynb
  03_recaudo_causas.ipynb
  04_riesgo_originacion.ipynb  # univariado, Gini, scorecard
  05_supervivencia.ipynb
  06_geografia.ipynb
assets/geo/                    # GeoJSON departamentos + DIVIPOLA (públicos, citados en SOURCES.md)
reports/figures/, reports/deck/  # salidas (fuera de git)
docs/                          # diccionario JSON, plan, definiciones
```

**Repos de terceros:** viven fuera del repo en `../_refs_kala/` (consulta, nunca dependencia ni código copiado):
`colombian_map` (TopoJSON DANE), `geo_colombia_gist` (GeoJSON departamentos), `scorecardpy` (referencia WoE/IV), `divipola/`.
Al repo solo entran los archivos de datos estrictamente necesarios, con fuente citada.

## 8. Descarga local de la fuente
- **Cómo:** lectura directa de la tabla (`list_rows` → Arrow → parquet en `data/raw/`), que conserva los arreglos anidados y no ejecuta consultas. DuckDB local crea tablas planas para Python.
- **Para qué:** iterar sin costo, laboratorio y preguntas posteriores a la presentación. El SQL entregable y las consultas en vivo se validan siempre en BigQuery (el dialecto de DuckDB no es igual).
- **Cuándo:** en el minuto 0 del reloj (toma minutos), no antes.
- **Gobierno:** preguntar a Kala si no hay inconveniente; fuera de git; se borra al cerrar el proceso.

## 9. Agenda de las 4 horas
| Tramo | Bloque | Salida |
|---|---|---|
| 0:00–0:10 | Descarga local + Q00 | Extracto y conteos |
| 0:10–0:40 | Perfilado y calidad (D1–D11) | Corte de reporte fijado; supuestos |
| 0:40–1:40 | Cartera, cosechas (heatmap + curvas S), cascada de recaudo | Prioridad M |
| 1:40–2:30 | Pagadurías, perfiles de riesgo, Gini del score, roll/hazard | Prioridad M/S |
| 2:30–3:15 | Figuras finales + deck | Deck v1 |
| 3:15–3:45 | Reproducibilidad cifra por cifra | Verificación |
| 3:45–4:00 | Margen, exportar PDF, enviar | Entrega |

**Regla de corte:** lo que a las 2:30 no esté claro pasa a "siguientes pasos". Prioridad L se trabaja después de la entrega (preparación de la sustentación).

## 10. Preparación antes del reloj
- [x] Ambiente, conexión BigQuery, tema Kala, catálogo SQL
- [x] Diccionario en `docs/data_dictionary.json`
- [x] `charts.py`: barras, 100% apiladas, histograma, boxplot, heatmap, líneas/curvas S, cascada, tornado, Sankey, ROC/Lorenz, mapa (probados con datos sintéticos)
- [x] `extract.py` + `local_db.py` (probados con datos sintéticos)
- [x] `assets/geo/`: GeoJSON de departamentos + DIVIPOLA
- [x] `geo.py`: normalización de ciudad → departamento + CTE BigQuery
- [x] `metrics.py` (Gini/KS/IV, Lorenz/HHI) y `survival.py` con tests
- [x] Deck HTML → PDF (`deck.py`) con identidad Kala y Poppins
- [x] `scripts/build_all.py`
- [x] Notebooks esqueleto 01–06
- [x] `cleaning.py`: reglas candidatas (auditar → marcar → excluir) en SQL BigQuery
