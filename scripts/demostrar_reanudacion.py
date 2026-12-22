"""Demuestra que una carga cortada de verdad y retomada da el mismo resultado.

Uso (desde la raíz del repositorio):
    python scripts/demostrar_reanudacion.py

Qué hace:
  1. Levanta la API simulada en el puerto 8765, con 429 frecuentes y páginas de 5,
     para que la descarga tarde unos segundos.
  2. Corre una carga completa sin cortes en salida/demo_reanudacion/sin_corte/.
  3. Corre otra carga en salida/demo_reanudacion/con_corte/ y, cuando ya guardó alguna
     página de la API pero todavía no terminó, MATA el proceso (kill: sin aviso, sin
     poder limpiar nada, como un corte de luz).
  4. Muestra en qué estado quedó la base y vuelve a correr la carga, que retoma.
  5. Compara precios, conciliación, rechazos y rechazados.csv de las dos cargas.
Termina con código 0 si son iguales y 1 si no.
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))  # para poder importar carrito desde scripts/

from carrito.verificacion import diferencias, foto_de_la_base  # noqa: E402

PUERTO = 8765
DEMO = RAIZ / "salida" / "demo_reanudacion"


def levantar_api() -> subprocess.Popen:
    entorno = {**os.environ, "API_PROB_429": "0.3", "API_RETRY_AFTER": "1",
               "API_SEMILLA": "7", "API_TAMANO_PAGINA": "5"}
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api_simulada.app:app", "--port", str(PUERTO),
         "--log-level", "warning"],
        cwd=RAIZ, env=entorno,
    )
    for _ in range(50):  # esperar hasta 10 s a que responda
        try:
            httpx.get(f"http://127.0.0.1:{PUERTO}/precios", timeout=1)
            return api
        except httpx.TransportError:
            time.sleep(0.2)
    api.kill()
    sys.exit("No se pudo levantar la API simulada")


def comando_cargar(carpeta: Path) -> list:
    return [sys.executable, "-m", "carrito", "cargar",
            "--base", str(carpeta / "carrito.db"), "--salida", str(carpeta / "salida")]


def entorno_carga() -> dict:
    return {**os.environ, "CARRITO_API_URL": f"http://127.0.0.1:{PUERTO}"}


def estado_api(ruta_base: Path):
    """(registros en staging, descarga completa) o None si todavía no se puede leer."""
    try:
        conexion = sqlite3.connect(ruta_base)
        guardados = conexion.execute("SELECT COUNT(*) FROM staging_api").fetchone()[0]
        completa = conexion.execute("SELECT MAX(completa) FROM progreso_api").fetchone()[0]
        conexion.close()
        return guardados, bool(completa)
    except sqlite3.Error:
        return None


def titulo(texto: str) -> None:
    print(f"\n=== {texto} ===", flush=True)


def main() -> int:
    shutil.rmtree(DEMO, ignore_errors=True)
    sin_corte, con_corte = DEMO / "sin_corte", DEMO / "con_corte"

    titulo("1. Levanto la API simulada")
    api = levantar_api()
    try:
        titulo("2. Carga completa, sin cortes")
        subprocess.run(comando_cargar(sin_corte), cwd=RAIZ, env=entorno_carga(), check=True,
                       stdout=subprocess.DEVNULL)
        print("Lista.")

        titulo("3. Carga que voy a matar a mitad de la descarga de la API")
        proceso = subprocess.Popen(comando_cargar(con_corte), cwd=RAIZ, env=entorno_carga(),
                                   stdout=subprocess.DEVNULL)
        while proceso.poll() is None:
            estado = estado_api(con_corte / "carrito.db")
            if estado and estado[0] > 0 and not estado[1]:
                proceso.kill()
                proceso.wait()
                print(f"Proceso MATADO con {estado[0]} registros de la API ya guardados.")
                break
            time.sleep(0.05)
        else:
            print("La carga terminó antes de poder cortarla; volvé a correr el script.")
            return 1

        titulo("4. Estado de la base después del corte")
        conexion = sqlite3.connect(con_corte / "carrito.db")
        for fila in conexion.execute("SELECT id, estado FROM corridas"):
            print(f"Corrida {fila[0]}: {fila[1]}")
        for fila in conexion.execute("SELECT comercio, COUNT(*) FROM precios GROUP BY comercio"):
            print(f"Precios cargados de {fila[0]}: {fila[1]}")
        cursor = conexion.execute("SELECT siguiente_cursor FROM progreso_api").fetchone()[0]
        print(f"Cursor guardado para seguir la API: {cursor}")
        conexion.close()

        titulo("5. Vuelvo a correr la carga: tiene que retomar")
        subprocess.run(comando_cargar(con_corte), cwd=RAIZ, env=entorno_carga(), check=True)
    finally:
        api.kill()

    titulo("6. Comparo las dos cargas")
    distintas = diferencias(foto_de_la_base(sin_corte / "carrito.db"),
                            foto_de_la_base(con_corte / "carrito.db"))
    csv_a = (sin_corte / "salida" / "rechazados_1.csv").read_bytes()
    csv_b = (con_corte / "salida" / "rechazados_1.csv").read_bytes()
    if csv_a != csv_b:
        distintas.append("rechazados.csv")

    if distintas:
        print(f"DISTINTAS: {', '.join(distintas)}")
        return 1
    print("IGUALES: precios, conciliación, rechazos y rechazados.csv coinciden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
