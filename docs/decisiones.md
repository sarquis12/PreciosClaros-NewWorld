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

## Tomadas en la etapa 1

| # | Decisión | Alternativa descartada | Estado |
|---|---|---|---|
| D7 | Una fecha en formato de otro origen (`2026-12-18` en Súper B) se **rechaza** | Aceptar varios formatos: genera ambigüedad (`05/06/2026`). | Confirmada por Elias |
| D8 | Mismo EAN con datos distintos en un archivo: gana la **fecha más reciente**; si empatan, la última fila | Quedarse con la primera, o rechazar ambas. | Confirmada por Elias |
| D9 | Se agrega `datos/catalogo.csv` con los 40 productos | No tener catálogo y usar la descripción de cada súper. | Propuesta |
| D10 | Nombre provisorio del producto: «Carrito Justo» | — | Propuesta |

## Tomadas antes de la etapa 2 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D11 | Montos en **centavos enteros**, leídos con `Decimal`, nunca `float` | `float` no representa exacto valores como 0,29; las sumas de control dejarían de cuadrar. |
| D12 | CSV con el módulo `csv` de la biblioteca estándar, sin pandas | Menos dependencias; cada paso se puede explicar. |
| D13 | Rama `main` creada con el commit de la etapa 1; cada etapa entra por PR | El repositorio estaba vacío. |

## Tomadas en la etapa 2 (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D14 | Se valida primero y se deduplica solo entre filas válidas. Una fila inválida repetida cuenta dos veces como rechazada. | Deduplicar antes de validar: una fila inválida repetida contaría una vez como rechazada y otra como descartada, lo que confunde el informe. |
| D15 | Se distinguen «formato de fecha inesperado» (no tiene la forma del origen) y «fecha inválida» (tiene la forma pero no existe) | Un único motivo «fecha inválida»: da menos información a quien corrige el archivo. |
| D16 | La configuración de cada origen (encoding, separador, columnas, formatos) vive en `carrito/origenes.py`, como código | Un archivo YAML/JSON de configuración: agrega una dependencia o un parser y no aporta en un MVP de dos archivos. |

## Agregadas al plan

| # | Decisión | Motivo | Estado |
|---|---|---|---|
| D17 | Front web separado del backend como etapa 6b: API de consulta en FastAPI sobre SQLite y una página estática HTML + JS sin framework, en su propio contenedor | El núcleo va primero; sin framework ni paso de build, cada línea se puede explicar en la defensa. Descartado React + Vite por sumar Node y más código. | Elegida por Elias |
