"""Proceso de carga: lee cada origen, guarda en SQLite y deja el informe.

Reanudación (etapa 5): todo avance se guarda en transacciones chicas, y al volver a
correr se retoma la corrida que quedó sin terminar:
  - un origen en archivo se guarda entero en una transacción (precios, rechazos y
    conciliación). Si ya tiene su conciliación en esta corrida, se saltea.
  - la API se descarga primero a `staging_api`, página por página, con el cursor de la
    siguiente en la misma transacción. Al retomar, sigue desde ese cursor.
  - cuando la descarga está completa, los registros se procesan y se guardan de una vez,
    igual que un archivo.
"""

import time
from pathlib import Path

import httpx

from carrito import base, conciliacion
from carrito.cliente_api import ErrorDeApi, recorrer_paginas
from carrito.origenes import ORIGENES, ORIGENES_API
from carrito.procesar import Descarte, filas_de_api, procesar_filas, procesar_origen


class CorteSimulado(Exception):
    """Se lanza a propósito para probar la reanudación (ver `cortar_despues_de_pagina`)."""


def guardar_origen(conexion, corrida_id: int, nombre: str, resultado) -> dict:
    """Upsert de las válidas, rechazos y fila de conciliación, en una transacción."""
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
        base.guardar_rechazos(conexion, corrida_id, nombre, resultado.rechazadas)
        fila = conciliacion.calcular(nombre, resultado, descartadas)
        base.guardar_conciliacion(conexion, {"corrida_id": corrida_id, **fila})
    return fila


def descargar_api(conexion, corrida_id: int, nombre: str, http: httpx.Client, dormir,
                  cortar_despues_de_pagina: int | None = None) -> None:
    """Descarga la API a staging_api, retomando desde el último cursor guardado."""
    cursor, completa, guardados = base.leer_progreso(conexion, corrida_id, nombre)
    if completa:
        return
    if guardados:
        print(f"  {nombre}: retomando la descarga después de {guardados} registros")

    paginas = 0
    for registros, siguiente in recorrer_paginas(http, cursor=cursor, dormir=dormir):
        base.guardar_pagina(conexion, corrida_id, nombre, guardados + 1, registros, siguiente)
        guardados += len(registros)
        paginas += 1
        print(f"  {nombre}: página guardada ({guardados} registros en total)")
        if cortar_despues_de_pagina is not None and paginas == cortar_despues_de_pagina:
            raise CorteSimulado(f"corte simulado después de la página {paginas}")


def cargar(raiz: Path, ruta_base: Path, carpeta_salida: Path,
           http: httpx.Client | None = None, dormir=time.sleep,
           cortar_despues_de_pagina: int | None = None) -> dict:
    """Corre la carga completa (o retoma la que quedó sin terminar).

    `http` y `dormir` se pueden reemplazar en las pruebas (API en memoria, sin esperas).
    Si la API falla después de los reintentos, la corrida queda como 'fallida' y se
    lanza ErrorDeApi; la próxima ejecución la retoma.
    """
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    conexion = base.conectar(ruta_base)
    corrida_id = base.corrida_pendiente(conexion)
    if corrida_id is None:
        corrida_id = base.iniciar_corrida(conexion)
    else:
        print(f"Retomando corrida {corrida_id}, que había quedado sin terminar")
        base.reabrir_corrida(conexion, corrida_id)

    try:
        for nombre, origen in ORIGENES.items():
            if base.origen_guardado(conexion, corrida_id, nombre):
                print(f"  {nombre}: ya cargado en esta corrida, se saltea")
                continue
            guardar_origen(conexion, corrida_id, nombre, procesar_origen(origen, raiz))
            print(f"  {nombre}: cargado")

        for nombre, origen in ORIGENES_API.items():
            if base.origen_guardado(conexion, corrida_id, nombre):
                print(f"  {nombre}: ya cargado en esta corrida, se saltea")
                continue
            cliente = http or httpx.Client(base_url=origen.url, timeout=10)
            descargar_api(conexion, corrida_id, nombre, cliente, dormir, cortar_despues_de_pagina)
            registros = base.leer_staging(conexion, corrida_id, nombre)
            resultado = procesar_filas(origen, filas_de_api(origen, registros))
            guardar_origen(conexion, corrida_id, nombre, resultado)
            print(f"  {nombre}: cargado")
    except (ErrorDeApi, httpx.HTTPError):
        base.terminar_corrida(conexion, corrida_id, estado="fallida")
        conexion.close()
        raise

    # El informe y los rechazados se arman desde la base, no desde memoria: así salen
    # completos aunque parte de la corrida se haya hecho antes de un corte.
    inicio = conexion.execute("SELECT inicio FROM corridas WHERE id = ?", (corrida_id,)).fetchone()[0]
    filas_conciliacion = base.leer_conciliacion(conexion, corrida_id)
    ruta_rechazados = carpeta_salida / f"rechazados_{corrida_id}.csv"
    conciliacion.escribir_rechazados(ruta_rechazados, base.leer_rechazos(conexion, corrida_id))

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
