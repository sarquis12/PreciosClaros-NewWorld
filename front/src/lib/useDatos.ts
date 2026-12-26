import { useEffect, useState } from "react";
import { pedir } from "./api";

/** Pide una ruta de la API al mostrar la pantalla. Con ruta null no pide nada. */
export function useDatos<T>(ruta: string | null) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    setDatos(null);
    setError("");
    if (!ruta) return;
    // Si la persona cambia de pantalla antes de la respuesta, el pedido se cancela.
    const control = new AbortController();
    pedir<T>(ruta, { signal: control.signal })
      .then(setDatos)
      .catch((e: Error) => {
        if (!control.signal.aborted) setError(e.message);
      });
    return () => control.abort();
  }, [ruta, intento]);

  return { datos, error, reintentar: () => setIntento((n) => n + 1) };
}
