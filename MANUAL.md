# Manual de uso de Carrito Justo

Este manual es para cualquier persona, sepa o no programar. Explica para qué sirve
Carrito Justo, cómo ponerlo en marcha, cómo leer sus resultados y qué hacer si algo
falla.

## 1. Para qué sirve

Cuando hacés las compras del mes, te interesa saber **en qué supermercado te sale más
barato el carrito completo**, no producto por producto. Carrito Justo:

1. **Junta los precios** de tres supermercados. Dos mandan un archivo y el tercero los
   publica en un servicio web (una «API»).
2. **Los revisa y limpia.** Descarta los datos repetidos y aparta los que tienen errores
   (una fecha que no existe, un precio vacío, un código de producto mal escrito).
3. **Deja un informe de cada carga** que dice cuántos datos llegaron, cuántos se
   guardaron y cuántos se apartaron, y comprueba que las cuentas cierran.
4. **Compara tu lista de compras:** te dice cuánto pagarías en cada supermercado, cuál
   conviene y cuánto ahorrás.

Los productos se identifican por su **código de barras (EAN)**, el número de 13
dígitos que está debajo de las barras en el envase. Los supermercados, los productos y
los precios de este proyecto son de prueba.

## 2. Qué necesitás

- Una computadora con **Docker Desktop** instalado y abierto
  (https://www.docker.com/products/docker-desktop/). Docker es un programa que
  ejecuta Carrito Justo sin que tengas que instalar nada más.
- La carpeta del proyecto descargada en tu computadora.
- Un navegador (Chrome, Firefox, Edge).

## 3. Cómo ponerlo en marcha

1. Abrí **Docker Desktop** y esperá a que diga que está funcionando («Engine running»).
2. Abrí una terminal en la carpeta del proyecto. En Windows: abrí la carpeta en el
   Explorador, hacé clic en la barra de direcciones, escribí `powershell` y apretá Enter.
3. Escribí este comando y apretá Enter:

   ```
   docker compose up --build
   ```

   La primera vez tarda unos minutos porque descarga lo necesario. Las siguientes es
   mucho más rápido.

4. Vas a ver mensajes como estos. Las líneas que empiezan con `api_simulada-1` son el
   supermercado C respondiendo: a veces dice `429 Too Many Requests` («demasiados
   pedidos»), y es normal. Las que empiezan con `pipeline-1` son la carga: cuando el
   supermercado C pide esperar, la carga espera y vuelve a intentar sola.

   ![Inicio de la carga en la terminal](docs/capturas/01_consola_inicio.png)

5. Al terminar la carga aparece el **informe de conciliación** (ver la sección 5) y la
   línea `pipeline-1 exited with code 0`. Eso significa que la carga terminó bien.

   ![Informe de conciliación en la terminal](docs/capturas/02_consola_informe.png)

6. Abrí el navegador en **http://localhost:8080**. Ahí está la página de Carrito Justo.

**No cierres la terminal** mientras uses la página: si la cerrás, la página deja de
funcionar. Para apagar todo, volvé a la terminal, apretá `Ctrl + C` y después escribí
`docker compose down`.

### Cómo cargar archivos nuevos de los supermercados

Los supermercados A y B mandan un archivo cada uno. Están en la carpeta `datos\entrada`
del proyecto. Cuando te manden uno nuevo:

1. Guardá una copia del archivo anterior en otra carpeta, por si la necesitás.
2. Poné el archivo nuevo en `datos\entrada` **con el mismo nombre** que tenía el
   anterior: `super_a.csv` o `super_b.csv`.
3. Repetí `docker compose up`. El informe muestra en «cargadas» lo nuevo o cambiado.

El supermercado C no manda archivo: sus precios se piden solos en cada carga.

Usá el archivo tal como lo mandó el supermercado, sin abrirlo y guardarlo con Excel:
Excel puede cambiar los códigos de barras, las fechas o las tildes. Cada archivo tiene su
formato acordado:

| Archivo | Columnas | Separador | Precio | Fecha | Tipo de texto |
|---|---|---|---|---|---|
| `super_a.csv` | `ean`, `descripcion`, `precio`, `actualizado` | coma | `1234.50` | `2026-12-18` | UTF-8 |
| `super_b.csv` | `EAN`, `Descripción`, `Precio`, `Fecha Actualización` | punto y coma | `1.234,50` | `18/12/2026` | Windows-1252 |

La página muestra solo los productos del catálogo (`datos\catalogo.csv`). Si el archivo
trae un producto que no está ahí, su precio se guarda pero no aparece en la página.

## 4. Cómo usar la página

La página tiene cuatro pestañas. Con el botón de arriba a la derecha se cambia entre modo
claro y oscuro.

### Comparar carrito

1. Buscá un producto (no importan las tildes ni las mayúsculas) y tocá **Agregar**. Con
   **−** y **+** cambiás la cantidad; también podés escribirla. Con **−** en 1, el producto
   se quita.
2. Lo que elegís aparece en **Mi lista**, a la derecha. En el celular está debajo de los
   productos: tocá **Ver mi lista** para llegar. Para probar sin armar una, con la lista
   vacía tocá **Cargar lista de ejemplo**.
3. Tocá **Comparar carrito**.
4. Aparece qué supermercado te conviene y cuánto ahorrás frente al más caro. Debajo, el
   total de cada supermercado.

![Pestaña Comparar carrito con el resultado](docs/capturas/04_web_comparar.png)

Cómo leer el resultado:

- **Total:** lo que pagarías por toda tu lista en ese supermercado.
- **Precio más viejo:** la fecha del precio más antiguo que se usó para ese total. Sirve
  para saber qué tan actualizado está.
- **Completo:** el supermercado tiene todos tus productos. Si dice
  «Falta 1: Arroz...», a ese supermercado le falta algo. Su total es más bajo porque no
  incluye ese producto, por eso **no compite** por el más barato.

Si cambiás la lista, el resultado se oculta: tocá de nuevo **Comparar carrito**. **Vaciar
lista** quita todos los productos. La lista queda guardada en ese navegador aunque cierres
la página.

### Precios por producto

El precio de cada producto en cada supermercado, con su fecha debajo. Con una ★, el más
barato de cada producto. Arriba podés buscar uno. «no hay» significa que ese supermercado
no tiene un precio válido para ese producto.

![Pestaña Precios por producto](docs/capturas/05_web_precios.png)

### Corridas

Cada vez que se hace `docker compose up` se ejecuta una **corrida**: una carga de
precios. Esta pestaña muestra el informe de conciliación de cada una (ver la sección 5),
de la más nueva a la más vieja.

![Pestaña Corridas](docs/capturas/06_web_corridas.png)

### Rechazados

Las filas que se apartaron por tener errores, en la corrida que elijas arriba. También podés
ver las de un solo supermercado. Cada una muestra el dato **tal como lo mandó el supermercado** y el motivo (ver la sección 6).

![Pestaña Rechazados](docs/capturas/07_web_rechazados.png)

## 5. Cómo leer el informe de conciliación

«Conciliar» es comprobar que las cuentas cierran: que ningún dato se perdió ni apareció
de la nada. Para cada supermercado, el informe reparte las filas que llegaron en cuatro
grupos:

| Grupo | Qué significa |
|---|---|
| **origen** | Todas las filas que mandó el supermercado. |
| **cargadas** | Filas nuevas o con cambios que se guardaron. |
| **sin cambios** | Filas iguales a otras que ya se habían guardado en una carga anterior. No hace falta volver a guardarlas. |
| **rechazadas** | Filas con errores. Van al archivo de rechazados con el motivo. |
| **descartadas** | Filas repetidas dentro del mismo envío, o versiones más viejas de un precio que ya se tiene más nuevo. No tienen errores, pero no se usan. |

Se cumple siempre: **origen = cargadas + sin cambios + rechazadas + descartadas**, tanto
en cantidad de filas como en la suma de los montos (la columna «suma de montos»). Si se
cumple, al lado del supermercado dice **CUADRA**. Si dijera **NO CUADRA**, algo anduvo
mal en la carga: guardá la carpeta `salida` y avisale a quien mantiene el sistema.

«Filas sin monto legible» cuenta las filas en las que el precio no era un número (por
ejemplo, «precio a confirmar»). Esas filas suman $ 0 en la suma de montos.

### La segunda corrida

Si volvés a hacer `docker compose up`, la carga **trae solo lo nuevo o cambiado**. Lo
que ya estaba aparece en «sin cambios» y casi nada en «cargadas». Para el supermercado
C, que se consulta por la web, solo se piden los precios de las últimas horas, por eso
en «origen» aparecen muy pocas filas.

![Informe de la segunda corrida](docs/capturas/03_consola_segunda_corrida.png)

Las filas rechazadas se vuelven a revisar en cada corrida y siguen apareciendo hasta
que el supermercado las corrija.

## 6. Cómo leer el archivo de rechazados

Además de la pestaña Rechazados, cada corrida deja un archivo en la carpeta `salida`
del proyecto: `rechazados_1.csv` para la corrida 1, `rechazados_2.csv` para la 2, y así.
En un Excel configurado en español se abre con doble clic y cada dato queda en su
columna, con las tildes bien. En LibreOffice Calc o Google Sheets, al importarlo elegí
el punto y coma (`;`) como separador.

| Columna | Qué tiene |
|---|---|
| `corrida` | El número de la carga. |
| `comercio` | De qué supermercado vino la fila (`super_a`, `super_b`, `super_c`). |
| `linea` | En qué línea del archivo del supermercado está. Para el supermercado C, que no manda un archivo, es el número de registro en el orden en que llegó. |
| `motivo` | Por qué se rechazó. |
| `ean`, `descripcion`, `precio`, `fecha` | El dato tal como lo mandó el supermercado, sin corregir. |

Motivos posibles y qué pedirle al supermercado:

| Motivo | Qué significa | Qué corregir |
|---|---|---|
| EAN vacío | La fila no tiene código de barras. | Completar el código. |
| EAN inválido: debe tener 13 dígitos | El código tiene letras o no tiene 13 números. | Revisar el código. |
| EAN inválido: dígito verificador incorrecto | El código tiene 13 números pero alguno está mal escrito (el último número no coincide con el cálculo de control de los códigos de barras). | Revisar el código. |
| precio vacío | No hay precio. | Completar el precio. |
| precio no numérico | El precio no es un número (por ejemplo «precio a confirmar») o está escrito en un formato distinto al que usa ese supermercado. | Escribir el precio como número, en el formato acordado. |
| precio no positivo | El precio es 0 o negativo. | Corregir el precio. |
| fecha vacía | No hay fecha. | Completar la fecha. |
| fecha inválida | La fecha no existe, como el 31 de febrero o el mes 13. | Corregir la fecha. |
| formato de fecha inesperado | La fecha está escrita en un formato distinto al acordado con ese supermercado (por ejemplo, `2026-12-18` cuando se esperaba `18/12/2026`). | Usar el formato acordado. |

## 7. Errores comunes

| Lo que ves | Qué pasa | Qué hacer |
|---|---|---|
| En la terminal: `error during connect` o `Cannot connect to the Docker daemon` | Docker Desktop no está abierto. | Abrí Docker Desktop, esperá a que diga «Engine running» y repetí el comando. |
| En la terminal: `port is already allocated` | Otro programa usa el puerto 8000, 8001 o 8080. | Cerrá ese programa (o una copia anterior de Carrito Justo con `docker compose down`) y repetí. |
| En la página, un recuadro rojo: «No se pudo conectar con la API de consulta» | La parte que entrega los datos a la página no está funcionando: se cerró la terminal o todavía está cargando. | Fijate en la terminal que la carga haya terminado (`pipeline-1 exited with code 0`). Si cerraste la terminal, repetí `docker compose up`. Después tocá **Reintentar**. |
| En la página: «La API respondió 503: Todavía no hay datos» (solo si se levantó sin Docker, ver el apéndice) | Se abrió la página antes de hacer la primera carga. | Corré la carga (`python -m carrito cargar`) y recargá la página. |
| En la terminal: `ERROR: la API del Súper C falló: la API siguió respondiendo 429 después de 5 intentos`, y después que el servicio `pipeline` no terminó bien | El supermercado C pidió esperar demasiadas veces seguidas. Lo ya cargado de los otros supermercados queda guardado. La página no arranca porque espera a que la carga termine bien. | Repetí `docker compose up`: la carga **retoma** donde quedó. |
| En la terminal: `faltan columnas` | El archivo de un supermercado no tiene las columnas acordadas o usa otro separador. | Compará la primera línea con la tabla de la sección 3 y pedí el archivo corregido. |
| La terminal se cerró o se cortó la luz en medio de la carga | La carga quedó a medias. | Repetí `docker compose up`. La carga muestra «Retomando corrida...» y termina sin duplicar nada. |
| Un error que dice `has no column named` (por ejemplo `table conciliacion has no column named sin_cambios`) | Quedó una carpeta `salida` de una versión anterior del proyecto. | Apagá todo (`docker compose down`), borrá la carpeta `salida` y repetí. Se pierde el historial de corridas. |

![Recuadro rojo cuando la página no puede conectarse](docs/capturas/08_web_error_sin_api.png)

## 8. Dónde quedan los resultados

Todo queda en la carpeta `salida` del proyecto:

- `carrito.db`: la base de datos con los precios y el historial.
- `informe_N.txt`: el informe de conciliación de la corrida N (el mismo que muestra la terminal).
- `rechazados_N.csv`: los rechazados de la corrida N.

Para empezar de cero, apagá todo y borrá la carpeta `salida`.

## Apéndice: uso por consola (sin Docker)

Para quien tenga Python 3.12 o superior instalado. Cada comando, en la carpeta del
proyecto:

```
pip install -r requirements.txt
uvicorn api_simulada.app:app --port 8000                       # en una terminal aparte
python -m carrito cargar                                       # carga e informe
python -m carrito comparar datos/lista_ejemplo.csv             # compara una lista
python -m carrito comparar datos/lista_ejemplo.csv --detalle   # con el precio de cada producto
```

La lista de compras para `comparar` es un archivo CSV separado por `;` con las columnas
`ean;cantidad;producto` (ver `datos/lista_ejemplo.csv`). Se puede armar en Excel y
guardar como «CSV (delimitado por punto y coma)». Si tiene un error, el comando dice en
qué línea.
