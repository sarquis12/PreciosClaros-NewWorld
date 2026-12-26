// La lista de compras: ean -> cantidad. Se guarda en el navegador para no perderla al
// recargar. Los nombres y precios no se guardan: siempre vienen de la API.

export type Carrito = Record<string, number>;

export const CANTIDAD_MAXIMA = 999;
const CLAVE = "carritojusto.lista";

/** Devuelve otro carrito con esa cantidad. Con 0 (o menos) el producto se quita. */
export function conCantidad(carrito: Carrito, ean: string, cantidad: number): Carrito {
  if (!Number.isFinite(cantidad) || cantidad < 1) {
    const { [ean]: _quitado, ...resto } = carrito;
    return resto;
  }
  return { ...carrito, [ean]: Math.min(Math.floor(cantidad), CANTIDAD_MAXIMA) };
}

export function leerCarrito(): Carrito {
  try {
    const guardado: unknown = JSON.parse(localStorage.getItem(CLAVE) ?? "{}");
    if (typeof guardado !== "object" || guardado === null) return {};
    // Lo guardado se puede haber editado a mano: solo se acepta lo que tiene sentido.
    return Object.entries(guardado)
      .filter(([ean, cantidad]) => /^\d{13}$/.test(ean) && Number.isInteger(cantidad))
      .reduce<Carrito>((carrito, [ean, cantidad]) => conCantidad(carrito, ean, cantidad), {});
  } catch {
    return {};
  }
}

export function guardarCarrito(carrito: Carrito): void {
  try {
    localStorage.setItem(CLAVE, JSON.stringify(carrito));
  } catch {
    // Sin almacenamiento (por ejemplo, bloqueado): la lista dura mientras la página esté abierta.
  }
}

/** La misma lista que datos/lista_ejemplo.csv (una prueba comprueba que coincidan). */
export const LISTA_EJEMPLO: Carrito = {
  "7790000000010": 2, // Arroz largo fino 1 kg
  "7790000000089": 1, // Yerba mate con palo 1 kg
  "7790000000102": 1, // Café molido 250 g
  "7790000000133": 1, // Aceite de girasol 1,5 l
  "7790000000164": 3, // Puré de tomate 520 g
  "7790000000195": 6, // Leche entera larga vida 1 l
  "7790000000218": 1, // Dulce de leche 400 g
  "7790000000256": 2, // Galletitas de agua 300 g
  "7790000000294": 1, // Huevos blancos x12
  "7790000000331": 1, // Detergente lavavajillas 750 ml
  "7790000000348": 1, // Lavandina 2 l
};
