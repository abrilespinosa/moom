// --- FRESCURA Y «¿LLEGO?» ---
//
// Principio 2 del producto: un dato viejo informa si se dice que es viejo.
// El aviso de conexión ya avisaba de un fallo, pero un tiempo de hace dos
// minutos sin fallo aparente se leía igual que uno recién pedido.
let ultimaRespuestaLlegadas = null;

// Segundos que se tarda andando hasta la parada abierta, o null si no
// sabemos dónde está el usuario. Usa la misma estimación que «Cerca de ti»,
// que ya tira por lo alto a propósito (principio 3).
function segundosAndandoALaParadaActual() {
  const parada = PARADAS_POR_ID.get(STOP_ID ?? STOP_ID_METRO ?? STOP_ID_CERCANIAS);
  const metros = parada ? distanciaAndando(parada) : null;
  return metros === null ? null : (metros / VELOCIDAD_ANDANDO) * 3600;
}

// antiguedad: segundos que el backend llevaba guardada la respuesta (solo la
// EMT lo manda, por su caché de 30 s); sin él, cuenta desde ahora.
function marcarLlegadasFrescas(antiguedad = 0) {
  ultimaRespuestaLlegadas = Date.now() - antiguedad * 1000;
  pintarFrescura();
}

function pintarFrescura() {
  tituloSeccion.innerHTML = "";
  if (ultimaRespuestaLlegadas === null) {
    return;
  }

  const segundos = Math.round((Date.now() - ultimaRespuestaLlegadas) / 1000);
  const hace =
    segundos < 5
      ? t("llegadas.ahoraMismo")
      : segundos < 60
        ? t("llegadas.haceSegundos", { n: segundos })
        : t("llegadas.haceMinutos", { n: Math.floor(segundos / 60) });

  const frescura = document.createElement("span");
  frescura.className = "frescura";
  // Pasado un minuto sin respuesta buena el punto deja de ser verde: los
  // refrescos van cada 10-20 s, así que algo está fallando.
  frescura.classList.toggle("vieja", segundos >= 60);
  frescura.textContent = t("llegadas.actualizado", { hace });
  tituloSeccion.appendChild(frescura);

  const andando = segundosAndandoALaParadaActual();
  if (andando !== null) {
    const tardas = document.createElement("span");
    tardas.textContent = t("llegadas.tuTardas", { tiempo: duracionLegible(Math.max(1, Math.round(andando / 60))) });
    tituloSeccion.appendChild(tardas);
  }
}

// --- LÍNEAS FAVORITAS DENTRO DE UNA PARADA ---
//
// La estrella de cada tarjeta de llegada. En una parada por la que pasan
// ocho líneas, quien la usa a diario espera casi siempre la misma: marcada,
// sus llegadas salen las primeras aunque tarden más que las demás.
const paradaAbierta = () => STOP_ID ?? STOP_ID_METRO ?? STOP_ID_CERCANIAS;
const claveLineaEnParada = (linea) => `${paradaAbierta()}|${linea}`;

// Hermana del botón de la llegada, no hija: un botón dentro de otro es HTML
// inválido. Va antes de la caja de afluencia, que ocupa la fila de abajo.
function anadirEstrellaDeLinea(item, linea) {
  if (!linea) return;
  item.dataset.linea = linea;
  const estrella = crearBotonFavorito("lineasEnParada", claveLineaEnParada(linea));
  estrella.classList.add("estrella-llegada");
  // Después del onclick que pone prepararBotonFavorito, así que corre detrás
  // de él, con el favorito ya cambiado.
  estrella.addEventListener("click", subirLineasFavoritas);
  item.insertBefore(estrella, item.querySelector(".caja-afluencia"));
}

// Mueve arriba las tarjetas de las líneas favoritas, sin cambiar el orden
// por tiempo dentro de cada mitad. Se llama al final de cada repintado de
// las cuatro redes y al pulsar la estrella.
function subirLineasFavoritas() {
  const favoritas = [...listaLlegadas.children].filter(
    (li) => li.dataset.linea && esFavorito("lineasEnParada", claveLineaEnParada(li.dataset.linea))
  );
  listaLlegadas.prepend(...favoritas);
}

