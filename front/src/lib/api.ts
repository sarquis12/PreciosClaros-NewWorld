// Los datos que entrega la API de consulta (consulta/app.py) y cómo pedirlos.

declare global {
  interface Window {
    CONFIG: { API_URL: string };
  }
}

export type Precio = { precio_centavos: number; fecha: string };

export type Producto = {
  ean: string;
  producto: string;
  precios: Record<string, Precio>; // comercio -> precio; si no está, ese súper no lo tiene
};

export type Catalogo = { comercios: string[]; productos: Producto[] };

export type TotalComercio = {
  comercio: string;
  total_centavos: number;
  completo: boolean;
  fecha_mas_vieja: string | null;
  faltantes: string[];
};

export type Comparacion = {
  comercios: TotalComercio[];
  conviene: string | null;
  mas_caro: string | null;
  ahorro_centavos: number | null;
};

export type Conciliacion = {
  comercio: string;
  filas_origen: number;
  cargadas: number;
  sin_cambios: number;
  rechazadas: number;
  descartadas: number;
  suma_origen: number;
  cuadra: boolean;
};

export type Corrida = { id: number; inicio: string; estado: string; conciliacion: Conciliacion[] };

export type Rechazo = {
  comercio: string;
  linea: number;
  motivo: string;
  ean: string;
  descripcion: string;
  precio: string;
  fecha: string;
};

/** Pide algo a la API. Si falla, lanza un Error con un mensaje para mostrar. */
export async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  const url = window.CONFIG.API_URL;
  let respuesta: Response;
  try {
    respuesta = await fetch(url + ruta, opciones);
  } catch (causa) {
    if (opciones?.signal?.aborted) throw causa;
    throw new Error(`No se pudo conectar con la API de consulta en ${url}. ¿Está levantada?`);
  }
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const detalle = typeof datos?.detail === "string" ? datos.detail : "datos inválidos";
    throw new Error(`La API respondió ${respuesta.status}: ${detalle}`);
  }
  return datos as T;
}

export function comparar(items: { ean: string; cantidad: number }[]): Promise<Comparacion> {
  return pedir("/comparar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items }),
  });
}
