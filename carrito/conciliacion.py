"""Informe de conciliación y archivo de rechazados de una corrida.

La conciliación comprueba que no se perdió ni se inventó ninguna fila:
    filas de origen  = cargadas + sin cambios + rechazadas + descartadas
    suma de origen   = suma de cada uno de esos cuatro grupos
«Sin cambios» son las filas idénticas a otras ya cargadas en corridas anteriores
(carga incremental, etapa 6).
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
        "sin_cambios": len(resultado.sin_cambios),
        "rechazadas": len(resultado.rechazadas),
        "descartadas": len(descartadas),
        "filas_sin_monto": resultado.filas_sin_monto,
        "suma_origen": resultado.suma_origen,
        "suma_cargadas": sum(p.precio_centavos for p in resultado.validas),
        "suma_sin_cambios": sum(x.monto_control or 0 for x in resultado.sin_cambios),
        "suma_rechazadas": sum(r.monto_control or 0 for r in resultado.rechazadas),
        "suma_descartadas": sum(d.precio.precio_centavos for d in descartadas),
    }


def cuadra(fila: dict) -> bool:
    grupos = ["cargadas", "sin_cambios", "rechazadas", "descartadas"]
    conteo = sum(fila[g] for g in grupos)
    suma = sum(fila[f"suma_{g}"] for g in grupos)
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
            f"  {'sin cambios':14}{f['sin_cambios']:>8}{pesos(f['suma_sin_cambios']):>20}",
            f"  {'rechazadas':14}{f['rechazadas']:>8}{pesos(f['suma_rechazadas']):>20}",
            f"  {'descartadas':14}{f['descartadas']:>8}{pesos(f['suma_descartadas']):>20}",
            f"  filas sin monto legible (suman $ 0): {f['filas_sin_monto']}",
            "",
        ]
    return "\n".join(lineas)


COLUMNAS_RECHAZADOS = ["corrida", "comercio", "linea", "motivo", "ean", "descripcion", "precio", "fecha"]


def escribir_rechazados(ruta: Path, filas) -> int:
    """Escribe rechazados_<corrida>.csv a partir de la tabla `rechazos`. Devuelve cuántas filas.

    UTF-8 con BOM ("utf-8-sig") y separador ";": así Excel en español lo abre con
    tildes correctas y cada dato en su columna. Los valores van tal como vinieron
    en el origen, para poder buscarlos y corregirlos allá.
    """
    with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(COLUMNAS_RECHAZADOS)
        for f in filas:
            escritor.writerow([
                f["corrida_id"], f["comercio"], f["linea"], f["motivo"],
                f["ean"], f["descripcion"], f["precio"], f["fecha"],
            ])
    return len(filas)
