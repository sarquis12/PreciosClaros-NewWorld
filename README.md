# Carrito Justo

Carrito Justo calcula **en qué supermercado conviene el carrito completo** a partir de
precios que llegan de fuentes distintas: dos comercios que mandan archivos CSV y un
tercero que publica una API. El foco está en la integración de datos que hay detrás:
leer, validar, limpiar, cargar de forma incremental y reanudable, y conciliar cada
corrida.

Para usarlo sin saber programar: [MANUAL.md](MANUAL.md).

## Cómo levantarlo: un comando

Requiere Docker con Docker Compose.

```bash
docker compose up --build
```

Eso levanta cuatro servicios:

| Servicio | Qué hace | Dirección |
|---|---|---|
| `api_simulada` | API del Súper C, con cursor y 429 | http://localhost:8000/precios |
| `pipeline` | Corre la carga una vez, imprime el informe y termina | — |
| `consulta` | API de solo lectura sobre la base, para el front | http://localhost:8001/docs |
| `front` | Página web: comparar carrito, precios, corridas y rechazados | **http://localhost:8080** |

Los CSV se leen de `datos/entrada/` en cada corrida: se pueden reemplazar sin
reconstruir la imagen.

El informe de conciliación aparece en la consola (líneas que empiezan con
`pipeline-1`) y queda, junto con la base y los rechazados, en la carpeta `salida/`. Cada
vez que se hace `docker compose up` corre una carga nueva: la segunda trae solo lo nuevo
o cambiado. Para cortar: `Ctrl+C` y después `docker compose down`.

## El problema

Quien hace las compras del mes arma una lista (productos y cantidades) y quiere saber
**en qué supermercado le sale más barato el carrito completo**. Los comparadores
existentes, como Precios Claros, comparan producto por producto y no cubren bien a los
supermercados chicos de barrio.

## La idea

La persona carga su lista una vez y la solución calcula el total del carrito en cada
supermercado de la zona, cuál conviene, cuánto ahorra y la fecha de cada precio.

El aporte está en la **integración de datos**: los precios llegan de fuentes distintas
(archivos CSV de dos comercios y la API de un tercero), con encodings y formatos
distintos, duplicados y fechas inválidas. Se validan, se normalizan, se identifican por
EAN y cada corrida deja un informe de lo cargado y lo rechazado.

## Qué construí

- **Ingesta de tres orígenes:** `super_a.csv` (UTF-8, `,`, `1234.50`, `AAAA-MM-DD`),
  `super_b.csv` (Windows-1252, `;`, CRLF, `1.234,50`, `DD/MM/AAAA`) y la API del Súper C
  (JSON paginado por cursor), con las mismas reglas de limpieza para los tres.
- **API simulada** en el mismo repositorio (FastAPI): cursor opaco, filtro `desde`,
  `429` con `Retry-After` configurable y reproducible con semilla, y un endpoint para
  simular cambios.
- **Cliente con reintentos limitados** que respeta `Retry-After`.
- **Carga en SQLite** con upsert por (comercio, EAN): un precio más viejo no pisa a uno
  más nuevo.
- **Reanudación:** si la carga se corta, la próxima ejecución retoma la misma corrida;
  la API se descarga página por página con el cursor guardado en la misma transacción.
- **Carga incremental:** huella (hash) por fila para los archivos y marca de agua con
  margen de solapamiento para la API.
- **Informe de conciliación por corrida** (conteos y sumas de control que cuadran) y
  `rechazados_<n>.csv` con el motivo por fila.
- **Comparador del carrito** por consola (`python -m carrito comparar lista.csv`) y en
  una **página web separada del backend** (React y TypeScript), que consulta una API de
  solo lectura.
- **106 pruebas** del backend con pytest, **13** del front con Vitest y **un comando** para levantar todo: `docker compose up`.

## Punto del núcleo → dónde se demuestra

