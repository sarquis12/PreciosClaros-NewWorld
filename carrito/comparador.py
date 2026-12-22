"""Comparador del carrito: el total de una lista de compras en cada supermercado.

La lista es un CSV con separador ";" y columnas ean;cantidad;producto. La columna
producto es solo para que la persona se ubique; el producto se identifica por EAN.

Reglas (decisión de la etapa 6):
  - Un súper al que le falta algún producto muestra «faltan N» y no compite por el
    más barato: su total no es comparable.
  - El ahorro es la diferencia entre el súper completo más caro y el más barato.
  - De cada súper se muestra la fecha de su precio más viejo, para saber qué tan
    actualizado está el total.
"""

import csv
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from carrito.conciliacion import pesos
from carrito.transformaciones import ErrorDeDato, validar_ean


class ErrorDeLista(ValueError):
    """La lista de compras tiene un problema; el mensaje dice cuál y en qué línea."""


@dataclass
class Item:
    ean: str
    cantidad: int
    producto: str


@dataclass
class TotalComercio:
    comercio: str
    total_centavos: int = 0
    faltantes: list = field(default_factory=list)       # Items sin precio en este súper
    fecha_mas_vieja: str | None = None
    detalle: dict = field(default_factory=dict)          # ean -> precio unitario

    @property
    def completo(self) -> bool:
        return not self.faltantes


def leer_lista(ruta: Path) -> list:
    """Lee la lista de compras. Si un EAN se repite, se suman las cantidades."""
    items = {}
    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo, delimiter=";")
        if not {"ean", "cantidad"} <= set(lector.fieldnames or []):
            raise ErrorDeLista("la lista tiene que tener las columnas ean;cantidad;producto")
        for fila in lector:
            linea = lector.line_num
            try:
                ean = validar_ean(fila["ean"] or "")
            except ErrorDeDato as error:
                raise ErrorDeLista(f"línea {linea}: {error}") from None
            cantidad = (fila["cantidad"] or "").strip()
            if not cantidad.isdigit() or int(cantidad) == 0:
                raise ErrorDeLista(f"línea {linea}: la cantidad tiene que ser un número entero mayor que 0")
            producto = (fila.get("producto") or "").strip() or ean
            if ean in items:
                items[ean].cantidad += int(cantidad)
            else:
                items[ean] = Item(ean, int(cantidad), producto)
    if not items:
        raise ErrorDeLista("la lista está vacía")
    return list(items.values())


def comparar(conexion: sqlite3.Connection, lista: list) -> list:
    """Total de la lista en cada comercio de la base. Completos primero, del más barato."""
    comercios = [f[0] for f in conexion.execute("SELECT DISTINCT comercio FROM precios ORDER BY comercio")]
    resultados = []
    for comercio in comercios:
        t = TotalComercio(comercio)
        for item in lista:
            fila = conexion.execute(
                "SELECT precio_centavos, fecha_precio FROM precios WHERE comercio = ? AND ean = ?",
                (comercio, item.ean),
            ).fetchone()
            if fila is None:
                t.faltantes.append(item)
                continue
            precio, fecha = fila
            t.detalle[item.ean] = precio
            t.total_centavos += precio * item.cantidad
            if t.fecha_mas_vieja is None or fecha < t.fecha_mas_vieja:
                t.fecha_mas_vieja = fecha
        resultados.append(t)
    return sorted(resultados, key=lambda t: (not t.completo, t.total_centavos))


def conclusion(resultados: list) -> tuple:
    """(más barato, más caro) entre los completos, o (None, None) si no hay completos."""
    completos = [t for t in resultados if t.completo]
    if not completos:
        return None, None
    return completos[0], completos[-1]


def texto_comparacion(lista: list, resultados: list, detalle: bool = False) -> str:
    unidades = sum(i.cantidad for i in lista)
    lineas = [f"COMPARACIÓN DEL CARRITO: {len(lista)} productos, {unidades} unidades", ""]
    lineas.append(f"  {'Supermercado':14}{'Total':>16}   {'Precio más viejo':16}   Estado")
    for t in resultados:
        if t.completo:
            estado = "completo"
        else:
            nombres = ", ".join(i.producto for i in t.faltantes)
            estado = f"faltan {len(t.faltantes)}: {nombres}"
        lineas.append(f"  {t.comercio:14}{pesos(t.total_centavos):>16}   "
                      f"{t.fecha_mas_vieja or '-':16}   {estado}")

    if detalle:
        lineas += ["", "  Detalle (precio unitario):"]
        for item in lista:
            precios = "  ".join(
                f"{t.comercio}: {pesos(t.detalle[item.ean]) if item.ean in t.detalle else 'no hay':>12}"
                for t in resultados
            )
            lineas.append(f"  {item.cantidad:>3} x {item.producto[:30]:30}  {precios}")

    barato, caro = conclusion(resultados)
    lineas.append("")
    if barato is None:
        lineas.append("Ningún supermercado tiene todos los productos de la lista.")
    elif barato is caro:
        lineas.append(f"Conviene: {barato.comercio} ({pesos(barato.total_centavos)}). "
                      "Es el único con todos los productos.")
    else:
        ahorro = caro.total_centavos - barato.total_centavos
        lineas.append(f"Conviene: {barato.comercio} ({pesos(barato.total_centavos)})")
        lineas.append(f"Ahorro:   {pesos(ahorro)} frente a {caro.comercio}, "
                      "el más caro con la lista completa.")
    return "\n".join(lineas)
