import { useEffect, useState } from "react";
import { CANTIDAD_MAXIMA } from "../lib/carrito";

type Props = { valor: number; producto: string; alCambiar: (cantidad: number) => void };

/** Botones − y + con la cantidad en el medio, que también se puede escribir. */
export function Cantidad({ valor, producto, alCambiar }: Props) {
  // Lo que se está escribiendo. Se confirma al salir del campo o con Enter: así, borrar
  // el número para escribir otro no quita el producto de la lista.
  const [texto, setTexto] = useState(String(valor));
  useEffect(() => setTexto(String(valor)), [valor]);

  function confirmar() {
    if (texto === "") setTexto(String(valor));
    else alCambiar(Number(texto));
  }

  return (
    <div className="cantidad" role="group" aria-label={`Cantidad de ${producto}`}>
      <button type="button" aria-label={`Quitar uno de ${producto}`} onClick={() => alCambiar(valor - 1)}>−</button>
      <input
        inputMode="numeric"
        aria-label={`Cantidad de ${producto}`}
        value={texto}
        onChange={(e) => setTexto(e.target.value.replace(/\D/g, "").slice(0, 3))}
        onBlur={confirmar}
        onKeyDown={(e) => e.key === "Enter" && confirmar()}
      />
      <button
        type="button"
        aria-label={`Agregar uno de ${producto}`}
        disabled={valor >= CANTIDAD_MAXIMA}
        onClick={() => alCambiar(valor + 1)}
      >+</button>
    </div>
  );
}
