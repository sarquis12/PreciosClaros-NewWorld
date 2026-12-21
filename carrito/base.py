"""Base SQLite: esquema y operaciones de escritura.

Tablas:
  precios       un precio vigente por (comercio, EAN)
  corridas      una fila por ejecución del proceso de carga
  conciliacion  los conteos y sumas de control de cada origen en cada corrida
"""

import sqlite3
from datetime import datetime
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS precios (
    comercio        TEXT    NOT NULL,
    ean             TEXT    NOT NULL,
    descripcion     TEXT    NOT NULL,
    precio_centavos INTEGER NOT NULL CHECK (precio_centavos > 0),
    fecha_precio    TEXT    NOT NULL,  -- AAAA-MM-DD: como texto ordena igual que como fecha
    corrida_id      INTEGER NOT NULL,  -- última corrida que escribió esta fila
    PRIMARY KEY (comercio, ean)
);

CREATE TABLE IF NOT EXISTS corridas (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    inicio  TEXT NOT NULL,
    fin     TEXT,
    estado  TEXT NOT NULL  -- 'en curso', 'completa' o 'fallida'
);

CREATE TABLE IF NOT EXISTS conciliacion (
    corrida_id        INTEGER NOT NULL REFERENCES corridas(id),
    comercio          TEXT    NOT NULL,
    filas_origen      INTEGER NOT NULL,
    cargadas          INTEGER NOT NULL,
    rechazadas        INTEGER NOT NULL,
    descartadas       INTEGER NOT NULL,
    filas_sin_monto   INTEGER NOT NULL,
    suma_origen       INTEGER NOT NULL,
    suma_cargadas     INTEGER NOT NULL,
    suma_rechazadas   INTEGER NOT NULL,
    suma_descartadas  INTEGER NOT NULL,
    PRIMARY KEY (corrida_id, comercio)
);
"""

# Upsert: si (comercio, ean) no existe, inserta. Si existe, actualiza solo cuando el
# precio que llega tiene fecha igual o más reciente que el guardado (decisión de la
# etapa 3): así un archivo viejo no pisa un precio más nuevo.
UPSERT_PRECIO = """
INSERT INTO precios (comercio, ean, descripcion, precio_centavos, fecha_precio, corrida_id)
VALUES (:comercio, :ean, :descripcion, :precio_centavos, :fecha_precio, :corrida_id)
ON CONFLICT (comercio, ean) DO UPDATE SET
    descripcion     = excluded.descripcion,
    precio_centavos = excluded.precio_centavos,
    fecha_precio    = excluded.fecha_precio,
    corrida_id      = excluded.corrida_id
WHERE excluded.fecha_precio >= precios.fecha_precio
"""


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def conectar(ruta: Path) -> sqlite3.Connection:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    conexion.executescript(ESQUEMA)
    return conexion


def iniciar_corrida(conexion: sqlite3.Connection) -> int:
    with conexion:  # "with" = una transacción: confirma al salir, deshace si hay error
        cursor = conexion.execute(
            "INSERT INTO corridas (inicio, estado) VALUES (?, 'en curso')", (ahora(),)
        )
    return cursor.lastrowid


def terminar_corrida(conexion: sqlite3.Connection, corrida_id: int, estado: str = "completa") -> None:
    with conexion:
        conexion.execute(
            "UPDATE corridas SET fin = ?, estado = ? WHERE id = ?",
            (ahora(), estado, corrida_id),
        )


def guardar_precio(conexion: sqlite3.Connection, precio, corrida_id: int) -> bool:
    """Hace el upsert de un precio. Devuelve False si la base ya tenía uno más reciente.

    rowcount vale 1 si se insertó o actualizó, y 0 si el WHERE del upsert lo impidió.
    """
    cursor = conexion.execute(
        UPSERT_PRECIO,
        {
            "comercio": precio.comercio,
            "ean": precio.ean,
            "descripcion": precio.descripcion,
            "precio_centavos": precio.precio_centavos,
            "fecha_precio": precio.fecha.isoformat(),
            "corrida_id": corrida_id,
        },
    )
    return cursor.rowcount == 1


def guardar_conciliacion(conexion: sqlite3.Connection, fila: dict) -> None:
    columnas = ", ".join(fila)
    marcadores = ", ".join(f":{c}" for c in fila)
    conexion.execute(f"INSERT INTO conciliacion ({columnas}) VALUES ({marcadores})", fila)
