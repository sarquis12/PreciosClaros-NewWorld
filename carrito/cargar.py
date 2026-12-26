"""Proceso de carga: lee cada origen, guarda en SQLite y deja el informe.

Reanudación (etapa 5): todo avance se guarda en transacciones chicas, y al volver a
correr se retoma la corrida que quedó sin terminar:
  - un origen en archivo se guarda entero en una transacción (precios, rechazos y
    conciliación). Si ya tiene su conciliación en esta corrida, se saltea.
  - la API se descarga primero a `staging_api`, página por página, con el cursor de la
    siguiente en la misma transacción. Al retomar, sigue desde ese cursor.
  - cuando la descarga está completa, los registros se procesan y se guardan de una vez,
    igual que un archivo.

Carga incremental (etapa 6):
  - archivos: cada fila cargada deja su huella (hash). En la próxima corrida, una fila
    con huella conocida que sigue siendo lo guardado va a «sin cambios» y no se recarga.
  - API: se guarda la fecha más nueva recibida (marca de agua) y la próxima corrida pide
    `desde` = marca - MARGEN. Lo que vuelve por el margen cae en «sin cambios» por huella.
"""

import time
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from carrito import base, conciliacion
from carrito.cliente_api import ErrorDeApi, recorrer_paginas
from carrito.origenes import ORIGENES, ORIGENES_API
from carrito.procesar import Descarte, filas_de_api, procesar_filas, procesar_origen
from carrito.transformaciones import ErrorDeDato, parsear_fecha

# Margen de solapamiento de la API: se vuelve a pedir la última hora ya recibida, por si
# llegaron registros con una fecha igual o apenas anterior a la marca (por ejemplo,
# cargados en el origen mientras se descargaba).
MARGEN = timedelta(hours=1)
FORMATO_API = "%Y-%m-%dT%H:%M:%SZ"


class CorteSimulado(Exception):
    """Se lanza a propósito para probar la reanudación (ver `cortar_despues_de_pagina`)."""


def guardar_origen(conexion, corrida_id: int, nombre: str, resultado,
                   marca_agua: str | None = None) -> dict:
    """Upsert de las válidas, huellas, rechazos, conciliación y marca de agua, en una
    transacción."""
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
        base.guardar_huellas(conexion, nombre, [p.huella for p in cargadas])
        if marca_agua:
            base.guardar_marca_agua(conexion, nombre, marca_agua)
        base.guardar_rechazos(conexion, corrida_id, nombre, resultado.rechazadas)
        fila = conciliacion.calcular(nombre, resultado, descartadas)
        base.guardar_conciliacion(conexion, {"corrida_id": corrida_id, **fila})
    return fila


def calcular_desde(marca_agua: str | None) -> str | None:
    """Qué pedirle a la API: la marca de agua menos el margen. Sin marca, todo."""
    if marca_agua is None:
        return None
    return (datetime.strptime(marca_agua, FORMATO_API) - MARGEN).strftime(FORMATO_API)


def nueva_marca_agua(origen, registros: list) -> str | None:
    """La fecha más nueva entre los registros con fecha válida."""
    validas = []
    for r in registros:
        try:
            parsear_fecha(r.get("actualizado_en") or "", origen.formato_fecha)
            validas.append(r["actualizado_en"])
        except ErrorDeDato:
            pass
    return max(validas, default=None)


def descargar_api(conexion, corrida_id: int, nombre: str, http: httpx.Client, dormir,
                  cortar_despues_de_pagina: int | None = None) -> None:
    """Descarga la API a staging_api, retomando desde el último cursor guardado.

    `desde` sale de la marca de agua, que solo cambia cuando el origen termina de
    guardarse: por eso al retomar se calcula igual y el cursor guardado sigue valiendo.
    """
    cursor, completa, guardados = base.leer_progreso(conexion, corrida_id, nombre)
    if completa:
        return
    if guardados:
        print(f"  {nombre}: retomando la descarga después de {guardados} registros")
    desde = calcular_desde(base.leer_marca_agua(conexion, nombre))
    if desde and not guardados:
        print(f"  {nombre}: carga incremental, pidiendo cambios desde {desde}")

    paginas = 0
    for registros, siguiente in recorrer_paginas(http, desde=desde, cursor=cursor, dormir=dormir):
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
            huellas = base.leer_huellas(conexion, nombre)
            vigentes = base.leer_vigentes(conexion, nombre)
            guardar_origen(conexion, corrida_id, nombre,
                           procesar_origen(origen, raiz, huellas, vigentes))
            print(f"  {nombre}: cargado")

        for nombre, origen in ORIGENES_API.items():
            if base.origen_guardado(conexion, corrida_id, nombre):
                print(f"  {nombre}: ya cargado en esta corrida, se saltea")
                continue
            cliente = http or httpx.Client(base_url=origen.url, timeout=10)
            descargar_api(conexion, corrida_id, nombre, cliente, dormir, cortar_despues_de_pagina)
            registros = base.leer_staging(conexion, corrida_id, nombre)
            huellas = base.leer_huellas(conexion, nombre)
            vigentes = base.leer_vigentes(conexion, nombre)
            resultado = procesar_filas(origen, filas_de_api(origen, registros), huellas, vigentes)
            guardar_origen(conexion, corrida_id, nombre, resultado,
                           marca_agua=nueva_marca_agua(origen, registros))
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
