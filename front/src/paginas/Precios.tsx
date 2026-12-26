import { useState } from "react";
import { Estado } from "../componentes/Estado";
import type { Catalogo } from "../lib/api";
import { coincide, fechaCorta, nombreComercio, pesos } from "../lib/formato";
import { useDatos } from "../lib/useDatos";

export function Precios() {
  const { datos, error, reintentar } = useDatos<Catalogo>("/productos");
  const [busqueda, setBusqueda] = useState("");
  if (!datos) return <Estado error={error} reintentar={reintentar} />;

  const visibles = datos.productos.filter((p) => coincide(p.producto, busqueda));

  return (
    <section>
      <h1>Precios por producto</h1>
      <p className="suave">El más bajo de cada producto está marcado con ★. Debajo de cada precio, su fecha.</p>
      <label className="campo">
        Buscar producto
        <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
      </label>
      {visibles.length === 0 && <p className="aviso">No hay productos que coincidan con «{busqueda}».</p>}
      <div className="tabla" tabIndex={0} role="region" aria-label="Precios por producto">
        <table>
          <thead>
            <tr>
              <th scope="col">Producto</th>
              {datos.comercios.map((c) => <th scope="col" key={c}>{nombreComercio(c)}</th>)}
            </tr>
          </thead>
          <tbody>
            {visibles.map((p) => {
              const minimo = Math.min(...Object.values(p.precios).map((x) => x.precio_centavos));
              return (
                <tr key={p.ean}>
                  <th scope="row">{p.producto}</th>
                  {datos.comercios.map((c) => {
                    const precio = p.precios[c];
                    if (!precio) return <td key={c} className="suave">no hay</td>;
                    const masBajo = precio.precio_centavos === minimo;
                    return (
                      <td key={c} className={masBajo ? "mas-bajo" : undefined}>
                        <span className="numero">{pesos(precio.precio_centavos)}{masBajo && " ★"}</span>
                        <small className="suave">{fechaCorta(precio.fecha)}</small>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
