"""Cliente de la API del Súper C: recorre las páginas y reintenta ante 429.

Reglas de reintento (decisión de la etapa 4):
  - Hasta MAX_INTENTOS pedidos por página.
  - Si la respuesta es 429 y trae Retry-After, se esperan esos segundos.
  - Si no lo trae, se espera 1, 2, 4, 8... segundos (espera exponencial).
  - Si se agotan los intentos, se lanza ErrorDeApi con un mensaje claro.
"""

import time

import httpx

MAX_INTENTOS = 5


class ErrorDeApi(Exception):
    """La API no respondió bien después de los reintentos permitidos."""


def segundos_a_esperar(respuesta: httpx.Response, intento: int) -> float:
    """Cuánto esperar antes del próximo intento. `intento` empieza en 1."""
    valor = respuesta.headers.get("Retry-After", "")
    if valor.isdigit():
        return int(valor)
    return 2 ** (intento - 1)  # 1, 2, 4, 8


def pedir_pagina(http: httpx.Client, params: dict, dormir=time.sleep) -> dict:
    """Pide una página. `dormir` se puede reemplazar en las pruebas para no esperar."""
    for intento in range(1, MAX_INTENTOS + 1):
        respuesta = http.get("/precios", params=params)
        if respuesta.status_code == 429:
            if intento == MAX_INTENTOS:
                break
            espera = segundos_a_esperar(respuesta, intento)
            print(f"  API: 429 demasiados pedidos; espero {espera} s "
                  f"(intento {intento} de {MAX_INTENTOS})")
            dormir(espera)
            continue
        if respuesta.status_code != 200:
            raise ErrorDeApi(f"la API respondió {respuesta.status_code}: {respuesta.text[:200]}")
        return respuesta.json()
    raise ErrorDeApi(
        f"la API siguió respondiendo 429 después de {MAX_INTENTOS} intentos; "
        "probá de nuevo más tarde"
    )


def recorrer_paginas(http: httpx.Client, desde: str | None = None, cursor: str | None = None,
                     dormir=time.sleep):
    """Devuelve las páginas una por una: (registros, siguiente_cursor).

    Es un generador: pide la próxima página recién cuando se la necesita. Así, en la
    etapa 5, cada página se puede guardar antes de pedir la siguiente.
    """
    while True:
        params = {}
        if cursor:
            params["cursor"] = cursor
        if desde:
            params["desde"] = desde
        pagina = pedir_pagina(http, params, dormir)
        yield pagina["datos"], pagina["siguiente_cursor"]
        cursor = pagina["siguiente_cursor"]
        if cursor is None:
            return
