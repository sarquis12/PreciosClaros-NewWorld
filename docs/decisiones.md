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
| D10 | Nombre del producto: «Carrito Justo» | «Precios Claros»: es el nombre del comparador oficial que el README menciona como antecedente. | Confirmada por Elias |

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

## Tomadas antes de la etapa 5 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D37 | La API se descarga a `staging_api`, una página por transacción junto con el cursor de la siguiente; al completarse se procesa todo junto | Cargar página por página cambiaría la deduplicación: un duplicado en otra página ya no se detecta igual y los conteos variarían. |
| D38 | Al volver a correr se retoma sola la última corrida sin terminar, con el mismo número | No hace falta ninguna opción; el informe queda con un solo número de corrida. |
| D39 | La demostración es doble: prueba automática con corte simulado y `scripts/demostrar_reanudacion.py` con un kill real | La prueba es reproducible; el script sirve para mostrarlo en vivo. |
| D40 | «Mismo resultado» = misma tabla de precios, misma conciliación, mismos rechazos y mismo `rechazados.csv` | Es lo que ve el usuario y lo que exige el informe. |

## Tomadas en la etapa 5 (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D41 | También se retoma una corrida `fallida` (la API agotó los reintentos), no solo una `en curso`. Reemplaza en parte a D34 | Empezar una corrida nueva: volvería a cargar los archivos y descartaría lo que ya bajó de la API. |
| D42 | Los rechazos se guardan en una tabla `rechazos`, en la misma transacción que su origen. El informe y el CSV se arman desde la base al final | Armarlos desde memoria: tras un corte faltarían los rechazos de los orígenes cargados antes. |
| D43 | El corte simulado es una excepción (`CorteSimulado`) que se lanza después de guardar la página N; desde consola se activa con `CARRITO_CORTAR_DESPUES_DE_PAGINA` | `os._exit` dentro de las pruebas: mataría también a pytest. El corte real lo cubre el script. |
| D44 | El script de demostración usa páginas de 5 y 30 % de 429 | Con los valores por defecto la descarga dura menos de un segundo y no da tiempo a cortarla. |
| D45 | `staging_api` se conserva después de procesar | Borrarla: se pierde el registro de lo que mandó la API en cada corrida. Son pocas filas. |

## Tomadas antes de la etapa 6 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D46 | Nueva categoría «sin cambios» en la conciliación | Muestra que la segunda corrida trajo solo lo nuevo, y las cuentas siguen cuadrando. |
| D47 | Huella (hash) solo de las filas cargadas; las rechazadas se reevalúan en cada corrida | El comercio sigue viendo sus errores hasta corregirlos. |
| D48 | API: `desde` = marca de agua − 1 hora | El solapamiento evita perder registros; lo repetido cae en «sin cambios» por huella. |
| D49 | `POST /simular-cambios` con un juego fijo de cambios y un script que modifica copias de los CSV | Reproducible y no toca los datos originales. |
| D50 | Lista de compras en CSV `ean;cantidad;producto` con ejemplo incluido | Se edita en Excel o en un editor de texto. |
| D51 | Un súper con faltantes no compite; ahorro contra el completo más caro; fecha del precio más viejo por súper | Un total incompleto no es comparable; la fecha dice qué tan actualizado está. |

## Tomadas en la etapa 6 (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D52 | La huella se calcula sobre el texto original de la fila, antes de limpiar | Sobre los valores limpios: una fila que cambia solo de formato (por ejemplo, espacios) contaría como sin cambios, pero no se podría verificar contra el archivo. |
| D53 | La marca de agua se guarda en la misma transacción que el origen y solo avanza. Al retomar tras un corte, `desde` se calcula igual y el cursor guardado sigue valiendo | Guardar `desde` en `progreso_api`: una columna más para obtener el mismo valor. |
| D54 | `POST /simular-cambios` agrega versiones nuevas (como un historial) y aplicarlo dos veces no hace nada | Reemplazar los registros: no muestra que el cliente se queda con la versión más nueva. |
| D55 | En la lista de compras, un EAN repetido suma cantidades | Dar error: es más molesto para quien arma la lista y no hay ambigüedad. |
| D56 | Sin migraciones de esquema: si hay una base de una etapa anterior, se borra `salida/` | Migraciones: complejidad que no aporta en un MVP sin datos reales. |

## Agregadas al plan

