import { useEffect, useState } from "react";
import { BotonTema } from "./componentes/BotonTema";
import type { Comparacion } from "./lib/api";
import { guardarCarrito, leerCarrito, type Carrito } from "./lib/carrito";
import { Comparar } from "./paginas/Comparar";
import { Corridas } from "./paginas/Corridas";
import { Precios } from "./paginas/Precios";
import { Rechazados } from "./paginas/Rechazados";

const PAGINAS = [
  { id: "comparar", titulo: "Comparar carrito" },
  { id: "precios", titulo: "Precios por producto" },
  { id: "corridas", titulo: "Corridas" },
  { id: "rechazados", titulo: "Rechazados" },
];

// La página visible está en la dirección (#precios): funcionan el botón Atrás y los enlaces.
function paginaActual(): string {
  const id = window.location.hash.slice(1);
  return PAGINAS.some((p) => p.id === id) ? id : "comparar";
}

/** Resultado de una comparación, junto con la lista con la que se calculó. */
export type Resultado = { datos: Comparacion; carrito: Carrito };

export function App() {
  const [pagina, setPagina] = useState(paginaActual);
  // La lista y su resultado viven acá para no perderse al cambiar de página.
  const [carrito, setCarrito] = useState(leerCarrito);
  const [resultado, setResultado] = useState<Resultado | null>(null);

  useEffect(() => guardarCarrito(carrito), [carrito]);

  useEffect(() => {
    const alCambiar = () => {
      setPagina(paginaActual());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  return (
    <>
      <header className="cabecera">
        <div className="ancho cabecera-fila">
          <a className="marca" href="#comparar">
            <img src="/favicon.svg" alt="" width="32" height="32" />
            Carrito Justo
          </a>
          <BotonTema />
        </div>
        <nav className="ancho pestanas" aria-label="Secciones">
          {PAGINAS.map((p) => (
            <a key={p.id} href={`#${p.id}`} aria-current={p.id === pagina ? "page" : undefined}>
              {p.titulo}
            </a>
          ))}
        </nav>
      </header>
      <main className="ancho">
        {pagina === "comparar" && (
          <Comparar
            carrito={carrito}
            alCambiar={setCarrito}
            resultado={resultado}
            alComparar={setResultado}
          />
        )}
        {pagina === "precios" && <Precios />}
        {pagina === "corridas" && <Corridas />}
        {pagina === "rechazados" && <Rechazados />}
      </main>
    </>
  );
}
