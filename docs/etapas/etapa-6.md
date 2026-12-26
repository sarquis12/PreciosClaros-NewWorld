# Etapa 6: carga incremental y comparador del carrito

**Objetivo:** que la segunda corrida traiga solo lo nuevo o cambiado (punto 5 del
núcleo) y que la persona pueda usar los datos: cargar su lista de compras y ver en qué
súper le conviene el carrito completo (la idea del proyecto).

## Carga incremental: cómo fluye una fila en la segunda corrida

```
fila del archivo ─> validar ─> deduplicar ─> ¿huella conocida e igual a lo guardado?
                                                ├─ sí ─> «sin cambios» (no se carga)
                                                └─ no ─> upsert ─> se guarda su huella

API:  marca de agua (2026-12-18T16:56:00Z) − 1 h ──> GET /precios?desde=2026-12-18T15:56:00Z
      llegan 2 registros ya conocidos (sin cambios) + los cambios nuevos (se cargan)
```

## Qué hace cada archivo

### `carrito/procesar.py` (cambio)
- `huella(comercio, fila)`: SHA-256 del texto original de los cuatro campos. Es como una
  «firma» de la fila: si cambia un carácter, cambia la firma.
- `procesar_filas` recibe `huellas_conocidas` y `vigentes` (lo que hay guardado). Una
  fila va a `sin_cambios` si su huella es conocida y coincide con lo guardado.
- La huella sola no alcanza: si un precio pasa de 1493,50 a 1550 y vuelve a 1493,50 con la
  misma fecha, la fila tiene huella conocida pero la base dice 1550. Hay que cargarla.
- Se deduplica con todas las filas, también las conocidas. Si no, con dos precios del
  mismo EAN y la misma fecha, la fila perdedora pisaría a la ganadora en la corrida
  siguiente.

### `carrito/base.py` (cambio)
- Tabla `huellas (comercio, huella)`: las filas ya cargadas.
- `leer_vigentes`: lo guardado de un comercio, para comparar con lo que llega.
- Tabla `marcas_agua (comercio, valor)`: la fecha más nueva recibida de la API. El
  upsert solo la deja avanzar (`WHERE excluded.valor > marcas_agua.valor`).
- `conciliacion` suma las columnas `sin_cambios` y `suma_sin_cambios`.

### `carrito/conciliacion.py` (cambio)
La cuenta ahora tiene cuatro grupos: cargadas + sin cambios + rechazadas + descartadas.
El informe muestra la fila «sin cambios».

### `carrito/cargar.py` (cambio)
- Lee las huellas y los precios vigentes del comercio antes de procesar, y `guardar_origen` guarda las de las
  filas cargadas en la misma transacción.
- `calcular_desde`: marca de agua menos `MARGEN` (1 hora).
- `nueva_marca_agua`: la fecha más nueva entre los registros con fecha válida (así el
  `2026-02-30` del Shampoo no rompe nada).
- `descargar_api` pide `desde` y avisa «carga incremental, pidiendo cambios desde ...».

### `api_simulada/app.py` y `api_simulada/datos/cambios.json`
`POST /simular-cambios` agrega los 4 registros de `cambios.json` (arroz, yerba y aceite
con precio nuevo, y el jabón de tocador, que antes venía con precio `null`), todos con
fecha 2026-12-21. Las versiones viejas quedan, como un historial. Aplicarlo dos veces no
hace nada.

### `carrito/comparador.py`
- `leer_lista`: lee el CSV con `utf-8-sig` (acepta el BOM que agrega Excel), valida
  cada EAN con la misma regla del pipeline y que la cantidad sea un entero mayor que 0.
  Un error indica la línea.
- `comparar`: para cada súper de la base, busca el precio de cada producto, suma
  precio × cantidad, anota los faltantes y la fecha más vieja. Ordena: primero los
  completos, del más barato al más caro; después los incompletos.
- `conclusion`: el más barato y el más caro entre los completos.
- `texto_comparacion`: la tabla, el detalle opcional y la conclusión («Conviene» y
  «Ahorro»). Contempla que haya uno solo completo o ninguno.

### `carrito/__main__.py` (cambio)
Nuevo comando `comparar <lista> [--base] [--detalle]`, con mensajes claros si no
existe la base, no existe la lista o la lista tiene errores.

### `datos/lista_ejemplo.csv`
11 productos, 20 unidades. Incluye arroz, que el Súper B no tiene (sus filas de arroz no
existen en el archivo), para mostrar el caso «faltan 1».

### `scripts/demostrar_incremental.py`
Copia `datos/` a `salida/demo_incremental/`, levanta la API, hace la corrida 1, cambia
las copias de los CSV (respetando Windows-1252 y CRLF en el Súper B), llama a
`/simular-cambios` y muestra el informe de la corrida 2.

### Tests nuevos
- `tests/test_incremental.py`: segunda corrida sin cambios (nada cargado; las cuentas por
  origen), los rechazados siguen apareciendo, archivos modificados traen solo lo
  cambiado, la API con cambios trae 4 registros y mueve la marca de agua, el jabón que
  estaba rechazado ahora se carga, `/simular-cambios` es idempotente y el cálculo de
  `desde` (incluido el cambio de mes).
- `tests/test_comparador.py`: lista de ejemplo, EAN repetido, errores de la lista,
  totales, orden, faltantes, fecha más vieja, ahorro, uno solo completo y ninguno completo.

## Cómo verificarlo

```bash
python -m pytest -v                         # 95 passed
python scripts/demostrar_incremental.py     # corrida 2: «sin cambios» en los tres orígenes

uvicorn api_simulada.app:app --port 8000    # en otra terminal
python -m carrito cargar
python -m carrito comparar datos/lista_ejemplo.csv
curl -X POST http://localhost:8000/simular-cambios
python -m carrito cargar                    # trae solo los cambios
python -m carrito comparar datos/lista_ejemplo.csv   # el total del Súper C subió
```

Salida esperada de la segunda corrida sin cambios en los archivos, Súper A:
`42 = 0 cargadas + 35 sin cambios + 6 rechazadas + 1 descartada`. La descartada es el
azúcar viejo (línea 7): como nunca se cargó, no tiene huella; se vuelve a evaluar y se
descarta porque el archivo tiene una versión más reciente (línea 37).

## Ideas para el cambio en vivo

- Cambiar el margen de la API: `MARGEN` en `cargar.py` y el test de `calcular_desde`.
- Que el comparador muestre también la diferencia en porcentaje.
- Que un súper incompleto sí compita si le falta un solo producto (cambiar `conclusion`).
- Agregar en el comparador la columna «cuántos productos tiene» de la lista.

## Preguntas probables en la defensa

- *¿Por qué hash por fila y no la fecha del archivo?* Los archivos no traen una marca de
  qué cambió: llega el archivo entero de nuevo. Comparar fila por fila contra lo ya
  cargado es la forma de saber qué es nuevo sin depender del comercio.
- *¿Por qué la API usa marca de agua y no hash?* Porque la API sí puede filtrar en el
  servidor (`desde`): pedir solo lo nuevo ahorra pedidos y 429. El hash se usa además
  para lo que vuelve por el margen.
- *¿Para qué el margen?* Si un registro se carga en el origen con la misma fecha que la
  marca (o con un reloj atrasado) mientras se descargaba, pedir exactamente `> marca` lo
  perdería para siempre. Pedir una hora más y descartar lo repetido es más seguro.
- *¿Por qué un súper con faltantes no compite?* Su total es más bajo porque le faltan
  cosas, no porque sea más barato. Compararlo engañaría a la persona.
