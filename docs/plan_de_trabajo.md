# Plan de trabajo — Caso Head of Data Kala

**Encargo:** presentar al Comité Directivo el estado de la cartera, dónde se pierde recaudo y qué hacer.
**Alcance de datos:** solo `kalaplatform-reporting.external_share.test_head_of_data`.
**Entregables:** deck (.pptx → .pdf) + `sql/kala_queries.sql` (cada cifra del deck = una consulta).

## 0. Línea ética del reloj
- **Antes del reloj (permitido):** leer documentos, plan, hipótesis, herramientas, plantilla del deck.
- **Dentro del reloj:** toda consulta a la tabla, todo resultado y toda conclusión.

## 1. Preguntas de datos (estructura y calidad) — primeros 30 min
| # | Pregunta | Por qué importa |
|---|---|---|
| D1 | ¿`loan_number` es único? ¿Cuántos créditos, rango de originación? | Grano y alcance |
| D2 | ¿Qué fechas de corte existen? ¿`LATEST_MONTH_END` cae en el mismo mes para todos? | Un crédito cancelado tiene su último cierre hace meses: la "foto actual" debe fijarse a un mes común |
| D3 | ¿Cuántos cortes por crédito? ¿Hay huecos o duplicados por `bal_date`? | Evitar doble conteo |
| D4 | Distribución de `reason_for_delinquency` (incl. nulos) | Base de la agrupación de causas |
| D5 | Cruce `reason_for_delinquency` × bucket de mora del último cierre | Incoherencias = argumento de "una sola versión de la verdad" |
| D6 | `pdp_totalCollectionEfficiency` vs `amountPaid / expectedAmountPaid` | Si el campo derivado falla, no se usa |
| D7 | `buro_risk_score`: códigos bajos, nulos, no numéricos | Score limpio para segmentar |
| D8 | `monthlyInstallment` vs `loan_instalment` vs mesada: escala | Decidir si sirve para carga financiera |
| D9 | Edad, mesada, plazo, monto: rangos y atípicos | Datos imposibles = fallas de originación |
| D10 | Prefijos de producto (`PPP`) y su mezcla | Única segmentación por producto |
| D11 | Pagadurías: concentración | Riesgo de concentración |

## 2. Preguntas de negocio
**Estado de la cartera**
- N1. ¿Cuánto se ha desembolsado y cuánto capital vivo hay hoy? ¿Cómo ha crecido mes a mes?
- N2. ¿Qué % del saldo está en mora 30+ y 90+ (PAR30 / PAR90)? ¿Tendencia?
- N3. ¿Las cosechas recientes se comportan peor que las antiguas al mismo MOB?

**Dónde se pierde recaudo**
- N4. Recaudo esperado vs recibido acumulado: ¿cuánto dinero falta y en qué causas se concentra?
- N5. ¿Qué parte de la pérdida es **controlable** por Kala (operación/incorporación) vs **no controlable** (vida, judicial, insolvencia)?
- N6. ¿Qué pagadurías concentran el problema (en tasa y en pesos)?
- N7. ¿Cuánto tarda un crédito en incorporarse? ¿Cuántos nunca pagan su primera cuota?

**A quién no deberíamos haber prestado**
- N8. Perfil del crédito que cae en mora: edad × plazo, cuota/mesada, score, nº de libranzas en buró, mora previa en buró.
- N9. ¿Qué regla simple de originación habría evitado la mayor pérdida con el menor sacrificio de volumen?

## 3. Agrupación de causas (propuesta, a declarar en el deck)
| Grupo | Valores | Lectura |
|---|---|---|
| Normal | incorporado, NULL | Recaudo por nómina operando |
| Cerrado | cancelado | Fuera de la cartera viva |
| En curso | cosecha_nueva | Aún no debe descontarse |
| Operativo — controlable Kala | pendiente_listado, pendiente_baja_de_tercero, error_operativo, error_simulador, credito_incompleto, sin_identificar | Se arregla con procesos |
| Pagaduría | error_pagaduria, restriccion_de_descuentos | Se gestiona con la pagaduría |
| Margen / capacidad | endeudamiento_simultaneo, descuento_priorizado, aumento_de_ley, disminucion_por_salario | Política de originación |
| Judicial / legal | embargo, descuento_voluntario, insolvente | Prelación legal; mitigable con filtros |
| Vida de la mesada | fallecido, suspension_pension_permanente | Riesgo actuarial; seguro |
| Fraude | fraude | Control de originación |