// Construye una tarjeta de llegada, la misma para autobuses y para trenes:
// distintivo de línea a la izquierda y, a su derecha, el destino con el
// tiempo más próximo debajo en grande.
//
//   etiqueta    lo que va dentro del distintivo ("27", "10", "R")
//   destino     hacia dónde va
//   tiempos     segundos que faltan, YA ordenados de menor a mayor
//   color       fondo del distintivo en hexadecimal sin "#", opcional:
//               si no se pasa, se queda el azul de la EMT que define el CSS
//   colorTexto  color del número, para que se lea sobre ese fondo
//   programado  los tiempos son del horario, no de la red en vivo: se dice
function crearTarjetaLlegada({
  etiqueta,
  destino,
  tiempos,
  color,
  colorTexto,
  idLinea = null,
  programado = false,
}) {
  const item = document.createElement("li");
  item.className = "tarjeta-bus";


  // Tiempos secundarios (todos menos el primero), cada uno en su píldora:
  // «9 min» «16 min» se leen de un vistazo; «Siguiente: 9 min, 16 min» había
  // que leerlo.
  const tiemposSecundarios = tiempos
    .slice(1)
    .map((s) => `<span class="pildora-tiempo">${textoEspera(s)}</span>`)
    .join("");

  // ¿Llego? Si el primero llega antes de lo que se tarda andando, la tarjeta
  // se atenúa y lo dice. Es la pregunta por la que se abre la aplicación:
  // ¿espero o echo a andar? Sin ubicación no se marca nada.
  const andando = segundosAndandoALaParadaActual();
  const noLlegas = andando !== null && tiempos[0] < andando;
  if (noLlegas) item.classList.add("no-llegas");

  const fondo = colorSeguro(color);
  const estilo = fondo
    ? ` style="background-color:#${fondo}; color:#${
        colorSeguro(colorTexto) ?? "FFFFFF"
      }"`
    : "";

  // El número va grande y la unidad pequeña. En "En camino" la unidad sale
  // vacía, porque el texto ya se explica solo.
  const { valor, unidad } = formatearEspera(tiempos[0]);

  // "En camino" no es un número: son dos palabras, y al tamaño de un dígito
  // ocupa media tarjeta y grita más que el propio tiempo. El número se lee de
  // un vistazo porque es corto; un texto largo necesita menos cuerpo para
  // pesar lo mismo. La unidad vacía es lo que distingue un caso del otro.
  const esTexto = unidad === "";

  const contenido = `
    <div class="tarjeta-linea"${estilo}>${escaparHTML(etiqueta)}</div>
    <div class="tarjeta-info">
      <div class="tarjeta-destino">${escaparHTML(destino)}</div>
      <div class="tiempo-proximo${esTexto ? " es-texto" : ""}${tiempos[0] < 60 ? " llegando" : ""}">${valor}<span class="unidad">${unidad}</span>${
    // En la fila del tiempo y no debajo del destino: así la tarjeta no
    // crece y el aviso queda pegado al número al que se refiere.
    // Metro es la única red de tren que pasa por esta tarjeta.
    noLlegas
      ? `<span class="nota-no-llegas">${t(STOP_ID_METRO !== null ? "llegadas.perderTren" : "llegadas.perderAutobus")}</span>`
      : ""
  }</div>
      ${
        tiemposSecundarios
          ? `<div class="tarjeta-tiempos"><span class="tiempos-luego">${t("llegadas.luego")}</span>${tiemposSecundarios}</div>`
          : ""
      }
      ${programado ? `<div class="tarjeta-tiempos"><span class="nota-cercanias">${t("cercanias.programado")}</span></div>` : ""}
    </div>
  `;

  // Con línea conocida y trazado posible (autobús), la tarjeta entera es un
  // botón que dibuja la ruta de ese autobús en el mapa. Metro no tiene
  // trazado por calles: su tarjeta sigue siendo solo información.
  if (idLinea) {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton-llegada";
    boton.innerHTML = contenido;
    const activa = rutaDeLlegada?.idLinea === idLinea && rutaDeLlegada?.destino === destino;
    boton.setAttribute("aria-pressed", String(activa));
    boton.title = activa ? t("llegadas.quitarRuta") : t("llegadas.verRuta");
    boton.addEventListener("click", () => alternarRutaDeLlegada(idLinea, destino, color, boton));
    item.appendChild(boton);

    if (idLinea.startsWith("EMT-") && LINEAS_POR_ID.has(idLinea)) {
      item.classList.add("con-afluencia");
      // Se añade después del botón y antes de la caja, que la pone él.
      const afluencia = crearBotonAfluencia(idLinea, destino, item);
      item.insertBefore(afluencia, item.querySelector(".caja-afluencia"));
    }
  } else {
    item.innerHTML = contenido;
  }

  anadirEstrellaDeLinea(item, etiqueta);
  return item;
}

// --- LA RUTA DE UN AUTOBÚS EN EL MAPA ---
//
// Al pulsar una llegada se dibuja por dónde va ese autobús: su trazado real
// por las calles (shapes.txt, ver /linea/{id}/forma), en el sentido en que
// viene. Volver a pulsarla lo quita.
let rutaDeLlegada = null; // { idLinea, destino } de la que está dibujada
let capasRutaDeLlegada = []; // el trazado y el nodo de tu parada

