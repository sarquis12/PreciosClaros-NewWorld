import { readFileSync } from "node:fs";
import { conCantidad, guardarCarrito, leerCarrito, LISTA_EJEMPLO } from "./carrito";
import { coincide, fechaCorta, fechaHora, nombreComercio, pesos } from "./formato";

const ARROZ = "7790000000010";
const YERBA = "7790000000089";

test("pesos usa el mismo formato que el informe de consola", () => {
  expect(pesos(123450)).toBe("$ 1.234,50");
  expect(pesos(5)).toBe("$ 0,05");
  expect(pesos(123456789)).toBe("$ 1.234.567,89");
  expect(pesos(-278100)).toBe("-$ 2.781,00");
});

test("nombres y fechas", () => {
  expect(nombreComercio("super_a")).toBe("Súper A");
  expect(fechaCorta("2026-12-18")).toBe("18/12/2026");
  expect(fechaHora("2026-12-26T20:03:07")).toBe("26/12/2026 20:03");
});

test("la búsqueda ignora tildes, mayúsculas y orden", () => {
  expect(coincide("Azúcar común 1 kg", "AZUCAR")).toBe(true);
  expect(coincide("Leche entera larga vida 1 l", "vida leche")).toBe(true);
  expect(coincide("Leche entera", "arroz")).toBe(false);
  expect(coincide("Leche entera", "  ")).toBe(true);
});

test("cambiar cantidades no toca el carrito original", () => {
  const original = { [ARROZ]: 2 };
  expect(conCantidad(original, YERBA, 1)).toEqual({ [ARROZ]: 2, [YERBA]: 1 });
  expect(conCantidad(original, ARROZ, 0)).toEqual({});
  expect(conCantidad(original, ARROZ, 5000)).toEqual({ [ARROZ]: 999 });
  expect(original).toEqual({ [ARROZ]: 2 });
});

test("la lista se guarda, y lo que no tiene sentido se descarta", () => {
  guardarCarrito({ [ARROZ]: 3 });
  expect(leerCarrito()).toEqual({ [ARROZ]: 3 });
  localStorage.setItem("carritojusto.lista", JSON.stringify({ [ARROZ]: -1, hola: 2, [YERBA]: "x" }));
  expect(leerCarrito()).toEqual({});
  localStorage.setItem("carritojusto.lista", "esto no es JSON");
  expect(leerCarrito()).toEqual({});
});

test("la lista de ejemplo es la de datos/lista_ejemplo.csv", () => {
  const filas = readFileSync("../datos/lista_ejemplo.csv", "utf-8").trim().split(/\r?\n/).slice(1);
  const esperada = Object.fromEntries(filas.map((f) => f.split(";")).map(([ean, n]) => [ean, Number(n)]));
  expect(LISTA_EJEMPLO).toEqual(esperada);
});
