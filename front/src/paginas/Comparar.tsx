import { useState } from "react";
import type { Resultado } from "../App";
import { Cantidad } from "../componentes/Cantidad";
import { AvisoError, Estado } from "../componentes/Estado";
import { ResultadoComparacion } from "../componentes/ResultadoComparacion";
import { comparar, type Catalogo, type Producto } from "../lib/api";
import { conCantidad, LISTA_EJEMPLO, type Carrito } from "../lib/carrito";
import { coincide, cuantos, nombreComercio, pesos } from "../lib/formato";
import { useDatos } from "../lib/useDatos";

type Props = {
  carrito: Carrito;
  alCambiar: (carrito: Carrito) => void;
  resultado: Resultado | null;
  alComparar: (resultado: Resultado | null) => void;
};

export function Comparar({ carrito, alCambiar, resultado, alComparar }: Props) {
  const { datos, error, reintentar } = useDatos<Catalogo>("/productos");
  const [busqueda, setBusqueda] = useState("");
  const [comparando, setComparando] = useState(false);
  const [errorComparar, setErrorComparar] = useState("");

  if (!datos) return <Estado error={error} reintentar={reintentar} />;

  const visibles = datos.productos.filter((p) => coincide(p.producto, busqueda));
  // Solo cuentan los productos que siguen en el catálogo.
  const porEan = new Map(datos.productos.map((p) => [p.ean, p]));
  const lista = Object.entries(carrito).flatMap(([ean, cantidad]) => {
    const producto = porEan.get(ean);
    return producto ? [{ producto, cantidad }] : [];
  });
  const unidades = lista.reduce((suma, { cantidad }) => suma + cantidad, 0);

  const cambiar = (ean: string, cantidad: number) => alCambiar(conCantidad(carrito, ean, cantidad));

  async function alTocarComparar() {
    setComparando(true);
    setErrorComparar("");
    try {
      const items = lista.map(({ producto, cantidad }) => ({ ean: producto.ean, cantidad }));
      alComparar({ datos: await comparar(items), carrito });
    } catch (e) {
      alComparar(null);
      setErrorComparar((e as Error).message);
    } finally {
      setComparando(false);
    }
  }

  return (
    <div className="comparar">
      <section aria-labelledby="titulo-productos">
        <div className="portada">
          <h1 id="titulo-productos">¿En qué supermercado te sale más barato el carrito completo?</h1>
          <label htmlFor="buscar">Agregá lo que comprás a tu lista</label>
          <input
            id="buscar"
            type="search"
            placeholder="Arroz, aceite, leche…"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </div>
        {visibles.length === 0 && <p className="aviso">No hay productos que coincidan con «{busqueda}».</p>}
        <ul className="productos">
          {visibles.map((p) => (
            <TarjetaProducto
              key={p.ean}
              producto={p}
              cantidad={carrito[p.ean] ?? 0}
              alCambiar={(cantidad) => cambiar(p.ean, cantidad)}
            />
          ))}
        </ul>
        {/* Solo en celular. Está dentro de esta sección para que desaparezca al llegar a la lista. */}
        <button
          type="button"
          className="principal ir-a-lista"
          onClick={() => document.getElementById("mi-lista")?.scrollIntoView({ behavior: "smooth" })}
        >
          Ver mi lista{lista.length > 0 && ` (${lista.length})`}
        </button>
      </section>

      <aside id="mi-lista" className="panel mi-lista" aria-labelledby="titulo-lista">
        <h2 id="titulo-lista">Mi lista</h2>
        {lista.length === 0 ? (
          <>
            <p className="suave">Está vacía. Agregá productos o probá con una lista de ejemplo.</p>
            <button type="button" onClick={() => alCambiar(LISTA_EJEMPLO)}>Cargar lista de ejemplo</button>
          </>
        ) : (
          <>
            <p className="suave" role="status">
              {cuantos(lista.length, "producto", "productos")} · {cuantos(unidades, "unidad", "unidades")}
            </p>
            <div className="acciones">
              <button type="button" className="principal" disabled={comparando} onClick={alTocarComparar}>
                {comparando ? "Comparando…" : "Comparar carrito"}
              </button>
              <button type="button" onClick={() => { alCambiar({}); alComparar(null); setErrorComparar(""); }}>
                Vaciar lista
              </button>
            </div>

            <div aria-live="polite">
              {errorComparar && <AvisoError mensaje={errorComparar} reintentar={alTocarComparar} />}
              {resultado && resultado.carrito !== carrito && (
                <p className="aviso">Cambiaste la lista: tocá «Comparar carrito» para actualizar el resultado.</p>
              )}
              {resultado && resultado.carrito === carrito && <ResultadoComparacion datos={resultado.datos} />}
            </div>

            <ul className="renglones">
              {lista.map(({ producto, cantidad }) => (
                <li key={producto.ean}>
                  <span>{producto.producto}</span>
                  <Cantidad
                    valor={cantidad}
                    producto={producto.producto}
                    alCambiar={(nueva) => cambiar(producto.ean, nueva)}
                  />
                </li>
              ))}
            </ul>
          </>
        )}
      </aside>
    </div>
  );
}

function TarjetaProducto({ producto, cantidad, alCambiar }: {
  producto: Producto;
  cantidad: number;
  alCambiar: (cantidad: number) => void;
}) {
  const [comercio, precio] = Object.entries(producto.precios)
    .sort(([, a], [, b]) => a.precio_centavos - b.precio_centavos)[0] ?? [];

  return (
    <li className={cantidad > 0 ? "producto elegido" : "producto"}>
      <strong>{producto.producto}</strong>
      <span className="suave">
        {comercio && precio ? `Desde ${pesos(precio.precio_centavos)} en ${nombreComercio(comercio)}` : "Sin precio por ahora"}
      </span>
      {cantidad > 0 ? (
        <Cantidad valor={cantidad} producto={producto.producto} alCambiar={alCambiar} />
      ) : (
        <button type="button" aria-label={`Agregar ${producto.producto}`} onClick={() => alCambiar(1)}>Agregar</button>
      )}
    </li>
  );
}
