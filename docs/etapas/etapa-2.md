# Etapa 2: transformaciones y tests

**Objetivo:** convertir en código las reglas de limpieza escritas en el README y probar
que cada fila sucia termina donde las tablas del README dicen. Todavía no se escribe en
ninguna base: el resultado queda en memoria y la carga llega en la etapa 3.

## Cómo fluye una fila

```
archivo CSV ──leer_filas──> fila con nombres comunes ──validar_fila──> Precio
  (encoding y separador        {ean, descripcion,           │
   según el origen)             precio, fecha}              └─ ErrorDeDato ──> Rechazo (con motivo)

lista de Precio válidos ──deduplicar──> validas  +  descartadas (duplicado exacto / versión anterior)
```

Cada fila de origen termina en exactamente un grupo, así que siempre se cumple:
**filas de origen = válidas + rechazadas + descartadas**.

## Qué hace cada archivo

### `carrito/origenes.py`
Describe cómo es el archivo de cada comercio: ruta, encoding, separador, qué columna del
archivo corresponde a cada campo común y en qué formato vienen precio y fecha. Es el
único lugar donde aparece «Windows-1252» o «punto y coma». Para sumar un comercio con
CSV se agrega una entrada en `ORIGENES`, sin tocar las reglas.

### `carrito/transformaciones.py`
Las reglas, una función por campo. Cada una recibe texto y devuelve el valor limpio o
lanza `ErrorDeDato("motivo")`. El motivo es el texto que va a ir a `rechazados.csv`.

- `validar_ean`: vacío → «EAN vacío»; no son 13 dígitos → «debe tener 13 dígitos»;
  verificador mal → «dígito verificador incorrecto». El cálculo del verificador está en
  `digito_verificador_ean13`: pesos alternados 1 y 3, y lo que falta para la decena.
- `parsear_precio`: primero comprueba con una expresión regular que el texto tenga la
  forma del origen (así `1.234,50` no se acepta en Súper A), después lo convierte con
  `Decimal` a centavos. Cero o negativo → «precio no positivo».
- `parsear_fecha`: dos pasos. Si el texto no tiene la forma del origen → «formato de
  fecha inesperado». Si la tiene pero la fecha no existe (31/02, mes 13) → «fecha
  inválida»; esto lo detecta `date()` de Python al construirla.
- `normalizar_descripcion`: saca espacios sobrantes. No cambia mayúsculas porque la
  descripción solo se muestra; el producto se identifica por EAN.

### `carrito/procesar.py`
Une todo para un archivo.

- `leer_filas`: abre el archivo con el encoding del origen y `newline=""` (para que el
  módulo `csv` maneje los CRLF), verifica que estén las columnas esperadas y devuelve
  cada fila con los nombres comunes y su número de línea.
- `validar_fila`: aplica las cuatro reglas. Si una falla, la fila se rechaza con ese
  motivo (el primero que falla, en orden EAN, precio, fecha).
- `deduplicar`: dos pasadas. La primera saca los duplicados exactos. La segunda elige,
  para cada EAN, la fila de fecha más reciente; con `>=` ante un empate gana la última.
- `procesar_origen`: arma el `Resultado` con `filas_origen`, `validas`, `rechazadas` y
  `descartadas`.

### `tests/test_transformaciones.py`
Una prueba por regla, con casos buenos y malos. Incluye `0.29` (que con `float` perdería
un centavo) y el 29 de febrero en año bisiesto y no bisiesto.

### `tests/test_procesar.py`
Procesa los dos archivos reales y compara contra las tablas del README: cuentas
`42 = 34 + 6 + 2` y `41 = 34 + 5 + 2`, y el motivo de cada línea sucia. También prueba
que leer `super_b.csv` como UTF-8 falla (el encoding importa) y la deduplicación con
datos armados a mano (empate de fechas, fecha más reciente que aparece antes).

### `requirements.txt` y `pytest.ini`
`pytest` es la única dependencia por ahora. `pytest.ini` le dice a pytest dónde están
las pruebas y que la raíz del repo esté en el `PYTHONPATH` para poder importar `carrito`.

## Cómo verificarlo

```bash
pip install -r requirements.txt
python -m pytest -v
# 42 passed
```

Para ver el resultado de un archivo a mano:

```bash
python -c "
from carrito.origenes import ORIGENES
from carrito.procesar import procesar_origen
r = procesar_origen(ORIGENES['super_b'])
print(r.filas_origen, len(r.validas), len(r.rechazadas), len(r.descartadas))
for x in r.rechazadas: print(x.linea, x.motivo)
"
```

## Ideas para el cambio en vivo

Cambios chicos que esta estructura permite hacer rápido:

- Aceptar precios con 3 decimales o con signo `$`: se toca solo `parsear_precio` y su test.
- Agregar un tercer CSV con otro formato: una entrada nueva en `ORIGENES`.
- Rechazar fechas futuras: una línea en `parsear_fecha` con un motivo nuevo.

## Preguntas probables en la defensa

- *¿Por qué centavos enteros?* Porque `float` es binario y no representa exacto 0,10 o
  0,29. Sumando cientos de precios, el total puede diferir en centavos y la conciliación
  no cuadraría.
- *¿Por qué validar antes de deduplicar?* Para que cada fila caiga en un solo grupo con
  un motivo claro. Si se deduplicara antes, una fila inválida repetida contaría una vez
  como descartada y otra como rechazada.
- *¿Por qué una expresión regular antes de `Decimal`?* `Decimal` acepta cosas como
  `1E3` o `NaN`. La regex asegura que el texto tenga exactamente la forma del origen.