function quitarRutaDeLlegada() {
  capasRutaDeLlegada.forEach((capa) => mapa.removeLayer(capa));
  capasRutaDeLlegada = [];
  rutaDeLlegada = null;
  listaLlegadas
    .querySelectorAll(".boton-llegada[aria-pressed='true']")
    .forEach((b) => b.setAttribute("aria-pressed", "false"));
}

// El id de nuestra línea («EMT-027») a partir de lo que trae cada API: la
// EMT da el número («27»), el CRTM su código («8__421___»).
function idDeLineaDeBus(fuente, numeroOCodigo) {
  if (fuente === "CRTM") {
    const id = `CRTM-${numeroOCodigo}`;
    return LINEAS_POR_ID.has(id) ? id : null;
  }
  return (
    TODAS_LAS_LINEAS.find((l) => l.fuente === "EMT" && l.numero === numeroOCodigo)?.id ?? null
  );
}

const normalizarDestino = (texto) =>
  texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// De los sentidos de la línea, el de este autobús: el que pasa por la parada
// abierta. Si pasan los dos (paradas compartidas, circulares), desempata el
// letrero de destino.
function sentidoDeLaLlegada(recorrido, destino) {
  const enEstaParada = recorrido.sentidos.filter((s) =>
    s.paradas.some((p) => p.id === STOP_ID)
  );
  const candidatos = enEstaParada.length > 0 ? enEstaParada : recorrido.sentidos;
  const buscado = normalizarDestino(destino);
  return (
    candidatos.find((s) => {
      const letrero = normalizarDestino(s.destino || "");
      return letrero && (letrero.includes(buscado) || buscado.includes(letrero));
    }) ?? candidatos[0]
  );
}

async function alternarRutaDeLlegada(idLinea, destino, color, boton) {
  const yaEstaba = rutaDeLlegada?.idLinea === idLinea && rutaDeLlegada?.destino === destino;
  quitarRutaDeLlegada();
  if (yaEstaba) {
    return;
  }

  const paradaPedida = STOP_ID;
  rutaDeLlegada = { idLinea, destino };
  boton.setAttribute("aria-pressed", "true");

  try {
    const [recorrido, forma] = await Promise.all([
      pedirJson(`${URL_BACKEND}/linea/${encodeURIComponent(idLinea)}`),
      pedirJson(`${URL_BACKEND}/linea/${encodeURIComponent(idLinea)}/forma`),
    ]);

    // Se pudo cambiar de parada, o pulsar otra llegada, mientras esperaba.
    if (STOP_ID !== paradaPedida || rutaDeLlegada?.idLinea !== idLinea ||
        rutaDeLlegada?.destino !== destino) {
      return;
    }

    const sentido = sentidoDeLaLlegada(recorrido, destino);
    const puntos = sentido ? forma.sentidos[sentido.sentido] : null;
    if (!puntos || puntos.length < 2) {
      quitarRutaDeLlegada();
      return;
    }

    const colorRuta = `#${colorSeguro(color) ?? "0178BC"}`;
    capasRutaDeLlegada.push(
      L.polyline(puntos, { color: colorRuta, weight: 6, opacity: 0.85 }).addTo(mapa)
    );

    // Al encuadrar la ruta entera el zoom baja de 15 y las paradas dejan de
    // pintarse, incluida la tuya. Un nodo del kit la sigue marcando.
    const parada = PARADAS_POR_ID.get(STOP_ID);
    if (parada) {
      capasRutaDeLlegada.push(
        L.circleMarker([parada.lat, parada.lon], {
          radius: 8,
          color: colorRuta,
          weight: 5,
          fillColor: "#ffffff",
          fillOpacity: 1,
        }).addTo(mapa)
      );
    }

    mapa.fitBounds(puntos, { padding: [40, 40] });
  } catch (error) {
    console.error("No se pudo dibujar la ruta:", error);
    quitarRutaDeLlegada();
  }
}

// Verde corporativo de los autobuses interurbanos. Va aquí como constante y
// no en un diccionario como los de Metro porque todas las líneas del GTFS del
// CRTM comparten exactamente este color, igual que las de la EMT
// comparten su azul (ese vive en el CSS, como valor por defecto).
const COLOR_LINEA_INTERURBANA = { color: "8EBF42", colorTexto: "FFFFFF" };

