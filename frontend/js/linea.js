// --- VISTA DE LÍNEA ---

// Línea que se está mirando, con sus sentidos y paradas, tal como la
// devuelve /linea/{id}.
let lineaActual = null;

botonVolverLinea.addEventListener("click", () => {
  lineaActual = null;
  mostrarVista("busqueda");
  subtituloHeader.textContent = t("subtitulo.buscar");
});

// Pinta la lista ordenada de paradas de uno de los sentidos, y marca su
// botón como activo.
function pintarSentido(indice) {
  const sentido = lineaActual.sentidos[indice];
  dibujarLineaEnMapa(lineaActual, sentido);

  [...sentidosLinea.children].forEach((boton, i) =>
    boton.classList.toggle("activo", i === indice)
  );

  tituloRecorrido.textContent = t("linea.paradas", { n: sentido.paradas.length });
  listaRecorrido.innerHTML = "";

  sentido.paradas.forEach((paradaDeLaLinea, posicion) => {
    const item = document.createElement("li");
    item.className = "parada-recorrido";

    const contenido = `
      <span class="orden">${posicion + 1}</span>
      <span class="nombre">${escaparHTML(paradaDeLaLinea.nombre)}</span>
    `;

    // El recorrido solo trae id y nombre. Para seleccionar la parada hace
    // falta el objeto completo que ya tenemos cargado, porque lleva las
    // coordenadas y la referencia a su marcador en el mapa.
    const parada = PARADAS_POR_ID.get(paradaDeLaLinea.id);

    if (parada) {
      // Igual que en los resultados de búsqueda: un botón de verdad, para que
      // el recorrido se pueda recorrer con el tabulador.
      const boton = crearBotonDeResultado(
        () => seleccionarParada(parada, "linea"),
        t("linea.paradaAria", { n: posicion + 1, nombre: paradaDeLaLinea.nombre })
      );
      boton.innerHTML = contenido;
      item.appendChild(boton);
    } else {
      item.innerHTML = contenido;
      // Puede pasar si el volcado de líneas y el de paradas no van a la
      // par. Se muestra igual para no romper el orden del recorrido, pero
      // sin poder abrirla.
      item.style.cursor = "default";
      item.style.opacity = "0.5";
      item.title = t("linea.paradaFueraDelMapa");
    }

    listaRecorrido.appendChild(item);
  });
}

// --- LA LÍNEA EN EL MAPA ---
//
// Al abrir una línea el mapa se quedaba en un Madrid cualquiera: media
// pantalla sin decir nada de la línea (crítica 2026-12-04). Ahora se dibuja
// el sentido elegido y se encuadra. En autobús, por las calles (su forma,
// /linea/{id}/forma); en Metro, que no tiene forma, de estación a estación,
// como en el plano.
let capasLineaEnMapa = [];
let ultimoDibujoLinea = 0;

function quitarLineaDelMapa() {
  capasLineaEnMapa.forEach((capa) => mapa.removeLayer(capa));
  capasLineaEnMapa = [];
}

async function dibujarLineaEnMapa(linea, sentido) {
  quitarLineaDelMapa();
  const numero = ++ultimoDibujoLinea;
  const color = `#${colorSeguro(linea.color) ?? "0178BC"}`;

  // pintarSentido se llama justo ANTES de mostrarVista("linea"): se cede el
  // turno para que la vista ya esté abierta cuando se compruebe abajo, también
  // en Metro, que no espera a ninguna petición.
  await null;

  let puntos = null;
  if (linea.fuente !== "METRO") {
    try {
      const forma = await pedirJson(`${URL_BACKEND}/linea/${encodeURIComponent(linea.id)}/forma`);
      puntos = forma.sentidos[sentido.sentido] ?? null;
    } catch (error) {
      console.error("No se pudo cargar el trazado de la línea:", error);
    }
  }
  if (!puntos || puntos.length < 2) {
    puntos = sentido.paradas
      .map((p) => PARADAS_POR_ID.get(p.id))
      .filter(Boolean)
      .map((p) => [p.lat, p.lon]);
  }

  // Se pudo cambiar de sentido, de línea o de vista mientras se esperaba.
  if (numero !== ultimoDibujoLinea || vistaVisibleAhora() !== "linea" || puntos.length < 2) {
    return;
  }

  capasLineaEnMapa.push(
    L.polyline(puntos, { color, weight: 6, opacity: 0.85 }).addTo(mapa)
  );
  mapa.fitBounds(puntos, { padding: [40, 40] });
}

