"""Procesa un origen (archivo o API): valida cada fila y deduplica.

El resultado separa cada fila de origen en exactamente uno de cuatro grupos:
  - sin_cambios:  ya se cargó en una corrida anterior (misma huella) y no hay que volver a
                  guardarla
  - validas:      pasan todas las reglas (se cargan en la base)
  - rechazadas:   no cumplen una regla; llevan el motivo
  - descartadas:  son válidas pero repetidas (duplicado exacto o versión anterior)
Así se cumple siempre: filas de origen = sin cambios + validas + rechazadas + descartadas.
"""

import csv
import hashlib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from carrito.origenes import Origen
from carrito.transformaciones import (
    ErrorDeDato,
    monto_de_control,
    normalizar_descripcion,
    parsear_fecha,
    parsear_precio,
    validar_ean,
)


@dataclass
class Precio:
    comercio: str
    ean: str
    descripcion: str
    precio_centavos: int
    fecha: date
    linea: int  # línea del archivo (el encabezado es la línea 1)
    huella: str = ""  # hash de la fila original (carga incremental, etapa 6)


@dataclass
class Rechazo:
    linea: int
    motivo: str
    fila: dict  # la fila tal como vino, para poder corregirla en el origen
    monto_control: int | None = None  # ver transformaciones.monto_de_control


@dataclass
class Descarte:
    linea: int
    motivo: str
    precio: Precio


@dataclass
class SinCambio:
    linea: int
    monto_control: int | None


@dataclass
class Resultado:
    filas_origen: int = 0
    suma_origen: int = 0     # suma de control de todas las filas, en centavos
    filas_sin_monto: int = 0  # filas cuyo monto no se pudo leer (suman 0)
    validas: list = field(default_factory=list)
    rechazadas: list = field(default_factory=list)
    descartadas: list = field(default_factory=list)
    sin_cambios: list = field(default_factory=list)


def leer_filas(origen: Origen, raiz: Path = Path(".")):
    """Devuelve (número de línea, fila con nombres de columna comunes).

    newline="" deja que el módulo csv maneje los CRLF de Windows.
    """
    ruta = raiz / origen.archivo
    with open(ruta, encoding=origen.encoding, newline="") as archivo:
        lector = csv.DictReader(archivo, delimiter=origen.separador)
        faltantes = set(origen.columnas) - set(lector.fieldnames or [])
        if faltantes:
            raise ValueError(f"{ruta}: faltan columnas {sorted(faltantes)}")
        for fila in lector:
            # line_num es la última línea leída: coincide con la fila porque no hay
            # campos con saltos de línea adentro.
            comun = {nuevo: (fila[viejo] or "") for viejo, nuevo in origen.columnas.items()}
            yield lector.line_num, comun


def filas_de_api(origen, registros):
    """Convierte los registros JSON de la API al mismo formato que leer_filas.

    El "número de línea" de un registro de la API es su posición en la respuesta
    (1, 2, 3...), contando todas las páginas. Un valor null se trata como vacío.
    """
    for numero, registro in enumerate(registros, start=1):
        comun = {}
        for campo, nuevo in origen.columnas.items():
            valor = registro.get(campo)
            comun[nuevo] = "" if valor is None else str(valor)
        yield numero, comun


def huella(comercio: str, fila: dict) -> str:
    """Hash SHA-256 de la fila tal como vino. Si cualquier campo cambia, cambia la huella.

    Se calcula sobre el texto original (antes de limpiar), así una fila idéntica a una
    ya cargada se reconoce sin volver a validarla.
    """
    texto = "\x1f".join([comercio, fila["ean"], fila["descripcion"], fila["precio"], fila["fecha"]])
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def validar_fila(origen, linea: int, fila: dict) -> Precio:
    """Aplica las reglas campo por campo. Lanza ErrorDeDato con el primer motivo."""
    return Precio(
        comercio=origen.comercio,
        ean=validar_ean(fila["ean"]),
        descripcion=normalizar_descripcion(fila["descripcion"]),
        precio_centavos=parsear_precio(fila["precio"], origen.formato_precio),
        fecha=parsear_fecha(fila["fecha"], origen.formato_fecha),
        linea=linea,
    )