// Pinta en el panel una lista de llegadas ya agrupadas por línea + destino,
// tal como la devuelven /metro/parada y /parada para las interurbanas.
//
//   grupos          lo que manda el backend, con horas ISO absolutas
//   mensajeVacio    qué decir si no viene ninguna
//   colorPorDefecto colores del distintivo para las líneas que no estén en
//                   COLORES_LINEAS_METRO (es decir, las interurbanas)
function pintarLlegadasAgrupadas(grupos, mensajeVacio, colorPorDefecto) {
  // El backend da la hora absoluta de llegada; aquí la convertimos en
  // segundos restantes contra el reloj del navegador y ordenamos.
  const tarjetas = grupos.map((grupo) => ({
    ...grupo,
    tiempos: grupo.tiempos.map(segundosHastaLlegada).sort((a, b) => a - b),
  }));

  tarjetas.sort((a, b) => a.tiempos[0] - b.tiempos[0]);

  marcarLlegadasFrescas();
  listaLlegadas.innerHTML = "";

  if (tarjetas.length === 0) {
    mostrarMensajeEnPanel(mensajeVacio);
    return;
  }

  tarjetas.forEach((tarjeta) => {
    const linea = COLORES_LINEAS_METRO[tarjeta.codLine];

    listaLlegadas.appendChild(
      crearTarjetaLlegada({
        etiqueta: tarjeta.linea,
        destino: tarjeta.destino,
        tiempos: tarjeta.tiempos,
        color: linea?.color ?? colorPorDefecto?.color,
        colorTexto: linea?.color_texto ?? colorPorDefecto?.colorTexto,
        // Solo en interurbano: Metro no tiene trazado por calles.
        idLinea: linea ? null : idDeLineaDeBus("CRTM", tarjeta.codLine),
        programado: tarjeta.programado,
      })
    );
  });
  subirLineasFavoritas();
}

// Icono que representa cada modo en las fichas y en la cabecera de parada:
// las teselas del kit de marca, un cuadrado en el color de la red con el
// icono de trazo en blanco. Son las mismas del mapa y de los filtros, que
// hacen de leyenda: el botón se parece a lo que se pinta.
const ICONO_CABECERA_POR_FUENTE = {
  EMT: "tesela-emt.svg",
  CRTM: "tesela-interurbano.svg",
  METRO: "tesela-metro.svg",
  METRO_LIGERO: "tesela-metro-ligero.svg",
  CERCANIAS: "tesela-cercanias.svg",
};

// Rellena la tarjeta de identidad de la parada: icono del modo, nombre y,
// solo en autobús, el código de parada (el que está escrito en la
// marquesina y sirve para buscarla). En Metro se omite porque su id
// interno, del tipo "est_90_58", no le dice nada a nadie.
function pintarCabeceraParada(parada) {
  const archivo =
    ICONO_CABECERA_POR_FUENTE[redDe(parada)] ?? ICONO_CABECERA_POR_FUENTE.EMT;

  iconoParadaActual.src = `assets/${archivo}`;
  nombreParadaActual.textContent = parada.nombre;
  codigoParadaActual.textContent = llevaCodigo(parada)
    ? t("ficha.codigo", { codigo: codigoDeParada(parada) })
    : "";
  codigoParadaActual.classList.toggle("sin-codigo", !llevaCodigo(parada));

  // La distancia también aquí: es donde se mira justo antes de decidir si
  // da tiempo a llegar al autobús que sale en cuatro minutos.
  const distancia = crearEtiquetaDistancia(parada);
  if (distancia) {
    codigoParadaActual.appendChild(distancia);
  }

  const accesibilidad = crearDistintivoAccesibilidad(parada);
  if (accesibilidad) {
    codigoParadaActual.appendChild(accesibilidad);
  }

  botonIrDesde.hidden = !esPlanificable(parada);
  botonCompartir.textContent = t("compartir");

  // NO se pone aquí lo que se sabe de las paradas de la EMT —flota con rampa
  // y código NaviLens— aunque sea cierto y esté verificado. Es idéntico en
  // las 4.894, así que un distintivo que sale siempre no distingue nada: solo
  // ocupa sitio delante del tiempo, que es el dato por el que se abre esto.
  // Vive en "Planos y tarifas", que es donde se consulta una vez, y en la
  // nota del filtro de accesibilidad, que es cuando la ausencia de autobuses
  // pide explicación.
  //
  // En Metro es al revés y por eso su distintivo sí está arriba: ahí el dato
  // VARÍA —166 estaciones con él y 76 sin él—, así que informa.

  prepararBotonFavorito(botonFavoritoParada, "paradas", parada.id);
}

