"""Punto de entrada por consola: python -m carrito <comando>

Comandos:
  cargar   procesa los archivos de entrada, actualiza la base y genera el informe
"""

import argparse
import sys
from pathlib import Path

import httpx

from carrito.cargar import cargar
from carrito.cliente_api import ErrorDeApi


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m carrito")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_cargar = sub.add_parser("cargar", help="carga los precios y genera el informe")
    p_cargar.add_argument("--base", default="salida/carrito.db", help="archivo SQLite")
    p_cargar.add_argument("--salida", default="salida", help="carpeta para informe y rechazados")

    args = parser.parse_args()
    if args.comando == "cargar":
        try:
            r = cargar(Path("."), Path(args.base), Path(args.salida))
        except ErrorDeApi as error:
            sys.exit(f"ERROR: la API del Súper C falló: {error}")
        except httpx.ConnectError:
            sys.exit(
                "ERROR: no se pudo conectar con la API del Súper C. "
                "¿Está levantada? (uvicorn api_simulada.app:app --port 8000)"
            )
        print(r["informe"])
        print(f"Informe guardado en:    {r['ruta_informe']}")
        print(f"Rechazados guardados en: {r['ruta_rechazados']}")


if __name__ == "__main__":
    main()
