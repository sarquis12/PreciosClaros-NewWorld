"""Proceso de carga: lee cada origen, guarda en SQLite y deja el informe.

Por cada origen, los precios y su fila de conciliación se guardan en una sola
transacción: o queda todo, o no queda nada.
"""

from pathlib import Path

from carrito import base, conciliacion
from carrito.origenes import ORIGENES
from carrito.procesar import Descarte, procesar_origen


def cargar(raiz: Path, ruta_base: Path, carpeta_salida: Path) -> dict:
    """Corre la carga completa. Devuelve un resumen con las rutas generadas."""
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    conexion = base.conectar(ruta_base)
    corrida_id = base.iniciar_corrida(conexion)
    inicio = conexion.execute("SELECT inicio FROM corridas WHERE id = ?", (corrida_id,)).fetchone()[0]

    filas_conciliacion = []
    rechazos = {}
    for nombre, origen in ORIGENES.items():
        resultado = procesar_origen(origen, raiz)
        descartadas = list(resultado.descartadas)
        with conexion:
            cargadas = []
            for precio in resultado.validas:
                if base.guardar_precio(conexion, precio, corrida_id):
                    cargadas.append(precio)
                else:
                    descartadas.append(
                        Descarte(precio.linea, "la base tiene un precio más reciente", precio)
                    )
            resultado.validas = cargadas
            fila = conciliacion.calcular(nombre, resultado, descartadas)
            base.guardar_conciliacion(conexion, {"corrida_id": corrida_id, **fila})
        filas_conciliacion.append(fila)
        rechazos[nombre] = resultado.rechazadas

    ruta_rechazados = carpeta_salida / f"rechazados_{corrida_id}.csv"
    conciliacion.escribir_rechazados(ruta_rechazados, corrida_id, rechazos)

    informe = conciliacion.texto_informe(corrida_id, inicio, filas_conciliacion)
    ruta_informe = carpeta_salida / f"informe_{corrida_id}.txt"
    ruta_informe.write_text(informe, encoding="utf-8")

    base.terminar_corrida(conexion, corrida_id)
    conexion.close()
    return {
        "corrida_id": corrida_id,
        "informe": informe,
        "ruta_informe": ruta_informe,
        "ruta_rechazados": ruta_rechazados,
        "conciliacion": filas_conciliacion,
    }