async function seleccionarLinea(linea) {
  try {
    const datos = await pedirJson(
      `${URL_BACKEND}/linea/${encodeURIComponent(linea.id)}`
    );

    if (!datos.encontrada) {
      console.error("Línea no encontrada:", linea.id);
      return;
    }

    lineaActual = datos;
    escribirRuta(RUTAS.linea(linea.id));

    // Se pliega y se vacía al cambiar de línea. Si no, el bloque se quedaría
    // abierto enseñando los horarios de la línea ANTERIOR bajo el nombre de
    // la nueva: es el mismo tipo de fallo que los trenes que se quedaban en
    // el mapa, y el más dañino, porque parece un dato bueno.
    detallesHorarios.open = false;
    contenidoHorarios.innerHTML = "";
    detallesAfluencia.open = false;
    detallesAfluencia.hidden = datos.fuente !== "EMT";
    contenidoAfluencia.innerHTML = "";
    afluenciaDeLinea.fecha = null;
    afluenciaDeLinea.hora = null;

    const fondo = colorSeguro(datos.color);
    const estilo = fondo
      ? `background-color:#${fondo}; color:#${
          colorSeguro(datos.colorTexto) ?? "FFFFFF"
        }`
      : "";
    distintivoLinea.setAttribute("style", estilo);

    // En Metro el recorrido se dibuja como en el plano: una línea continua en
    // su color con cada estación colgando de ella. Solo en Metro, porque es
    // donde el viajero ya lee las líneas así; un autobús no tiene plano.
    // Sin recorrido (la Línea 3) no hay espina: colgaría del mensaje.
    listaRecorrido.classList.toggle(
      "con-espina",
      datos.fuente === "METRO" && datos.sentidos.length > 0
    );
    listaRecorrido.style.setProperty("--color-espina", fondo ? `#${fondo}` : "");

    distintivoLinea.textContent = datos.numero;
    nombreLinea.textContent = datos.nombre;
    fuenteLinea.textContent = NOMBRE_DE_FUENTE[redDe(datos)] ?? datos.fuente;

    // El id del recorrido y el de la lista del buscador son el mismo, así
    // que la estrella queda sincronizada entre las dos vistas.
    prepararBotonFavorito(botonFavoritoLinea, "lineas", datos.id);

    // Un botón por sentido. Casi siempre son dos, pero alguna línea trae
    // más de un itinerario, así que se generan sobre la marcha.
    sentidosLinea.innerHTML = "";
    datos.sentidos.forEach((sentido, i) => {
      const boton = document.createElement("button");
      boton.className = "boton-sentido";
      // «Hacia …»: solo con el destino, «Cuatro Caminos / Las Rosas» no
      // decía que eran sentidos y no paradas.
      boton.textContent = sentido.destino
        ? t("linea.hacia", { destino: sentido.destino })
        : t("linea.sentido", { n: i + 1 });
      boton.title = sentido.destino;
      boton.addEventListener("click", () => pintarSentido(i));
      sentidosLinea.appendChild(boton);
    });

    // 21 líneas reales (la F, la G, la Línea 3 de Metro…) no aparecen en el
    // trips.txt que publican EMT y CRTM, así que llegan aquí sin recorrido.
    // Se abren igual, con su nombre y su color, y lo que falta se explica en
    // vez de dejar una lista vacía sin motivo aparente.
    if (datos.sentidos.length === 0) {
      tituloRecorrido.textContent = t("linea.sinRecorrido");
      const aviso = document.createElement("li");
      aviso.className = "recorrido-no-disponible";
      aviso.textContent = t("linea.sinRecorrido.texto");
      listaRecorrido.replaceChildren(aviso);
    } else {
      pintarSentido(0);
    }

    mostrarVista("linea");
    subtituloHeader.textContent = t("subtitulo.linea");

    inputBuscar.value = "";
    actualizarResultadosBusqueda();
  } catch (error) {
    console.error("Error al cargar el recorrido de la línea:", error);
    // Aquí no hay dato viejo que conservar: se pulsó una línea y no se abrió
    // nada, así que sin aviso el clic parecería no haber funcionado.
    mostrarAvisoConexion(t("error.recorrido"));
  }
}