// --- ACCESIBILIDAD ---
//
// Solo aparece cuando SE SABE. La lista oficial de Metro clasifica sus
// estaciones en tres grados, y de las que no están en ella no se sabe nada:
// no llevan distintivo, que es distinto de llevar uno que diga "no accesible".
//
// Los dos grados que existen no son lo mismo y no se pueden fundir en un
// icono único:
//
// - "universal": ascensor o rampa MÁS medidas complementarias.
// - "solo_ascensor": se puede entrar y salir en silla, pero le falta el resto.
// - "solo_medidas": tiene lo complementario pero NO ascensor, así que para
//   quien va en silla esto NO es accesible. Por eso no lleva el icono de
//   silla: sería justo el error que más daño hace.
const GRADOS_DE_ACCESIBILIDAD = {
  universal: {
    texto: t("acc.universal"),
    detalle: t("acc.universal.detalle"),
    silla: true,
  },
  solo_ascensor: {
    texto: t("acc.ascensor"),
    detalle: t("acc.ascensor.detalle"),
    silla: true,
  },
  solo_medidas: {
    texto: t("acc.medidas"),
    detalle: t("acc.medidas.detalle"),
    silla: false,
  },
  // Cercanías: los dos símbolos del plano de Renfe. En los dos se entra en
  // silla a la estación; en el segundo, no a todos los trenes.
  cercanias_trenes: {
    texto: t("acc.cercaniasTrenes"),
    detalle: t("acc.cercaniasTrenes.detalle"),
    silla: true,
  },
  cercanias_estacion: {
    texto: t("acc.cercaniasEstacion"),
    detalle: t("acc.cercaniasEstacion.detalle"),
    silla: true,
  },
};

// El símbolo internacional de accesibilidad, dibujado. Nada de emoji: a este
// tamaño se ven distintos en cada sistema y no heredan el color.
const SVG_SILLA = `
  <svg viewBox="0 0 24 24" aria-hidden="true" width="13" height="13"
       fill="none" stroke="currentColor" stroke-width="2"
       stroke-linecap="round" stroke-linejoin="round">
    <circle cx="13" cy="4" r="1.6" />
    <path d="M11.5 8v5h5" />
    <path d="M16.5 13l2 5" />
    <path d="M15.5 15.5a5 5 0 1 1-5.5-4" />
  </svg>`;

// Los dos grados en los que se puede entrar en silla. "solo_medidas" queda
// FUERA a propósito: tiene encaminamientos y avisos, pero no ascensor ni
// rampa, así que contarlo como accesible sería el error que más daño hace de
// todos los posibles aquí. Son 2 estaciones de 166.
const GRADOS_CON_SILLA = new Set([
  "universal",
  "solo_ascensor",
  "cercanias_trenes",
  "cercanias_estacion",
]);

function esAccesible(parada) {
  return GRADOS_CON_SILLA.has(parada.accesibilidad);
}

// La versión de una sola pieza para los resultados del buscador, donde no
// cabe "Accesibilidad universal" al lado del nombre y la distancia.
//
// Solo aparece en los dos grados con silla. En "solo_medidas" no se pinta
// nada, igual que en una estación sin dato: para quien va en silla las dos
// significan lo mismo, que no puede contar con entrar por ahí.
function crearDistintivoAccesibilidadCompacto(parada) {
  if (!esAccesible(parada)) {
    return null;
  }

  const grado = GRADOS_DE_ACCESIBILIDAD[parada.accesibilidad];

  const distintivo = document.createElement("span");
  distintivo.className = `accesibilidad-compacta accesibilidad-${parada.accesibilidad}`;
  distintivo.title = grado.detalle;
  // El icono es decorativo (aria-hidden), así que el texto tiene que llegar
  // por otra vía o para un lector de pantalla no habría distintivo ninguno.
  distintivo.innerHTML = SVG_SILLA + `<span class="solo-lector">${grado.texto}</span>`;

  return distintivo;
}

function crearDistintivoAccesibilidad(parada) {
  const grado = GRADOS_DE_ACCESIBILIDAD[parada.accesibilidad];

  if (!grado) {
    return null;
  }

  const distintivo = document.createElement("span");
  distintivo.className = `accesibilidad accesibilidad-${parada.accesibilidad}`;
  distintivo.title = grado.detalle;
  distintivo.innerHTML = (grado.silla ? SVG_SILLA : "") + `<span>${grado.texto}</span>`;

  return distintivo;
}

// --- RESPUESTAS QUE LLEGAN TARDE ---
//
// Los tres pollers piden datos y ESPERAN, y el CRTM tarda entre 0,1 y 4,5
// segundos. En ese hueco la persona puede haber pulsado Volver o haber
// elegido otra parada.
//
// Comprobar la parada solo al ENTRAR en la función no basta: cuando la
// respuesta llega, ya no vale, y pintarla igualmente produce dos fallos
// distintos. En el mapa, trenes de una estación de la que ya has salido, que
// además no se limpian nunca porque el siguiente ciclo sale por el return
// inicial. Y en el panel, los tiempos de la estación ANTERIOR bajo el nombre
// de la nueva, que es peor todavía porque parece un dato bueno.
//
// Por eso cada poller apunta a qué parada estaba preguntando y lo comprueba
// DESPUÉS de cada espera, antes de tocar nada.
function siguesMirando(paradaBus, paradaMetro, paradaCercanias = null) {
  return (
    STOP_ID === paradaBus &&
    STOP_ID_METRO === paradaMetro &&
    STOP_ID_CERCANIAS === paradaCercanias
  );
}

