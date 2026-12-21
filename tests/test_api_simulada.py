"""Pruebas de la API simulada: paginación por cursor, filtro desde y respuestas 429."""

from fastapi.testclient import TestClient

from api_simulada.app import codificar_cursor, crear_app, decodificar_cursor


def cliente(**opciones):
    opciones.setdefault("prob_429", 0)
    return TestClient(crear_app(**opciones))


def test_cursor_ida_y_vuelta():
    assert decodificar_cursor(codificar_cursor(30)) == 30
    assert "30" not in codificar_cursor(30)  # es opaco: no se ve el número


def test_paginas_cubren_todos_los_registros_una_vez():
    http = cliente(tamano_pagina=10)
    vistos, cursor, paginas = [], None, 0
    while True:
        r = http.get("/precios", params={"cursor": cursor} if cursor else {})
        assert r.status_code == 200
        cuerpo = r.json()
        vistos += cuerpo["datos"]
        paginas += 1
        cursor = cuerpo["siguiente_cursor"]
        if cursor is None:
            break
    assert len(vistos) == 42
    assert paginas == 5  # 10 + 10 + 10 + 10 + 2


def test_desde_filtra_por_fecha_de_actualizacion():
    r = cliente(tamano_pagina=100).get("/precios", params={"desde": "2026-12-18T00:00:00Z"})
    datos = r.json()["datos"]
    assert datos and all(d["actualizado_en"] >= "2026-12-18T00:00:00Z" for d in datos)


def test_cursor_invalido_responde_400():
    assert cliente().get("/precios", params={"cursor": "no-es-un-cursor"}).status_code == 400


def test_429_con_retry_after():
    r = cliente(prob_429=1, retry_after=3).get("/precios")
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "3"


def test_misma_semilla_misma_secuencia_de_429():
    def secuencia():
        http = cliente(prob_429=0.5, semilla=42)
        return [http.get("/precios").status_code for _ in range(20)]

    primera = secuencia()
    assert primera == secuencia()
    assert 429 in primera and 200 in primera
