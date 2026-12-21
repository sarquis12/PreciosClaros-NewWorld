"""Informe de conciliación y archivo de rechazados de una corrida.

La conciliación comprueba que no se perdió ni se inventó ninguna fila:
    filas de origen  = cargadas + rechazadas + descartadas
    suma de origen   = suma cargadas + suma rechazadas + suma descartadas
Las sumas son de los montos en centavos. Una fila cuyo monto no se puede leer suma 0
y se informa aparte como «sin monto».
"""

import csv
from pathlib import Path


def calcular(comercio: str, resultado, descartadas: list) -> dict:
    """Arma la fila de conciliación de un origen.

    `descartadas` incluye las del archivo (duplicados) y las que la base no aceptó por
    tener un precio más reciente: por eso se recibe aparte de `resultado`.
    """
    return {
        "comercio": comercio,
        "filas_origen": resultado.filas_origen,
        "cargadas": len(resultado.validas),
        "rechazadas": len(resultado.rechazadas),
        "descartadas": len(descartadas),
        "filas_sin_monto": resultado.filas_sin_monto,
        "suma_origen": resultado.suma_origen,
        "suma_cargadas": sum(p.precio_centavos for p in resultado.validas),
        "suma_rechazadas": sum(r.monto_control or 0 for r in resultado.rechazadas),
        "suma_descartadas": sum(d.precio.precio_centavos for d in descartadas),
    }


def cuadra(fila: dict) -> bool:
    conteo = fila["cargadas"] + fila["rechazadas"] + fila["descartadas"]
    suma = fila["suma_cargadas"] + fila["suma_rechazadas"] + fila["suma_descartadas"]
    return conteo == fila["filas_origen"] and suma == fila["suma_origen"]


def pesos(centavos: int) -> str:
    """123450 -> '$ 1.234,50' (formato argentino, para el informe)."""
    signo = "-" if centavos < 0 else ""
    enteros, resto = divmod(abs(centavos), 100)
    return f"{signo}$ {enteros:,}".replace(",", ".") + f",{resto:02d}"


def texto_informe(corrida_id: int, inicio: str, filas: list) -> str:
    lineas = [
        f"INFORME DE CONCILIACIÓN - corrida {corrida_id} - {inicio}",
        "",
    ]
    for f in filas:
        estado = "CUADRA" if cuadra(f) else "NO CUADRA"
        lineas += [
            f"Origen: {f['comercio']}   [{estado}]",
            f"  {'':14}{'filas':>8}{'suma de montos':>20}",
            f"  {'origen':14}{f['filas_origen']:>8}{pesos(f['suma_origen']):>20}",
            f"  {'cargadas':14}{f['cargadas']:>8}{pesos(f['suma_cargadas']):>20}",
            f"  {'rechazadas':14}{f['rechazadas']:>8}{pesos(f['suma_rechazadas']):>20}",
            f"  {'descartadas':14}{f['descartadas']:>8}{pesos(f['suma_descartadas']):>20}",
            f"  filas sin monto legible (suman $ 0): {f['filas_sin_monto']}",
            "",
        ]
    return "\n".join(lineas)


COLUMNAS_RECHAZADOS = ["corrida", "comercio", "linea", "motivo", "ean", "descripcion", "precio", "fecha"]


def escribir_rechazados(ruta: Path, corrida_id: int, rechazos_por_comercio: dict) -> int:
    """Escribe rechazados_<corrida>.csv. Devuelve cuántas filas escribió.

    UTF-8 con BOM ("utf-8-sig") y separador ";": así Excel en español lo abre con
    tildes correctas y cada dato en su columna. Los valores van tal como vinieron
    en el archivo de origen, para poder buscarlos y corregirlos allá.
    """
    filas = 0
    with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(COLUMNAS_RECHAZADOS)
        for comercio, rechazos in rechazos_por_comercio.items():
            for r in rechazos:
                escritor.writerow([
                    corrida_id, comercio, r.linea, r.motivo,
                    r.fila["ean"], r.fila["descripcion"], r.fila["precio"], r.fila["fecha"],
                ])
                filas += 1
    return filas