// El globo que sale al pulsar un autobús del mapa. Decía «Llega en 1530
// segundos», que nadie convierte de cabeza en la parada; ahora habla igual
// que las tarjetas del panel (formatearEspera): minutos, «está llegando» o,
// pasada la hora, la hora de paso.
//
// Se monta con nodos y textContent, no con una plantilla HTML: la línea y el
// destino vienen de la API de la EMT y no se inyectan como marcado.
function textoDelGlobo(bus) {
  const { valor, unidad } = formatearEspera(bus.estimateArrive);
  const minutos = Math.floor(bus.estimateArrive / 60);
  const cuando =
    minutos < 1
      ? t("llegadas.estaLlegando")
      : unidad
        ? t("globo.llegaEn", { tiempo: `${valor} ${unidad}` })
        : t("globo.llegaA", { hora: valor });

  const globo = document.createElement("div");
  globo.append(
    t("globo.linea", { linea: bus.line, destino: bus.destination }),
    document.createElement("br"),
    cuando
  );
  return globo;
}

// Sin colores, el azul de la EMT que pone .circulo-bus.
function pintarAutobusEnMapa(bus, lat, lon, colores) {
  const estilo = colores ? ` style="background-color:#${colores.color};color:#${colores.colorTexto}"` : "";
  const iconoLinea = L.divIcon({
    className: "icono-bus",
    html: `<div class="circulo-bus"${estilo}>${escaparHTML(bus.line)}</div>`,
    iconSize: [30, 30],
  });

  const marcador = L.marker([lat, lon], {
    icon: iconoLinea,
    zIndexOffset: Z_INDEX_VEHICULOS,
  }).addTo(mapa);
  marcador.bindPopup(textoDelGlobo(bus));

  marcadoresActuales.push(marcador);
}

async function actualizarAutobuses() {
  if (STOP_ID === null) {
    return; // todavía no se ha seleccionado ninguna parada
  }

  const paradaPedida = STOP_ID;

  try {
    const datos = await pedirJson(`${URL_BACKEND}/parada/${paradaPedida}`);

    if (!siguesMirando(paradaPedida, null)) {
      return; // se salió o se cambió de parada mientras esperábamos
    }

    ocultarAvisoConexion();

    // Las paradas interurbanas (CRTM) vienen ya agrupadas por línea y
    // destino, con la misma forma que las de Metro. Hay que comprobarlo
    // ANTES de tocar datos.data, que solo existe en la respuesta de EMT.
    //
    // No se pintan vehículos en el mapa para el interurbano: la API sí los
    // devuelve, pero con posiciones congeladas (ver la nota de cabecera en
    // metro_client.py), así que dibujarlos sería mentir.
    if (datos.llegadas) {
      limpiarMarcadoresAutobuses();
      // La excepción son los urbanos de Fuenlabrada: su GPS sí se mueve.
      (datos.autobuses ?? []).forEach((bus) =>
        pintarAutobusEnMapa(bus, bus.lat, bus.lon, COLOR_LINEA_INTERURBANA)
      );
      pintarLlegadasAgrupadas(
        datos.llegadas,
        t("llegadas.sinBuses"),
        COLOR_LINEA_INTERURBANA
      );
      return;
    }

    // Red de seguridad heredada: si algún día el backend vuelve a declarar
    // una parada sin tiempo real, se muestra su mensaje en vez de fallar.
    if (datos.tiempo_real_disponible === false) {
      limpiarMarcadoresAutobuses();
      mostrarMensajeEnPanel(IDIOMA === "es" && datos.mensaje ? datos.mensaje : t("llegadas.errorParada"));
      return;
    }

    // Red de seguridad para respuestas inesperadas de la API de EMT (por
    // ejemplo si se agota la cuota diaria o la parada no existe): sin esto
    // volveríamos a caer en el catch sin ningún mensaje para el usuario.
    const autobuses = datos?.data?.[0]?.Arrive;
    if (!autobuses) {
      limpiarMarcadoresAutobuses();
      mostrarMensajeEnPanel(t("llegadas.errorParada"));
      return;
    }

    // --- 1. Dibujamos los marcadores en el mapa (igual que antes) ---
    limpiarMarcadoresAutobuses();

    autobuses.forEach((bus) => {
      const [lon, lat] = bus.geometry.coordinates;
      if (lon === 0 && lat === 0) {
        return;
      }

      pintarAutobusEnMapa(bus, lat, lon);
    });

    // --- 2. Agrupamos los buses por línea+destino para el panel ---
    // Clave: "27|Plaza de Castilla". Así, ida y vuelta de una misma
    // línea no se mezclan en la misma tarjeta.
    const grupos = {};
    autobuses.forEach((bus) => {
      const clave = `${bus.line}|${bus.destination}`;
      if (!grupos[clave]) {
        grupos[clave] = {
          line: bus.line,
          destination: bus.destination,
          tiempos: [],
        };
      }
      grupos[clave].tiempos.push(bus.estimateArrive);
    });

    // Convertimos el objeto "grupos" en un array para poder ordenarlo
    const tarjetas = Object.values(grupos);

    // Dentro de cada tarjeta, el tiempo más próximo va primero
    tarjetas.forEach((tarjeta) => tarjeta.tiempos.sort((a, b) => a - b));

    // Las tarjetas se ordenan por su tiempo más próximo (tiempos[0])
    tarjetas.sort((a, b) => a.tiempos[0] - b.tiempos[0]);

    // --- 3. Pintamos las tarjetas en el panel izquierdo ---
    // Con el calendario de la afluencia abierto no se repinta: rehacer las
    // tarjetas mueve su caja de sitio, el campo pierde el foco y en el móvil
    // el selector de fecha se cierra antes de elegir. Medido: tras un
    // refresco, document.activeElement ya no era el campo. Se repinta en el
    // ciclo siguiente a cerrarlo, y la frescura no se marca, que es la verdad.
    if (afluenciaEnParada.caja.querySelector("input") === document.activeElement) {
      return;
    }
    marcarLlegadasFrescas(datos.antiguedad ?? 0);
    listaLlegadas.innerHTML = "";

    if (tarjetas.length === 0) {
      mostrarMensajeEnPanel(t("llegadas.sinBuses"));
      return;
    }

    tarjetas.forEach((tarjeta) => {
      // Sin color: todas las líneas de la EMT comparten el mismo azul, que ya
      // viene puesto por defecto en .tarjeta-linea.
      listaLlegadas.appendChild(
        crearTarjetaLlegada({
          etiqueta: tarjeta.line,
          destino: tarjeta.destination,
          tiempos: tarjeta.tiempos,
          idLinea: idDeLineaDeBus("EMT", tarjeta.line),
        })
      );
    });
    subirLineasFavoritas();
  } catch (error) {
    console.error("Error al actualizar los autobuses:", error);
    mostrarAvisoConexion(
      t("error.llegadas")
    );
  }
}


