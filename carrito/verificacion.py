"""Foto del resultado de una carga, para comparar dos bases.

La usan la prueba de reanudación y scripts/demostrar_reanudacion.py: una carga cortada
y retomada tiene que dejar exactamente la misma foto que una carga sin cortes.
"""

import sqlite3
from pathlib import Path


def foto_de_la_base(ruta: Path) -> dict:
    """Precios, conciliación y rechazos de la base, sin fechas ni horas de ejecución."""
    conexion = sqlite3.connect(ruta)
    try:
        return {
            "precios": conexion.execute(
                "SELECT * FROM precios ORDER BY comercio, ean").fetchall(),
            "conciliacion": conexion.execute(
                "SELECT * FROM conciliacion ORDER BY corrida_id, comercio").fetchall(),
            "rechazos": conexion.execute(
                "SELECT * FROM rechazos ORDER BY corrida_id, comercio, linea").fetchall(),
            "corridas": conexion.execute(
                "SELECT id, estado FROM corridas ORDER BY id").fetchall(),
        }
    finally:
        conexion.close()


def diferencias(foto_a: dict, foto_b: dict) -> list:
    """Nombres de las partes que no coinciden. Lista vacía = resultados iguales."""
    return [parte for parte in foto_a if foto_a[parte] != foto_b[parte]]
