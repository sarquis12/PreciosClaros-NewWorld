"""Pruebas del cliente: respeta Retry-After, reintenta con límite y recorre el cursor.

Las esperas no son reales: se pasa una función `dormir` que solo anota los segundos.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from api_simulada.app import crear_app
from carrito.cliente_api import MAX_INTENTOS, ErrorDeApi, pedir_pagina, recorrer_paginas


def cliente_falso(respuestas):
    """Cliente HTTP que devuelve las respuestas dadas, en orden, sin red."""
    pendientes = list(respuestas)

    def responder(pedido):
        return pendientes.pop(0)

    return httpx.Client(transport=httpx.MockTransport(responder), base_url="http://falso")


OK = httpx.Response(200, json={"datos": [], "siguiente_cursor": None})


def test_respeta_retry_after():
    esperas = []
    http = cliente_falso([
        httpx.Response(429, headers={"Retry-After": "3"}),
        httpx.Response(429, headers={"Retry-After": "7"}),
        OK,
    ])
    assert pedir_pagina(http, {}, dormir=esperas.append) == {"datos": [], "siguiente_cursor": None}
    assert esperas == [3, 7]


def test_sin_retry_after_espera_exponencial():
    esperas = []
    http = cliente_falso([httpx.Response(429)] * 4 + [OK])
    pedir_pagina(http, {}, dormir=esperas.append)
    assert esperas == [1, 2, 4, 8]


def test_se_rinde_despues_del_limite():
    esperas = []
    http = cliente_falso([httpx.Response(429, headers={"Retry-After": "1"})] * MAX_INTENTOS)
    with pytest.raises(ErrorDeApi, match="5 intentos"):
        pedir_pagina(http, {}, dormir=esperas.append)
    assert len(esperas) == MAX_INTENTOS - 1  # no espera después del último intento


def test_otro_error_no_se_reintenta():
    http = cliente_falso([httpx.Response(500, text="falla interna")])
    with pytest.raises(ErrorDeApi, match="500"):
        pedir_pagina(http, {}, dormir=lambda s: None)


def todos(http, esperas):
    return [r for pagina, _ in recorrer_paginas(http, dormir=esperas.append) for r in pagina]


def test_con_429_trae_lo_mismo_que_sin_429():
    sin_429 = todos(TestClient(crear_app(prob_429=0)), [])
    esperas = []
    con_429 = todos(TestClient(crear_app(prob_429=0.4, retry_after=2, semilla=1)), esperas)

    assert con_429 == sin_429
    assert len(sin_429) == 42
    assert esperas and set(esperas) == {2}  # hubo 429 y se esperó lo pedido