// Convierte una hora ISO absoluta (ej. "2026-06-21T16:43:51+02:00") en
// segundos restantes desde ahora. A diferencia de bus (que da segundos
// restantes directamente), Metro da la hora exacta de llegada, así que
// calculamos la diferencia contra el reloj del navegador.
function segundosHastaLlegada(horaISO) {
  const ahora = new Date();
  const llegada = new Date(horaISO);
  const segundosRestantes = (llegada - ahora) / 1000;
  return Math.max(0, segundosRestantes);
}

async function actualizarTiemposMetro() {
  if (STOP_ID_METRO === null) {
    return; // todavía no se ha seleccionado ninguna estación de Metro
  }

  const estacionPedida = STOP_ID_METRO;

  try {
    const datos = await pedirJson(
      `${URL_BACKEND}/metro/parada/${estacionPedida}`
    );

    if (!siguesMirando(null, estacionPedida)) {
      return;
    }

    ocultarAvisoConexion();

    // Igual que en las paradas de bus: si el backend no pudo resolver el
    // andén de esta estación, avisamos en vez de reventar al recorrer
    // datos.llegadas, que en ese caso no existe.
    if (!datos.llegadas) {
      mostrarMensajeEnPanel(
        (IDIOMA === "es" && datos.mensaje) || t("llegadas.errorEstacion")
      );
      return;
    }

    // Los chips salen de esta misma respuesta, que ya trae codLines
    // filtrado a líneas de Metro. Repintarlos en cada refresco es
    // inofensivo y evita tener que sincronizarlos por otro camino.
    pintarChipsLineas(datos.codLines ?? []);

    // Sin color por defecto: todas las líneas de Metro están en
    // COLORES_LINEAS_METRO, así que cada tarjeta encuentra el suyo. Si el
    // diccionario no hubiera cargado, quedaría el azul que pone el CSS.
    pintarLlegadasAgrupadas(
      datos.llegadas,
      t("llegadas.sinTrenes")
    );
    ponerCortesDeMetro();
  } catch (error) {
    console.error("Error al actualizar los tiempos de Metro:", error);
    mostrarAvisoConexion(
      t("error.tiemposMetro")
    );
  }
}


