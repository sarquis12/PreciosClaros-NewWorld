# Decisiones técnicas

Cada decisión tiene estado: **tomada** (con su motivo) o **pendiente** (espera
confirmación de Elias antes de programarse).

## Tomadas en el plan

| # | Decisión | Motivo |
|---|---|---|
| D1 | Python 3.12 | Lenguaje conocido, biblioteca estándar suficiente (`csv`, `sqlite3`, `decimal`). |
| D2 | SQLite, upsert por (comercio, EAN), checkpoint del cursor en la misma transacción que los precios | Un solo archivo, sin servidor; la transacción única es lo que permite reanudar sin duplicar. |
| D3 | API simulada con FastAPI, cursor opaco, 429 con Retry-After configurable y semilla | Cumple el punto 3 del núcleo y permite pruebas reproducibles. |
| D4 | Incremental: watermark de `actualizado_en` con margen de solapamiento (API) y hash por fila (archivos) | Trae solo lo nuevo o cambiado; el solapamiento evita perder filas con la misma marca de tiempo. |
| D5 | Conciliación: origen = cargados + rechazados + descartados, con conteos y sumas de montos | Las cuentas tienen que cuadrar en cada corrida. |
| D6 | pytest; `docker compose up` levanta todo | Exigido por el punto 7 del núcleo. |

## Tomadas en la etapa 1 (a confirmar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D7 | Una fecha en formato de otro origen (`2026-12-18` en Súper B) se **rechaza** | Aceptar varios formatos: genera ambigüedad (`05/06/2026`). |
| D8 | Mismo EAN con datos distintos en un archivo: gana la **fecha más reciente**; si empatan, la última fila | Quedarse con la primera, o rechazar ambas. |
| D9 | Se agrega `datos/catalogo.csv` con los 40 productos | No tener catálogo y usar la descripción de cada súper. |
| D10 | Nombre provisorio del producto: «Carrito Justo» | — |

## Pendientes para la etapa 2

Se listan en el hilo de trabajo y se pasan a «tomadas» cuando Elias responde.