// Hora del reloj en formato 24h ("14:05").
//
// Se compone a mano en vez de usar toLocaleTimeString para no depender del
// idioma del navegador: en una configuración anglosajona saldría "2:05 PM",
// que no es lo que espera nadie mirando horarios de Madrid.
function horaDelReloj(fecha) {
  const horas = String(fecha.getHours()).padStart(2, "0");
  const minutos = String(fecha.getMinutes()).padStart(2, "0");
  return `${horas}:${minutos}`;
}

// Convierte los segundos que faltan en un texto legible, devuelto en dos
// piezas para que la tarjeta pueda pintar el número grande y la unidad
// pequeña, como en la app oficial.
//
//   menos de 1 min   ->  { valor: "En camino", unidad: ""    }
//   menos de 1 hora  ->  { valor: "7",         unidad: "min" }
//   1 hora o más     ->  { valor: "14:05",     unidad: ""    }
//
// A partir de la hora se deja de contar hacia atrás y se da la hora de
// paso. Una cuenta atrás sirve para decidir si te da tiempo a llegar a la
// parada; a partir de cierta distancia lo que se quiere saber es a qué hora
// hay que estar allí. En interurbano se publican llegadas con muchísima
// antelación — se han visto de más de diez horas, que son los primeros
// autobuses del día siguiente — y ahí "10 h 52 min" no le dice nada a nadie.
function formatearEspera(segundos) {
  const minutos = Math.floor(segundos / 60);

  if (minutos < 1) {
    // «Llegando» y no «En camino»: todos los autobuses de la lista están en
    // camino; este es el que está a punto de entrar en la parada.
    return { valor: t("llegadas.llegando"), unidad: "" };
  }

  if (minutos < 60) {
    return { valor: `${minutos}`, unidad: t("llegadas.min") };
  }

  // Reconstruimos la hora de llegada sumando la espera al reloj actual.
  // Metro e interurbano traen la hora absoluta del backend, pero la de EMT
  // llega solo como segundos restantes, así que este camino es el único que
  // vale para las tres fuentes.
  return {
    valor: horaDelReloj(new Date(Date.now() + segundos * 1000)),
    unidad: "",
  };
}

// La misma espera pero en una sola cadena, para los tiempos secundarios,
// que van todos seguidos en texto pequeño y no se separan por tamaño.
function textoEspera(segundos) {
  const { valor, unidad } = formatearEspera(segundos);
  return unidad ? `${valor} ${unidad}` : valor;
}

// Cada fuente se refresca al ritmo al que de verdad cambian sus datos,
// no al que nos gustaría que cambiaran.
//
// EMT (autobuses): 10s. La API devuelve segundos restantes hasta la
// llegada, que van bajando de forma continua, así que refrescar seguido
// sí aporta información nueva.
//
// CRTM (Metro): 20s. Medido en vivo contra la API, el CRTM solo actualiza
// las posiciones de los trenes cada 20-30s, y la caché de tiempos de
// espera del backend es también de 20s. Pedirlo cada 10s significaba que
// una de cada dos peticiones devolvía exactamente lo mismo que la
// anterior: el doble de tráfico para cero información nueva.
const INTERVALO_REFRESCO_EMT = 10000;
const INTERVALO_REFRESCO_METRO = 20000;

// Guardamos los marcadores actuales del mapa para poder borrarlos y
// redibujarlos cada vez que llegan datos nuevos.
let marcadoresActuales = [];

// Limpia del mapa los marcadores de autobús de la actualización anterior.
// Está en su propia función porque hace falta llamarla tanto al redibujar
// como al mostrar un mensaje (si no, los buses de la parada anterior se
// quedarían clavados en el mapa mientras el panel dice otra cosa).
function limpiarMarcadoresAutobuses() {
  marcadoresActuales.forEach((marcador) => mapa.removeLayer(marcador));
  marcadoresActuales = [];
}

// La equivalente para los trenes de Metro. Mismo motivo, y además hace
// falta al cambiar de modo: ver la nota en seleccionarParada().
function limpiarMarcadoresTrenes() {
  marcadoresTrenesActuales.forEach((marcador) => mapa.removeLayer(marcador));
  marcadoresTrenesActuales = [];
}

// Vacía el panel y deja un único mensaje explicativo. Reutiliza el estilo
// de "mensaje-vacio" que ya existía para el caso de "no hay autobuses".
function mostrarMensajeEnPanel(texto) {
  // textContent y no innerHTML: a veces es el «mensaje» que manda el backend.
  const mensaje = document.createElement("div");
  mensaje.id = "mensaje-vacio";
  mensaje.textContent = texto;
  listaLlegadas.replaceChildren(mensaje);
}