| # | Decisión | Motivo | Estado |
|---|---|---|---|
| D17 | Front web separado del backend como etapa 6b: API de consulta en FastAPI sobre SQLite y una página estática HTML + JS sin framework, en su propio contenedor | El núcleo va primero; sin framework ni paso de build, cada línea se puede explicar en la defensa. Descartado React + Vite por sumar Node y más código. | Elegida por Elias; el front sin framework se reemplazó en la etapa 8 (D73) |

## Tomadas antes de la etapa 6b (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D57 | API de consulta nueva en `consulta/`, de solo lectura, separada de la API simulada; `POST /comparar` reusa el comparador | Front y backend separados; la página y la consola dan el mismo resultado. |
| D58 | Una página con cuatro pestañas: Comparar carrito, Precios, Corridas, Rechazados | Cubre el uso (comparar) y la integración de datos (conciliación y rechazos). |
| D59 | Front estático servido aparte (nginx en Docker, `http.server` en local), URL de la API en `config.js`, CORS solo para el origen del front | Es lo mínimo para que sean dos programas independientes. |
| D60 | Docker compose con cuatro servicios: `api_simulada`, `pipeline`, `consulta`, `front`, con `salida/` compartida | Cumple «todo se levanta con un comando». |
| D61 | Front y compose juntos; después la etapa 7 | El compose ya incluye el front. |

## Tomadas en la etapa 6b (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D62 | Una sola imagen de Python para los tres servicios de Python; cambia solo el comando | Una imagen por servicio: tres Dockerfile casi iguales. |
| D63 | El servicio `pipeline` corre la carga una vez por `docker compose up` y termina; `consulta` arranca recién cuando terminó bien (`service_completed_successfully`) | Un proceso programado que cargue cada cierto tiempo: la actualización programada quedó para después del MVP. |
| D64 | La API de consulta abre SQLite con `mode=ro` | Abrirla normal: un error en la API podría modificar la base. |
| D65 | El front arma todo con `textContent`, nunca con `innerHTML` | `innerHTML` es más corto, pero un dato de un archivo con `<script>` se ejecutaría (XSS). |
| D66 | nginx con versión fija (`nginx:1.27-alpine`) | `nginx:latest`: puede cambiar sin aviso. |
| D67 | Dentro de Docker, la hora de inicio de cada corrida queda en UTC | Configurar la zona horaria del contenedor: no afecta ningún cálculo. |

## Tomadas antes de la etapa 7 (confirmadas por Elias)

| # | Decisión | Motivo |
|---|---|---|
| D68 | Las capturas del MANUAL se generan de corridas reales en este entorno: la consola a partir de la salida real de `docker compose up` y la página con un navegador automatizado | El manual queda completo; se pueden reemplazar por capturas propias en el ensayo. |
| D69 | El MANUAL sigue el camino Docker Desktop → `docker compose up` → página web; los comandos de consola van en un apéndice | Es el camino más corto para alguien que no programa. |
| D70 | En «Uso de IA», el ejemplo de corrección queda pendiente hasta el ensayo: no se inventa | La consigna pide un ejemplo real. |

## Correcciones posteriores (a revisar por Elias)

| # | Decisión | Alternativa descartada |
|---|---|---|
| D71 | «Sin cambios» exige huella conocida **y** que la fila coincida con lo guardado; se deduplica con todas las filas | Solo la huella: un precio que volvía a su valor anterior con la misma fecha no se actualizaba, y dos precios con la misma fecha se alternaban entre corridas. |
| D72 | `datos/` se monta en Docker en modo solo lectura | Copiarla en la imagen: al reemplazar un CSV sin `--build` se cargaba el viejo. |

## Etapa 8: front nuevo

| # | Decisión | Alternativa descartada | Estado |
|---|---|---|---|
| D73 | Rehacer el front con Node: React + TypeScript + Vite | Seguir sin framework (D17), o Angular: más estructura de la que necesitan cuatro pantallas. | Pedida por Elias; React, a revisar |
| D74 | Tomar ideas de diseño del front de Mayorista Claro, con código propio | Copiar sus archivos: es de un proyecto en equipo, no tiene licencia y trae partes que acá no hacen falta. | A revisar por Elias |
| D75 | Sin Bootstrap, sin enrutador y sin biblioteca de estado: CSS propio, `#seccion` en la dirección y `useState` | Sumarlos: más dependencias para explicar y poco que resolver. | A revisar por Elias |
| D76 | El front tiene su propia imagen: Node compila y nginx sirve | Compilar a mano antes de levantar: dejaría de ser un solo comando. | A revisar por Elias |
