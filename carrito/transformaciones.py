"""Transformaciones de un valor por vez: validan y normalizan un campo.

Cada función recibe el texto tal como viene del archivo y devuelve el valor limpio, o
lanza ErrorDeDato con el motivo del rechazo. No leen archivos ni tocan la base: por eso
se pueden probar una por una (tests/test_transformaciones.py).
"""

import re
from datetime import date, datetime
from decimal import Decimal


class ErrorDeDato(ValueError):
    """Un campo no cumple una regla. El mensaje es el motivo que va a rechazados.csv."""


# --- EAN --------------------------------------------------------------------------

def digito_verificador_ean13(primeros_12: str) -> int:
    """Calcula el dígito verificador de un EAN-13.

    Los 12 primeros dígitos se multiplican alternadamente por 1 y por 3 (empezando por 1),
    se suman, y el verificador es lo que le falta a esa suma para llegar a la decena
    siguiente.
    """
    suma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(primeros_12))
    return (10 - suma % 10) % 10


def validar_ean(texto: str) -> str:
    ean = texto.strip()
    if ean == "":
        raise ErrorDeDato("EAN vacío")
    if len(ean) != 13 or not ean.isdigit():
        raise ErrorDeDato("EAN inválido: debe tener 13 dígitos")
    if digito_verificador_ean13(ean[:12]) != int(ean[12]):
        raise ErrorDeDato("EAN inválido: dígito verificador incorrecto")
    return ean


# --- Precio -----------------------------------------------------------------------

# 1493.50 | 1493 | -2781.00
_PRECIO_PUNTO = re.compile(r"-?\d+(\.\d{1,2})?")
# 1.234,50 | 523,80 | 1234,50 | 931
_PRECIO_COMA = re.compile(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d{1,2})?")


def texto_a_centavos(texto: str, formato: str) -> int:
    """Convierte el monto del archivo a centavos enteros: "1.234,50" -> 123450.

    No juzga si el monto tiene sentido (acepta negativos y cero): solo si se puede
    leer. Se usa Decimal y nunca float: float no representa exacto 0,10 y las sumas
    de control de la conciliación dejarían de cuadrar por centavos.
    """
    valor = texto.strip()
    if valor == "":
        raise ErrorDeDato("precio vacío")

    if formato == "punto_decimal":
        if not _PRECIO_PUNTO.fullmatch(valor):
            raise ErrorDeDato("precio no numérico")
        numero = Decimal(valor)
    elif formato == "coma_decimal":
        if not _PRECIO_COMA.fullmatch(valor):
            raise ErrorDeDato("precio no numérico")
        numero = Decimal(valor.replace(".", "").replace(",", "."))
    else:
        raise ValueError(f"formato de precio desconocido: {formato}")
    return int(numero * 100)


def parsear_precio(texto: str, formato: str) -> int:
    """Regla del precio: tiene que poder leerse y ser mayor que cero."""
    centavos = texto_a_centavos(texto, formato)
    if centavos <= 0:
        raise ErrorDeDato("precio no positivo")
    return centavos


def monto_de_control(texto: str, formato: str) -> int | None:
    """Monto que la fila aporta a la suma de control de la conciliación.

    Es el monto tal como vino, aunque la fila se rechace (un precio negativo suma
    negativo). Si no se puede leer (vacío o "precio a confirmar") devuelve None: suma 0
    y el informe lo cuenta como fila sin monto.
    """
    try:
        return texto_a_centavos(texto, formato)
    except ErrorDeDato:
        return None


# --- Fecha ------------------------------------------------------------------------

_FECHA_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")   # AAAA-MM-DD
_FECHA_AR = re.compile(r"(\d{2})/(\d{2})/(\d{4})")    # DD/MM/AAAA
_FECHA_HORA_UTC = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z")  # API


def parsear_fecha(texto: str, formato: str) -> date:
    """Convierte la fecha según el único formato aceptado para el origen.

    En la API la fecha trae hora (AAAA-MM-DDTHH:MM:SSZ); se valida completa y se
    guarda solo el día, igual que en los archivos.

    Distingue dos errores: el texto no tiene la forma esperada ("formato de fecha
    inesperado") o la tiene pero la fecha no existe, como 31/02 o mes 13 ("fecha
    inválida").
    """
    valor = texto.strip()
    if valor == "":
        raise ErrorDeDato("fecha vacía")

    if formato == "AAAA-MM-DD":
        partes = _FECHA_ISO.fullmatch(valor)
        if not partes:
            raise ErrorDeDato("formato de fecha inesperado")
        anio, mes, dia = partes.groups()
    elif formato == "DD/MM/AAAA":
        partes = _FECHA_AR.fullmatch(valor)
        if not partes:
            raise ErrorDeDato("formato de fecha inesperado")
        dia, mes, anio = partes.groups()
    elif formato == "AAAA-MM-DDTHH:MM:SSZ":
        partes = _FECHA_HORA_UTC.fullmatch(valor)
        if not partes:
            raise ErrorDeDato("formato de fecha inesperado")
        try:
            return datetime(*(int(x) for x in partes.groups())).date()
        except ValueError:
            raise ErrorDeDato("fecha inválida") from None
    else:
        raise ValueError(f"formato de fecha desconocido: {formato}")

    try:
        return date(int(anio), int(mes), int(dia))
    except ValueError:
        raise ErrorDeDato("fecha inválida") from None


# --- Texto ------------------------------------------------------------------------

def normalizar_descripcion(texto: str) -> str:
    """Saca espacios de los bordes y junta espacios repetidos. No cambia mayúsculas:
    la descripción es solo para mostrar; la identidad del producto es el EAN."""
    return " ".join(texto.split())
