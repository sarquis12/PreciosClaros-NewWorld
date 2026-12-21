# Etapa 4: API simulada del Súper C y cliente con reintentos

**Objetivo:** sumar un tercer origen que llega por API, como pasa en una integración
real. La API pagina por cursor y a veces responde `429 Too Many Requests` con
`Retry-After`. El cliente tiene que respetar esa espera y reintentar, con un límite.

## Cómo fluye

```
python -m carrito cargar
  ├─ super_a, super_b  (archivos, igual que en la etapa 3)
  └─ super_c (API)
       recorrer_paginas ──> pedir_pagina ──GET /precios?cursor=...──> API simulada
                                │  429 + Retry-After: 2  <──────────────┘
                                ├─ dormir(2) y reintenta (hasta 5 intentos)
                                └─ 200: {"datos": [...], "siguiente_cursor": "b2Zmc2V0OjEw"}
       filas_de_api ──> procesar_filas (mismas reglas) ──> guardar_origen (upsert + conciliación)
```

## Qué hace cada archivo

### `api_simulada/app.py`
La API, con FastAPI. `crear_app()` arma la aplicación con su configuración (por
parámetros en las pruebas o por variables de entorno al levantarla con uvicorn).

- `GET /precios`: primero decide al azar si responde 429. Si no, filtra por `desde`,
  toma la página que indica el cursor y devuelve el cursor de la siguiente (o `null`).
- `codificar_cursor` / `decodificar_cursor`: el cursor es `"offset:20"` en base64. El
  cliente no lo interpreta: solo lo devuelve. Un cursor roto responde 400.
- `random.Random(semilla)`: un generador de azar propio. Con la misma semilla, la
  secuencia de 429 se repite exacta, y eso hace reproducibles las pruebas.
- Los registros se ordenan por (`actualizado_en`, EAN) para que las páginas sean
  estables.

### `api_simulada/datos/super_c.json`
42 registros: 36 válidos, 2 repetidos (uno exacto y una versión más vieja del azúcar) y
4 sucios (EAN inválido, precio `null`, 30 de febrero, precio con formato `1.799,00`).
Ver la tabla en el README.

### `carrito/cliente_api.py`
- `pedir_pagina`: el bucle de reintentos. 429 → calcula la espera (`segundos_a_esperar`),
  la muestra, duerme y vuelve a pedir. Otro código distinto de 200 → error inmediato
  (no tiene sentido reintentar un 500 de datos). Al quinto 429 → `ErrorDeApi`.
- `segundos_a_esperar`: usa `Retry-After` si es un número; si no, `2 ** (intento - 1)`.
- `recorrer_paginas`: un generador que sigue el cursor hasta que es `null`. Devuelve una
  página por vez: en la etapa 5 eso permite guardar cada página antes de pedir la
  siguiente.
- `dormir` es un parámetro (por defecto `time.sleep`): en las pruebas se pasa una
  función que anota los segundos sin esperar.

### `carrito/origenes.py` (cambio)
Nuevo `OrigenApi` y `ORIGENES_API` con el Súper C: URL (variable `CARRITO_API_URL`),
mapeo de campos y formatos.

### `carrito/transformaciones.py` (cambio)
`parsear_fecha` acepta el formato `AAAA-MM-DDTHH:MM:SSZ` de la API. Valida fecha y
hora completas y devuelve solo el día.

### `carrito/procesar.py` (cambio)
`procesar_origen` se dividió: `procesar_filas` tiene la lógica (validar y deduplicar) y
no sabe de dónde vienen las filas. `filas_de_api` convierte el JSON al mismo formato que
`leer_filas` (y `null` en vacío). Así las reglas son exactamente las mismas para los tres
orígenes.

### `carrito/cargar.py` (cambio)
`guardar_origen` agrupa el upsert y la conciliación (antes estaban dentro de `cargar`).
`cargar` recorre primero los archivos y después la API. Si la API falla, marca la
corrida como `fallida` y relanza el error.

### `carrito/__main__.py` (cambio)
Muestra un mensaje claro si la API no está levantada o si se agotaron los reintentos, y
sale con código 1.

### Tests nuevos
- `tests/test_api_simulada.py`: el cursor es opaco, las páginas cubren los 42 registros
  una sola vez (5 páginas), `desde` filtra, cursor roto da 400, 429 trae `Retry-After`,
  misma semilla → misma secuencia.
- `tests/test_cliente_api.py`: con un servidor falso (`httpx.MockTransport`) se prueba
  que espera 3 y 7 s si eso pide `Retry-After`, que sin el encabezado espera 1, 2, 4 y 8,
  que se rinde al quinto intento sin esperar después del último, y que un 500 no se
  reintenta. Con la API real en memoria y 40 % de 429, trae lo mismo que sin 429.
- `tests/test_conciliacion.py` (cambio): ahora la corrida completa incluye la API (con
  30 % de 429): 104 precios, los tres orígenes cuadran, 15 rechazados. Si la API nunca
  responde bien, la corrida queda `fallida` y los 68 precios de los archivos se conservan.

## Cómo verificarlo

```bash
pip install -r requirements.txt
API_PROB_429=0.4 API_SEMILLA=1 uvicorn api_simulada.app:app --port 8000   # terminal 1
python -m carrito cargar                                                  # terminal 2
python -m pytest -v                                                       # 71 passed
```

Para ver la API a mano: `curl -i http://localhost:8000/precios` (repetirlo hasta ver un
429) o abrir `http://localhost:8000/docs`, la documentación que genera FastAPI.

## Ideas para el cambio en vivo

- Cambiar el límite de intentos: `MAX_INTENTOS` en `cliente_api.py` y el test que lo usa.
- Reintentar también ante 503: agregar el código en la condición de `pedir_pagina`.
- Poner un tope a la espera (por ejemplo, nunca más de 30 s aunque `Retry-After` pida más).
- Cambiar el tamaño de página: `API_TAMANO_PAGINA=5`.

## Preguntas probables en la defensa

- *¿Por qué no reintentar para siempre?* Porque si el servicio está caído, el proceso
  quedaría colgado sin avisar. Con un límite, falla con un mensaje y la corrida queda
  registrada como `fallida`.
- *¿Por qué el cursor es opaco?* Para que el servidor pueda cambiar cómo pagina sin
  romper a los clientes. El cliente solo devuelve lo que recibió.
- *¿Cómo probás las esperas sin que el test tarde?* Inyectando `dormir`: en producción es
  `time.sleep`, en el test una función que guarda los segundos en una lista.
- *¿Qué pasa si los datos cambian mientras pagino?* Con un cursor por offset se podría
  saltear o repetir un registro. El upsert evita duplicados en la base, y la etapa 6
  (watermark con solapamiento) cubre lo que cambió.
