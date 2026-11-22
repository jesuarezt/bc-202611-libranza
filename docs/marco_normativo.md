# Marco normativo — Ley 1527 de 2012 (libranza o descuento directo)

**Fuente:** Función Pública, Gestor Normativo, norma 47213 (consultada 2026-11-22).
Diario Oficial 48414 del 27-abr-2012. Declarada exequible (Sentencia C-751 de 2013); apartes
declarados inexequibles (Sentencias C-15 y C-751 de 2013). Modificada por la Ley 1902 de 2018
(arts. 1, 2 lit. c, 10; adiciona arts. 16–23, cuyo texto no aparece en esta página y no se usa aquí).

Las citas entre comillas son textuales. El resto es interpretación propia para el análisis, no asesoría legal.

## 1. Reglas que acotan el análisis

| # | Regla (artículo) | Texto clave | Qué implica para el análisis |
|---|---|---|---|
| R1 | Tope de descuento (art. 3, num. 5) | "siempre y cuando el asalariado o pensionado no reciba menos del cincuenta por ciento (50%) del neto de su salario o pensión, después de los descuentos de ley." | **Capacidad máxima:** Σ cuotas de libranza ≤ 50% × (mesada − descuentos de ley). Una cuota Kala que sola supere ese margen es inviable desde la originación (→ `error_simulador`, calidad de dato). Base para medir **margen residual** con las libranzas de buró. |
| R2 | Orden de giro (art. 6) | La pagaduría debe descontar y trasladar las cuotas "dentro de los tres días hábiles siguientes de haber efectuado el pago […] en el mismo orden cronológico en que haya recibido la libranza" | La **prelación entre libranzas es por fecha de radicación**: la velocidad de Kala entre desembolso y radicación es una palanca de recaudo. Explica `endeudamiento_simultaneo` (otro acreedor radicó antes). |
| R3 | Responsabilidad de la pagaduría (art. 6, par. 1 y 2) | "Si el empleador o entidad pagadora no cumple con la obligación […] por motivos que le sean imputables, será solidariamente responsable por el pago de la obligación" | Los casos `error_pagaduria` (y los de orden de giro desconocido) son **recaudo reclamable**, no solo pérdida: cuantificarlos como monto recuperable vía gestión/reclamación. |
| R4 | Acuerdo obligatorio (art. 6) | "El empleador o entidad pagadora no podrá negarse injustificadamente a la suscripción de dicho acuerdo." | `pendiente_listado` prolongado o `restriccion_de_descuentos` deben leerse por pagaduría: el problema es operativo/contractual, gestionable. |
| R5 | Continuidad (art. 7) | Si cambia la pagaduría, "la fecha de recibo de la libranza será la de empleador o entidad pagadora original." | Un cambio de pagaduría no debería hacer perder la prelación; si hay pérdida, es gestión de cobro, no riesgo del deudor. |
| R6 | Libre escogencia (arts. 4 y 12) | El beneficiario puede "escoger libre y gratuitamente cualquier entidad operadora" | La **compra de cartera por la competencia** no se puede impedir: el riesgo de prepago se gestiona con retención y precio. `cancelado` mezcla pago y compra (límite del dataset). |
| R7 | Tasa máxima (art. 3, num. 2) | "en ningún caso la tasa de interés […] supere la tasa máxima permitida legalmente." | El dataset **no trae tasa**: no se puede verificar cumplimiento ni calcular margen financiero (se declara como límite). |
| R8 | Reporte a centrales (art. 5) | La operadora "deberá reportar la suscripción de la libranza a los bancos de datos" | El crédito de Kala debería aparecer en el buró del pensionado; no hay llave para identificarlo (`account_number` ≠ `loan_number`), riesgo de **doble conteo de la propia cuota** al medir carga. |
| R9 | Cesión y titularización (art. 3, par. 1) | La cesión transfiere "por ministerio de la ley" el derecho a recibir el descuento; aplica a procesos de titularización. | La calidad de la cartera y la trazabilidad de las cifras impactan directamente la **titularización**: argumento para gobierno de datos. |
| R10 | Cobros de la pagaduría (art. 4) | La pagaduría no puede "cobrar o descontar cuota de administración, comisión o suma alguna por realizar el descuento o el giro" | Cualquier diferencia entre cuota descontada y girada no se explica por comisiones de la pagaduría. |

## 2. Supuestos que se declaran en el deck
- **Descuentos de ley** sobre la mesada (aporte a salud, cuyo porcentaje depende del nivel de la mesada): el dataset no los trae. El margen legal se aproxima y el supuesto usado se escribe junto a la cifra.
- **Mesada declarada** (`applicant_pension_income`) se toma como bruta.
- Los descuentos judiciales (embargo, alimentos) tienen prelación sobre la libranza según el diccionario de datos; se usan como dados, sin citar norma adicional.

## 3. Nuevas preguntas e hipótesis derivadas
- **D12.** ¿Qué % de créditos tiene `loan_instalment / applicant_pension_income` > 50% (inviable aun sin otras deducciones)? ¿Cómo se distribuye cerca del tope?
- **D13.** ¿Aparece Kala (o su entidad cesionaria) como `lender_name` en el buró? Si sí, excluirla al medir la carga previa.
- **H11.** Los créditos originados cerca del tope legal (margen residual bajo) concentran `endeudamiento_simultaneo`, `descuento_priorizado` y `aumento_de_ley`.
- **H12.** Parte de la pérdida atribuida a la pagaduría es **legalmente recuperable** (art. 6 par. 1): cuantificar el saldo en `error_pagaduria`/`restriccion_de_descuentos` por pagaduría.