// Los tres pollers y las cargas iniciales fallaban en silencio: su catch
// solo escribía en la consola, así que ante un backend caído o sin red el
// panel se quedaba enseñando los últimos tiempos indefinidamente, sin
// distinguirse de unos datos frescos. Estas dos funciones son el aviso.
//
// No borramos lo que ya hay en pantalla: unos tiempos de hace treinta
// segundos siguen siendo más útiles que un panel vacío, siempre que quede
// claro que son viejos.
function mostrarAvisoConexion(texto) {
  avisoConexion.textContent = texto;
  avisoConexion.hidden = false;
}

// Un único aviso compartido por todos los pollers. Cuando falla la red
// suele fallar todo a la vez, así que la simplificación se sostiene; el
// caso raro es que actualizarTiemposMetro y actualizarTrenesMetro discrepen
// en el mismo ciclo, y entonces el aviso parpadea un momento. Preferible a
// llevar la cuenta de qué poller está fallando.
function ocultarAvisoConexion() {
  avisoConexion.hidden = true;
}

// fetch NO lanza excepción ante un 4xx o 5xx: solo falla si la petición no
// llega a completarse. Sin esta comprobación, el 503 del backend seguía su
// camino y reventaba más adelante al leer campos que no existen, o peor,
// se colaba como una respuesta vacía legítima ("no hay trenes ahora
// mismo"), que es justo lo contrario de lo que ha pasado.
async function pedirJson(url) {
  const respuesta = await fetch(url);

  if (!respuesta.ok) {
    // Solo la ruta, sin la consulta: en /direcciones?q= va lo que se
    // escribió, y este mensaje acaba en la consola (auditoría, hallazgo 22).
    throw new Error(`${respuesta.status} al pedir ${new URL(url, location.href).pathname}`);
  }

  return respuesta.json();
}

// Pinta un distintivo redondo por cada línea que pasa por la estación,
// con su número y sus colores oficiales.
//
// Se le pasa la lista de códigos de línea tal como la devuelve el backend
// en /metro/parada. Las líneas que no estén en COLORES_LINEAS_METRO se
// omiten en vez de pintarse en gris: si el diccionario no cargó, es mejor
// no enseñar nada que enseñar chips sin sentido.
function pintarChipsLineas(codLines) {
  chipsLineas.innerHTML = "";

  // Botones y no adornos: pulsar el 2 abre el recorrido de la Línea 2, que
  // es lo siguiente que se quiere ver desde una estación («¿hasta dónde
  // llega?»). Antes había que volver al buscador y escribirlo.
  codLines.forEach((codLinea) => {
    const chip = crearChipLinea(codLinea, "button");
    if (chip) {
      chip.type = "button";
      chip.title = t("llegadas.verRecorridoLinea", { numero: chip.textContent });
      chip.setAttribute("aria-label", chip.title);
      chip.addEventListener("click", () => seleccionarLinea({ id: `METRO-${codLinea}` }));
      chipsLineas.appendChild(chip);
    }
  });
}

// El distintivo de una línea de Metro, o null si no se conoce su color.
// `etiqueta` es "span" para enseñar y "button" para los que se pulsan (las
// líneas que se cierran en el planificador).
function crearChipLinea(codLinea, etiqueta = "span") {
  const linea = COLORES_LINEAS_METRO[codLinea];
  if (!linea) {
    return null;
  }

  const chip = document.createElement(etiqueta);
  chip.className = "chip-linea";
  chip.textContent = linea.numero;
  chip.title = t("llegadas.linea", { numero: linea.numero });
  // Inline y no por clase CSS: los colores salen del GTFS, así que no
  // queremos una regla de estilo por cada línea.
  chip.style.backgroundColor = `#${linea.color}`;
  chip.style.color = `#${linea.color_texto}`;
  return chip;
}

// Los chips pertenecen a la estación seleccionada, así que hay que
// vaciarlos al cambiar de parada. Si no, los de la estación anterior se
// quedarían bajo el nombre de una parada de autobús — el mismo problema
// que tenían los marcadores de vehículo al cambiar de modo.
function limpiarChipsLineas() {
  chipsLineas.innerHTML = "";
}
