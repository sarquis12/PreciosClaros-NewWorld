"""Carga incremental (punto 5 del núcleo): la segunda corrida trae solo lo nuevo o cambiado.

Las pruebas trabajan sobre una copia de datos/ en una carpeta temporal, para poder
modificar los CSV sin tocar los originales.
"""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api_simulada.app import crear_app
from carrito import base
from carrito.cargar import calcular_desde, cargar
from carrito.conciliacion import cuadra

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def entorno(tmp_path):
    """Copia de los datos + una API que conserva su estado entre corridas."""
    shutil.copytree(RAIZ / "datos", tmp_path / "datos")
    return tmp_path, TestClient(crear_app(prob_429=0))


def correr(entorno):
    carpeta, api = entorno
    r = cargar(carpeta, carpeta / "carrito.db", carpeta / "salida", http=api, dormir=lambda s: None)
    return {f["comercio"]: f for f in r["conciliacion"]}


def grupos(fila):
    return fila["cargadas"], fila["sin_cambios"], fila["rechazadas"], fila["descartadas"]


def test_segunda_corrida_sin_cambios_no_carga_nada(entorno):
    primera = correr(entorno)
    assert [primera[c]["cargadas"] for c in ("super_a", "super_b", "super_c")] == [34, 34, 36]

    segunda = correr(entorno)
    assert all(cuadra(f) for f in segunda.values())
    # super_a: las 34 cargadas + la copia exacta de la línea 4 están sin cambios.
    # La versión vieja del azúcar se vuelve a evaluar y se descarta: la base tiene una más nueva.
    assert grupos(segunda["super_a"]) == (0, 35, 6, 1)
    assert grupos(segunda["super_b"]) == (0, 36, 5, 0)
    # super_c: solo vuelven los 2 registros de la última hora (margen de solapamiento)
    assert segunda["super_c"]["filas_origen"] == 2
    assert grupos(segunda["super_c"]) == (0, 2, 0, 0)


def test_los_rechazados_siguen_apareciendo(entorno):
    correr(entorno)
    correr(entorno)
    carpeta, _ = entorno
    con = base.conectar(carpeta / "carrito.db")
    por_corrida = dict(con.execute(
        "SELECT corrida_id, COUNT(*) FROM rechazos WHERE comercio != 'super_c' GROUP BY corrida_id"))
    assert por_corrida == {1: 11, 2: 11}


def test_archivo_modificado_trae_solo_lo_cambiado(entorno):
    carpeta, _ = entorno
    correr(entorno)

    # Súper A: cambia el precio del arroz y aparece el jabón de tocador con EAN correcto
    ruta_a = carpeta / "datos/entrada/super_a.csv"
    texto = ruta_a.read_text(encoding="utf-8")
    texto = texto.replace("7790000000010,Arroz largo fino 1 kg,1493.50,2026-12-10",
                          "7790000000010,Arroz largo fino 1 kg,1550.00,2026-12-20")
    texto += "7790000000379,Jabón de tocador 90 g,720.00,2026-12-20\n"
    ruta_a.write_text(texto, encoding="utf-8")

    # Súper B: cambia el precio de la sal (Windows-1252, ; y CRLF, como el original)
    ruta_b = carpeta / "datos/entrada/super_b.csv"
    datos_b = ruta_b.read_bytes().replace(b"SAL FINA 500 G;523,80;16/12/2026",
                                          b"SAL FINA 500 G;549,90;20/12/2026", 1)
    ruta_b.write_bytes(datos_b)

    segunda = correr(entorno)
    assert all(cuadra(f) for f in segunda.values())
    assert grupos(segunda["super_a"]) == (2, 34, 6, 1)
    # la sal cambió en la línea 2, pero su copia exacta de la línea 36 tiene el precio
    # viejo: llega igual a la huella vieja y queda sin cambios
    assert segunda["super_b"]["cargadas"] == 1

    con = base.conectar(carpeta / "carrito.db")
    arroz = con.execute("SELECT precio_centavos FROM precios WHERE comercio='super_a' "
                        "AND ean='7790000000010'").fetchone()[0]
    assert arroz == 155000
    assert con.execute("SELECT COUNT(*) FROM precios WHERE comercio='super_a'").fetchone()[0] == 35


