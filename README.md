# Business case 202611 – Crédito de libranza

Análisis y estrategias para un portafolio de crédito de libranza: riesgo, rentabilidad y decisiones de originación/cobranza.

> Nombre provisional. Se renombrará cuando el proyecto tenga nombre oficial.

## Puesta en marcha

```powershell
uv sync                  # crea .venv e instala dependencias
uv run pytest            # tests
uv run ruff check .      # lint
uv run ruff format .     # formato
```

En VS Code, selecciona el intérprete `.venv` para los notebooks.

## Estructura

```
src/bc_libranza/   lógica reutilizable (carga, features, modelos, métricas de negocio)
notebooks/         exploración y comunicación (01_eda.ipynb, 02_..., ...)
data/raw/          datos originales, inmutables — NO se versionan
data/processed/    datos derivados — NO se versionan
models/            artefactos entrenados — NO se versionan
reports/           salidas para negocio (gráficos, tablas) — NO se versionan
tests/
```

## Datos

Los datos no se suben al repositorio. Documenta aquí su origen, fecha de corte y diccionario de variables.

| Archivo | Origen | Fecha de corte | Descripción |
|---|---|---|---|
| _pendiente_ | | | |