| # | Punto del núcleo | Código | Cómo se ve funcionando | Prueba |
|---|---|---|---|---|
| 1 | Proceso que alimenta la función con datos externos: importar archivos y consumir una API | `carrito/procesar.py` (`leer_filas`), `carrito/cliente_api.py`, `carrito/cargar.py` | `docker compose up`: servicio `pipeline` | `tests/test_procesar.py`, `tests/test_conciliacion.py::test_carga_completa_cuadra_y_guarda_104_precios` |
| 2 | Datos sucios (duplicados, UTF-8 y Windows-1252, fechas inválidas) tratados con reglas escritas | Datos: `datos/entrada/`, `api_simulada/datos/super_c.json`. Reglas: `carrito/transformaciones.py`. Escritas en: [Datos sucios incluidos](#datos-sucios-incluidos) y [Reglas de limpieza](#reglas-de-limpieza) | `rechazados_<n>.csv` y la pestaña Rechazados | `tests/test_transformaciones.py`, `tests/test_procesar.py` (cada línea sucia con su motivo; `test_super_b_como_utf8_falla`) |
| 3 | API simulada que pagina por cursor y responde 429 con Retry-After; el cliente espera y reintenta con límite | `api_simulada/app.py`, `carrito/cliente_api.py` | En la consola de `docker compose up`: `429 Too Many Requests` y `espero 1 s (intento 1 de 5)` | `tests/test_api_simulada.py`, `tests/test_cliente_api.py` (`test_respeta_retry_after`, `test_se_rinde_despues_del_limite`, `test_con_429_trae_lo_mismo_que_sin_429`) |
| 4 | Reanudar tras un corte sin duplicar | `carrito/cargar.py` (`descargar_api`), `carrito/base.py` (`guardar_pagina`) | `python scripts/demostrar_reanudacion.py`: mata la carga a mitad, la retoma y termina con `IGUALES` | `tests/test_reanudacion.py` |
| 5 | Carga incremental: la segunda corrida trae solo lo nuevo o cambiado | `carrito/procesar.py` (`huella`), `carrito/cargar.py` (`calcular_desde`) | Segundo `docker compose up` o `python scripts/demostrar_incremental.py`: columna «sin cambios» del informe | `tests/test_incremental.py` |
| 6 | Informe de conciliación por corrida que cuadra y rechazados con motivo por fila | `carrito/conciliacion.py` | `salida/informe_<n>.txt`, `salida/rechazados_<n>.csv`, pestañas Corridas y Rechazados | `tests/test_conciliacion.py` |
| 7 | Pruebas de las transformaciones; todo se levanta con un comando | `tests/`, `docker-compose.yml` | `docker compose up --build` | `python -m pytest` (106 pruebas) y, en `front/`, `npm test` (13) |

## Cómo correrlo sin Docker

Requiere Python 3.12 o superior y, para la página, Node.js 24.

```bash
pip install -r requirements.txt

# Terminal 1: la API simulada del Súper C
uvicorn api_simulada.app:app --port 8000

# Terminal 2: la carga
python -m carrito cargar      # carga los precios y muestra el informe
python -m carrito comparar datos/lista_ejemplo.csv            # total del carrito por súper
python -m carrito comparar datos/lista_ejemplo.csv --detalle  # con el precio de cada producto
python -m pytest              # corre las pruebas (no necesitan la API levantada)

# Front web (otra terminal cada uno)
uvicorn consulta.app:app --port 8001          # API de consulta
cd front && npm ci && npm run dev             # página en http://localhost:8080

# Demostraciones (cada una levanta su propia API)
python scripts/demostrar_reanudacion.py   # corta la carga a mitad y la retoma
python scripts/demostrar_incremental.py   # segunda corrida con cambios en los tres orígenes
```

Si quedó una base de una versión anterior del proyecto, borrá la carpeta `salida/`
antes de correr: el esquema de la base cambió entre etapas y no hay migraciones.

La API simulada se configura con variables de entorno: `API_PROB_429` (probabilidad de
responder 429, por defecto 0.3), `API_RETRY_AFTER` (segundos, por defecto 1),
`API_SEMILLA` (para repetir la misma secuencia de 429) y `API_TAMANO_PAGINA` (por
defecto 10). El proceso de carga busca la API en `CARRITO_API_URL` (por defecto
`http://localhost:8000`).

Cada corrida genera, dentro de `salida/`:

| Archivo | Contenido |
|---|---|
| `carrito.db` | Base SQLite con los precios vigentes, las corridas y su conciliación |
| `informe_<n>.txt` | Informe de conciliación de la corrida `n` (el mismo que se muestra en consola) |
| `rechazados_<n>.csv` | Una fila por cada fila rechazada, con el motivo. Separador `;`, UTF-8 con BOM (abre bien en Excel en español) |

## Estructura

```
PreciosClaros-NewWorld/
├── README.md
├── MANUAL.md               # manual para quien no programa
├── .gitignore
├── .gitattributes          # Git no toca los bytes de los CSV de entrada
├── requirements.txt        # dependencias: fastapi, uvicorn, httpx, pytest
├── Dockerfile              # imagen de Python para api_simulada, pipeline y consulta
├── docker-compose.yml      # los cuatro servicios: docker compose up
├── pytest.ini
├── carrito/
│   ├── origenes.py         # cómo es el archivo de cada comercio (encoding, columnas, formatos)
│   ├── transformaciones.py # reglas por campo: EAN, precio, fecha, descripción
│   ├── procesar.py         # lee un archivo, valida cada fila y deduplica
│   ├── base.py             # esquema SQLite y upsert por (comercio, EAN)
│   ├── conciliacion.py     # informe de conciliación y rechazados.csv
│   ├── cliente_api.py      # cliente de la API: cursor y reintentos ante 429
│   ├── cargar.py           # proceso de carga completo de una corrida, con reanudación
│   ├── verificacion.py     # foto de una base para comparar dos cargas
│   ├── comparador.py       # total de una lista de compras en cada súper
│   └── __main__.py         # comandos de consola: python -m carrito ...
├── consulta/
│   └── app.py              # API de consulta (solo lectura) para el front
├── front/                  # página web: React + TypeScript, compilada con Vite
│   ├── Dockerfile          # compila con Node y sirve el resultado con nginx
│   ├── public/config.js    # dirección de la API de consulta
│   └── src/
│       ├── App.tsx         # cabecera, pestañas y estado compartido (la lista)
│       ├── paginas/        # una por pestaña: Comparar, Precios, Corridas, Rechazados
│       ├── componentes/    # piezas: cantidad, resultado, errores, modo oscuro
│       └── lib/            # pedidos a la API, formato de pesos y fechas, la lista
├── scripts/
│   ├── demostrar_reanudacion.py  # mata una carga a mitad, la retoma y compara
│   └── demostrar_incremental.py  # cambia los orígenes y muestra la segunda corrida
├── api_simulada/
│   ├── app.py              # API del Súper C (FastAPI): cursor, filtro desde y 429
│   └── datos/
│       ├── super_c.json    # los registros que sirve, con casos sucios
│       └── cambios.json    # los cambios que aplica POST /simular-cambios
├── tests/
│   ├── test_transformaciones.py
│   ├── test_procesar.py    # comprueba las tablas de datos sucios de este README
│   ├── test_base.py        # upsert
│   ├── test_api_simulada.py
│   ├── test_cliente_api.py # Retry-After, espera exponencial y límite de intentos
│   ├── test_conciliacion.py
│   ├── test_reanudacion.py # cortar y retomar da el mismo resultado
│   ├── test_incremental.py # la segunda corrida trae solo lo nuevo o cambiado
│   ├── test_comparador.py
│   └── test_consulta.py    # API de consulta y CORS
├── docs/                   # documentación del proceso: etapas, decisiones, uso de IA, capturas
└── datos/
    ├── catalogo.csv        # los 40 productos del MVP, identificados por EAN
    ├── lista_ejemplo.csv   # una lista de compras para el comparador
    └── entrada/
        ├── super_a.csv     # Súper A: UTF-8, separador coma
        └── super_b.csv     # Súper B: Windows-1252, separador punto y coma, CRLF
```

El tercer supermercado (Súper C) llega por la API simulada de `api_simulada/`.

## Fuentes de datos

Los comercios y los EAN son **ficticios**: los EAN usan el prefijo argentino 779 y
tienen dígito verificador válido, pero no corresponden a productos reales.

| Origen | Formato | Encoding | Separador | Precio | Fecha |
|---|---|---|---|---|---|
| Súper A | `super_a.csv` | UTF-8 | `,` | `1019.70` (punto decimal) | `AAAA-MM-DD` |
| Súper B | `super_b.csv` | Windows-1252 | `;` | `1.234,50` (punto de miles, coma decimal) | `DD/MM/AAAA` |
| Súper C | API `GET /precios` | JSON / UTF-8 | — | `"1234.50"` (texto, punto decimal) | `AAAA-MM-DDTHH:MM:SSZ` |

Cada archivo usa nombres de columna distintos, como pasa con exportaciones reales:

- Súper A: `ean,descripcion,precio,actualizado`
- Súper B: `EAN;Descripción;Precio;Fecha Actualización`
- Súper C: `ean`, `nombre`, `precio`, `actualizado_en`

El precio de la API viene como texto y no como número JSON: un número JSON se lee como
`float` y podría perder centavos.

## Datos sucios incluidos

Los problemas están puestos a propósito y cada uno tiene un resultado esperado. Los
números de línea cuentan el encabezado como línea 1.

**`super_a.csv`** (42 filas de datos)

| Línea | Problema | Resultado esperado |
|---|---|---|
| 36 | Copia exacta de la línea 4 (Fideos moñito) | Descartada: duplicado exacto |
| 7 y 37 | Mismo EAN (Azúcar), precio y fecha distintos | Queda la línea 37 (fecha más reciente); la 7 se descarta como versión anterior |
| 38 | Fecha `2024-13-01` (mes 13) | Rechazada: fecha inválida |
| 39 | Fecha vacía | Rechazada: fecha vacía |
| 40 | EAN con dígito verificador incorrecto | Rechazada: EAN inválido |
| 41 | EAN vacío | Rechazada: EAN vacío |
| 42 | Precio vacío | Rechazada: precio vacío |
| 43 | Precio negativo | Rechazada: precio no positivo |

Cuenta esperada: **42 = 34 cargadas + 6 rechazadas + 2 descartadas**.

**`super_b.csv`** (41 filas de datos)

| Línea | Problema | Resultado esperado |
|---|---|---|
| 36 | Copia exacta de la línea 2 (Sal fina) | Descartada: duplicado exacto |
| 37 | Copia exacta de la línea 12 (Arvejas) | Descartada: duplicado exacto |
| 38 | Fecha `31/02/2024` (no existe) | Rechazada: fecha inválida |
| 39 | Fecha vacía | Rechazada: fecha vacía |
| 40 | Precio `precio a confirmar` | Rechazada: precio no numérico |
| 41 | Fecha `2026-12-18`, en formato de otro origen | Rechazada: formato de fecha inesperado |
| 42 | EAN `7790000ABC123` (tiene letras) | Rechazada: EAN inválido |

Cuenta esperada: **41 = 34 cargadas + 5 rechazadas + 2 descartadas**.

**API del Súper C** (42 registros en `api_simulada/datos/super_c.json`). La API los
ordena por `actualizado_en` y EAN; como «línea» se usa la posición del registro en la
respuesta, contando todas las páginas.

| Registro | Problema | Resultado esperado |
|---|---|---|
| Harina de trigo (repetido) | Copia exacta de otro registro | Descartado: duplicado exacto |
| Azúcar con fecha `2026-12-01` | Mismo EAN que otro registro más reciente | Descartado: versión anterior |
| EAN `7790000000400` | Dígito verificador incorrecto | Rechazado: EAN inválido |
| Jabón de tocador | `precio: null` | Rechazado: precio vacío |
| Shampoo | Fecha `2026-02-30T12:00:00Z` | Rechazado: fecha inválida |
| Pasta dental | Precio `"1.799,00"` (formato de otro origen) | Rechazado: precio no numérico |

Cuenta esperada: **42 = 36 cargadas + 4 rechazadas + 2 descartadas**.

Además, todo el archivo del Súper B tiene montos con formato `1.234,50` y tildes y eñes (MAÍZ,
MOÑITO, ÑOQUIS) codificadas en Windows-1252: si se lee como UTF-8, falla o muestra
caracteres rotos.

## Reglas de limpieza

Están en `carrito/transformaciones.py` y `carrito/procesar.py`, y cada una tiene pruebas.

1. **Encoding:** cada origen declara su encoding y se lee con ese. No se intenta adivinar.
2. **EAN:** tiene que tener 13 dígitos y un dígito verificador válido. Si no, la fila se
   rechaza. El EAN es la identidad del producto; la descripción solo se usa para mostrar.
3. **Precio:** se interpreta según el formato del origen (punto decimal en Súper A;
   `1.234,50` en Súper B). Vacío, no numérico, cero o negativo se rechaza. Se guarda en
   centavos enteros (`1.234,50` → `123450`), leído con `Decimal` y nunca con `float`.
4. **Fecha:** cada origen tiene un único formato aceptado. Una fecha vacía, imposible
   (`31/02`, mes 13) o en otro formato se rechaza. No se acepta un formato alternativo
   porque una fecha como `05/06/2026` sería ambigua.
5. **Orden:** primero se valida cada fila; la deduplicación se hace solo entre las filas
   válidas. Una fila inválida siempre cuenta como rechazada, aunque esté repetida.
6. **Duplicados exactos:** una fila idéntica a otra del mismo archivo se descarta.
7. **Mismo EAN con datos distintos:** se conserva la fila con la fecha más reciente y la
   otra se descarta como versión anterior. Si las fechas son iguales, gana la última del
   archivo.
8. **Carga (upsert):** se guarda un precio por (comercio, EAN). Un precio reemplaza al
   guardado solo si su fecha es igual o más reciente. Si la base ya tiene uno más
   reciente, la fila se descarta con el motivo «la base tiene un precio más reciente».

## API simulada y reintentos

`GET /precios?cursor=&desde=` devuelve `{"datos": [...], "siguiente_cursor": ...}`. El
cursor es opaco (el offset codificado en base64) y es `null` en la última página. `desde`
filtra por `actualizado_en`. Con probabilidad `API_PROB_429`, la API responde `429 Too
Many Requests` con `Retry-After`.

El cliente (`carrito/cliente_api.py`) hace hasta 5 intentos por página. Ante un 429
espera los segundos de `Retry-After`; si no viene, espera 1, 2, 4 y 8 segundos. Cada
espera se muestra en consola. Si se agotan los intentos, la corrida termina con un
error claro y queda marcada como `fallida`. Los orígenes en archivo que ya se habían
cargado quedan guardados, y la próxima ejecución la retoma.

## Reanudar tras un corte

Si el proceso muere a mitad de una carga (se cierra la terminal, se corta la luz, se
mata el proceso), la próxima vez que se corre `python -m carrito cargar` **retoma la
misma corrida** y el resultado final es igual al de una carga sin cortes.

- Cada archivo se guarda en una sola transacción: precios, rechazos y conciliación. O
  queda todo o no queda nada. Al retomar, los archivos que ya tienen su conciliación en
  esa corrida se saltean.
- La API se descarga primero a una tabla intermedia (`staging_api`). Cada página se
  guarda **junto con el cursor de la siguiente**, en la misma transacción. Al retomar, se
  sigue desde ese cursor: ninguna página se pierde ni se guarda dos veces.
- Cuando la descarga está completa, los registros se validan, se deduplican y se cargan
  de una vez, igual que un archivo. Por eso un duplicado que cae en otra página se
  detecta igual que sin cortes.
- El informe y `rechazados.csv` se arman desde la base al final, así incluyen también lo
  que se guardó antes del corte.

Para probarlo a mano se puede cortar la carga después de N páginas de la API con
`CARRITO_CORTAR_DESPUES_DE_PAGINA=2 python -m carrito cargar` y volver a correrla sin la
variable. El script `scripts/demostrar_reanudacion.py` hace la prueba con un corte real
(mata el proceso) y compara contra una carga sin cortes.

## Carga incremental

La segunda corrida trae solo lo nuevo o cambiado:

- **Archivos:** cada fila cargada deja su huella (un hash SHA-256 del texto original de
  la fila). En la corrida siguiente, una fila con huella conocida que coincide con lo
  guardado va a «sin cambios» y no se vuelve a cargar. Si cambia cualquier campo, cambia
  la huella y la fila se carga. Si un precio cambia y después vuelve al valor anterior, su
  huella es conocida pero ya no coincide con lo guardado: también se carga. Las filas rechazadas no dejan huella: se vuelven a evaluar
  y siguen apareciendo en `rechazados.csv` hasta que el comercio las corrija.
- **API:** se guarda la fecha `actualizado_en` más nueva recibida (marca de agua). La
  corrida siguiente pide `desde` = marca − 1 hora. Ese margen de solapamiento evita
  perder registros que llegan con una fecha igual o apenas anterior a la marca; los que
  vuelven repetidos por el margen caen en «sin cambios» por su huella.
- `POST /simular-cambios` en la API agrega 3 precios nuevos y 1 producto nuevo
  (`api_simulada/datos/cambios.json`), para probar la carga incremental.

## Conciliación

Cada corrida verifica, por origen, que no se perdió ni se inventó ninguna fila:

- **Conteos:** filas de origen = cargadas + sin cambios + rechazadas + descartadas.
- **Sumas de control:** suma de montos de origen = la suma de esos cuatro grupos. Cada fila suma su monto tal como vino, aunque se rechace (un precio
  negativo resta). Si el monto no se puede leer (vacío, «precio a confirmar») suma 0, y
  el informe dice cuántas filas fueron así.

El informe marca cada origen con `CUADRA` o `NO CUADRA` y queda guardado en la tabla
`conciliacion` de la base. Las filas rechazadas van a `rechazados_<n>.csv` con el valor
original de cada campo, para buscarlas y corregirlas en el archivo de origen. Las
descartadas no van a ese archivo porque no hay nada que corregir: solo se cuentan.

## Comparador del carrito

`python -m carrito comparar <lista.csv>` lee una lista de compras (CSV con separador
`;` y columnas `ean;cantidad;producto`; la columna producto es solo para ubicarse) y
muestra, para cada súper, el total del carrito, la fecha de su precio más viejo y si
tiene todos los productos.

- Un súper al que le falta algún producto muestra «faltan N» con sus nombres y **no
  compite** por el más barato: su total no es comparable.
- «Conviene» es el súper completo más barato. El ahorro es la diferencia con el súper
  completo más caro.
- `--detalle` agrega el precio unitario de cada producto en cada súper.
- Si un EAN se repite en la lista, se suman las cantidades. Un EAN inválido o una
  cantidad que no es un entero mayor que 0 detienen el comando con la línea del error.

## Front web, separado del backend

El front (`front/`) está hecho con React y TypeScript. Node solo se usa para compilarlo:
el resultado son archivos estáticos que sirve nginx. No accede a la base: pide los datos
por HTTP a la API de consulta (`consulta/app.py`), que abre la base en modo solo lectura.
Son dos programas separados que se pueden levantar, cambiar y reemplazar por separado.

La lista de compras se guarda en el navegador, tiene modo claro y oscuro y se adapta al
celular. Los totales y qué súper conviene los calcula siempre el backend. Detalle en
[docs/etapas/etapa-8.md](docs/etapas/etapa-8.md).

| Pestaña | Qué muestra | Endpoint |
|---|---|---|
| Comparar carrito | Buscador y lista de compras → total por súper, faltantes, el más barato y el ahorro | `POST /comparar` |
| Precios por producto | Precio y fecha de cada producto en cada súper; con ★, el más bajo | `GET /productos` |
| Corridas | Conciliación de cada corrida, con CUADRA / NO CUADRA | `GET /corridas` |
| Rechazados | Filas rechazadas de la corrida elegida, con el dato original y el motivo | `GET /corridas/{n}/rechazos` |

`POST /comparar` usa el mismo código que `python -m carrito comparar`, así que la
página y la consola dan el mismo resultado. La API solo acepta pedidos del navegador
desde la dirección del front (CORS, variable `CONSULTA_ORIGEN_FRONT`).

## Decisiones importantes

El registro completo, con alternativas descartadas, está en
[docs/decisiones.md](docs/decisiones.md). Las principales:

1. **Cada origen declara su formato** (encoding, separador, columnas, formato de precio
   y fecha) en `carrito/origenes.py`. No se adivina el encoding y cada origen acepta un
   solo formato de fecha: `05/06/2026` sería ambiguo.
2. **Montos en centavos enteros, leídos con `Decimal`**, nunca con `float`. Así las
   sumas de control cuadran al centavo. Por eso la API manda el precio como texto.
3. **Se valida antes de deduplicar,** y cada fila termina en un solo grupo: cargada, sin
   cambios, rechazada o descartada. Eso es lo que hace que la conciliación cuadre.
4. **Upsert por (comercio, EAN) que solo acepta fechas iguales o más nuevas,** para que
   un archivo viejo no pise un precio más reciente.
5. **La API se descarga a una tabla intermedia,** una página por transacción junto con
   el cursor de la siguiente, y se procesa recién completa. Así un corte nunca deja
   páginas a medias y la deduplicación da lo mismo con o sin cortes.
6. **Incremental con dos técnicas:** huella por fila para los archivos (llegan enteros
   cada vez) y marca de agua con 1 hora de margen para la API (puede filtrar en el
   servidor). Lo que vuelve por el margen cae en «sin cambios».
7. **Un súper con faltantes no compite** por el más barato: su total no es comparable.
8. **Front y backend separados:** página en React que lee una API de solo
   lectura (SQLite en `mode=ro`, CORS solo para el front).
9. **Biblioteca estándar siempre que alcanza** (`csv`, `sqlite3`, `decimal`,
   `argparse`). Dependencias del backend: FastAPI, uvicorn, httpx y pytest. Del front:
   React; Vite, TypeScript y Vitest solo para compilar y probar.

## Qué dejé para después

Dividir la compra entre dos comercios, equivalentes de otra marca, unificar productos
sin EAN por nombre, app móvil, más comercios y ciudades, actualización programada
(hoy la carga corre una vez por `docker compose up` o a mano) y alertas de precio.
También: migraciones del esquema de la base (hoy, ante un cambio de esquema, se borra
`salida/`) y autenticación en la API de consulta.

## Origen de la idea

La idea nace de Mayorista Claro, un comparador de precios mayoristas del NEA escrito en Go
en un proyecto en equipo en el que participé. Este repositorio **no reutiliza su código**:
es una implementación nueva, enfocada en el pipeline de datos. El diseño de la página toma
ideas de su front (buscador, «Mi lista» al costado, recomendación destacada, modo oscuro),
también con código propio.

## Documentación del proceso

- [MANUAL.md](MANUAL.md): manual para quien no programa, con capturas.
- [docs/etapas/](docs/etapas/): qué se hizo en cada etapa y qué hace cada archivo.
- [docs/decisiones.md](docs/decisiones.md): decisiones técnicas con su motivo.
- [docs/uso_ia.md](docs/uso_ia.md): registro del uso de IA.

## Uso de IA

**Herramienta:** Claude Code (modelos Claude Opus 5.5 y 5.6), la única IA usada en el proyecto.

**Para qué:** proponer la estructura del repositorio y los datos de prueba sucios,
escribir el código y las pruebas de cada etapa y redactar la documentación (`docs/`,
este README y el MANUAL).

**Cómo se trabajó:** por etapas. Antes de cada etapa, la IA presentó las decisiones
técnicas con alternativas y una recomendación, y no avanzó hasta que las confirmé (están
marcadas en [docs/decisiones.md](docs/decisiones.md)). Cada etapa quedó explicada archivo
por archivo en `docs/etapas/`, para revisarla y poder defender el código.

**Un ejemplo de algo que me propuso y corregí:** para la página web, la IA recomendó HTML y
JavaScript sin frameworks y descartó React por sumar Node y más código (D17). Primero lo
acepté; después decidí cambiarla por un front en React, tomando como
referencia el de Mayorista Claro. El backend no se tocó, porque front y backend ya estaban
separados. El registro completo está en [docs/uso_ia.md](docs/uso_ia.md).
