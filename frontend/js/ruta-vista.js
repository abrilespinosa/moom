// --- PLANIFICADOR: LA VISTA ---
//
// Abrirla, salir de ella y lo que pasa al tocar cada control. Va detrás de los
// otros dos: varias escuchas reciben la función por su nombre, y tiene que
// existir ya al registrarlas.

// origen y destino son extremos (ver estadoRuta) o null para dejarlo vacío.
async function abrirRutaMetro({ origen = null, destino = null } = {}) {
  // Siempre entra a pantalla completa, con los campos a la vista.
  quitarRutaDelMapa();
  const actual = vistaVisibleAhora();
  if (actual !== "rutaMetro") {
    vistaAntesDeRuta = actual;
  }

  // Se suelta la parada que se estuviera mirando (y se recuerda para el
  // Volver): sus llegadas dejarían de verse pero se seguirían pidiendo.
  if (STOP_ID || STOP_ID_METRO || STOP_ID_CERCANIAS) {
    paradaAntesDeRuta = PARADAS_POR_ID.get(STOP_ID ?? STOP_ID_METRO ?? STOP_ID_CERCANIAS) ?? null;
    soltarLaParadaYVolver("rutaMetro");
  } else {
    // Sin parada delante, el Volver no puede apuntar a una de otra visita.
    if (actual !== "rutaMetro") paradaAntesDeRuta = null;
    mostrarVista("rutaMetro");
  }
  subtituloHeader.textContent = t("subtitulo.ruta");

  // La dirección se escribe ya, aunque falte el destino. Si no, se quedaba
  // la de la estación de la que se venía, y recargar (o el gesto de atrás)
  // devolvía a esa estación en vez de al planificador.
  escribirRuta(RUTAS.rutaMetro(claveDeExtremo(origen), claveDeExtremo(destino)));

  await esperarAQueCarguenLasParadas();
  rellenarEstacionesRuta();
  pintarLineasCerrables();

  estadoRuta.origen = origen;
  estadoRuta.destino = destino;
  inputRutaOrigen.value = etiquetaDeExtremo(origen);
  inputRutaDestino.value = etiquetaDeExtremo(destino);
  cerrarSugerencias();

  // El foco va al campo que falta por rellenar: es lo siguiente que se va a
  // hacer, y con teclado o lector de pantalla no hay que ir a buscarlo.
  // Si no falta ninguno, la ruta ya está calculada y no se enfoca nada: en
  // el móvil enfocar un campo abre el teclado y la lista de estaciones
  // ENCIMA del resultado que se venía a ver (crítica 2026-12-04).
  if (!inputRutaOrigen.value) {
    inputRutaOrigen.focus();
  } else if (!inputRutaDestino.value) {
    inputRutaDestino.focus();
  }

  calcularRutaMetro();
}

botonIrDesde.addEventListener("click", () => {
  const estacion = PARADAS_POR_ID.get(STOP_ID_METRO ?? STOP_ID_CERCANIAS);
  abrirRutaMetro({ origen: estacion ? { tipo: "estacion", parada: estacion } : null });
});

// La dirección de la página ya es la de la parada (#/parada/72). Con el menú
// del sistema donde lo hay (móviles, Safari); si no, al portapapeles.
async function compartirEnlace(boton, title, url) {
  try {
    if (navigator.share) {
      await navigator.share({ title, url });
      return;
    }
    await navigator.clipboard.writeText(url);
    boton.textContent = t("compartir.copiado");
  } catch (error) {
    // Cerrar el menú sin elegir también llega aquí, y no es un fallo.
    if (error.name !== "AbortError") console.error("No se pudo compartir el enlace:", error);
  }
}

botonCompartir.addEventListener("click", () =>
  compartirEnlace(botonCompartir, nombreParadaActual.textContent, location.href)
);

// La ruta se comparte por sus extremos, no por la hora: quien abre el enlace
// ve cómo llegar en ese momento. Siempre a la lista, aunque se esté en el mapa.
botonCompartirRuta.addEventListener("click", () => {
  const { origen, destino } = estadoRuta;
  const url = new URL(RUTAS.rutaMetro(claveDeExtremo(origen), claveDeExtremo(destino)), location.href).href;
  // «aqui» será la ubicación de quien lo abra, no la tuya: solo el destino.
  const extremos = origen.tipo === "aqui" ? [destino] : [origen, destino];
  compartirEnlace(botonCompartirRuta, extremos.map(etiquetaDeExtremo).join(" – "), url);
});

