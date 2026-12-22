"""Punto de entrada por consola: python -m carrito <comando>

Comandos:
  cargar    procesa los archivos de entrada y la API, actualiza la base y genera el informe
  comparar  calcula el total de una lista de compras en cada supermercado
"""

import argparse
import os
import sqlite3
import sys
from pathlib import Path

import httpx

from carrito.cargar import CorteSimulado, cargar
from carrito.cliente_api import ErrorDeApi
from carrito.comparador import ErrorDeLista, comparar, leer_lista, texto_comparacion


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m carrito")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_cargar = sub.add_parser("cargar", help="carga los precios y genera el informe")
    p_cargar.add_argument("--base", default="salida/carrito.db", help="archivo SQLite")
    p_cargar.add_argument("--salida", default="salida", help="carpeta para informe y rechazados")

    p_comparar = sub.add_parser("comparar", help="compara el total de una lista de compras")
    p_comparar.add_argument("lista", help="CSV con columnas ean;cantidad;producto")
    p_comparar.add_argument("--base", default="salida/carrito.db", help="archivo SQLite")
    p_comparar.add_argument("--detalle", action="store_true", help="muestra el precio de cada producto")

    args = parser.parse_args()
    if args.comando == "cargar":
        # Solo para demostrar la reanudación: corta la carga después de N páginas de la API.
        corte = os.environ.get("CARRITO_CORTAR_DESPUES_DE_PAGINA")
        try:
            r = cargar(Path("."), Path(args.base), Path(args.salida),
                       cortar_despues_de_pagina=int(corte) if corte else None)
        except CorteSimulado as corte_simulado:
            sys.exit(f"CORTE: {corte_simulado}. Volvé a correr el comando para retomar.")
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

    elif args.comando == "comparar":
        if not Path(args.base).exists():
            sys.exit(f"ERROR: no existe la base {args.base}. Corré primero: python -m carrito cargar")
        try:
            lista = leer_lista(Path(args.lista))
        except FileNotFoundError:
            sys.exit(f"ERROR: no se encontró la lista {args.lista}")
        except ErrorDeLista as error:
            sys.exit(f"ERROR en la lista de compras: {error}")
        conexion = sqlite3.connect(args.base)
        print(texto_comparacion(lista, comparar(conexion, lista), detalle=args.detalle))
        conexion.close()


if __name__ == "__main__":
    main()
