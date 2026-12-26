import { useEffect, useState } from "react";

const CLAVE = "carritojusto.tema";

function temaInicial(): "claro" | "oscuro" {
  try {
    const guardado = localStorage.getItem(CLAVE);
    if (guardado === "claro" || guardado === "oscuro") return guardado;
  } catch {
    // Sin almacenamiento: se usa el del sistema.
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro";
}

/** Cambia entre modo claro y oscuro. Empieza con el del sistema y recuerda la elección. */
export function BotonTema() {
  const [tema, setTema] = useState(temaInicial);

  useEffect(() => {
    document.documentElement.dataset.tema = tema;
  }, [tema]);

  function cambiar() {
    const nuevo = tema === "claro" ? "oscuro" : "claro";
    setTema(nuevo);
    try {
      localStorage.setItem(CLAVE, nuevo);
    } catch {
      // No se pudo guardar: el cambio vale para esta visita.
    }
  }

  return (
    <button type="button" className="boton-tema" onClick={cambiar}>
      {tema === "claro" ? "Modo oscuro" : "Modo claro"}
    </button>
  );
}
