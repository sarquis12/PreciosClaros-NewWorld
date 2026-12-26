import { Estado } from "../componentes/Estado";
import type { Corrida } from "../lib/api";
import { fechaHora, nombreComercio, pesos } from "../lib/formato";
import { useDatos } from "../lib/useDatos";

export function Corridas() {
  const { datos, error, reintentar } = useDatos<Corrida[]>("/corridas");
  if (!datos) return <Estado error={error} reintentar={reintentar} />;

  return (
    <section>
      <h1>Corridas de carga</h1>
      <p className="suave">
        Cada corrida cuenta las filas que llegaron de cada origen y en qué terminaron. «Cuadra» significa que
        origen = cargadas + sin cambios + rechazadas + descartadas, en cantidad y en suma de montos.
      </p>
      {datos.length === 0 && <p className="aviso">Todavía no hay corridas.</p>}
      {datos.map((corrida) => (
        <article className="panel" key={corrida.id}>
          <h2>Corrida {corrida.id} · {corrida.estado} · {fechaHora(corrida.inicio)}</h2>
          <div className="tabla" tabIndex={0} role="region" aria-label={`Conciliación de la corrida ${corrida.id}`}>
            <table>
              <thead>
                <tr>
                  {["Origen", "Filas", "Cargadas", "Sin cambios", "Rechazadas", "Descartadas", "Suma de origen", "Control"]
                    .map((titulo) => <th scope="col" key={titulo}>{titulo}</th>)}
                </tr>
              </thead>
              <tbody>
                {corrida.conciliacion.map((f) => (
                  <tr key={f.comercio}>
                    <th scope="row">{nombreComercio(f.comercio)}</th>
                    <td>{f.filas_origen}</td>
                    <td>{f.cargadas}</td>
                    <td>{f.sin_cambios}</td>
                    <td>{f.rechazadas}</td>
                    <td>{f.descartadas}</td>
                    <td className="numero">{pesos(f.suma_origen)}</td>
                    <td><strong className={f.cuadra ? "bien" : "mal"}>{f.cuadra ? "✓ CUADRA" : "✗ NO CUADRA"}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      ))}
    </section>
  );
}