botonVolverRuta.addEventListener("click", () => {
  // Desde la ruta sobre el mapa, Volver es un paso atrás: a la lista de
  // rutas, no fuera del planificador (decisión de Abril, 2026-12-11).
  if (rutaEnMapa()) {
    volverALaListaDeRutas();
    return;
  }
  // La ruta del mapa la borra mostrarVista() al salir, sea cual sea el camino.
  if (paradaAntesDeRuta) {
    const parada = paradaAntesDeRuta;
    paradaAntesDeRuta = null;
    seleccionarParada(parada);
    return;
  }

  escribirRuta(RUTAS.busqueda());
  mostrarVista(vistaAntesDeRuta);
  subtituloHeader.textContent =
    vistaAntesDeRuta === "linea" ? t("subtitulo.linea") : t("subtitulo.buscar");
});

// Al escribir, lo elegido antes deja de valer y sale la lista. Si lo escrito
// es justo el nombre de una estación, vale sin tener que pulsarla.
[inputRutaOrigen, inputRutaDestino].forEach((campo) => {
  const cual = campo === inputRutaOrigen ? "origen" : "destino";
  campo.addEventListener("input", () => {
    const estacion = estacionPorNombre(campo.value);
    if (estacion) {
      elegirExtremo(campo, { tipo: "estacion", parada: estacion });
      return;
    }
    // Al borrar un extremo que estaba elegido, la ruta que se enseñaba (o la
    // que se estaba calculando) deja de valer: se quita y se invalida.
    if (estadoRuta[cual]) {
      estadoRuta[cual] = null;
      calcularRutaMetro();
    }
    pintarSugerencias(campo);
  });
  campo.addEventListener("focus", () => pintarSugerencias(campo));
  campo.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") cerrarSugerencias();
    const opciones = listaSugerencias.hidden ? [] : [...listaSugerencias.querySelectorAll('[role="option"]')];
    const activa = opciones.findIndex((o) => o.id === campo.getAttribute("aria-activedescendant"));
    // Las flechas recorren las opciones en los dos sentidos, dando la vuelta.
    if ((evento.key === "ArrowDown" || evento.key === "ArrowUp") && opciones.length) {
      evento.preventDefault();
      const paso = evento.key === "ArrowDown" ? 1 : -1;
      const siguiente = activa === -1 ? (paso === 1 ? 0 : opciones.length - 1) : (activa + paso + opciones.length) % opciones.length;
      opciones.forEach((o, i) => o.setAttribute("aria-selected", String(i === siguiente)));
      campo.setAttribute("aria-activedescendant", opciones[siguiente].id);
      opciones[siguiente].scrollIntoView({ block: "nearest" });
    }
    if (evento.key === "Enter" && activa !== -1) {
      evento.preventDefault();
      opciones[activa].click();
    }
  });
});

// Se cierra al salir de los campos y de la lista, no al pasar de uno a otra.
document.getElementById("vista-ruta-metro").addEventListener("focusout", (evento) => {
  const dentro = (nodo) => nodo && (listaSugerencias.contains(nodo) || nodo === inputRutaOrigen || nodo === inputRutaDestino);
  if (!dentro(evento.relatedTarget)) cerrarSugerencias();
});

// Safari (iPhone y Mac) no da el foco a un <button> al tocarlo: el campo
// perdía el foco sin relatedTarget, lo de arriba cerraba la lista y el click
// caía en una lista ya oculta. Había que escribir el destino a mano
// (reportado el 2026-12-09). Cancelar el mousedown deja el foco en el campo
// y el click llega igual; al teclado no le afecta, que no hace mousedown.
listaSugerencias.addEventListener("mousedown", (evento) => evento.preventDefault());

botonIntercambiar.addEventListener("click", () => {
  [estadoRuta.origen, estadoRuta.destino] = [estadoRuta.destino, estadoRuta.origen];
  inputRutaOrigen.value = etiquetaDeExtremo(estadoRuta.origen);
  inputRutaDestino.value = etiquetaDeExtremo(estadoRuta.destino);
  calcularRutaMetro();
});

