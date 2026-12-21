# Etapa 1: estructura, README inicial y datos sucios

**Objetivo:** dejar el repositorio con los datos de entrada que el pipeline va a tener
que limpiar, y con las reglas de limpieza escritas *antes* de programarlas. Todavía no
hay código.

## Qué hace cada archivo

### `README.md`
Presenta el problema, la idea, las fuentes de datos, la lista de datos sucios con su
resultado esperado y las reglas de limpieza. Las reglas están escritas como diseño: en
la etapa 2 se convierten en código y en tests, y cada test va a corresponder a una fila
de las tablas de datos sucios.

### `.gitattributes`
Una sola regla: `datos/entrada/*.csv -text`. Le dice a Git que trate los CSV de entrada
como bytes. Sin esto, Git en Windows (con `core.autocrlf`) podría convertir los finales
de línea de `super_b.csv` y el archivo dejaría de ser el «archivo sucio» que el reto pide.

### `.gitignore`
Excluye lo que se regenera en cada corrida: caché de Python, entorno virtual, la base
SQLite (`*.db`) y la carpeta `salida/` (donde van a ir el informe y los rechazados).

### `datos/catalogo.csv`
Los 40 productos del MVP: `ean,producto,presentacion`. Es la lista de referencia. Los
EAN son ficticios (prefijo argentino 779) pero tienen dígito verificador válido, así la
validación del EAN es real y no un chequeo de largo.

### `datos/entrada/super_a.csv`
Exportación del Súper A. UTF-8, separador coma, precio con punto decimal (`1019.70`),
fecha `AAAA-MM-DD`. 42 filas de datos: 34 buenas, 2 descartables y 6 rechazables.

### `datos/entrada/super_b.csv`
Exportación del Súper B. **Windows-1252**, separador punto y coma, finales de línea CRLF,
montos `1.234,50`, fecha `DD/MM/AAAA` y descripciones en mayúsculas con tildes y eñes.
41 filas de datos: 34 buenas, 2 descartables y 5 rechazables.

## Por qué los datos son así

- **Dos encodings reales.** Si se abre `super_b.csv` como UTF-8, `CAFÉ` produce un error
  de decodificación. Eso obliga a que cada origen declare su encoding.
- **Columnas con nombres distintos** en cada archivo, como en exportaciones reales: el
  pipeline tiene que mapear cada origen a un formato común.
- **Cada caso sucio tiene un resultado esperado escrito** (tablas del README). Así las
  cuentas de conciliación se pueden verificar a mano: `42 = 34 + 6 + 2` y `41 = 34 + 5 + 2`.

## Cómo verificarlo

```bash
file datos/entrada/*.csv
# super_a.csv: CSV Unicode text, UTF-8 text
# super_b.csv: ISO-8859 text, with CRLF line terminators   (Windows-1252)

python -c "open('datos/entrada/super_b.csv', encoding='utf-8').read()"
# UnicodeDecodeError: es el comportamiento esperado

python -c "print(open('datos/entrada/super_b.csv', encoding='cp1252').read()[:200])"
# se lee bien
```

Se verificó además, con un script descartable, que los 40 EAN del catálogo tienen
dígito verificador válido y que las únicas filas con EAN inválido son las previstas:
línea 40 y 41 de `super_a.csv` y línea 42 de `super_b.csv`.

## Preguntas probables en la defensa

- *¿Por qué no detectar el encoding automáticamente?* Porque la detección es una
  adivinanza (por ejemplo con `chardet`) y puede fallar en archivos cortos. Cada comercio
  manda siempre el mismo formato, así que es más simple y seguro declararlo.
- *¿Por qué se rechaza `2026-12-18` en Súper B si es una fecha válida?* Porque no es el
  formato de ese origen. Aceptar varios formatos abre la puerta a ambigüedades como
  `05/06/2026` (¿5 de junio o 6 de mayo?).
