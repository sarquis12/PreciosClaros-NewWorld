"""Pruebas del upsert en SQLite."""

from datetime import date

from carrito import base
from carrito.procesar import Precio


def precio(centavos, fecha):
    return Precio("super_a", "7790000000010", "Arroz", centavos, fecha, linea=2)


def leer(conexion):
    return conexion.execute("SELECT precio_centavos, fecha_precio FROM precios").fetchall()


def test_upsert_inserta_y_no_duplica(tmp_path):
    con = base.conectar(tmp_path / "t.db")
    assert base.guardar_precio(con, precio(100, date(2026, 12, 1)), corrida_id=1)
    assert base.guardar_precio(con, precio(100, date(2026, 12, 1)), corrida_id=2)
    assert [tuple(f) for f in leer(con)] == [(100, "2026-12-01")]


def test_upsert_actualiza_con_fecha_mas_reciente(tmp_path):
    con = base.conectar(tmp_path / "t.db")
    base.guardar_precio(con, precio(100, date(2026, 12, 1)), corrida_id=1)
    assert base.guardar_precio(con, precio(150, date(2026, 12, 5)), corrida_id=2)
    assert [tuple(f) for f in leer(con)] == [(150, "2026-12-05")]


def test_upsert_no_pisa_con_fecha_mas_vieja(tmp_path):
    con = base.conectar(tmp_path / "t.db")
    base.guardar_precio(con, precio(150, date(2026, 12, 5)), corrida_id=1)
    assert not base.guardar_precio(con, precio(100, date(2026, 12, 1)), corrida_id=2)
    assert [tuple(f) for f in leer(con)] == [(150, "2026-12-05")]


def test_upsert_misma_fecha_actualiza(tmp_path):
    con = base.conectar(tmp_path / "t.db")
    base.guardar_precio(con, precio(100, date(2026, 12, 1)), corrida_id=1)
    assert base.guardar_precio(con, precio(120, date(2026, 12, 1)), corrida_id=2)
    assert [tuple(f) for f in leer(con)] == [(120, "2026-12-01")]
