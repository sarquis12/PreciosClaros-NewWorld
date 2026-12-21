"""Pruebas del procesamiento completo de cada archivo de entrada.

Verifican que el resultado coincide con las tablas «Datos sucios incluidos» del
README: cada línea sucia termina en el grupo y con el motivo previstos.
"""

from datetime import date
from pathlib import Path

import pytest

from carrito.origenes import ORIGENES, Origen
from carrito.procesar import Precio, deduplicar, procesar_origen

RAIZ = Path(__file__).resolve().parent.parent


def motivos(lista):
    return {item.linea: item.motivo for item in lista}


def test_super_a_cuentas_y_motivos():
    r = procesar_origen(ORIGENES["super_a"], RAIZ)

    assert r.filas_origen == 42
    assert (len(r.validas), len(r.rechazadas), len(r.descartadas)) == (34, 6, 2)
    assert r.filas_origen == len(r.validas) + len(r.rechazadas) + len(r.descartadas)

    assert motivos(r.rechazadas) == {
        38: "fecha inválida",
        39: "fecha vacía",
        40: "EAN inválido: dígito verificador incorrecto",
        41: "EAN vacío",
        42: "precio vacío",
        43: "precio no positivo",
    }
    assert motivos(r.descartadas) == {
        7: "versión anterior del mismo EAN",
        36: "duplicado exacto",
    }


def test_super_a_azucar_queda_la_fecha_mas_reciente():
    r = procesar_origen(ORIGENES["super_a"], RAIZ)
    azucar = [p for p in r.validas if p.ean == "7790000000065"]
    assert len(azucar) == 1
    assert azucar[0].linea == 37
    assert azucar[0].precio_centavos == 118800
    assert azucar[0].fecha == date(2026, 12, 19)


def test_super_b_cuentas_y_motivos():
    r = procesar_origen(ORIGENES["super_b"], RAIZ)

    assert r.filas_origen == 41
    assert (len(r.validas), len(r.rechazadas), len(r.descartadas)) == (34, 5, 2)

    assert motivos(r.rechazadas) == {
        38: "fecha inválida",
        39: "fecha vacía",
        40: "precio no numérico",
        41: "formato de fecha inesperado",
        42: "EAN inválido: debe tener 13 dígitos",
    }
    assert motivos(r.descartadas) == {
        36: "duplicado exacto",
        37: "duplicado exacto",
    }


def test_super_b_lee_windows_1252_y_montos_con_coma():
    r = procesar_origen(ORIGENES["super_b"], RAIZ)
    cafe = next(p for p in r.validas if p.ean == "7790000000102")
    assert cafe.descripcion == "CAFÉ MOLIDO 250 G"
    assert cafe.precio_centavos == 407400


def test_super_b_como_utf8_falla():
    """Prueba que el encoding importa: leído como UTF-8, el archivo no se puede abrir."""
    mal_configurado = Origen(**{**ORIGENES["super_b"].__dict__, "encoding": "utf-8"})
    with pytest.raises(UnicodeDecodeError):
        procesar_origen(mal_configurado, RAIZ)


def test_rechazo_guarda_la_fila_original():
    r = procesar_origen(ORIGENES["super_b"], RAIZ)
    rechazo = next(x for x in r.rechazadas if x.linea == 40)
    assert rechazo.fila["precio"] == "precio a confirmar"


# --- Deduplicación con datos armados a mano ---------------------------------------

def precio(linea, centavos, fecha, ean="7790000000010"):
    return Precio("x", ean, "Arroz", centavos, fecha, linea)


def test_deduplicar_empate_de_fecha_gana_la_ultima_fila():
    a = precio(2, 100, date(2026, 12, 1))
    b = precio(3, 200, date(2026, 12, 1))
    conservados, descartados = deduplicar([a, b])
    assert conservados == [b]
    assert [d.linea for d in descartados] == [2]


def test_deduplicar_fecha_mas_reciente_aunque_venga_antes():
    nueva = precio(2, 200, date(2026, 12, 5))
    vieja = precio(3, 100, date(2026, 12, 1))
    conservados, descartados = deduplicar([nueva, vieja])
    assert conservados == [nueva]
    assert descartados[0].motivo == "versión anterior del mismo EAN"


def test_deduplicar_no_toca_eans_distintos():
    a = precio(2, 100, date(2026, 12, 1), ean="7790000000010")
    b = precio(3, 100, date(2026, 12, 1), ean="7790000000027")
    conservados, descartados = deduplicar([a, b])
    assert conservados == [a, b]
    assert descartados == []


# --- Registros de la API ----------------------------------------------------------

def test_registros_de_la_api_pasan_por_las_mismas_reglas():
    from carrito.origenes import ORIGENES_API
    from carrito.procesar import filas_de_api, procesar_filas

    origen = ORIGENES_API["super_c"]
    registros = [
        {"ean": "7790000000010", "nombre": "Arroz", "precio": "1500.00", "actualizado_en": "2026-12-15T10:00:00Z"},
        {"ean": "7790000000027", "nombre": "Fideos", "precio": None, "actualizado_en": "2026-12-15T10:00:00Z"},
        {"ean": "7790000000034", "nombre": "Moñito", "precio": "900.00", "actualizado_en": "2026-02-30T10:00:00Z"},
    ]
    r = procesar_filas(origen, filas_de_api(origen, registros))
    assert [p.ean for p in r.validas] == ["7790000000010"]
    assert r.validas[0].fecha == date(2026, 12, 15)
    assert motivos(r.rechazadas) == {2: "precio vacío", 3: "fecha inválida"}
