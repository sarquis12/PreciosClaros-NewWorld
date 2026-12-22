// Front de Carrito Justo: JavaScript sin frameworks.
// Pide los datos a la API de consulta (config.js) y arma las tablas en la página.

const API = window.CONFIG.API_URL;

// ---------- Ayudas ----------

// 123450 -> "$ 1.234,50" (mismo formato que el informe de consola)
function pesos(centavos) {
  const signo = centavos < 0 ? "-" : "";
  const abs = Math.abs(centavos);
  const enteros = Math.floor(abs / 100).toLocaleString("es-AR");
  const resto = String(abs % 100).padStart(2, "0");
  return `${signo}$ ${enteros},${resto}`;
}

// "super_a" -> "Súper A"
function nombreComercio(id) {
  return "Súper " + id.replace("super_", "").toUpperCase();
}

// Crea un elemento HTML. El texto se pone con textContent, nunca como HTML: así un dato
// raro que venga de un archivo (por ejemplo "<script>") se muestra como texto y no se ejecuta.
function el(etiqueta, texto, clase) {
  const nodo = document.createElement(etiqueta);
  if (texto !== undefined && texto !== null) nodo.textContent = texto;
  if (clase) nodo.className = clase;
  return nodo;
}

// Arma una tabla a partir de encabezados y filas (cada fila, una lista de celdas).
// Una celda puede ser texto o un elemento ya armado.
function llenarTabla(tabla, encabezados, filas) {
  tabla.replaceChildren();
  const cabecera = el("tr");
  encabezados.forEach((h) => cabecera.append(el("th", h)));
  tabla.append(cabecera);
  filas.forEach((fila) => {
    const tr = el("tr");
    fila.forEach((celda) => {
      const td = el("td");
      if (celda instanceof Node) td.append(celda);
      else td.textContent = celda;
      tr.append(td);
    });
    tabla.append(tr);
  });
}

function mostrarError(mensaje) {
  const caja = document.getElementById("error");
  caja.textContent = mensaje;
  caja.hidden = !mensaje;
}

// Pide algo a la API. Si falla, muestra el motivo arriba de la página.
async function api(ruta, opciones) {
  let respuesta;
  try {
    respuesta = await fetch(API + ruta, opciones);
  } catch (e) {
    mostrarError(`No se pudo conectar con la API de consulta en ${API}. ¿Está levantada?`);
    throw e;
  }
  const datos = await respuesta.json();
  if (!respuesta.ok) {
    const detalle = typeof datos.detail === "string" ? datos.detail : "datos inválidos";
    mostrarError(`La API respondió ${respuesta.status}: ${detalle}`);
    throw new Error(detalle);
  }
  mostrarError("");
  return datos;
}

// ---------- Pestañas ----------

const cargadores = {}; // sección -> función que la llena al abrirla

document.querySelectorAll(".pestana").forEach((boton) => {
  boton.addEventListener("click", () => {
    document.querySelectorAll(".pestana").forEach((b) => b.classList.remove("activa"));
    boton.classList.add("activa");
    document.querySelectorAll("main section").forEach((s) => {
      s.hidden = s.id !== boton.dataset.seccion;
    });
    cargadores[boton.dataset.seccion]();
  });
});

// ---------- Comparar carrito ----------

let productos = [];

cargadores.comparar = async () => {
  if (productos.length) return; // la lista ya está armada: no perder las cantidades
  const datos = await api("/productos");
  productos = datos.productos;
  const filas = productos.map((p) => {
    const cantidad = el("input");
    cantidad.type = "number";
    cantidad.min = "0";
    cantidad.value = "0";
    cantidad.dataset.ean = p.ean;
    return [p.producto, p.ean, cantidad];
  });
  llenarTabla(document.getElementById("tabla-lista"), ["Producto", "EAN", "Cantidad"], filas);
};

document.getElementById("boton-limpiar").addEventListener("click", () => {
  document.querySelectorAll("#tabla-lista input").forEach((i) => (i.value = "0"));
  document.getElementById("resultado-comparacion").replaceChildren();
});

