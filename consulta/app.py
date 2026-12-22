"""API de consulta para el front web (etapa 6b). Solo lee la base: nunca escribe.

Endpoints:
  GET  /productos                 catálogo con el precio de cada súper
  GET  /corridas                  historial de corridas con su conciliación
  GET  /corridas/{n}/rechazos     filas rechazadas de la corrida n
  POST /comparar                  total de una lista de compras en cada súper

Configuración por variables de entorno:
  CONSULTA_BASE          ruta del SQLite (por defecto salida/carrito.db)
  CONSULTA_CATALOGO      ruta del catálogo (por defecto datos/catalogo.csv del repositorio)
  CONSULTA_ORIGEN_FRONT  dirección desde la que se sirve el front, para CORS
                         (por defecto http://localhost:8080)
"""

import csv
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from carrito.comparador import Item, comparar, conclusion
from carrito.conciliacion import cuadra
from carrito.transformaciones import ErrorDeDato, validar_ean

CATALOGO = Path(__file__).resolve().parent.parent / "datos" / "catalogo.csv"


class ItemLista(BaseModel):
    ean: str
    cantidad: int = Field(gt=0)


class Lista(BaseModel):
    items: list[ItemLista] = Field(min_length=1)


def leer_catalogo(ruta: Path) -> dict:
    """ean -> {"producto", "presentacion"}"""
    with open(ruta, encoding="utf-8", newline="") as archivo:
        return {f["ean"]: {"producto": f["producto"], "presentacion": f["presentacion"]}
                for f in csv.DictReader(archivo)}


def crear_app(ruta_base: Path | None = None, ruta_catalogo: Path | None = None,
              origen_front: str | None = None) -> FastAPI:
    ruta_base = ruta_base or Path(os.environ.get("CONSULTA_BASE", "salida/carrito.db"))
    ruta_catalogo = ruta_catalogo or Path(os.environ.get("CONSULTA_CATALOGO", CATALOGO))
    origen_front = origen_front or os.environ.get("CONSULTA_ORIGEN_FRONT", "http://localhost:8080")
    catalogo = leer_catalogo(ruta_catalogo)

    app = FastAPI(title="Carrito Justo - API de consulta")
    # CORS: el navegador solo deja que el front (servido desde otra dirección) lea esta
    # API si la API lo autoriza. Se autoriza únicamente el origen del front.
    app.add_middleware(CORSMiddleware, allow_origins=[origen_front],
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    def conectar() -> sqlite3.Connection:
        """Abre la base en modo solo lectura (mode=ro): esta API no puede modificarla."""
        if not ruta_base.exists():
            raise HTTPException(503, "Todavía no hay datos: corré primero la carga.")
        conexion = sqlite3.connect(f"file:{ruta_base}?mode=ro", uri=True)
        conexion.row_factory = sqlite3.Row
        return conexion

    def nombre(ean: str) -> str:
        datos = catalogo.get(ean)
        return f"{datos['producto']} {datos['presentacion']}" if datos else ean

    @app.get("/productos")
    def productos():
        conexion = conectar()
        try:
            comercios = [f[0] for f in conexion.execute(
                "SELECT DISTINCT comercio FROM precios ORDER BY comercio")]
            precios = {}
            for f in conexion.execute("SELECT comercio, ean, precio_centavos, fecha_precio FROM precios"):
                precios.setdefault(f["ean"], {})[f["comercio"]] = {
                    "precio_centavos": f["precio_centavos"], "fecha": f["fecha_precio"]}
        finally:
            conexion.close()
        return {
            "comercios": comercios,
            "productos": [
                {"ean": ean, "producto": nombre(ean), "precios": precios.get(ean, {})}
                for ean in catalogo
            ],
        }

    @app.get("/corridas")
    def corridas():
        conexion = conectar()
        try:
            resultado = []
            for c in conexion.execute("SELECT * FROM corridas ORDER BY id DESC"):
                filas = [dict(f) for f in conexion.execute(
                    "SELECT * FROM conciliacion WHERE corrida_id = ? ORDER BY comercio", (c["id"],))]
                for f in filas:
                    f["cuadra"] = cuadra(f)
                resultado.append({**dict(c), "conciliacion": filas})
        finally:
            conexion.close()
        return resultado

    @app.get("/corridas/{corrida_id}/rechazos")
    def rechazos(corrida_id: int):
        conexion = conectar()
        try:
            filas = conexion.execute(
                "SELECT comercio, linea, motivo, ean, descripcion, precio, fecha FROM rechazos "
                "WHERE corrida_id = ? ORDER BY comercio, linea", (corrida_id,)).fetchall()
        finally:
            conexion.close()
        return [dict(f) for f in filas]

    @app.post("/comparar")
    def comparar_lista(lista: Lista):
        items = {}
        for it in lista.items:
            try:
                ean = validar_ean(it.ean)
            except ErrorDeDato as error:
                raise HTTPException(422, f"{it.ean}: {error}") from None
            if ean in items:
                items[ean].cantidad += it.cantidad
            else:
                items[ean] = Item(ean, it.cantidad, nombre(ean))
        conexion = conectar()
        try:
            resultados = comparar(conexion, list(items.values()))
        finally:
            conexion.close()
        barato, caro = conclusion(resultados)
        return {
            "comercios": [
                {"comercio": t.comercio, "total_centavos": t.total_centavos,
                 "completo": t.completo, "fecha_mas_vieja": t.fecha_mas_vieja,
                 "faltantes": [i.producto for i in t.faltantes]}
                for t in resultados
            ],
            "conviene": barato.comercio if barato else None,
            "mas_caro": caro.comercio if caro else None,
            "ahorro_centavos": (caro.total_centavos - barato.total_centavos) if barato else None,
        }

    return app


app = crear_app()
