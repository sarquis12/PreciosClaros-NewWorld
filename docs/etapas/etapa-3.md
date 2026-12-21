# Etapa 3: carga en SQLite, conciliación y rechazados

**Objetivo:** que el resultado de la limpieza quede guardado en una base, que cada
corrida demuestre con números que no perdió ninguna fila (conciliación) y que quien
manda los archivos sepa qué filas corregir (rechazados).

## Cómo fluye una corrida

```
python -m carrito cargar
  └─ cargar()                                  carrito/cargar.py
       ├─ iniciar_corrida  -> corridas: id=n, estado 'en curso'
       ├─ por cada origen (super_a, super_b):
       │    ├─ procesar_origen   -> válidas, rechazadas, descartadas, sumas
       │    └─ una transacción:
       │         ├─ upsert de cada válida (si la base tenía algo más nuevo -> descartada)
       │         └─ fila de conciliación del origen
       ├─ salida/rechazados_n.csv
       ├─ salida/informe_n.txt (y se imprime)
       └─ terminar_corrida -> estado 'completa'
```

## Qué hace cada archivo

### `carrito/transformaciones.py` (cambio)
`parsear_precio` se dividió en dos: `texto_a_centavos` solo lee el número (acepta cero y
negativos) y `parsear_precio` le agrega la regla «mayor que cero». Se agregó
`monto_de_control`, que usa `texto_a_centavos` para saber cuánto aporta cada fila a la
suma de control, aunque la fila se rechace. Si no se puede leer devuelve `None`.

### `carrito/procesar.py` (cambio)
`Resultado` suma `suma_origen` y `filas_sin_monto`, y cada `Rechazo` guarda su
`monto_control`. Se calculan mientras se leen las filas.

### `carrito/base.py`
Esquema y escritura en SQLite (módulo `sqlite3` de la biblioteca estándar).

- `precios`: clave primaria `(comercio, ean)`, así es imposible tener dos precios del
  mismo producto en el mismo súper. `CHECK (precio_centavos > 0)` es una segunda red de
  seguridad por si alguna regla fallara.
- `UPSERT_PRECIO`: `INSERT ... ON CONFLICT DO UPDATE ... WHERE excluded.fecha_precio >=
  precios.fecha_precio`. `excluded` es la fila que se intentó insertar. Si el `WHERE` es
  falso, SQLite no hace nada y `rowcount` vale 0: así `guardar_precio` sabe que la base
  tenía un precio más reciente.
- La fecha se guarda como texto `AAAA-MM-DD`: ordenado como texto da el mismo orden que
  como fecha, por eso la comparación `>=` funciona.
- `with conexion:` abre una transacción: si todo sale bien confirma (commit); si hay una
  excepción, deshace (rollback).

### `carrito/conciliacion.py`
- `calcular`: arma los conteos y sumas de un origen.
- `cuadra`: verifica las dos igualdades (conteos y sumas).
- `texto_informe`: el informe en texto, con montos en formato argentino (`pesos`).
- `escribir_rechazados`: el CSV con `encoding="utf-8-sig"` (agrega el BOM) y `;`.
  Escribe los valores originales, no los limpios, para encontrarlos en el archivo.

### `carrito/cargar.py`
Orquesta la corrida (ver diagrama). Recibe las rutas como parámetros para que las
pruebas usen una carpeta temporal y no toquen `salida/`.

### `carrito/__main__.py`
Permite correr `python -m carrito cargar`. Usa `argparse`, que viene con Python.
Opciones: `--base` (ruta del SQLite) y `--salida` (carpeta de informes).

### Tests nuevos
- `tests/test_base.py`: el upsert inserta, no duplica, actualiza con fecha más reciente
  o igual, y no pisa con una más vieja.
- `tests/test_conciliacion.py`: formato de pesos, `cuadra` detecta diferencias, corrida
  completa (68 precios, todo cuadra, suma de rechazadas calculada a mano), el CSV tiene
  BOM, 11 filas y tildes correctas, la segunda corrida no duplica, y un precio más nuevo
  en la base hace que la fila se descarte y la conciliación siga cuadrando.

## Cómo verificarlo

```bash
python -m carrito cargar
python -m pytest -v          # 57 passed
```

Salida esperada (las sumas se pueden recalcular a mano con los CSV):

```
Origen: super_a   [CUADRA]
                   filas      suma de montos
  origen              42         $ 82.094,49
  cargadas            34         $ 73.463,10
  rechazadas           6          $ 6.478,69
  descartadas          2          $ 2.152,70
  filas sin monto legible (suman $ 0): 1
```

`$ 6.478,69` = 2.884 + 2.369 + 710,69 + 3.296 − 2.781 (el precio negativo resta; la
fila sin precio suma 0).

Para mirar la base: `sqlite3 salida/carrito.db "SELECT * FROM conciliacion"`.

## Ideas para el cambio en vivo

- Agregar una columna al informe (por ejemplo, el porcentaje de rechazadas): `texto_informe`.
- Cambiar la regla del upsert para que siempre gane lo último cargado: sacar el `WHERE`.
- Agregar el nombre del archivo de origen a `rechazados.csv`: `COLUMNAS_RECHAZADOS` y `escribir_rechazados`.

## Preguntas probables en la defensa

- *¿Qué pasa si corro dos veces?* Las mismas filas actualizan las mismas claves: siguen
  68 precios. Se suma una corrida nueva con su propio informe.
- *¿Por qué una transacción por origen?* Para que precios y conciliación queden juntos:
  si el proceso se corta a mitad de un origen, no queda nada de ese origen a medias.
- *¿Por qué la suma de control usa el monto aunque la fila se rechace?* Porque el
  objetivo es demostrar que el total del archivo se repartió completo entre los tres
  grupos. Si las rechazadas no sumaran, el total no cuadraría.
