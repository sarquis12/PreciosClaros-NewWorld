"""Pruebas del comparador del carrito."""

from datetime import date
from pathlib import Path

import pytest

from carrito import base
from carrito.comparador import (
    ErrorDeLista,
    comparar,
    conclusion,
    leer_lista,
    texto_comparacion,
)
from carrito.procesar import Precio

RAIZ = Path(__file__).resolve().parent.parent
ARROZ, YERBA, CAFE = "7790000000010", "7790000000089", "7790000000102"


def escribir_lista(tmp_path, texto):
    ruta = tmp_path / "lista.csv"
    ruta.write_text(texto, encoding="utf-8")
    return ruta


@pytest.fixture
def conexion(tmp_path):
    con = base.conectar(tmp_path / "t.db")
    precios = [
        ("super_a", ARROZ, 100000, "2026-12-10"), ("super_a", YERBA, 400000, "2026-12-12"),
        ("super_b", ARROZ, 90000, "2026-12-15"), ("super_b", YERBA, 380000, "2026-12-14"),
        ("super_c", ARROZ, 80000, "2026-12-16"),  # no tiene yerba
    ]
    with con:
        for comercio, ean, centavos, fecha in precios:
            p = Precio(comercio, ean, "x", centavos, date.fromisoformat(fecha), linea=0)
            base.guardar_precio(con, p, corrida_id=1)
    return con


def test_leer_lista_de_ejemplo():
    lista = leer_lista(RAIZ / "datos/lista_ejemplo.csv")
    assert len(lista) == 11
    assert lista[0].ean == ARROZ and lista[0].cantidad == 2


def test_leer_lista_suma_eans_repetidos(tmp_path):
    ruta = escribir_lista(tmp_path, f"ean;cantidad;producto\n{ARROZ};2;Arroz\n{ARROZ};1;Arroz\n")
    lista = leer_lista(ruta)
    assert len(lista) == 1 and lista[0].cantidad == 3


@pytest.mark.parametrize(
    "contenido, mensaje",
    [
        (f"ean;cantidad\n{ARROZ};0\n", "línea 2: la cantidad"),
        (f"ean;cantidad\n{ARROZ};dos\n", "línea 2: la cantidad"),
        ("ean;cantidad\n7790000000011;1\n", "línea 2: EAN inválido"),
        ("ean;cantidad\n", "vacía"),
        (f"codigo;cant\n{ARROZ};1\n", "columnas"),
    ],
)
def test_leer_lista_con_errores(tmp_path, contenido, mensaje):
    with pytest.raises(ErrorDeLista, match=mensaje):
        leer_lista(escribir_lista(tmp_path, contenido))


def test_comparar_totales_faltantes_y_fecha(conexion, tmp_path):
    lista = leer_lista(escribir_lista(tmp_path, f"ean;cantidad;producto\n{ARROZ};2;Arroz\n{YERBA};1;Yerba\n"))
    resultados = comparar(conexion, lista)

    # completos primero, del más barato; el incompleto al final aunque sume menos
    assert [t.comercio for t in resultados] == ["super_b", "super_a", "super_c"]
    b, a, c = resultados
    assert b.total_centavos == 2 * 90000 + 380000
    assert a.total_centavos == 2 * 100000 + 400000
    assert b.fecha_mas_vieja == "2026-12-14"
    assert [i.producto for i in c.faltantes] == ["Yerba"]

    barato, caro = conclusion(resultados)
    assert (barato.comercio, caro.comercio) == ("super_b", "super_a")
    texto = texto_comparacion(lista, resultados)
    assert "Conviene: super_b ($ 5.600,00)" in texto
    assert "Ahorro:   $ 400,00 frente a super_a" in texto
    assert "faltan 1: Yerba" in texto


def test_un_solo_completo(conexion, tmp_path):
    lista = leer_lista(escribir_lista(tmp_path, f"ean;cantidad\n{ARROZ};1\n{YERBA};1\n"))
    con = conexion
    with con:
        con.execute("DELETE FROM precios WHERE comercio = 'super_b' AND ean = ?", (YERBA,))
    texto = texto_comparacion(lista, comparar(con, lista))
    assert "Es el único con todos los productos" in texto


def test_ninguno_completo(conexion, tmp_path):
    lista = leer_lista(escribir_lista(tmp_path, f"ean;cantidad\n{CAFE};1\n"))
    texto = texto_comparacion(lista, comparar(conexion, lista))
    assert "Ningún supermercado tiene todos los productos" in texto
