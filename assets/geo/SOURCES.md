# Fuentes geográficas (públicas)

| Archivo | Fuente | Uso |
|---|---|---|
| `departamentos.geo.json` | GeoJSON de departamentos de Colombia (John Guerra, gist `43c7656821069d00dcbc`), derivado de shapefiles del Marco Geoestadístico Nacional del DANE. Llave: `properties.DPTO` (código DANE de 2 dígitos). | Mapa coroplético por departamento |
| `divipola_municipios.csv` | DIVIPOLA — códigos de municipios, Datos Abiertos Colombia (`datos.gov.co`, recurso `gdxc-w37w`), descargado 2026-11-22. Coordenadas con coma decimal. | Normalizar `applicant_city` → municipio y departamento |

Los nombres de departamento del GeoJSON tienen problemas de codificación: se cruza siempre por código DANE, nunca por nombre.
