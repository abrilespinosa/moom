// --- LA DIRECCIÓN DE CADA VISTA ---
//
// Hasta ahora la barra de direcciones decía lo mismo estuvieras donde
// estuvieras, y de ahí salían cuatro problemas de golpe: no se podía guardar
// una parada en marcadores ni en la pantalla de inicio, no se podía compartir,
// recargar te devolvía al principio, y el gesto de atrás del móvil te sacaba
// de la aplicación entera desde cualquiera de las cinco vistas, porque no
// había historial que recorrer.
//
// Va con almohadilla y no con History API a propósito. Con rutas de verdad
// (/parada/72) haría falta que el servidor sirviera index.html en cualquier
// ruta —tocando vercel.json Y el service worker— y una URL mal escrita daría
// un 404. La almohadilla no necesita nada de eso y no puede fallar así.
const RUTAS = {
  parada: (id) => `#/parada/${encodeURIComponent(id)}`,
  linea: (id) => `#/linea/${encodeURIComponent(id)}`,
  avisos: () => "#/avisos",
  planos: () => "#/planos",
  ajustes: () => "#/ajustes",
  // Con origen y destino cuando ya los hay; sin ellos, la vista vacía.
  // «/mapa» es la ruta elegida sobre el mapa en el móvil: una entrada propia
  // del historial para que Volver y el gesto de atrás vuelvan a la lista de
  // rutas en vez de salir del planificador y perderla (reportado 2026-12-11).
  rutaMetro: (origen, destino, enMapa = false) =>
    origen && destino
      ? `#/como-llegar/${encodeURIComponent(origen)}/${encodeURIComponent(destino)}${enMapa ? "/mapa" : ""}`
      : "#/como-llegar",
  busqueda: () => "#/",
};

// La dirección de una vista a la que se VUELVE. Los Volver de Ajustes, Avisos
// y Planos escribían siempre la de búsqueda, así que al regresar a una parada
// la URL ya no era la suya y recargar te sacaba de ella (2026-12-09).
function rutaDeVista(nombre) {
  const parada = STOP_ID ?? STOP_ID_METRO ?? STOP_ID_CERCANIAS;
  if (nombre === "llegadas" && parada) return RUTAS.parada(parada);
  if (nombre === "linea" && lineaActual) return RUTAS.linea(lineaActual.id);
  if (nombre === "ajustes") return RUTAS.ajustes();
  return RUTAS.busqueda();
}

// Cuando la URL la escribimos nosotros no hay que volver a interpretarla: el
// cambio de vista ya ha ocurrido. Sin esto, escribir la ruta dispararía
// hashchange, que volvería a navegar, que volvería a escribirla.
//
// Se apunta cada dirección escrita y su hashchange se reconoce por
// evento.newURL, una sola vez. Antes era un cerrojo que se soltaba con
// setTimeout(0), pero el orden entre ese temporizador y hashchange no está
// garantizado y a veces el evento llegaba con el cerrojo suelto: la vista se
// reabría sola y, en el planificador, la ruta se volvía a pedir mientras
// llegaban las completas (2026-12-08). Probablemente es la causa de los
// tests de navegador inestables que CLAUDE.md da por desconocida.
const rutasEscritasPorNosotros = [];

function escribirRuta(ruta) {
  if (location.hash === ruta) {
    return;
  }

  rutasEscritasPorNosotros.push(ruta);
  location.hash = ruta;
}

function leerRuta() {
  const partes = location.hash.replace(/^#\/?/, "").split("/");
  return {
    tipo: partes[0] ?? "",
    id: partes[1] ? decodeURIComponent(partes[1]) : null,
    // Solo la usa como-llegar, que lleva origen y destino.
    otroId: partes[2] ? decodeURIComponent(partes[2]) : null,
    enMapa: partes[3] === "mapa",
  };
}

async function irADondeDigaLaRuta() {
  const { tipo, id, otroId, enMapa } = leerRuta();

  if (tipo === "parada" && id) {
    // Hay que esperar a que estén las paradas: PARADAS_POR_ID se rellena de
    // forma asíncrona, así que leer la URL y buscar el id de inmediato daría
    // "no existe" en cada recarga.
    await esperarAQueCarguenLasParadas();

    const parada = PARADAS_POR_ID.get(id);

    if (parada) {
      // Se entra por seleccionarParada() y no pintando a mano, para no
      // saltarse la limpieza de marcadores ni las protecciones de
      // siguesMirando() contra respuestas que llegan tarde.
      seleccionarParada(parada);
      return;
    }
  }

  if (tipo === "linea" && id) {
    await esperarAQueCarguenLasParadas();
    const linea = LINEAS_POR_ID.get(id);

    if (linea) {
      seleccionarLinea(linea);
      return;
    }
  }

  if (tipo === "avisos" && incidenciasCargadas) {
    vistaAntesDeIncidencias = "busqueda";
    pintarIncidencias(incidenciasCargadas);
    mostrarVista("incidencias");
    subtituloHeader.textContent = t("subtitulo.avisos");
    return;
  }

  if (tipo === "como-llegar") {
    // La misma ruta que ya está en pantalla, con o sin «/mapa»: es el gesto
    // de atrás (o adelante) entre la lista y el mapa. Solo cambia el modo;
    // volver a abrirla recalcularía y se perdería la tarjeta elegida.
    if (
      vistaVisibleAhora() === "rutaMetro" &&
      estadoRuta.rutas.length > 0 &&
      id === claveDeExtremo(estadoRuta.origen) &&
      otroId === claveDeExtremo(estadoRuta.destino)
    ) {
      if (enMapa !== rutaEnMapa()) verRutaEnMapa(enMapa);
      return;
    }
    await esperarAQueCarguenLasParadas();
    const [origen, destino] = await Promise.all([extremoDeClave(id), extremoDeClave(otroId)]);
    abrirRutaMetro({ origen, destino });
    return;
  }

  if (tipo === "planos") {
    vistaAntesDeInformacion = "busqueda";
    pintarInformacion();
    mostrarVista("informacion");
    subtituloHeader.textContent = t("subtitulo.planos");
    return;
  }

  if (tipo === "ajustes") {
    vistaAntesDeAjustes = "busqueda";
    mostrarVista("ajustes");
    return;
  }

  // Cualquier otra cosa —vacío, o una ruta que ya no existe— es el buscador.
  // No se avisa del error: una parada que desapareció de un volcado no es
  // culpa de quien guardó el enlace.
  soltarLaParadaYVolver("busqueda");
}

function esperarAQueCarguenLasParadas() {
  if (PARADAS_POR_ID.size > 0) {
    return Promise.resolve();
  }

  return new Promise((listo) => {
    const revisar = setInterval(() => {
      if (PARADAS_POR_ID.size > 0) {
        clearInterval(revisar);
        listo();
      }
    }, 100);

    // Si el callejero no llega nunca, se sigue adelante: el aviso de conexión
    // ya explica lo que pasa, y quedarse esperando para siempre es peor.
    setTimeout(() => {
      clearInterval(revisar);
      listo();
    }, 10000);
  });
}

window.addEventListener("hashchange", (evento) => {
  // Dos escrituras en el mismo turno dan UN solo evento, con la última: al
  // reconocerla se descartan también las anteriores, que ya no tendrán el
  // suyo. Así no queda ninguna que pueda tragarse un «atrás» de verdad.
  const i = rutasEscritasPorNosotros.indexOf(new URL(evento.newURL).hash);
  if (i !== -1) {
    rutasEscritasPorNosotros.splice(0, i + 1);
    return;
  }

  irADondeDigaLaRuta();
});
