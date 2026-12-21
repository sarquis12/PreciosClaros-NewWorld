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

## Tomadas antes de la etapa 3 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D18 | El upsert reemplaza un precio solo si la fecha que llega es igual o más reciente | Un archivo viejo no pisa un precio más nuevo. La fila no aceptada se cuenta como descartada. |
| D19 | `rechazados_<n>.csv` por corrida, separador `;`, UTF-8 con BOM | Excel en español lo abre con tildes correctas y cada dato en su columna. |
| D20 | Las descartadas se cuentan en el informe pero no van a rechazados | No hay nada que corregir en el origen. |
| D21 | En la suma de control, un monto ilegible suma 0 y se informa la cantidad | La suma de origen cuadra siempre y no se esconde la fila. |
| D22 | Informe por consola, en `salida/informe_<n>.txt` y en las tablas `corridas` y `conciliacion` | Se ve al correr, queda como archivo y hay historial consultable. |

## Tomadas en la etapa 3 (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D23 | La conciliación de cada corrida se guarda en una tabla aparte, `conciliacion`, con una fila por (corrida, comercio). `corridas` guarda solo inicio, fin y estado | Todo en `corridas`: necesitaría columnas por comercio y no escala al agregar el Súper C. |
| D24 | Los precios de un origen y su fila de conciliación se guardan en una sola transacción | Una transacción por fila: más lento y deja estados a medias. Es la base para la reanudación de la etapa 5. |
| D25 | Comando por consola con `argparse`: `python -m carrito cargar` | Click o Typer: otra dependencia para lo mismo. |

## Tomadas antes de la etapa 4 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D26 | El precio en el JSON de la API viene como texto y se lee con `Decimal` | Un número JSON se convierte en `float` y podría perder centavos. |
| D27 | La API sirve 42 registros de un JSON propio, con casos sucios que pasan por las mismas reglas | Demuestra que las reglas no dependen del origen. |
| D28 | Cursor = offset en base64, páginas de 10 | Opaco para el cliente y fácil de explicar. |
| D29 | Hasta 5 intentos por página; `Retry-After` si viene, si no 1, 2, 4 y 8 s; después, error claro | Respeta lo que pide el servidor y no se queda reintentando para siempre. |
| D30 | Cliente HTTP con `httpx` | FastAPI ya lo usa para su cliente de pruebas: los tests levantan la API en memoria. |

## Tomadas en la etapa 4 (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D31 | La API ordena por (`actualizado_en`, EAN) antes de paginar | Sin orden fijo, el mismo offset podría devolver otros registros entre pedidos. |
| D32 | La fecha de la API trae hora; se valida completa y se guarda solo el día | Guardar fecha y hora solo para el Súper C: dos formatos en la misma columna. La hora se va a usar en la etapa 6 para el watermark. |
| D33 | La «línea» de un registro de la API en `rechazados.csv` es su posición en la respuesta | Agregar otra columna solo para la API. |
| D34 | Si la API falla, la corrida queda `fallida` y lo cargado de los archivos se conserva | Deshacer también los archivos: no hay motivo, cada origen es independiente. |
| D35 | Las esperas por 429 se muestran en consola con `print` | `logging`: más configuración para el mismo resultado en un MVP. |
| D36 | El cliente recibe `http` y `dormir` como parámetros | Esperas reales en los tests: tardarían segundos y no se podría verificar cuánto se esperó. |

## Agregadas al plan

| # | Decisión | Motivo | Estado |
|---|---|---|---|
| D17 | Front web separado del backend como etapa 6b: API de consulta en FastAPI sobre SQLite y una página estática HTML + JS sin framework, en su propio contenedor | El núcleo va primero; sin framework ni paso de build, cada línea se puede explicar en la defensa. Descartado React + Vite por sumar Node y más código. | Elegida por Elias |
