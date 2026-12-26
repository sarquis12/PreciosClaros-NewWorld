/** Lo que se ve mientras llegan los datos, o si el pedido falló. */
export function Estado({ error, reintentar }: { error: string; reintentar: () => void }) {
  if (!error) return <p className="cargando" role="status">Cargando…</p>;
  return <AvisoError mensaje={error} reintentar={reintentar} />;
}

export function AvisoError({ mensaje, reintentar }: { mensaje: string; reintentar: () => void }) {
  return (
    <div className="error" role="alert">
      <p>{mensaje}</p>
      <button type="button" onClick={reintentar}>Reintentar</button>
    </div>
  );
}