def test_api_con_cambios_trae_solo_los_cambios(entorno):
    carpeta, api = entorno
    correr(entorno)
    assert api.post("/simular-cambios").json() == {"aplicados": 4}

    segunda = correr(entorno)
    c = segunda["super_c"]
    assert cuadra(c)
    assert c["filas_origen"] == 6  # 2 por el margen + 4 cambios
    assert grupos(c) == (4, 2, 0, 0)

    con = base.conectar(carpeta / "carrito.db")
    assert base.leer_marca_agua(con, "super_c") == "2026-12-21T09:00:00Z"
    jabon = con.execute("SELECT precio_centavos FROM precios WHERE comercio='super_c' "
                        "AND ean='7790000000379'").fetchone()
    assert jabon[0] == 65500  # antes estaba rechazado (precio null); ahora es nuevo


def test_simular_cambios_dos_veces_no_duplica(entorno):
    _, api = entorno
    assert api.post("/simular-cambios").json()["aplicados"] == 4
    assert api.post("/simular-cambios").json()["aplicados"] == 0


def test_calcular_desde_resta_el_margen():
    assert calcular_desde(None) is None
    assert calcular_desde("2026-12-18T16:56:00Z") == "2026-12-18T15:56:00Z"
    assert calcular_desde("2026-12-01T00:30:00Z") == "2026-11-30T23:30:00Z"


ARROZ = "7790000000010,Arroz largo fino 1 kg,1493.50,2026-12-10"


def precio_arroz(carpeta):
    con = base.conectar(carpeta / "carrito.db")
    precio = con.execute("SELECT precio_centavos FROM precios WHERE comercio='super_a' "
                         "AND ean='7790000000010'").fetchone()[0]
    con.close()
    return precio


def test_precio_que_vuelve_al_valor_anterior_se_actualiza(entorno):
    """1493,50 -> 1550 -> 1493,50 con la misma fecha: la fila de la tercera corrida ya
    tiene huella (de la primera), pero no es lo que está guardado y hay que cargarla."""
    carpeta, _ = entorno
    ruta = carpeta / "datos/entrada/super_a.csv"
    original = ruta.read_text(encoding="utf-8")
    correr(entorno)

    ruta.write_text(original.replace(ARROZ, ARROZ.replace("1493.50", "1550.00")), encoding="utf-8")
    correr(entorno)
    assert precio_arroz(carpeta) == 155000

    ruta.write_text(original, encoding="utf-8")
    tercera = correr(entorno)
    assert precio_arroz(carpeta) == 149350
    assert cuadra(tercera["super_a"])
    assert grupos(tercera["super_a"]) == (1, 34, 6, 1)

    cuarta = correr(entorno)  # y después queda estable
    assert grupos(cuarta["super_a"]) == (0, 35, 6, 1)


def test_dos_precios_con_la_misma_fecha_no_se_alternan(entorno):
    """Gana la última fila del archivo, también en las corridas siguientes."""
    carpeta, _ = entorno
    ruta = carpeta / "datos/entrada/super_a.csv"
    texto = ruta.read_text(encoding="utf-8")
    ruta.write_text(texto + ARROZ.replace("1493.50", "1550.00") + "\n", encoding="utf-8")

    correr(entorno)
    assert precio_arroz(carpeta) == 155000
    for _ in range(2):
        siguiente = correr(entorno)
        assert precio_arroz(carpeta) == 155000
        assert siguiente["super_a"]["cargadas"] == 0
        assert cuadra(siguiente["super_a"])
