# Etapa 7: README completo y MANUAL con capturas

**Objetivo:** cumplir con lo que pide la entrega: README con el comando para levantarlo,
el problema, qué se construyó y qué quedó para después, decisiones importantes, la tabla
«punto del núcleo → dónde se demuestra» y la sección «Uso de IA»; y un MANUAL para
alguien que no programa.

## Qué cambió

### `README.md`
Reordenado para quien evalúa: primero cómo levantarlo, el problema y la idea, «Qué
construí» y la tabla del núcleo (cada punto con su código, cómo se ve funcionando y su
prueba). Después el detalle técnico (fuentes, datos sucios, reglas, API, reanudación,
incremental, conciliación, comparador, front), las decisiones importantes, lo que quedó
para después y el uso de IA.

### `MANUAL.md`
Para quien no programa: para qué sirve, qué necesita, cómo ponerlo en marcha con Docker
Desktop, cómo usar cada pestaña de la página, cómo leer el informe de conciliación (con
la segunda corrida), cómo leer el archivo de rechazados (columnas y cada motivo con qué
pedirle al comercio), errores comunes y dónde quedan los resultados. Los comandos de
consola van en un apéndice.

### `docs/capturas/`
Ocho capturas de corridas reales hechas en este entorno el 24/12/2026:

- `01` a `03`: la salida de `docker compose up` (inicio con los 429, informe de la
  corrida 1 e informe de la corrida 2 con «sin cambios»). Son el texto real de la
  consola, dibujado en una ventana de terminal.
- `04` a `07`: las cuatro pestañas de la página, con un navegador automatizado. En
  Comparar se cargó la lista de `datos/lista_ejemplo.csv`.
- `08`: la franja roja de la página cuando la API de consulta está apagada.

## Cómo se verificó que el MANUAL no describe nada que el sistema no haga

Cada afirmación del MANUAL se contrastó con una corrida o con el código:

- Mensajes de error: los de Carrito Justo están copiados del código
  (`carrito/__main__.py`, `front/app.js`, `consulta/app.py`). El de una base vieja se
  reprodujo creando una tabla con el esquema anterior: `table conciliacion has no column
  named sin_cambios`.
- La segunda corrida y los números del informe salen de las corridas que aparecen en las
  capturas.
- Lo que depende de programas externos (mensajes de Docker, cómo abre Excel un CSV) está
  escrito con la condición en la que vale («Excel configurado en español»).

## Pendiente

- El ejemplo de «algo que la IA propuso y corregí» se completa en el ensayo (etapa 8).
- Conviene correr `docker compose up --build` en la máquina de Elias y, si se quiere,
  reemplazar las capturas por propias de Windows.
