"""Demuestra la carga incremental: la segunda corrida trae solo lo nuevo o cambiado.

Uso (desde la raíz del repositorio):
    python scripts/demostrar_incremental.py

Qué hace:
  1. Copia datos/ a salida/demo_incremental/ (los originales no se tocan) y levanta la
     API simulada en el puerto 8766, sin 429 para que sea rápido.
  2. Corrida 1: carga todo.
  3. Simula cambios en los tres orígenes:
       - Súper A: sube el precio del arroz y aparece el jabón de tocador.
       - Súper B: sube el precio de la sal (el archivo sigue en Windows-1252).
       - Súper C: POST /simular-cambios (3 precios nuevos y 1 producto nuevo).
  4. Corrida 2: muestra el informe. Lo que no cambió aparece como «sin cambios».
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))  # para poder importar carrito desde scripts/

from carrito.cargar import cargar  # noqa: E402

PUERTO = 8766
DEMO = RAIZ / "salida" / "demo_incremental"


def levantar_api() -> subprocess.Popen:
    entorno = {**os.environ, "API_PROB_429": "0"}
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api_simulada.app:app", "--port", str(PUERTO),
         "--log-level", "warning"],
        cwd=RAIZ, env=entorno,
    )
    for _ in range(50):
        try:
            httpx.get(f"http://127.0.0.1:{PUERTO}/precios", timeout=1)
            return api
        except httpx.TransportError:
            time.sleep(0.2)
    api.kill()
    sys.exit("No se pudo levantar la API simulada")


def simular_cambios_en_archivos() -> None:
    ruta_a = DEMO / "datos/entrada/super_a.csv"
    texto = ruta_a.read_text(encoding="utf-8")
    texto = texto.replace("7790000000010,Arroz largo fino 1 kg,1493.50,2026-12-10",
                          "7790000000010,Arroz largo fino 1 kg,1550.00,2026-12-20")
    texto += "7790000000379,Jabón de tocador 90 g,720.00,2026-12-20\n"
    ruta_a.write_text(texto, encoding="utf-8")
    print("Súper A: arroz $ 1.493,50 -> $ 1.550,00 y producto nuevo: jabón de tocador")

    ruta_b = DEMO / "datos/entrada/super_b.csv"
    texto = ruta_b.read_text(encoding="cp1252")
    texto = texto.replace("SAL FINA 500 G;523,80;16/12/2026", "SAL FINA 500 G;549,90;20/12/2026", 1)
    ruta_b.write_bytes(texto.encode("cp1252"))  # bytes: conserva los CRLF del original
    print("Súper B: sal fina $ 523,80 -> $ 549,90")


def correr(http: httpx.Client) -> dict:
    return cargar(DEMO, DEMO / "carrito.db", DEMO / "salida", http=http)


def main() -> int:
    shutil.rmtree(DEMO, ignore_errors=True)
    shutil.copytree(RAIZ / "datos", DEMO / "datos")

    print("=== 1. Levanto la API simulada ===")
    api = levantar_api()
    try:
        http = httpx.Client(base_url=f"http://127.0.0.1:{PUERTO}", timeout=10)

        print("\n=== 2. Corrida 1: carga completa ===")
        r1 = correr(http)
        for f in r1["conciliacion"]:
            print(f"{f['comercio']}: {f['cargadas']} cargadas de {f['filas_origen']} filas")

        print("\n=== 3. Simulo cambios en los orígenes ===")
        simular_cambios_en_archivos()
        respuesta = http.post("/simular-cambios").json()
        print(f"Súper C: la API aplicó {respuesta['aplicados']} cambios")

        print("\n=== 4. Corrida 2: solo lo nuevo o cambiado ===")
        r2 = correr(http)
        print(r2["informe"])
    finally:
        api.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