// Dado el texto de itinerario que devuelve la API (ej. "2-Las Rosas-
// Cuatro Caminos"), nos quedamos solo con el último tramo tras el
// último guión: el destino final hacia el que circula ese tren.
// No usamos el primer guión porque el número de línea también lleva
// uno delante; el ÚLTIMO segmento es siempre el destino, incluso si
// el propio nombre de una estación trajera un guión interno.
function destinoDesdeDescripcion(descripcion) {
  const partes = descripcion.split("-");
  return partes[partes.length - 1].trim();
}

async function actualizarTrenesMetro() {
  if (STOP_ID_METRO === null) {
    return; // todavía no se ha seleccionado ninguna estación de Metro
  }

  const estacionPedida = STOP_ID_METRO;

  try {
    // Primero necesitamos saber qué líneas pasan por esta estación. Esta
    // llamada se mantiene aparte de la del panel a propósito: son funciones
    // independientes y cada una debe poder fallar o recargarse sin depender
    // de que la otra ya corrió.
    //
    // Pero pide la variante "/lineas", que solo hace la llamada barata al
    // CRTM. Antes pedía /metro/parada entero y se quedaba esperando a unos
    // tiempos de espera que aquí no se usan y que el panel ya está pidiendo
    // en paralelo: los trenes tardaban en salir entre medio segundo y cinco
    // de más, según lo que tardase el CRTM ese día.
    const datosEstacion = await pedirJson(
      `${URL_BACKEND}/metro/parada/${estacionPedida}/lineas`
    );

    // Se comprueba también aquí, entre las dos esperas, y no solo al final:
    // así se ahorra lanzar una petición por línea para una estación que ya
    // nadie está mirando.
    if (!siguesMirando(null, estacionPedida)) {
      return;
    }

    if (!datosEstacion.codLines) {
      return; // estación sin info de líneas disponible (caso raro)
    }

    // Pedimos los vehículos de TODAS las líneas de la estación a la
    // vez (Promise.all), en vez de una por una: si Gran Vía tiene 2
    // líneas, lanzamos 2 peticiones en paralelo y esperamos a ambas,
    // en lugar de esperar la primera para empezar la segunda.
    // Pasamos la estación que se está mirando (cod_stop). La API del CRTM
    // no devuelve todos los trenes de la línea, sino los más cercanos a la
    // estación por la que preguntas: sin este parámetro el backend usaba la
    // cabecera del itinerario y salían siempre los mismos trenes parados en
    // los extremos de la línea, en vez de los que se acercan a ti.
    const respuestas = await Promise.all(
      datosEstacion.codLines.map((codLinea) =>
        pedirJson(
          `${URL_BACKEND}/metro/linea/${codLinea}/vehiculos?cod_stop=${estacionPedida}`
        )
      )
    );

    // La comprobación que arregla el fallo visible: sin ella, los trenes se
    // pintaban en el mapa DESPUÉS de que Volver los hubiera limpiado, y ahí
    // se quedaban para siempre.
    if (!siguesMirando(null, estacionPedida)) {
      return;
    }

    ocultarAvisoConexion();

    // Limpiamos los trenes de la actualización anterior antes de
    // pintar los nuevos, igual que ya haces con marcadoresActuales
    // en actualizarAutobuses().
    limpiarMarcadoresTrenes();

    respuestas.forEach((datosLinea) => {
      const color = colorSeguro(datosLinea.color) ?? "0078BC"; // azul de respaldo si faltase
      const colorTexto = colorSeguro(datosLinea.colorTexto) ?? "FFFFFF";

      datosLinea.vehiculos.forEach((tren) => {
        const { latitude, longitude } = tren.coordinates;
        const numeroLinea = tren.line.shortDescription;
        const destino = destinoDesdeDescripcion(tren.line.description);

        const iconoTren = L.divIcon({
          className: "icono-bus", // misma clase "neutralizadora" que ya usas en buses (quita el fondo blanco por defecto de Leaflet)
          html: `<div class="circulo-tren" style="background-color:#${color}; color:#${colorTexto};">${escaparHTML(numeroLinea)}</div>`,
          iconSize: [28, 28],
        });

        const marcador = L.marker([latitude, longitude], {
          icon: iconoTren,
          zIndexOffset: Z_INDEX_VEHICULOS,
        }).addTo(mapa);
        marcador.bindTooltip(escaparHTML(t("tren.sentido", { destino })));

        marcadoresTrenesActuales.push(marcador);
      });
    });
  } catch (error) {
    console.error("Error al actualizar los trenes de Metro:", error);
    // Los trenes del mapa se quedan donde estaban. Es el mismo criterio que
    // con los tiempos: una posición de hace un minuto informa más que un
    // mapa vacío, mientras el aviso deje claro que no está al día.
    mostrarAvisoConexion(
      t("error.trenes")
    );
  }
}
