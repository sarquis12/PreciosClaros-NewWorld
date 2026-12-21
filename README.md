# Carrito Justo *(nombre provisorio)*

> **Estado:** etapa 3 de 8. Los dos archivos se limpian, se cargan en SQLite y cada
> corrida deja un informe de conciliación y un archivo de rechazados. Todavía faltan la
> API del tercer súper, la reanudación, la carga incremental, el comparador y el
> `docker compose up`: se agregan en las próximas etapas.

## Cómo correrlo (por ahora)

Requiere Python 3.12 o superior.

```bash
pip install -r requirements.txt
python -m carrito cargar      # carga los precios y muestra el informe
python -m pytest              # corre las pruebas
```

Cada corrida genera, dentro de `salida/`:

| Archivo | Contenido |
|---|---|
| `carrito.db` | Base SQLite con los precios vigentes, las corridas y su conciliación |
| `informe_<n>.txt` | Informe de conciliación de la corrida `n` (el mismo que se muestra en consola) |
| `rechazados_<n>.csv` | Una fila por cada fila rechazada, con el motivo. Separador `;`, UTF-8 con BOM (abre bien en Excel) |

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

## Estructura actual

```
PreciosClaros-NewWorld/
├── README.md
├── .gitignore
├── .gitattributes          # Git no toca los bytes de los CSV de entrada
├── requirements.txt        # dependencias (por ahora solo pytest)
├── pytest.ini
├── carrito/
│   ├── origenes.py         # cómo es el archivo de cada comercio (encoding, columnas, formatos)
│   ├── transformaciones.py # reglas por campo: EAN, precio, fecha, descripción
│   ├── procesar.py         # lee un archivo, valida cada fila y deduplica
│   ├── base.py             # esquema SQLite y upsert por (comercio, EAN)
│   ├── conciliacion.py     # informe de conciliación y rechazados.csv
│   ├── cargar.py           # proceso de carga completo de una corrida
│   └── __main__.py         # comandos de consola: python -m carrito ...
├── tests/
│   ├── test_transformaciones.py
│   ├── test_procesar.py    # comprueba las tablas de datos sucios de este README
│   ├── test_base.py        # upsert
│   └── test_conciliacion.py
├── docs/                   # documentación del proceso: etapas, decisiones, uso de IA
└── datos/
    ├── catalogo.csv        # los 40 productos del MVP, identificados por EAN
    └── entrada/
        ├── super_a.csv     # Súper A: UTF-8, separador coma
        └── super_b.csv     # Súper B: Windows-1252, separador punto y coma, CRLF
```

El tercer supermercado (Súper C) llega por una API simulada que se agrega en la etapa 4.

## Fuentes de datos

Los comercios y los EAN son **ficticios**: los EAN usan el prefijo argentino 779 y
tienen dígito verificador válido, pero no corresponden a productos reales.

| Origen | Formato | Encoding | Separador | Precio | Fecha |
|---|---|---|---|---|---|
| Súper A | `super_a.csv` | UTF-8 | `,` | `1019.70` (punto decimal) | `AAAA-MM-DD` |
| Súper B | `super_b.csv` | Windows-1252 | `;` | `1.234,50` (punto de miles, coma decimal) | `DD/MM/AAAA` |
| Súper C | API (etapa 4) | JSON / UTF-8 | — | — | — |

Cada archivo usa nombres de columna distintos, como pasa con exportaciones reales:

- Súper A: `ean,descripcion,precio,actualizado`
- Súper B: `EAN;Descripción;Precio;Fecha Actualización`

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

Además, todo el archivo tiene montos con formato `1.234,50` y tildes y eñes (MAÍZ,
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

## Conciliación

Cada corrida verifica, por origen, que no se perdió ni se inventó ninguna fila:

- **Conteos:** filas de origen = cargadas + rechazadas + descartadas.
- **Sumas de control:** suma de montos de origen = suma cargadas + suma rechazadas +
  suma descartadas. Cada fila suma su monto tal como vino, aunque se rechace (un precio
  negativo resta). Si el monto no se puede leer (vacío, «precio a confirmar») suma 0, y
  el informe dice cuántas filas fueron así.

El informe marca cada origen con `CUADRA` o `NO CUADRA` y queda guardado en la tabla
`conciliacion` de la base. Las filas rechazadas van a `rechazados_<n>.csv` con el valor
original de cada campo, para buscarlas y corregirlas en el archivo de origen. Las
descartadas no van a ese archivo porque no hay nada que corregir: solo se cuentan.

## Qué queda para después del MVP

Dividir la compra entre dos comercios, equivalentes de otra marca, unificar productos sin
EAN por nombre, interfaz web o móvil, más comercios y ciudades, actualización programada y
alertas.

## Origen de la idea

La idea nace de Mayorista Claro, un comparador de precios mayoristas del NEA escrito en Go
en un proyecto en equipo en el que participé. Este repositorio **no reutiliza su código**:
es una implementación nueva, enfocada en el pipeline de datos.

## Documentación del proceso

La carpeta [`docs/`](docs/README.md) registra cómo se construyó el proyecto:

- [`docs/etapas/`](docs/etapas/): qué se hizo en cada etapa y qué hace cada archivo.
- [`docs/decisiones.md`](docs/decisiones.md): decisiones técnicas, tomadas y pendientes.
- [`docs/uso_ia.md`](docs/uso_ia.md): registro de propuestas de la IA corregidas.

El manual para quien no programa (`MANUAL.md`) se agrega en la etapa 7.

## Uso de IA

*(Se completa en la etapa 7 a partir de [`docs/uso_ia.md`](docs/uso_ia.md).)*
