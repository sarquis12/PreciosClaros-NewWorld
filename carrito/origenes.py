"""Configuración de cada origen de datos en archivo.

Cada comercio exporta su CSV a su manera. En vez de adivinar el formato, cada origen
lo declara acá: encoding, separador, nombre de cada columna y formato de precio y fecha.
Agregar un comercio nuevo es agregar una entrada a ORIGENES.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Origen:
    comercio: str        # identificador interno del comercio
    archivo: str         # ruta del CSV, relativa a la raíz del repositorio
    encoding: str        # cómo están codificados los bytes del archivo
    separador: str       # separador de columnas
    columnas: dict       # nombre en el archivo -> nombre común (ean, descripcion, precio, fecha)
    formato_precio: str  # "punto_decimal" (1234.50) o "coma_decimal" (1.234,50)
    formato_fecha: str   # "AAAA-MM-DD" o "DD/MM/AAAA"


ORIGENES = {
    "super_a": Origen(
        comercio="super_a",
        archivo="datos/entrada/super_a.csv",
        encoding="utf-8",
        separador=",",
        columnas={
            "ean": "ean",
            "descripcion": "descripcion",
            "precio": "precio",
            "actualizado": "fecha",
        },
        formato_precio="punto_decimal",
        formato_fecha="AAAA-MM-DD",
    ),
    "super_b": Origen(
        comercio="super_b",
        archivo="datos/entrada/super_b.csv",
        encoding="cp1252",  # Windows-1252
        separador=";",
        columnas={
            "EAN": "ean",
            "Descripción": "descripcion",
            "Precio": "precio",
            "Fecha Actualización": "fecha",
        },
        formato_precio="coma_decimal",
        formato_fecha="DD/MM/AAAA",
    ),
}