// La entrada principal (decisión de Abril, 2026-12-08): junto al buscador.
// Sale desde tu estación más cercana si sabemos dónde estás.
// Si ya se había mirado una ruta en esta visita, vuelve a ella en vez de
// empezar de cero: salir con Volver no debe hacerla perder (2026-12-11).
botonComoLlegar.addEventListener("click", () => {
  const { origen, destino } = estadoRuta;
  if (origen && destino) {
    abrirRutaMetro({ origen, destino });
  } else {
    irEnMetroA(null);
  }
});

botonTachar.addEventListener("click", tacharEstacion);
inputTachar.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter") tacharEstacion();
});
casillaPaso.addEventListener("change", calcularRutaMetro);

// --- LA RUTA SOBRE EL MAPA (móvil) ---
//
// En el móvil el planificador ocupa la pantalla entera: comparar rutas pide
// sitio y el mapa no ayuda a elegir (decisión de Abril, 2026-12-09). Al tocar
// una, la hoja baja a la recogida con esa ruta dibujada y solo su resumen;
// «Ver pasos» y «Otras rutas» vuelven a la pantalla completa. Todo lo que
// cambia de aspecto lo hace el CSS a partir de la clase del body.
function rutaEnMapa() {
  return document.body.classList.contains("ruta-en-mapa");
}

function verRutaEnMapa(enMapa) {
  if (enMapa) {
    document.body.classList.add("ruta-en-mapa");
  } else {
    quitarRutaDelMapa();
  }
  panel.scrollTop = 0;
  vistaRutaMetro.scrollTop = 0;
  if (enMapa) {
    // A pantalla completa el mapa no se ve, pero sigue midiendo lo mismo: no
    // haría falta. Se llama por si se giró el teléfono mientras tanto.
    mapa.invalidateSize();
    // Una entrada propia en el historial: el gesto de atrás vuelve a la
    // lista (ver RUTAS.rutaMetro).
    escribirRuta(RUTAS.rutaMetro(claveDeExtremo(estadoRuta.origen), claveDeExtremo(estadoRuta.destino), true));
    // Repinta ya en modo mapa: mide la hoja con solo el resumen y encuadra.
    pintarRutas();
  }
  fijarEstadoHoja("recogida");
}

// Al salir del planificador o volver a su pantalla completa. La altura a
// medida de la hoja solo vale para el resumen de la ruta.
function quitarRutaDelMapa() {
  document.body.classList.remove("ruta-en-mapa");
  document.body.style.removeProperty("--hoja-recogida");
}

// Sobre el mapa la hoja recogida mide lo que su contenido (el resumen y los
// dos botones), no el 46 % de siempre: quedaba media pantalla en blanco
// tapando el mapa, que es lo que se venía a ver. Como mucho el 60 %, por si
// la ruta lleva tantas líneas que el resumen no cabe.
// En px: alturaRecogidaEnPixeles() solo entiende vh y px.
function ajustarHojaAlResumen() {
  const acciones = document.getElementById("ruta-acciones-mapa");
  const alto =
    acciones.getBoundingClientRect().bottom -
    panel.getBoundingClientRect().top +
    parseFloat(getComputedStyle(panel).paddingBottom || 0);
  document.body.style.setProperty("--hoja-recogida", `${Math.round(Math.min(alto, window.innerHeight * 0.6))}px`);
  // Si la hoja ya estaba recogida (llegan las completas y cambia el
  // resumen), se recoloca a la nueva altura.
  if (posicionHoja === "recogida") fijarEstadoHoja("recogida");
}

// Se deshace la entrada «/mapa» del historial en vez de escribir otra: si
// no, el gesto de atrás desde la lista volvería a llevar al mapa.
function volverALaListaDeRutas() {
  verRutaEnMapa(false);
  if (leerRuta().enMapa) history.back();
}

function verPasosDeLaRuta() {
  volverALaListaDeRutas();
  document.querySelector(".ruta-tarjeta.abierta")?.scrollIntoView({ block: "start" });
}

document.getElementById("boton-ver-pasos").addEventListener("click", verPasosDeLaRuta);
document.getElementById("boton-otras-rutas").addEventListener("click", volverALaListaDeRutas);
