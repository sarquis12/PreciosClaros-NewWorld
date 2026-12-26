"""Base SQLite: esquema y operaciones de escritura.

Tablas:
  precios       un precio vigente por (comercio, EAN)
  corridas      una fila por ejecución del proceso de carga
  conciliacion  los conteos y sumas de control de cada origen en cada corrida
  rechazos      las filas rechazadas de cada corrida, con su motivo
  staging_api   los registros de la API tal como llegaron, página por página
  progreso_api  hasta qué cursor se descargó la API en cada corrida
  huellas       hash de cada fila ya cargada, por comercio (carga incremental)
  marcas_agua   fecha más nueva recibida de cada API (carga incremental)
"""

import json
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
    sin_cambios       INTEGER NOT NULL,
    rechazadas        INTEGER NOT NULL,
    descartadas       INTEGER NOT NULL,
    filas_sin_monto   INTEGER NOT NULL,
    suma_origen       INTEGER NOT NULL,
    suma_cargadas     INTEGER NOT NULL,
    suma_sin_cambios  INTEGER NOT NULL,
    suma_rechazadas   INTEGER NOT NULL,
    suma_descartadas  INTEGER NOT NULL,
    PRIMARY KEY (corrida_id, comercio)
);

CREATE TABLE IF NOT EXISTS rechazos (
    corrida_id   INTEGER NOT NULL REFERENCES corridas(id),
    comercio     TEXT    NOT NULL,
    linea        INTEGER NOT NULL,
    motivo       TEXT    NOT NULL,
    ean          TEXT    NOT NULL,  -- los cuatro campos, tal como vinieron
    descripcion  TEXT    NOT NULL,
    precio       TEXT    NOT NULL,
    fecha        TEXT    NOT NULL,
    PRIMARY KEY (corrida_id, comercio, linea)
);

-- Etapa 5: la API se descarga a esta tabla. Cada página y el cursor de la siguiente se
-- guardan en la misma transacción, así un corte nunca deja una página a medias.
CREATE TABLE IF NOT EXISTS staging_api (
    corrida_id  INTEGER NOT NULL REFERENCES corridas(id),
    comercio    TEXT    NOT NULL,
    posicion    INTEGER NOT NULL,  -- 1, 2, 3... en el orden en que llegaron
    registro    TEXT    NOT NULL,  -- el JSON del registro, sin tocar
    PRIMARY KEY (corrida_id, comercio, posicion)
);

CREATE TABLE IF NOT EXISTS progreso_api (
    corrida_id        INTEGER NOT NULL REFERENCES corridas(id),
    comercio          TEXT    NOT NULL,
    siguiente_cursor  TEXT,              -- desde dónde seguir; NULL si ya terminó
    completa          INTEGER NOT NULL,  -- 1 cuando llegó la última página
    PRIMARY KEY (corrida_id, comercio)
);

-- Etapa 6: carga incremental.
CREATE TABLE IF NOT EXISTS huellas (
    comercio  TEXT NOT NULL,
    huella    TEXT NOT NULL,  -- SHA-256 de la fila original
    PRIMARY KEY (comercio, huella)
);

CREATE TABLE IF NOT EXISTS marcas_agua (
    comercio  TEXT PRIMARY KEY,
    valor     TEXT NOT NULL  -- AAAA-MM-DDTHH:MM:SSZ más nuevo recibido y válido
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


def corrida_pendiente(conexion: sqlite3.Connection) -> int | None:
    """La última corrida, si no terminó ('en curso' tras un corte, o 'fallida')."""
    fila = conexion.execute("SELECT id, estado FROM corridas ORDER BY id DESC LIMIT 1").fetchone()
    if fila and fila["estado"] != "completa":
        return fila["id"]
    return None


def origen_guardado(conexion: sqlite3.Connection, corrida_id: int, comercio: str) -> bool:
    """True si el origen ya se cargó en esta corrida (tiene su fila de conciliación)."""
    fila = conexion.execute(
        "SELECT 1 FROM conciliacion WHERE corrida_id = ? AND comercio = ?", (corrida_id, comercio)
    ).fetchone()
    return fila is not None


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


def reabrir_corrida(conexion: sqlite3.Connection, corrida_id: int) -> None:
    with conexion:
        conexion.execute(
            "UPDATE corridas SET fin = NULL, estado = 'en curso' WHERE id = ?", (corrida_id,)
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


def guardar_rechazos(conexion: sqlite3.Connection, corrida_id: int, comercio: str, rechazos) -> None:
    conexion.executemany(
        "INSERT INTO rechazos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (corrida_id, comercio, r.linea, r.motivo,
             r.fila["ean"], r.fila["descripcion"], r.fila["precio"], r.fila["fecha"])
            for r in rechazos
        ],
    )


