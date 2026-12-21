"""Proceso de carga: lee cada origen, guarda en SQLite y deja el informe.

Por cada origen, los precios y su fila de conciliación se guardan en una sola
transacción: o queda todo, o no queda nada.
"""

import time
from pathlib import Path

import httpx

from carrito import base, conciliacion
from carrito.cliente_api import ErrorDeApi, recorrer_paginas
from carrito.origenes import ORIGENES, ORIGENES_API
from carrito.procesar import Descarte, filas_de_api, procesar_filas, procesar_origen


def leer_api(origen, http: httpx.Client, dormir) -> list:
    """Trae todos los registros de la API, página por página."""
    registros = []
    for pagina, _siguiente_cursor in recorrer_paginas(http, dormir=dormir):
        registros.extend(pagina)
    return registros


def guardar_origen(conexion, corrida_id: int, nombre: str, resultado) -> dict:
    """Upsert de las filas válidas y fila de conciliación, en una transacción."""
    descartadas = list(resultado.descartadas)
    with conexion:
        cargadas = []
        for precio in resultado.validas:
            if base.guardar_precio(conexion, precio, corrida_id):
                cargadas.append(precio)
            else:
                descartadas.append(
                    Descarte(precio.linea, "la base tiene un precio más reciente", precio)
                )
        resultado.validas = cargadas
        fila = conciliacion.calcular(nombre, resultado, descartadas)
        base.guardar_conciliacion(conexion, {"corrida_id": corrida_id, **fila})
    return fila


def cargar(raiz: Path, ruta_base: Path, carpeta_salida: Path,
           http: httpx.Client | None = None, dormir=time.sleep) -> dict:
    """Corre la carga completa. Devuelve un resumen con las rutas generadas.

    `http` y `dormir` se pueden reemplazar en las pruebas (API en memoria, sin esperas).
    Si la API falla después de los reintentos, la corrida queda como 'fallida' y se
    lanza ErrorDeApi. Los orígenes en archivo ya cargados quedan guardados.
    """
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    conexion = base.conectar(ruta_base)
    corrida_id = base.iniciar_corrida(conexion)
    inicio = conexion.execute("SELECT inicio FROM corridas WHERE id = ?", (corrida_id,)).fetchone()[0]

    filas_conciliacion = []
    rechazos = {}
    try:
        for nombre, origen in ORIGENES.items():
            resultado = procesar_origen(origen, raiz)
            filas_conciliacion.append(guardar_origen(conexion, corrida_id, nombre, resultado))
            rechazos[nombre] = resultado.rechazadas

        for nombre, origen in ORIGENES_API.items():
            cliente = http or httpx.Client(base_url=origen.url, timeout=10)
            registros = leer_api(origen, cliente, dormir)
            resultado = procesar_filas(origen, filas_de_api(origen, registros))
            filas_conciliacion.append(guardar_origen(conexion, corrida_id, nombre, resultado))
            rechazos[nombre] = resultado.rechazadas
    except (ErrorDeApi, httpx.HTTPError):
        base.terminar_corrida(conexion, corrida_id, estado="fallida")
        conexion.close()
        raise

    ruta_rechazados = carpeta_salida / f"rechazados_{corrida_id}.csv"
    conciliacion.escribir_rechazados(ruta_rechazados, corrida_id, rechazos)

    informe = conciliacion.texto_informe(corrida_id, inicio, filas_conciliacion)
    ruta_informe = carpeta_salida / f"informe_{corrida_id}.txt"
    ruta_informe.write_text(informe, encoding="utf-8")

    base.terminar_corrida(conexion, corrida_id)
    conexion.close()
    return {
        "corrida_id": corrida_id,
        "informe": informe,
        "ruta_informe": ruta_informe,
        "ruta_rechazados": ruta_rechazados,
        "conciliacion": filas_conciliacion,
    }
