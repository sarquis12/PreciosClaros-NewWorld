# Etapa 8: front nuevo en React y TypeScript

**Objetivo:** que armar la lista y entender el resultado sea más rápido, también desde el
celular, sin tocar el backend.

## Qué cambió para quien la usa

- Buscador que ignora tildes y mayúsculas, y tarjetas con el precio más bajo de cada
  producto, en lugar de una tabla de 40 filas con cantidades en 0.
- «Mi lista» al costado, con botones − y +. Se guarda en el navegador y no se pierde al
  recargar. Hay una lista de ejemplo para probar.
- El resultado destaca qué súper conviene y cuánto se ahorra. Si la lista cambia, el
  resultado anterior se oculta y avisa que hay que comparar de nuevo.
- Filtro por supermercado en Rechazados y buscador en Precios.
- Modo claro y oscuro, diseño para celular y botón «Reintentar» cuando algo falla.

## Cómo encajan las piezas

```
npm run build (Node, dentro de Docker) ─> archivos estáticos ─> nginx (8080)
                                                                  │
navegador: index.html ─> config.js (dirección de la API) ─> App ──┤
   App ─ guarda la lista y el último resultado                    │
    ├─ Comparar   ─ GET /productos, POST /comparar ──┐            │
    ├─ Precios    ─ GET /productos                   ├─> consulta (8001)
    ├─ Corridas   ─ GET /corridas                    │
    └─ Rechazados ─ GET /corridas, /corridas/{n}/rechazos
```

## Qué hace cada archivo (`front/`)

- `public/config.js`: la dirección de la API. No se compila: se puede cambiar en el servidor.
- `src/App.tsx`: cabecera, pestañas y página visible, que sale de la dirección (`#precios`);
  por eso funciona el botón Atrás. Guarda la lista para no perderla al cambiar de pestaña.
- `src/lib/api.ts`: los tipos de lo que responde la API y `pedir`, que convierte cada falla
  en un mensaje para mostrar.
- `src/lib/useDatos.ts`: pide una ruta al abrir una página y devuelve los datos o el error.
  Si se cambia de página antes de la respuesta, cancela el pedido.
- `src/lib/carrito.ts`: la lista es un objeto `ean -> cantidad`. Cada cambio devuelve uno
  nuevo, sin modificar el anterior: así React detecta el cambio, y comparar los dos objetos
  alcanza para saber si el resultado quedó viejo.
- `src/lib/formato.ts`: pesos, fechas y búsqueda sin tildes.
- `src/componentes/`: cantidad (− y +), resultado, avisos de error y modo oscuro.
- `src/paginas/`: una por pestaña.
- `src/estilos.css`: los colores son variables; el modo oscuro solo cambia sus valores.
- `Dockerfile`: Node compila y nginx sirve. Node no queda en la imagen final.

React muestra los datos como texto, nunca como HTML: un `<script>` en un archivo de un
supermercado se ve escrito y no se ejecuta. Hay una prueba que lo comprueba.

## Cómo verificarlo

```bash
docker compose up --build    # y abrir http://localhost:8080
cd front && npm ci && npm test    # 13 pruebas
```

Para cambiar el front y ver el resultado al instante, con la API de consulta levantada y el
servicio `front` detenido (`docker compose stop front`): `cd front && npm run dev`.

Se probó en Edge a 1280 y 375 px de ancho, en modo claro y oscuro. Con la lista de ejemplo
da lo mismo que la consola: Súper C, con $ 783,44 de ahorro frente a Súper A.