## 4. Hipótesis (se confirman o descartan con datos)
| # | Hipótesis | Cómo se prueba | Si se confirma → acción |
|---|---|---|---|
| H1 | La mayor fuga de recaudo es **operativa** (incorporación), no de voluntad de pago | $ esperado − recaudado por grupo de causa | Célula de incorporación, SLA por pagaduría |
| H2 | Pocas pagadurías concentran la mora (entes territoriales / aseguradoras peor que Colpensiones/Fopep) | PAR30 y brecha por pagaduría, con volumen | Límites o condiciones por pagaduría |
| H3 | Las cosechas del crecimiento acelerado son peores a igual MOB | Curva % 30+ por cosecha vs MOB | Ajustar política / canal |
| H4 | Edad + plazo largo dispara la causa `fallecido` | Tasa por edad final (edad + plazo/12) | Tope edad final, seguro de vida |
| H5 | Carga alta (cuota/mesada) y muchas libranzas previas → margen tomado / priorizado | Tasa por quintil de carga y nº libranzas en buró | Regla de capacidad mínima residual |
| H6 | Mal comportamiento en buró (mora 12m, castigos) predice mora en Kala | Mora Kala por peor mora 12m en buró | Filtro de buró en originación |
| H7 | Muchos créditos nunca se incorporan: mora temprana (MOB ≤ 3) | % que nunca registra pago | Control antes de desembolsar |
| H8 | `reason_for_delinquency` y los días de mora no cuentan la misma historia | Cruce estado × bucket | Gobierno de datos: una sola versión |
| H9 | Compra de cartera queda atrapada en `pendiente_baja_de_tercero` | Causa por producto (prefijo) | Desembolso condicionado a baja del tercero |

## 5. Definiciones de métricas (borrador)
- **Corte de reporte:** último cierre de mes común a la cartera (`MAX(bal_date)` con `balance_type_v2` en `MONTH_END`/`LATEST_MONTH_END`).
- **Cartera vigente:** Σ `bal_principal` en el corte, créditos con saldo > 0.
- **PAR30 / PAR90:** Σ `bal_principal` con `pdp_daysPastDue` ≥ 30 / ≥ 90 ÷ cartera vigente.
- **Brecha de recaudo:** Σ (`pdp_expectedAmountPaid` − `pdp_amountPaid`) en el último cierre de cada crédito.
- **Eficiencia de recaudo:** Σ `pdp_amountPaid` ÷ Σ `pdp_expectedAmountPaid` (calculada, no el campo derivado, salvo validación).
- **Cosecha:** mes de `origination_date`; **MOB:** meses entre desembolso y `bal_date`.

## 6. Estructura del deck (≈12 slides, 30–40 min)
1. Resumen ejecutivo: 3 cifras + 3 decisiones
2. La cartera hoy: tamaño, crecimiento, PAR30/PAR90
3. Cosechas: ¿empeoramos al crecer?
4. Dónde se pierde el recaudo: esperado → recaudado por causa
5. Controlable vs no controlable
6. Pagadurías: dónde se concentra
7. A quién no prestar: perfiles de riesgo
8. Calidad del dato: por qué hoy no hay una sola versión de la verdad
9. Qué haría: plan 30-60-90 días con impacto en $
10. Definiciones, supuestos y lo que el dataset no responde
11. Anexo: trazabilidad cifra → consulta

## 7. Agenda de las 4 horas
| Tramo | Bloque | Salida |
|---|---|---|
| 0:00–0:30 | Perfilado y calidad (D1–D11) | Corte de reporte fijado; supuestos anotados |
| 0:30–1:30 | Estado de cartera, cosechas, brecha de recaudo (N1–N5) | Q01–Q08 |
| 1:30–2:30 | Pagadurías y perfiles de riesgo (N6–N9, H2–H7) | Q09–Q15 |
| 2:30–3:15 | Gráficos + redacción del deck | Deck v1 |
| 3:15–3:45 | Reproducibilidad: correr todo el .sql y cruzar cada cifra | Verificación cifra a cifra |
| 3:45–4:00 | Margen, exportar PDF, enviar | Correo de entrega |

**Regla de priorización:** si a las 2:30 una hipótesis no está clara, se descarta y se menciona como "siguiente paso".

## 8. Preparación antes del reloj
- [x] Ambiente, conexión BigQuery, tema visual Kala, catálogo SQL
- [x] Diccionario en `docs/data_dictionary.json`
- [ ] Plantilla del deck con identidad Kala (portada, slide de cifra, slide de gráfico, definiciones)
- [ ] Funciones de gráfico reutilizables (barras, curvas de cosecha, cascada esperado→recaudado)
- [ ] Script que corre todas las consultas del .sql y regenera las figuras de punta a punta
