"""Pruebas de cada regla de limpieza, valor por valor."""

from datetime import date

import pytest

from carrito.transformaciones import (
    ErrorDeDato,
    digito_verificador_ean13,
    monto_de_control,
    normalizar_descripcion,
    parsear_fecha,
    parsear_precio,
    validar_ean,
)


# --- EAN --------------------------------------------------------------------------

def test_digito_verificador_de_un_ean_real():
    # Mismos EAN que el catálogo: 7790000000010 (Arroz) y 7790000000379 (Jabón)
    assert digito_verificador_ean13("779000000001") == 0
    assert digito_verificador_ean13("779000000037") == 9


def test_ean_valido_se_devuelve_sin_espacios():
    assert validar_ean(" 7790000000379 ") == "7790000000379"


@pytest.mark.parametrize(
    "texto, motivo",
    [
        ("", "EAN vacío"),
        ("   ", "EAN vacío"),
        ("7790000ABC123", "EAN inválido: debe tener 13 dígitos"),
        ("779000000037", "EAN inválido: debe tener 13 dígitos"),
        ("7790000000370", "EAN inválido: dígito verificador incorrecto"),
    ],
)
def test_ean_invalido(texto, motivo):
    with pytest.raises(ErrorDeDato, match=motivo):
        validar_ean(texto)


# --- Precio -----------------------------------------------------------------------

@pytest.mark.parametrize(
    "texto, formato, centavos",
    [
        ("1019.70", "punto_decimal", 101970),
        ("1493.5", "punto_decimal", 149350),
        ("800", "punto_decimal", 80000),
        ("1.234,50", "coma_decimal", 123450),
        ("523,80", "coma_decimal", 52380),
        ("10.094,00", "coma_decimal", 1009400),
        ("1234,50", "coma_decimal", 123450),
        ("931", "coma_decimal", 93100),
    ],
)
def test_precio_a_centavos(texto, formato, centavos):
    assert parsear_precio(texto, formato) == centavos


def test_precio_no_pierde_centavos_por_float():
    # Con float, 0.29 * 100 da 28.999999999999996 y se perdería un centavo.
    assert parsear_precio("0.29", "punto_decimal") == 29


@pytest.mark.parametrize(
    "texto, formato, motivo",
    [
        ("", "punto_decimal", "precio vacío"),
        ("precio a confirmar", "coma_decimal", "precio no numérico"),
        ("1.234,50", "punto_decimal", "precio no numérico"),  # formato del otro origen
        ("1,234.50", "coma_decimal", "precio no numérico"),
        ("12.34", "coma_decimal", "precio no numérico"),       # punto que no es de miles
        ("-2781.00", "punto_decimal", "precio no positivo"),
        ("0,00", "coma_decimal", "precio no positivo"),
    ],
)
def test_precio_invalido(texto, formato, motivo):
    with pytest.raises(ErrorDeDato, match=motivo):
        parsear_precio(texto, formato)


# --- Fecha ------------------------------------------------------------------------

def test_fecha_iso():
    assert parsear_fecha("2026-12-19", "AAAA-MM-DD") == date(2026, 12, 19)


def test_fecha_argentina():
    assert parsear_fecha("16/12/2026", "DD/MM/AAAA") == date(2026, 12, 16)


@pytest.mark.parametrize(
    "texto, formato, motivo",
    [
        ("", "AAAA-MM-DD", "fecha vacía"),
        ("2024-13-01", "AAAA-MM-DD", "fecha inválida"),         # mes 13
        ("31/02/2024", "DD/MM/AAAA", "fecha inválida"),         # 31 de febrero
        ("2026-12-18", "DD/MM/AAAA", "formato de fecha inesperado"),
        ("18/12/2026", "AAAA-MM-DD", "formato de fecha inesperado"),
        ("5/6/2026", "DD/MM/AAAA", "formato de fecha inesperado"),
    ],
)
def test_fecha_invalida(texto, formato, motivo):
    with pytest.raises(ErrorDeDato, match=motivo):
        parsear_fecha(texto, formato)


def test_fecha_con_hora_de_la_api():
    assert parsear_fecha("2026-12-15T10:30:00Z", "AAAA-MM-DDTHH:MM:SSZ") == date(2026, 12, 15)
    with pytest.raises(ErrorDeDato, match="fecha inválida"):
        parsear_fecha("2026-02-30T10:00:00Z", "AAAA-MM-DDTHH:MM:SSZ")
    with pytest.raises(ErrorDeDato, match="formato de fecha inesperado"):
        parsear_fecha("2026-12-15", "AAAA-MM-DDTHH:MM:SSZ")


def test_29_de_febrero_solo_en_bisiesto():
    assert parsear_fecha("29/02/2024", "DD/MM/AAAA") == date(2024, 2, 29)
    with pytest.raises(ErrorDeDato, match="fecha inválida"):
        parsear_fecha("29/02/2026", "DD/MM/AAAA")


# --- Texto ------------------------------------------------------------------------

def test_normalizar_descripcion():
    assert normalizar_descripcion("  CAFÉ   MOLIDO 250 G ") == "CAFÉ MOLIDO 250 G"


# --- Monto de control (para la conciliación) ----------------------------------------

@pytest.mark.parametrize(
    "texto, formato, esperado",
    [
        ("1.234,50", "coma_decimal", 123450),
        ("-2781.00", "punto_decimal", -278100),  # se rechaza, pero su monto se lee
        ("", "punto_decimal", None),
        ("precio a confirmar", "coma_decimal", None),
    ],
)
def test_monto_de_control(texto, formato, esperado):
    assert monto_de_control(texto, formato) == esperado
