import { useState } from "react";
import { Estado } from "../componentes/Estado";
import type { Corrida, Rechazo } from "../lib/api";
import { cuantos, fechaHora, nombreComercio } from "../lib/formato";
import { useDatos } from "../lib/useDatos";

export function Rechazados() {
  const corridas = useDatos<Corrida[]>("/corridas");
  const [elegida, setElegida] = useState<number | null>(null);
  const [comercio, setComercio] = useState("");

  // Mientras no se elija otra, se muestra la corrida más nueva (la primera).
  const corrida = elegida ?? corridas.datos?.[0]?.id ?? null;
  const rechazos = useDatos<Rechazo[]>(corrida === null ? null : `/corridas/${corrida}/rechazos`);

  if (!corridas.datos) return <Estado error={corridas.error} reintentar={corridas.reintentar} />;
  if (corrida === null) return <p className="aviso">Todavía no hay corridas.</p>;

  const comercios = [...new Set(rechazos.datos?.map((r) => r.comercio))];
  const visibles = rechazos.datos?.filter((r) => !comercio || r.comercio === comercio) ?? [];

  return (
    <section>
      <h1>Filas rechazadas</h1>
      <p className="suave">Cada fila muestra el dato tal como lo mandó el supermercado y el motivo del rechazo.</p>
      <div className="filtros">
        <label className="campo">
          Corrida
          <select value={corrida} onChange={(e) => { setElegida(Number(e.target.value)); setComercio(""); }}>
            {corridas.datos.map((c) => <option key={c.id} value={c.id}>Corrida {c.id} ({fechaHora(c.inicio)})</option>)}
          </select>
        </label>
        <label className="campo">
          Supermercado
          <select value={comercio} onChange={(e) => setComercio(e.target.value)}>
            <option value="">Todos</option>
            {comercios.map((c) => <option key={c} value={c}>{nombreComercio(c)}</option>)}
          </select>
        </label>
      </div>
      {!rechazos.datos ? (
        <Estado error={rechazos.error} reintentar={rechazos.reintentar} />
      ) : (
        <>
          <p role="status">{cuantos(visibles.length, "fila rechazada", "filas rechazadas")}</p>
          {visibles.length > 0 && (
            <div className="tabla" tabIndex={0} role="region" aria-label="Filas rechazadas">
              <table>
                <thead>
                  <tr>
                    {["Origen", "Línea", "Motivo", "EAN", "Descripción", "Precio", "Fecha"]
                      .map((titulo) => <th scope="col" key={titulo}>{titulo}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {visibles.map((r) => (
                    <tr key={`${r.comercio}-${r.linea}`}>
                      <td>{nombreComercio(r.comercio)}</td>
                      <td>{r.linea}</td>
                      <td><strong className="mal">{r.motivo}</strong></td>
                      <td>{r.ean || <Vacio />}</td>
                      <td>{r.descripcion || <Vacio />}</td>
                      <td>{r.precio || <Vacio />}</td>
                      <td>{r.fecha || <Vacio />}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function Vacio() {
  return <em className="suave">vacío</em>;
}
