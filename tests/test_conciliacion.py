"""Pruebas del informe de conciliación y del archivo de rechazados."""

import csv
from datetime import date
from pathlib import Path

from carrito import base
from carrito.cargar import cargar
from carrito.conciliacion import cuadra, pesos
from carrito.procesar import Precio

RAIZ = Path(__file__).resolve().parent.parent


def test_pesos_formato_argentino():
    assert pesos(123450) == "$ 1.234,50"
    assert pesos(5) == "$ 0,05"
    assert pesos(-278100) == "-$ 2.781,00"


def test_cuadra_detecta_diferencias():
    fila = {
        "filas_origen": 10, "cargadas": 7, "rechazadas": 2, "descartadas": 1,
        "suma_origen": 1000, "suma_cargadas": 700, "suma_rechazadas": 200, "suma_descartadas": 100,
    }
    assert cuadra(fila)
    assert not cuadra({**fila, "cargadas": 6})
    assert not cuadra({**fila, "suma_cargadas": 699})


def correr(tmp_path):
    return cargar(RAIZ, tmp_path / "carrito.db", tmp_path / "salida")


def test_carga_completa_cuadra_y_guarda_68_precios(tmp_path):
    r = correr(tmp_path)
    por_comercio = {f["comercio"]: f for f in r["conciliacion"]}

    assert all(cuadra(f) for f in r["conciliacion"])
    assert (por_comercio["super_a"]["cargadas"], por_comercio["super_b"]["cargadas"]) == (34, 34)
    # Montos legibles de super_a: el negativo resta y la fila sin precio suma 0
    assert por_comercio["super_a"]["suma_rechazadas"] == 288400 + 236900 + 71069 + 329600 - 278100
    assert por_comercio["super_a"]["filas_sin_monto"] == 1

    con = base.conectar(tmp_path / "carrito.db")
    assert con.execute("SELECT COUNT(*) FROM precios").fetchone()[0] == 68
    assert con.execute("SELECT COUNT(*) FROM conciliacion").fetchone()[0] == 2
    assert con.execute("SELECT estado FROM corridas").fetchone()[0] == "completa"


def test_rechazados_csv_para_excel(tmp_path):
    r = correr(tmp_path)
    contenido = r["ruta_rechazados"].read_bytes()
    assert contenido.startswith(b"\xef\xbb\xbf")  # BOM de UTF-8

    with open(r["ruta_rechazados"], encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo, delimiter=";"))
    assert len(filas) == 11  # 6 de super_a + 5 de super_b
    fideos = next(f for f in filas if f["linea"] == "40" and f["comercio"] == "super_b")
    assert fideos["motivo"] == "precio no numérico"
    assert fideos["descripcion"] == "FIDEOS MOÑITO 500 G"  # tildes y eñes bien convertidas


def test_informe_se_guarda_en_archivo(tmp_path):
    r = correr(tmp_path)
    texto = r["ruta_informe"].read_text(encoding="utf-8")
    assert "Origen: super_a   [CUADRA]" in texto
    assert "Origen: super_b   [CUADRA]" in texto


def test_segunda_corrida_no_duplica(tmp_path):
    correr(tmp_path)
    r2 = correr(tmp_path)
    assert r2["corrida_id"] == 2
    con = base.conectar(tmp_path / "carrito.db")
    assert con.execute("SELECT COUNT(*) FROM precios").fetchone()[0] == 68


def test_precio_mas_nuevo_en_base_se_descarta_y_cuadra(tmp_path):
    con = base.conectar(tmp_path / "carrito.db")
    arroz_nuevo = Precio("super_a", "7790000000010", "Arroz", 999900, date(2027, 1, 1), linea=0)
    with con:
        base.guardar_precio(con, arroz_nuevo, corrida_id=0)
    con.close()

    r = correr(tmp_path)
    a = next(f for f in r["conciliacion"] if f["comercio"] == "super_a")
    assert (a["cargadas"], a["descartadas"]) == (33, 3)
    assert cuadra(a)
