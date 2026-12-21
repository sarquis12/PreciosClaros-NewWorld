# Documentación del proceso

Esta carpeta registra **cómo** se construyó el proyecto, etapa por etapa. El README de
la raíz describe **qué** hace; esta carpeta sirve para preparar la defensa y para que
cada decisión tenga su porqué escrito.

| Archivo | Para qué sirve |
|---|---|
| [`etapas/`](etapas/) | Un archivo por etapa: qué se hizo, qué hace cada archivo y cómo verificarlo. |
| [`decisiones.md`](decisiones.md) | Decisiones técnicas: las tomadas (con su motivo) y las pendientes de confirmar. |
| [`uso_ia.md`](uso_ia.md) | Herramientas de IA usadas y propuestas que se corrigieron. Alimenta la sección «Uso de IA» del README. |

## Plan de etapas

| # | Etapa | Estado |
|---|---|---|
| 1 | Estructura del repo, README inicial y datos sucios | Hecha |
| 2 | Transformaciones (encoding, montos, fechas, normalización, deduplicación) y tests | Hecha |
| 3 | Carga en SQLite con upsert, informe de conciliación y rechazados | Pendiente |
| 4 | API simulada y cliente con reintentos que respetan Retry-After | Pendiente |
| 5 | Reanudación tras un corte, con script y prueba | Pendiente |
| 6 | Carga incremental y comparador del carrito | Pendiente |
| 6b | Front web separado del backend: API de consulta (FastAPI) y página HTML + JS sin framework | Pendiente |
| 7 | README completo y MANUAL.md con capturas | Pendiente |
| 8 | Ensayo de la defensa | Pendiente |
