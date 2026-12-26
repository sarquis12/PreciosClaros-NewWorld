# Registro para la sección «Uso de IA»

**Herramienta:** Claude Code (modelos Claude Opus 5.5 y 5.6). Es la única IA usada en el proyecto.

**Para qué se usó:** estructura del repositorio, datos de prueba sucios, código y pruebas
de cada etapa, documentación (`docs/`, README, MANUAL) y capturas del MANUAL.

**Cómo:** antes de cada etapa la IA presentó las decisiones técnicas con alternativas y
una recomendación, y esperó la confirmación (ver [`decisiones.md`](decisiones.md): las
marcadas «Confirmada por Elias» o «confirmadas por Elias»). Las decisiones menores que
tomó durante cada etapa están marcadas «a revisar por Elias».

## Propuestas de la IA que corregí o cambié

| Etapa | Qué propuso la IA | Qué cambié y por qué |
|---|---|---|
| 8 | Página en HTML y JavaScript sin frameworks; descartó React por sumar Node y más código (D17) | Pedí rehacerla con Node, tomando como referencia el front de Mayorista Claro. La IA eligió React entre las opciones que di (Node.js o Angular) y escribió el código (D73). |

## Cambios de rumbo durante el trabajo (no son correcciones a la IA)

- Etapa 6b: el plan original dejaba la interfaz web para después del MVP; decidí
  sumarla, separada del backend.
- Etapa 7: la IA señaló que «Precios Claros» es el nombre del comparador oficial que el
  README menciona como antecedente, y se mantuvo «Carrito Justo».