def leer_rechazos(conexion: sqlite3.Connection, corrida_id: int) -> list:
    return conexion.execute(
        "SELECT * FROM rechazos WHERE corrida_id = ? ORDER BY comercio, linea", (corrida_id,)
    ).fetchall()


def leer_conciliacion(conexion: sqlite3.Connection, corrida_id: int) -> list:
    filas = conexion.execute(
        "SELECT * FROM conciliacion WHERE corrida_id = ? ORDER BY comercio", (corrida_id,)
    ).fetchall()
    return [{k: f[k] for k in f.keys() if k != "corrida_id"} for f in filas]


# --- Descarga de la API (etapa 5) -------------------------------------------------

def leer_progreso(conexion: sqlite3.Connection, corrida_id: int, comercio: str):
    """Devuelve (siguiente_cursor, completa, registros_guardados).

    Sin fila de progreso: la descarga no empezó -> (None, False, 0).
    """
    fila = conexion.execute(
        "SELECT siguiente_cursor, completa FROM progreso_api WHERE corrida_id = ? AND comercio = ?",
        (corrida_id, comercio),
    ).fetchone()
    guardados = conexion.execute(
        "SELECT COUNT(*) FROM staging_api WHERE corrida_id = ? AND comercio = ?",
        (corrida_id, comercio),
    ).fetchone()[0]
    if fila is None:
        return None, False, guardados
    return fila["siguiente_cursor"], bool(fila["completa"]), guardados


def guardar_pagina(conexion: sqlite3.Connection, corrida_id: int, comercio: str,
                   primera_posicion: int, registros: list, siguiente_cursor: str | None) -> None:
    """Guarda una página y el cursor de la siguiente en UNA transacción.

    Si el proceso muere antes del commit, no queda ni la página ni el cursor nuevo: al
    retomar se vuelve a pedir esa misma página. Si muere después, quedan los dos y se
    sigue desde la próxima. En ningún caso se pierde ni se repite un registro.
    """
    with conexion:
        conexion.executemany(
            "INSERT INTO staging_api VALUES (?, ?, ?, ?)",
            [
                (corrida_id, comercio, primera_posicion + i, json.dumps(r, ensure_ascii=False))
                for i, r in enumerate(registros)
            ],
        )
        conexion.execute(
            """INSERT INTO progreso_api VALUES (?, ?, ?, ?)
               ON CONFLICT (corrida_id, comercio) DO UPDATE SET
                   siguiente_cursor = excluded.siguiente_cursor,
                   completa = excluded.completa""",
            (corrida_id, comercio, siguiente_cursor, int(siguiente_cursor is None)),
        )


def leer_staging(conexion: sqlite3.Connection, corrida_id: int, comercio: str) -> list:
    filas = conexion.execute(
        "SELECT registro FROM staging_api WHERE corrida_id = ? AND comercio = ? ORDER BY posicion",
        (corrida_id, comercio),
    ).fetchall()
    return [json.loads(f["registro"]) for f in filas]


# --- Carga incremental (etapa 6) --------------------------------------------------

def leer_huellas(conexion: sqlite3.Connection, comercio: str) -> frozenset:
    filas = conexion.execute("SELECT huella FROM huellas WHERE comercio = ?", (comercio,))
    return frozenset(f[0] for f in filas)


def leer_vigentes(conexion: sqlite3.Connection, comercio: str) -> dict:
    """Lo que hay guardado de un comercio: ean -> (descripción, centavos, fecha)."""
    filas = conexion.execute(
        "SELECT ean, descripcion, precio_centavos, fecha_precio FROM precios WHERE comercio = ?",
        (comercio,))
    return {f["ean"]: (f["descripcion"], f["precio_centavos"], f["fecha_precio"]) for f in filas}


def guardar_huellas(conexion: sqlite3.Connection, comercio: str, huellas) -> None:
    conexion.executemany(
        "INSERT OR IGNORE INTO huellas VALUES (?, ?)", [(comercio, h) for h in huellas]
    )


def leer_marca_agua(conexion: sqlite3.Connection, comercio: str) -> str | None:
    fila = conexion.execute("SELECT valor FROM marcas_agua WHERE comercio = ?", (comercio,)).fetchone()
    return fila[0] if fila else None


def guardar_marca_agua(conexion: sqlite3.Connection, comercio: str, valor: str) -> None:
    """Solo avanza: si ya hay una marca más nueva, la deja."""
    conexion.execute(
        """INSERT INTO marcas_agua VALUES (?, ?)
           ON CONFLICT (comercio) DO UPDATE SET valor = excluded.valor
           WHERE excluded.valor > marcas_agua.valor""",
        (comercio, valor),
    )
