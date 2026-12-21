"""Punto de entrada por consola: python -m carrito <comando>

Comandos:
  cargar   procesa los archivos de entrada, actualiza la base y genera el informe
"""

import argparse
from pathlib import Path

from carrito.cargar import cargar


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m carrito")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_cargar = sub.add_parser("cargar", help="carga los precios y genera el informe")
    p_cargar.add_argument("--base", default="salida/carrito.db", help="archivo SQLite")
    p_cargar.add_argument("--salida", default="salida", help="carpeta para informe y rechazados")

    args = parser.parse_args()
    if args.comando == "cargar":
        r = cargar(Path("."), Path(args.base), Path(args.salida))
        print(r["informe"])
        print(f"Informe guardado en:    {r['ruta_informe']}")
        print(f"Rechazados guardados en: {r['ruta_rechazados']}")


if __name__ == "__main__":
    main()
