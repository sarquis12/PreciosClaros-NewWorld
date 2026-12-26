# Etapa 6b: front web separado del backend y `docker compose up`

**Objetivo:** mostrar los datos en una página web que funcione separada del backend, y
cumplir el punto 7 del núcleo: todo se levanta con un comando.

## Cómo encajan las piezas

```
docker compose up
 ├─ api_simulada (8000) <──HTTP── pipeline (corre la carga y termina)
 │                                   │ escribe
 │                                   ▼
 │                              salida/carrito.db
 │                                   │ lee (solo lectura)
 ├─ consulta (8001) ─────────────────┘
 │      ▲  JSON por HTTP (CORS: solo acepta al front)
 └─ front (8080, nginx) ── el navegador descarga index.html + app.js y pide los datos a consulta
```

El front nunca toca la base: solo conoce la dirección de la API de consulta
(`front/config.js`). Se podría reemplazar por una app móvil sin cambiar el backend.

## Qué hace cada archivo

### `consulta/app.py`
API FastAPI de solo lectura.

- `conectar()` abre SQLite con `file:...?mode=ro`: aunque hubiera un error en el código,
  esta API no puede escribir la base. Si la base no existe, responde 503 con «corré
  primero la carga».
- `GET /productos`: los 40 productos del catálogo con el precio y la fecha de cada súper.
- `GET /corridas`: las corridas, de la más nueva a la más vieja, con su conciliación y
  un campo `cuadra` calculado con la misma función que el informe de consola.
- `GET /corridas/{n}/rechazos`: las filas de la tabla `rechazos`.
- `POST /comparar`: recibe `{"items": [{"ean", "cantidad"}]}`. Pydantic valida la forma
  (lista no vacía, cantidad > 0) y `validar_ean` el EAN; después usa `comparar` y
  `conclusion` del comparador de consola.
- CORS: el navegador bloquea que una página lea una API de otra dirección, salvo que la
  API lo autorice. `CORSMiddleware` autoriza solo `CONSULTA_ORIGEN_FRONT`.

### `front/index.html`
La estructura: encabezado, cuatro botones de pestaña y cuatro secciones. Carga
`config.js` y `app.js`.

### `front/config.js`
La dirección de la API de consulta. Es lo único que se cambia si la API está en otro lado.

### `front/app.js`
JavaScript sin frameworks, en bloques:

- Ayudas: `pesos` (mismo formato que la consola), `nombreComercio` («super_a» → «Súper
  A»), `el` (crea elementos con `textContent`, nunca `innerHTML`, para que un dato con
  `<script>` se muestre como texto y no se ejecute) y `llenarTabla`.
- `api(ruta)`: hace el `fetch`; si no hay conexión o la API responde un error, muestra
  el motivo en una franja roja arriba.
- Pestañas: cada botón muestra su sección y llama a su función de `cargadores`.
- Comparar carrito: arma la tabla de productos con un campo de cantidad, junta los que
  tienen cantidad > 0 y hace `POST /comparar`. Muestra la conclusión y la tabla.
- Precios, Corridas y Rechazados: piden su endpoint y arman la tabla.

### `front/estilos.css`
Estilos simples: colores, tablas, pestañas y las marcas de CUADRA y del más barato.

### `Dockerfile`
Una imagen `python:3.12-slim` con las dependencias y el código. La usan tres servicios;
cada uno cambia el comando. Primero copia `requirements.txt` e instala, después copia
el código: así, si solo cambia el código, Docker no reinstala las dependencias.

### `.dockerignore`
Deja fuera de la imagen `salida/`, `.git` y cachés.

### `docker-compose.yml`
- `api_simulada`: con 30 % de 429. Su `healthcheck` hace un pedido cada 2 s; cuando
  responde algo, está «sana».
- `pipeline`: espera a que la API esté sana, corre `python -m carrito cargar` y termina.
  Monta `./salida` para que la base y los informes queden en la carpeta del proyecto.
- `consulta`: arranca recién cuando `pipeline` terminó bien
  (`service_completed_successfully`), así nunca muestra una base a medio cargar.
- `front`: nginx sirviendo `./front`.

### `tests/test_consulta.py`
Hace una carga en una carpeta temporal y prueba cada endpoint: productos, corridas,
rechazos, comparar (igual que la consola), listas inválidas (422), CORS (acepta el
front y no otro origen) y la respuesta 503 sin base.

## Cómo verificarlo

```bash
python -m pytest -v          # 106 passed
docker compose up --build    # y abrir http://localhost:8080
```

Se probó en este entorno: los cuatro servicios levantan, el pipeline termina con código
0 y CUADRA en los tres orígenes, y en un navegador automatizado las cuatro pestañas
cargan sin errores. Con la lista de ejemplo, la página dice «Conviene Súper C: ahorrás
$ 783,44 frente a Súper A», igual que la consola.

Sin Docker, cada comando en su terminal:

```bash
uvicorn api_simulada.app:app --port 8000        # terminal 1
python -m carrito cargar                        # terminal 2 (termina solo)
uvicorn consulta.app:app --port 8001            # terminal 2, después de la carga
python -m http.server 8080 --directory front    # terminal 3
```

## Ideas para el cambio en vivo

- Agregar una columna a una tabla del front (por ejemplo, el EAN en Precios).
- Botón «Cargar lista de ejemplo» en Comparar carrito.
- Un endpoint nuevo en `consulta/app.py` (por ejemplo, `GET /comercios`) y usarlo en el front.
- Cambiar el puerto del front: `ports` en el compose y `CONSULTA_ORIGEN_FRONT`.

## Preguntas probables en la defensa

- *¿Por qué una API de consulta aparte y no usar la API simulada?* La API simulada
  representa a un comercio externo; la de consulta es nuestra y expone nuestros datos ya
  limpios. Mezclarlas confundiría quién es quién.
- *¿Qué es CORS y por qué lo configuraste?* El front está en el puerto 8080 y la API en el
  8001: para el navegador son sitios distintos. Sin el permiso de la API, el navegador no
  deja leer la respuesta. Se autoriza solo al front.
- *¿Por qué `textContent` y no `innerHTML`?* Los datos rechazados vienen tal cual de los
  archivos de los comercios. Si alguno tuviera HTML, con `innerHTML` se ejecutaría.
- *¿Qué pasa si la base no existe todavía?* La API responde 503 y la página muestra el
  mensaje en la franja roja.
