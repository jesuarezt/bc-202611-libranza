# Caso Head of Data — Kala: diagnóstico de cartera y recaudo

Diagnóstico de la cartera de libranza a pensionados de Kala para el Comité Directivo:
estado de la cartera, dónde se pierde recaudo y qué hacer.

- **Fuente:** BigQuery `kalaplatform-reporting.external_share.test_head_of_data` (solo lectura).
- **Entregables:** `sql/kala_queries.sql` (cada cifra = una consulta) y el deck en PDF.
- **Plan, hipótesis y definiciones:** [docs/plan_de_trabajo.md](docs/plan_de_trabajo.md) ·
  [docs/marco_normativo.md](docs/marco_normativo.md) · [docs/data_dictionary.json](docs/data_dictionary.json).

## Puesta en marcha (PowerShell)

```powershell
uv sync
Copy-Item .env.example .env        # completar BQ_BILLING_PROJECT
$env:PYTHONUTF8 = "1"
uv run python -m bc_libranza.bq Q00_verificacion_acceso --refresh   # verifica acceso
```

## Flujo de trabajo

| Paso | Comando | Resultado |
|---|---|---|
| 1. Extracto local | `uv run python -m bc_libranza.extract` | `data/raw/test_head_of_data.parquet` + manifiesto |
| 2. Laboratorio | notebooks `01`–`09` (DuckDB local); resumen en `docs/laboratorio.md` | Hallazgos, reglas de limpieza, modelos, validación, PCA/MCA |
| 3. Consulta oficial | bloque `-- name: Qxx` en `sql/kala_queries.sql` | Cifra rastreable |
| 4. Una consulta | `uv run python -m bc_libranza.bq Qxx --refresh` | Resultado desde BigQuery |
| 5. Entregables | `uv run python scripts/build_all.py --refresh` | `reports/entrega/`: PDF, PPTX editable, `.sql`, índice de consultas y guion; `reports/entrega/drive/`: PDF, PPTX y `.sql` compacto |
| 6. Consultas en local | notebook `10_consultas_en_vivo` o `uv run python -m bc_libranza.local_db Qxx` | Cualquier consulta en sintaxis BigQuery, sin BigQuery |

Calidad: `uv run ruff check .` · `uv run pytest`.

### Consultas en local (sin BigQuery)

`local_db` registra el extracto con el nombre de la tabla de BigQuery y traduce cada consulta a DuckDB
con sqlglot. Una consulta escrita para BigQuery corre en local sin edición, y al revés. Las 20
consultas de `sql/kala_queries.sql` dan el mismo resultado en ambos; la única diferencia conocida es
`APPROX_QUANTILES`, que es aproximado en BigQuery y exacto en local.

```python
from bc_libranza import local_db
local_db.query("SELECT COUNT(*) FROM `kalaplatform-reporting.external_share.test_head_of_data`")
```

## Módulos (`src/bc_libranza/`)

| Módulo | Para qué |
|---|---|
| `bq`, `sql_catalog`, `config` | Conexión BigQuery (OAuth), ejecución de consultas nombradas, caché |
| `extract`, `local_db` | Descarga a parquet; consultas en dialecto BigQuery sobre DuckDB y vistas `loans`, `balances`, `bureau` |
| `cleaning` | Reglas de calidad (auditar/marcar/excluir) en SQL BigQuery |
| `metrics`, `survival` | Gini/KS/WoE-IV, Lorenz/HHI; hazard y Kaplan-Meier por MOB |
| `features`, `multivariate` | Variables de originación y matriz del modelo; MCA con suplementarias |
| `geo` | Ciudad → municipio/departamento (DIVIPOLA) y CTE para el .sql |
| `charts`, `fmt` | Gráficos con identidad Kala; formatos numéricos colombianos |
| `deck`, `report` | Deck HTML → PDF (Chrome); slides construidas desde los resultados |

## Datos

Los datos del caso no se versionan (`data/` está en `.gitignore`) y el extracto local se elimina al
cerrar el proceso. Fuentes públicas en [assets/geo/SOURCES.md](assets/geo/SOURCES.md).
