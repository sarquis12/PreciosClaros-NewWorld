"""API simulada del Súper C.

GET /precios?cursor=<opaco>&desde=<AAAA-MM-DDTHH:MM:SSZ>
POST /simular-cambios   aplica datos/cambios.json: 3 precios nuevos y 1 producto nuevo

Respuesta 200:
    {"datos": [ {ean, nombre, precio, actualizado_en}, ... ],
     "siguiente_cursor": "<opaco>" o null si no hay más páginas}

Para simular un servicio real con límite de uso, con cierta probabilidad responde
429 Too Many Requests con el encabezado Retry-After (segundos a esperar).

Configuración por variables de entorno (las lee crear_app):
    API_PROB_429      probabilidad de responder 429 en cada pedido (0 a 1, por defecto 0.3)
    API_RETRY_AFTER   segundos que se piden en Retry-After (por defecto 1)
    API_SEMILLA       semilla del azar, para que la secuencia de 429 sea reproducible
    API_TAMANO_PAGINA registros por página (por defecto 10)
"""

import base64
import json
import os
import random
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

DATOS = Path(__file__).parent / "datos" / "super_c.json"
CAMBIOS = Path(__file__).parent / "datos" / "cambios.json"


def codificar_cursor(offset: int) -> str:
    """El cursor es opaco para el cliente: no tiene que saber que adentro hay un número."""
    return base64.urlsafe_b64encode(f"offset:{offset}".encode()).decode()


def decodificar_cursor(cursor: str) -> int:
    try:
        texto = base64.urlsafe_b64decode(cursor.encode()).decode()
        prefijo, numero = texto.split(":")
        if prefijo != "offset":
            raise ValueError
        return int(numero)
    except ValueError:
        raise HTTPException(status_code=400, detail="cursor inválido") from None


def ordenar(registros: list) -> list:
    # Orden estable: por fecha de actualización y EAN. Sin un orden fijo, el mismo
    # offset podría devolver otros registros entre un pedido y el siguiente.
    return sorted(registros, key=lambda r: (r["actualizado_en"] or "", r["ean"] or ""))


def cargar_registros(ruta: Path = DATOS) -> list:
    return ordenar(json.loads(ruta.read_text(encoding="utf-8")))


def crear_app(
    prob_429: float | None = None,
    retry_after: int | None = None,
    semilla: int | None = None,
    tamano_pagina: int | None = None,
    ruta_datos: Path = DATOS,
) -> FastAPI:
    """Crea la API. Los parámetros que no se pasan se toman del entorno."""
    if prob_429 is None:
        prob_429 = float(os.environ.get("API_PROB_429", "0.3"))
    if retry_after is None:
        retry_after = int(os.environ.get("API_RETRY_AFTER", "1"))
    if semilla is None and os.environ.get("API_SEMILLA"):
        semilla = int(os.environ["API_SEMILLA"])
    if tamano_pagina is None:
        tamano_pagina = int(os.environ.get("API_TAMANO_PAGINA", "10"))

    azar = random.Random(semilla)
    estado = {"registros": cargar_registros(ruta_datos), "cambios_aplicados": False}
    app = FastAPI(title="API simulada - Súper C")

    @app.post("/simular-cambios")
    def simular_cambios():
        """Agrega las versiones nuevas de cambios.json, como si el súper hubiera
        actualizado precios. Las versiones viejas quedan (como en un historial) y el
        cliente se queda con la más reciente. Aplicarlo dos veces no hace nada."""
        if estado["cambios_aplicados"]:
            return {"aplicados": 0, "mensaje": "los cambios ya estaban aplicados"}
        cambios = json.loads(CAMBIOS.read_text(encoding="utf-8"))
        estado["registros"] = ordenar(estado["registros"] + cambios)
        estado["cambios_aplicados"] = True
        return {"aplicados": len(cambios)}

    @app.get("/precios")
    def precios(cursor: str | None = None, desde: str | None = None):
        if azar.random() < prob_429:
            return JSONResponse(
                status_code=429,
                content={"error": "demasiados pedidos"},
                headers={"Retry-After": str(retry_after)},
            )

        seleccion = estado["registros"]
        if desde:
            # Comparar como texto funciona porque el formato ISO ordena igual que el tiempo.
            seleccion = [r for r in seleccion if (r["actualizado_en"] or "") >= desde]

        inicio = decodificar_cursor(cursor) if cursor else 0
        fin = inicio + tamano_pagina
        siguiente = codificar_cursor(fin) if fin < len(seleccion) else None
        return {"datos": seleccion[inicio:fin], "siguiente_cursor": siguiente}

    return app


app = crear_app()
