/** 123450 -> "$ 1.234,50" (mismo formato que el informe de consola) */
export function pesos(centavos: number): string {
  const abs = Math.abs(centavos);
  const enteros = String(Math.floor(abs / 100)).replace(/\B(?=(\d{3})+$)/g, ".");
  return `${centavos < 0 ? "-" : ""}$ ${enteros},${String(abs % 100).padStart(2, "0")}`;
}

/** "super_a" -> "Súper A" */
export function nombreComercio(id: string): string {
  return "Súper " + id.replace("super_", "").toUpperCase();
}

/** "2026-12-18" -> "18/12/2026" */
export function fechaCorta(fecha: string): string {
  return fecha.split("-").reverse().join("/");
}

/** "2026-12-26T20:03:07" -> "26/12/2026 20:03" */
export function fechaHora(momento: string): string {
  const [fecha, hora] = momento.split("T");
  return `${fechaCorta(fecha)} ${hora.slice(0, 5)}`;
}

export function cuantos(n: number, uno: string, varios: string): string {
  return `${n} ${n === 1 ? uno : varios}`;
}

/** Para buscar sin que importen mayúsculas ni tildes: "Azúcar" -> "azucar" */
export function sinTildes(texto: string): string {
  return texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

/** Verdadero si el texto contiene todas las palabras buscadas, en cualquier orden. */
export function coincide(texto: string, busqueda: string): boolean {
  const donde = sinTildes(texto);
  return sinTildes(busqueda).split(/\s+/).every((palabra) => donde.includes(palabra));
}
