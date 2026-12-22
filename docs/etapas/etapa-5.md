# Etapa 5: reanudar tras un corte sin duplicar

**Objetivo (punto 4 del núcleo):** si el proceso muere a mitad de una carga y se vuelve
a correr, el resultado tiene que ser igual al de una carga sin cortes, sin perder ni
duplicar nada. Y hay que demostrarlo.

## La idea central

Un corte puede pasar en cualquier instrucción. Lo único que sobrevive es lo que ya se
confirmó (commit) en SQLite. Entonces:

1. Todo avance se guarda en transacciones, y cada transacción deja la base en un estado
   del que se puede seguir.
2. Junto con cada avance se guarda **por dónde seguir**: para un archivo, su fila de
   conciliación (si está, el archivo terminó); para la API, el cursor de la siguiente
   página.
3. Al arrancar, el proceso mira si hay una corrida sin terminar y sigue desde ahí.

```
corrida 1  ─ super_a ✔ (1 transacción) ─ super_b ✔ (1 transacción) ─ super_c:
                                                      página 1 + cursor ✔
                                                      página 2 + cursor ✔
                                                      página 3 ✘  <- kill
volver a correr:
  "Retomando corrida 1"  super_a: se saltea · super_b: se saltea
                         super_c: sigue desde el cursor guardado (página 3)
                         descarga completa -> procesar y cargar (1 transacción)
                         informe y rechazados desde la base
```

## Qué hace cada archivo

### `carrito/base.py` (cambio)
Tablas nuevas:

- `rechazos`: las filas rechazadas de cada corrida. Se guardan en la misma transacción
  que los precios de su origen.
- `staging_api`: los registros de la API tal como llegaron (el JSON en texto), numerados
  por posición.
- `progreso_api`: el `siguiente_cursor` y si la descarga está `completa`.

Funciones nuevas:

- `corrida_pendiente`: la última corrida si no está `completa`.
- `origen_guardado`: si un origen ya tiene conciliación en la corrida.
- `guardar_pagina`: **la pieza clave**. Inserta la página en `staging_api` y actualiza
  el cursor en `progreso_api` dentro del mismo `with conexion:`. Si el proceso muere antes
  del commit, no queda ni la página ni el cursor nuevo, y al retomar se vuelve a pedir
  esa página. Si muere después, quedan las dos cosas y se sigue con la próxima.
- `leer_progreso`, `leer_staging`, `guardar_rechazos`, `leer_rechazos`, `leer_conciliacion`.

### `carrito/cargar.py` (cambio)
- Al empezar busca una corrida pendiente; si la hay, la reabre y avisa «Retomando
  corrida n».
- Saltea los orígenes que ya tienen conciliación en esa corrida.
- `descargar_api`: lee el progreso, sigue desde el cursor guardado y guarda cada página
  con `guardar_pagina`. Con `cortar_despues_de_pagina` lanza `CorteSimulado` después de
  guardar la página N (solo para probar).
- Cuando la descarga está completa, procesa los registros de `staging_api` con las mismas
  reglas y los guarda con `guardar_origen`, como un archivo.
- El informe y `rechazados.csv` se arman leyendo la base al final.

### `carrito/conciliacion.py` (cambio)
`escribir_rechazados` ahora recibe las filas de la tabla `rechazos`.

### `carrito/__main__.py` (cambio)
Lee `CARRITO_CORTAR_DESPUES_DE_PAGINA` para poder provocar un corte desde la consola, y
muestra «CORTE: ... Volvé a correr el comando para retomar».

### `carrito/verificacion.py`
`foto_de_la_base` lee precios, conciliación, rechazos y el estado de las corridas, sin
horarios. `diferencias` dice qué partes no coinciden entre dos fotos.

### `scripts/demostrar_reanudacion.py`
La demostración con un corte real. Levanta la API (páginas de 5 y 30 % de 429 para que
tarde), hace una carga sin cortes, empieza otra y la **mata** (`kill`) en cuanto guardó
alguna página de la API. Muestra el estado de la base, vuelve a correr la carga y
compara las dos. Funciona en Windows y Linux (`proceso.kill()` usa el mecanismo de
cada sistema).

### `tests/test_reanudacion.py`
- Corte después de la página 1, 2, 3 y 4 de la API (con 429 de por medio): la base queda
  con la corrida pendiente y 10 × N registros en staging; al retomar, todo coincide con
  la carga sin cortes, incluido el archivo `rechazados_1.csv` byte por byte.
- Dos cortes seguidos y después la carga completa.
- Corte en medio de la transacción del Súper B: no queda ningún precio del Súper B (la
  transacción se deshizo entera) y al retomar coincide.
- Una corrida `fallida` porque la API agotó los reintentos se retoma y coincide.
- Una corrida completa no se retoma: la siguiente es la corrida 2.

## Cómo verificarlo

```bash
python -m pytest tests/test_reanudacion.py -v      # 8 passed
python scripts/demostrar_reanudacion.py            # termina con "IGUALES"

# A mano, con la API levantada en otra terminal:
CARRITO_CORTAR_DESPUES_DE_PAGINA=2 python -m carrito cargar    # termina con CORTE
python -m carrito cargar                                       # "Retomando corrida 1"
```

En PowerShell la variable se pone así: `$env:CARRITO_CORTAR_DESPUES_DE_PAGINA=2`, y se
borra con `Remove-Item Env:CARRITO_CORTAR_DESPUES_DE_PAGINA`.

## Ideas para el cambio en vivo

- Mostrar en el informe si la corrida fue retomada: agregar una columna `retomada` a
  `corridas` y ponerla en 1 en `reabrir_corrida`.
- Borrar `staging_api` después de procesarla: un `DELETE` dentro de la transacción de
  `guardar_origen`.
- Cortar también entre archivos (por ejemplo, después de `super_a`).

## Preguntas probables en la defensa

- *¿Qué pasa si se corta justo entre guardar la página y guardar el cursor?* No puede
  pasar: se guardan en la misma transacción. SQLite confirma las dos o ninguna.
- *¿Por qué no cargar los precios página por página?* Porque la deduplicación necesita
  ver todos los registros: el azúcar viejo y el nuevo pueden caer en páginas distintas.
  Cargando por página, el viejo contaría como cargado y después se pisaría, y los conteos
  no serían iguales a los de una carga sin cortes.
- *¿Y si los datos de la API cambian entre el corte y la reanudación?* Se sigue desde el
  cursor; lo que cambió lo trae la siguiente corrida incremental (etapa 6).
- *¿Cómo sabés que no duplica?* La tabla `precios` tiene clave (comercio, EAN) y
  `staging_api` clave (corrida, comercio, posición): la base misma impide duplicar. Y la
  prueba compara contra una carga sin cortes.
