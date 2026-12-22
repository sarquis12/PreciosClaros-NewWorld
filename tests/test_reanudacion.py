"""Reanudar tras un corte sin duplicar (punto 4 del núcleo).

Cada prueba corre una carga sin cortes en una carpeta y una carga cortada y retomada en
otra, y compara: precios, conciliación, rechazos y el archivo rechazados.csv tienen que
ser idénticos.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api_simulada.app import crear_app
from carrito import base
from carrito.cargar import CorteSimulado, cargar
from carrito.cliente_api import ErrorDeApi
from carrito.verificacion import diferencias, foto_de_la_base

RAIZ = Path(__file__).resolve().parent.parent


def api(prob_429=0.0, semilla=5):
    return TestClient(crear_app(prob_429=prob_429, semilla=semilla))


def correr(carpeta: Path, http=None, corte=None):
    return cargar(RAIZ, carpeta / "carrito.db", carpeta / "salida",
                  http=http or api(), dormir=lambda s: None, cortar_despues_de_pagina=corte)


def comparar(sin_corte: Path, con_corte: Path):
    assert diferencias(foto_de_la_base(sin_corte / "carrito.db"),
                       foto_de_la_base(con_corte / "carrito.db")) == []
    archivo = "salida/rechazados_1.csv"
    assert (sin_corte / archivo).read_bytes() == (con_corte / archivo).read_bytes()


@pytest.fixture
def sin_corte(tmp_path):
    carpeta = tmp_path / "sin_corte"
    correr(carpeta)
    return carpeta


@pytest.mark.parametrize("pagina", [1, 2, 3, 4])
def test_corte_en_la_api_y_retomar_da_lo_mismo(sin_corte, tmp_path, pagina):
    con_corte = tmp_path / "con_corte"
    with pytest.raises(CorteSimulado):
        correr(con_corte, http=api(prob_429=0.3), corte=pagina)

    # Estado después del corte: corrida sin terminar, archivos cargados, API a medias
    conexion = base.conectar(con_corte / "carrito.db")
    assert base.corrida_pendiente(conexion) == 1
    assert conexion.execute("SELECT COUNT(*) FROM staging_api").fetchone()[0] == pagina * 10
    assert not base.origen_guardado(conexion, 1, "super_c")
    conexion.close()

    r = correr(con_corte, http=api(prob_429=0.3))
    assert r["corrida_id"] == 1
    comparar(sin_corte, con_corte)


def test_dos_cortes_seguidos(sin_corte, tmp_path):
    con_corte = tmp_path / "con_corte"
    with pytest.raises(CorteSimulado):
        correr(con_corte, corte=1)
    with pytest.raises(CorteSimulado):
        correr(con_corte, corte=2)  # retoma y vuelve a cortarse
    correr(con_corte)
    comparar(sin_corte, con_corte)


def test_corte_en_medio_de_la_transaccion_de_un_archivo(sin_corte, tmp_path, monkeypatch):
    """Si el proceso muere en medio de guardar super_b, no queda nada de super_b."""
    con_corte = tmp_path / "con_corte"
    original = base.guardar_conciliacion

    def fallar_en_super_b(conexion, fila):
        if fila["comercio"] == "super_b":
            raise CorteSimulado("corte guardando super_b")
        original(conexion, fila)

    monkeypatch.setattr(base, "guardar_conciliacion", fallar_en_super_b)
    with pytest.raises(CorteSimulado):
        correr(con_corte)

    conexion = base.conectar(con_corte / "carrito.db")
    por_comercio = dict(conexion.execute(
        "SELECT comercio, COUNT(*) FROM precios GROUP BY comercio").fetchall())
    assert por_comercio == {"super_a": 34}  # super_b se deshizo completo
    conexion.close()

    monkeypatch.setattr(base, "guardar_conciliacion", original)
    correr(con_corte)
    comparar(sin_corte, con_corte)


def test_corrida_fallida_por_la_api_se_retoma(sin_corte, tmp_path):
    con_corte = tmp_path / "con_corte"
    with pytest.raises(ErrorDeApi):
        correr(con_corte, http=api(prob_429=1))
    correr(con_corte)
    comparar(sin_corte, con_corte)


def test_corrida_completa_no_se_retoma(tmp_path):
    correr(tmp_path)
    r2 = correr(tmp_path)
    assert r2["corrida_id"] == 2
