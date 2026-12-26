import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { App } from "./App";

const CATALOGO = {
  comercios: ["super_a", "super_b"],
  productos: [
    { ean: "7790000000010", producto: "Arroz largo fino 1 kg", precios: { super_a: { precio_centavos: 149350, fecha: "2026-12-10" } } },
    { ean: "7790000000065", producto: "Azúcar común 1 kg", precios: { super_a: { precio_centavos: 118800, fecha: "2026-12-19" }, super_b: { precio_centavos: 110000, fecha: "2026-12-15" } } },
  ],
};
const COMPARACION = {
  comercios: [
    { comercio: "super_a", total_centavos: 298700, completo: true, fecha_mas_vieja: "2026-12-10", faltantes: [] },
    { comercio: "super_b", total_centavos: 0, completo: false, fecha_mas_vieja: null, faltantes: ["Arroz largo fino 1 kg"] },
  ],
  conviene: "super_a", mas_caro: "super_a", ahorro_centavos: 0,
};
const CORRIDAS = [
  { id: 2, inicio: "2026-12-26T20:03:07", estado: "completa", conciliacion: [] },
  { id: 1, inicio: "2026-12-26T16:31:35", estado: "completa", conciliacion: [
    { comercio: "super_a", filas_origen: 42, cargadas: 34, sin_cambios: 0, rechazadas: 6, descartadas: 1, suma_origen: 8209449, cuadra: false },
  ] },
];
const RECHAZO = { comercio: "super_a", linea: 41, motivo: "EAN vacío", ean: "", descripcion: "<b>Shampoo</b>", precio: "3296.00", fecha: "2026-12-15" };

let respuestas: Record<string, { status?: number; cuerpo: unknown }>;
const pedidos = vi.fn();

beforeEach(() => {
  localStorage.clear();
  window.location.hash = "";
  window.scrollTo = vi.fn();
  window.CONFIG = { API_URL: "http://api" };
  respuestas = {
    "/productos": { cuerpo: CATALOGO }, "/comparar": { cuerpo: COMPARACION }, "/corridas": { cuerpo: CORRIDAS },
    "/corridas/2/rechazos": { cuerpo: [] }, "/corridas/1/rechazos": { cuerpo: [RECHAZO] },
  };
  pedidos.mockReset();
  vi.stubGlobal("fetch", async (url: string, opciones?: RequestInit) => {
    const ruta = url.replace("http://api", "");
    pedidos(ruta, opciones?.body && JSON.parse(String(opciones.body)));
    const { status = 200, cuerpo } = respuestas[ruta];
    return new Response(JSON.stringify(cuerpo), { status });
  });
});
afterEach(cleanup);

function abrir(pagina: string) {
  window.location.hash = pagina;
  render(<App />);
}

test("armar la lista, comparar y cambiarla", async () => {
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Agregar Arroz largo fino 1 kg" }));
  const lista = within(screen.getByRole("complementary"));
  fireEvent.click(lista.getByRole("button", { name: "Agregar uno de Arroz largo fino 1 kg" }));
  fireEvent.click(lista.getByRole("button", { name: "Comparar carrito" }));

  expect(await lista.findByRole("heading", { name: "Súper A" })).toBeTruthy();
  expect(lista.getByText("Es el único con todos los productos.")).toBeTruthy();
  expect(lista.getByText("✗ Falta 1: Arroz largo fino 1 kg")).toBeTruthy();
  expect(pedidos).toHaveBeenCalledWith("/comparar", { items: [{ ean: "7790000000010", cantidad: 2 }] });

  // Con otra lista, el resultado anterior ya no vale y se deja de mostrar.
  fireEvent.click(lista.getByRole("button", { name: "Agregar uno de Arroz largo fino 1 kg" }));
  expect(lista.getByText(/Cambiaste la lista/)).toBeTruthy();
  expect(lista.queryByRole("heading", { name: "Súper A" })).toBeNull();
});

test("borrar el número para escribir otro no quita el producto", async () => {
  localStorage.setItem("carritojusto.lista", '{"7790000000010":2}');
  render(<App />);
  await screen.findByText("Mi lista");
  const campo = within(screen.getByRole("complementary")).getByRole("textbox") as HTMLInputElement;
  fireEvent.change(campo, { target: { value: "" } });
  fireEvent.blur(campo);
  expect(campo.value).toBe("2");
  fireEvent.change(campo, { target: { value: "12" } });
  fireEvent.blur(campo);
  expect(screen.getByText("1 producto · 12 unidades")).toBeTruthy();
});

test("buscar filtra los productos", async () => {
  render(<App />);
  fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "azucar" } });
  expect(screen.getByText("Azúcar común 1 kg")).toBeTruthy();
  expect(screen.queryByText("Arroz largo fino 1 kg")).toBeNull();
});

test("si la API falla se ve el motivo y se puede reintentar", async () => {
  respuestas["/productos"] = { status: 503, cuerpo: { detail: "Todavía no hay datos" } };
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toContain("La API respondió 503: Todavía no hay datos");
  respuestas["/productos"] = { cuerpo: CATALOGO };
  fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(await screen.findByText("Arroz largo fino 1 kg")).toBeTruthy();
});

test("sin conexión avisa qué dirección no responde", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toContain("No se pudo conectar con la API de consulta en http://api");
});

test("corridas muestra si no cuadra", async () => {
  abrir("corridas");
  expect(await screen.findByText("✗ NO CUADRA")).toBeTruthy();
  expect(screen.getByText("$ 82.094,49")).toBeTruthy();
});

test("rechazados: elegir corrida, y el dato del archivo se muestra como texto", async () => {
  abrir("rechazados");
  expect(await screen.findByText("0 filas rechazadas")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Corrida"), { target: { value: "1" } });
  expect(await screen.findByText("<b>Shampoo</b>")).toBeTruthy();
  expect(screen.getByText("vacío")).toBeTruthy();
});