def deduplicar(precios: list) -> tuple[list, list]:
    """Deja un precio por EAN. Devuelve (conservados, descartados).

    1. Duplicado exacto (mismo EAN, descripción, precio y fecha que una fila anterior):
       se descarta la repetición.
    2. Mismo EAN con datos distintos: se conserva la fecha más reciente; si empatan,
       la última fila del archivo. Las demás se descartan como versión anterior.
    """
    descartados = []
    vistos = set()
    sin_exactos = []
    for p in precios:
        clave = (p.ean, p.descripcion, p.precio_centavos, p.fecha)
        if clave in vistos:
            descartados.append(Descarte(p.linea, "duplicado exacto", p))
        else:
            vistos.add(clave)
            sin_exactos.append(p)

    ganador_por_ean = {}
    for p in sin_exactos:  # recorre en orden de archivo: ante empate gana la última
        actual = ganador_por_ean.get(p.ean)
        if actual is None or p.fecha >= actual.fecha:
            ganador_por_ean[p.ean] = p

    conservados = []
    for p in sin_exactos:
        if ganador_por_ean[p.ean] is p:
            conservados.append(p)
        else:
            descartados.append(Descarte(p.linea, "versión anterior del mismo EAN", p))

    descartados.sort(key=lambda d: d.linea)
    return conservados, descartados


def procesar_origen(origen: Origen, raiz: Path = Path("."), huellas_conocidas=frozenset(),
                    vigentes: dict | None = None) -> Resultado:
    """Procesa un origen en archivo CSV."""
    return procesar_filas(origen, leer_filas(origen, raiz), huellas_conocidas, vigentes)


def procesar_filas(origen, filas, huellas_conocidas=frozenset(),
                   vigentes: dict | None = None) -> Resultado:
    """Valida y deduplica filas ya leídas: (número de línea, fila con nombres comunes).

    Es igual para archivos y para la API: solo cambia de dónde vienen las filas.

    Carga incremental: `huellas_conocidas` son las de las filas cargadas en corridas
    anteriores y `vigentes` es lo que hay guardado, ean -> (descripción, centavos, fecha).
    Una fila que gana la deduplicación va a «sin cambios» si tiene huella conocida y
    además es lo que está guardado. La huella sola no alcanza: si un precio cambia y
    después vuelve al valor anterior, su huella es conocida pero hay que cargarlo.
    """
    vigentes = vigentes or {}
    resultado = Resultado()
    aceptadas = []
    for linea, fila in filas:
        resultado.filas_origen += 1
        monto = monto_de_control(fila["precio"], origen.formato_precio)
        if monto is None:
            resultado.filas_sin_monto += 1
        else:
            resultado.suma_origen += monto
        try:
            precio = validar_fila(origen, linea, fila)
            precio.huella = huella(origen.comercio, fila)
            aceptadas.append(precio)
        except ErrorDeDato as error:
            resultado.rechazadas.append(Rechazo(linea, str(error), fila, monto))

    # Se deduplica con todas las filas, también las conocidas: así una fila que ya perdió
    # contra otra del mismo EAN vuelve a perder en las corridas siguientes.
    ganadoras, perdedoras = deduplicar(aceptadas)
    for p in ganadoras:
        guardado = vigentes.get(p.ean) == (p.descripcion, p.precio_centavos, p.fecha.isoformat())
        if p.huella in huellas_conocidas and guardado:
            resultado.sin_cambios.append(SinCambio(p.linea, p.precio_centavos))
        else:
            resultado.validas.append(p)
    for d in perdedoras:
        if d.precio.huella in huellas_conocidas:
            resultado.sin_cambios.append(SinCambio(d.linea, d.precio.precio_centavos))
        else:
            resultado.descartadas.append(d)
    return resultado