document.getElementById("boton-comparar").addEventListener("click", async () => {
  const items = [...document.querySelectorAll("#tabla-lista input")]
    .map((i) => ({ ean: i.dataset.ean, cantidad: parseInt(i.value, 10) || 0 }))
    .filter((i) => i.cantidad > 0);
  const caja = document.getElementById("resultado-comparacion");
  if (!items.length) {
    caja.replaceChildren(el("p", "Poné al menos un producto con cantidad mayor que 0.", "aviso"));
    return;
  }

  const r = await api("/comparar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items }),
  });

  const tabla = el("table");
  llenarTabla(tabla, ["Supermercado", "Total", "Precio más viejo", "Estado"],
    r.comercios.map((c) => [
      nombreComercio(c.comercio),
      pesos(c.total_centavos),
      c.fecha_mas_vieja || "-",
      c.completo ? "completo" : `faltan ${c.faltantes.length}: ${c.faltantes.join(", ")}`,
    ]));

  let conclusion;
  if (!r.conviene) {
    conclusion = "Ningún supermercado tiene todos los productos de la lista.";
  } else if (r.conviene === r.mas_caro) {
    conclusion = `Conviene ${nombreComercio(r.conviene)}. Es el único con todos los productos.`;
  } else {
    conclusion = `Conviene ${nombreComercio(r.conviene)}: ahorrás ${pesos(r.ahorro_centavos)} ` +
      `frente a ${nombreComercio(r.mas_caro)}, el más caro con la lista completa.`;
  }
  caja.replaceChildren(el("p", conclusion, "conclusion"), tabla);
});

// ---------- Precios por producto ----------

cargadores.precios = async () => {
  const datos = await api("/productos");
  const filas = datos.productos.map((p) => {
    const valores = Object.values(p.precios).map((x) => x.precio_centavos);
    const minimo = Math.min(...valores);
    const celdas = datos.comercios.map((c) => {
      const precio = p.precios[c];
      if (!precio) return el("span", "no hay", "sin-dato");
      const celda = el("div", null, precio.precio_centavos === minimo ? "mas-barato" : "");
      celda.append(el("div", pesos(precio.precio_centavos)), el("small", precio.fecha));
      return celda;
    });
    return [p.producto, ...celdas];
  });
  llenarTabla(document.getElementById("tabla-precios"),
    ["Producto", ...datos.comercios.map(nombreComercio)], filas);
};

// ---------- Corridas ----------

cargadores.corridas = async () => {
  const corridas = await api("/corridas");
  const contenedor = document.getElementById("lista-corridas");
  contenedor.replaceChildren();
  if (!corridas.length) contenedor.append(el("p", "Todavía no hay corridas."));
  corridas.forEach((c) => {
    const tarjeta = el("div", null, "tarjeta");
    tarjeta.append(el("h3", `Corrida ${c.id} · ${c.estado} · ${c.inicio.replace("T", " ")}`));
    const tabla = el("table");
    llenarTabla(tabla,
      ["Origen", "Filas", "Cargadas", "Sin cambios", "Rechazadas", "Descartadas", "Suma de origen", ""],
      c.conciliacion.map((f) => [
        nombreComercio(f.comercio), f.filas_origen, f.cargadas, f.sin_cambios,
        f.rechazadas, f.descartadas, pesos(f.suma_origen),
        el("span", f.cuadra ? "CUADRA" : "NO CUADRA", f.cuadra ? "ok" : "mal"),
      ]));
    tarjeta.append(tabla);
    contenedor.append(tarjeta);
  });
};

// ---------- Rechazados ----------

const selector = document.getElementById("selector-corrida");

cargadores.rechazados = async () => {
  const corridas = await api("/corridas");
  selector.replaceChildren();
  corridas.forEach((c) => {
    const opcion = el("option", `Corrida ${c.id} (${c.inicio.replace("T", " ")})`);
    opcion.value = c.id;
    selector.append(opcion);
  });
  if (corridas.length) await mostrarRechazados();
};

async function mostrarRechazados() {
  const filas = await api(`/corridas/${selector.value}/rechazos`);
  llenarTabla(document.getElementById("tabla-rechazados"),
    ["Origen", "Línea", "Motivo", "EAN", "Descripción", "Precio", "Fecha"],
    filas.map((r) => [nombreComercio(r.comercio), r.linea, r.motivo, r.ean,
      r.descripcion, r.precio, r.fecha]));
}

selector.addEventListener("change", mostrarRechazados);

// Al abrir la página se muestra la primera pestaña.
cargadores.comparar();
