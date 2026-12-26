import type { Comparacion } from "../lib/api";
import { cuantos, fechaCorta, nombreComercio, pesos } from "../lib/formato";

/** La respuesta: qué súper conviene, cuánto se ahorra y el total en cada uno. */
export function ResultadoComparacion({ datos }: { datos: Comparacion }) {
  const { conviene, mas_caro: masCaro, ahorro_centavos: ahorro } = datos;
  const ganador = datos.comercios.find((c) => c.comercio === conviene);

  return (
    <>
      {ganador ? (
        <div className="recomendacion">
          <p>Te conviene</p>
          <h3>{nombreComercio(ganador.comercio)}</h3>
          <p className="recomendacion-total">{pesos(ganador.total_centavos)}</p>
          {masCaro && masCaro !== conviene ? (
            <p>
              Ahorrás <strong>{pesos(ahorro ?? 0)}</strong> frente a {nombreComercio(masCaro)}, el
              más caro con la lista completa.
            </p>
          ) : (
            <p>Es el único con todos los productos.</p>
          )}
        </div>
      ) : (
        <p className="aviso">Ningún supermercado tiene todos los productos de la lista.</p>
      )}

      <ul className="totales">
        {datos.comercios.map((c) => (
          <li key={c.comercio}>
            <div className="totales-fila">
              <strong>{nombreComercio(c.comercio)}</strong>
              <span className="numero">{pesos(c.total_centavos)}</span>
            </div>
            <p className={c.completo ? "bien" : "mal"}>
              {c.completo
                ? "✓ Completo"
                : `✗ ${c.faltantes.length === 1 ? "Falta" : "Faltan"} ${c.faltantes.length}: ${c.faltantes.join(", ")}`}
            </p>
            {c.fecha_mas_vieja && <p className="suave">Precio más viejo: {fechaCorta(c.fecha_mas_vieja)}</p>}
          </li>
        ))}
      </ul>
      {datos.comercios.some((c) => !c.completo) && (
        <p className="suave">
          {cuantos(datos.comercios.filter((c) => !c.completo).length, "supermercado no compite", "supermercados no compiten")}{" "}
          por el más barato: su total no incluye lo que le falta.
        </p>
      )}
    </>
  );
}
