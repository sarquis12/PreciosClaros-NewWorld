"""Pruebas de la API de consulta que usa el front."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api_simulada.app import crear_app as crear_api_simulada
from carrito.cargar import cargar
from consulta.app import crear_app

RAIZ = Path(__file__).resolve().parent.parent
ARROZ, YERBA = "7790000000010", "7790000000089"


@pytest.fixture(scope="module")
def consulta(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("consulta")
    cargar(RAIZ, carpeta / "carrito.db", carpeta / "salida",
           http=TestClient(crear_api_simulada(prob_429=0)), dormir=lambda s: None)
    return TestClient(crear_app(ruta_base=carpeta / "carrito.db",
                                origen_front="http://localhost:8080"))


def test_productos_con_precios_por_comercio(consulta):
    datos = consulta.get("/productos").json()
    assert datos["comercios"] == ["super_a", "super_b", "super_c"]
    assert len(datos["productos"]) == 40
    arroz = next(p for p in datos["productos"] if p["ean"] == ARROZ)
    assert arroz["producto"] == "Arroz largo fino 1 kg"
    assert arroz["precios"]["super_a"] == {"precio_centavos": 149350, "fecha": "2026-12-10"}
    assert "super_b" not in arroz["precios"]


def test_corridas_con_conciliacion(consulta):
    corridas = consulta.get("/corridas").json()
    assert len(corridas) == 1
    assert corridas[0]["estado"] == "completa"
    assert [f["comercio"] for f in corridas[0]["conciliacion"]] == ["super_a", "super_b", "super_c"]
    assert all(f["cuadra"] for f in corridas[0]["conciliacion"])


def test_rechazos_de_una_corrida(consulta):
    rechazos = consulta.get("/corridas/1/rechazos").json()
    assert len(rechazos) == 15
    assert {"comercio": "super_b", "linea": 40, "motivo": "precio no numérico"}.items() \
        <= next(r for r in rechazos if r["comercio"] == "super_b" and r["linea"] == 40).items()


def test_comparar_igual_que_la_consola(consulta):
    r = consulta.post("/comparar", json={"items": [
        {"ean": ARROZ, "cantidad": 2}, {"ean": YERBA, "cantidad": 1}]})
    assert r.status_code == 200
    datos = r.json()
    assert datos["conviene"] == "super_c"
    b = next(c for c in datos["comercios"] if c["comercio"] == "super_b")
    assert b["completo"] is False and b["faltantes"] == ["Arroz largo fino 1 kg"]
    assert datos["ahorro_centavos"] > 0


@pytest.mark.parametrize("cuerpo", [
    {"items": []},
    {"items": [{"ean": ARROZ, "cantidad": 0}]},
    {"items": [{"ean": "123", "cantidad": 1}]},
])
def test_comparar_rechaza_listas_invalidas(consulta, cuerpo):
    assert consulta.post("/comparar", json=cuerpo).status_code == 422


def test_cors_solo_para_el_front(consulta):
    permitido = consulta.get("/productos", headers={"Origin": "http://localhost:8080"})
    assert permitido.headers["access-control-allow-origin"] == "http://localhost:8080"
    otro = consulta.get("/productos", headers={"Origin": "http://otro-sitio.com"})
    assert "access-control-allow-origin" not in otro.headers


def test_sin_base_responde_503(tmp_path):
    api = TestClient(crear_app(ruta_base=tmp_path / "no-existe.db"))
    r = api.get("/productos")
    assert r.status_code == 503
    assert "corré primero la carga" in r.json()["detail"]
