// Dónde está el backend, que no es el mismo sitio en local y en producción.
//
// En Vercel los dos comparten dominio (el backend cuelga de /api, ver
// vercel.json), así que basta una ruta relativa: además de ahorrar la
// configuración de CORS, el frontend deja de tener escrito un dominio
// concreto y el mismo archivo sirve para cualquier despliegue.
//
// En local no vale, porque el flujo de desarrollo son dos servidores en
// puertos distintos: el frontend en el 5500 y uvicorn en el 8000. Una ruta
// relativa apuntaría al 5500, donde no hay backend. De ahí la distinción.
const EN_DESARROLLO_LOCAL = location.port === "5500";

// Los textos fijos del HTML, en el idioma elegido (ver textos.js), antes de
// que nada más se pinte.
aplicarTextosFijos();
const selectorIdioma = document.getElementById("boton-idioma");
selectorIdioma.addEventListener("change", () => cambiarIdioma(selectorIdioma.value));

// La página de privacidad se enlaza en el idioma de la interfaz.
const PAGINA_PRIVACIDAD = { en: "privacy.html", fr: "confidentialite.html", it: "privacy-it.html", pt: "privacy-pt.html", de: "privacy-de.html", "zh-Hans": "privacy-zh.html", pl: "privacy-pl.html", ja: "privacy-ja.html", nl: "privacy-nl.html", ko: "privacy-ko.html", ro: "privacy-ro.html", ar: "privacy-ar.html", ca: "privacy-ca.html", eu: "privacy-eu.html", gl: "privacy-gl.html", "ca-valencia": "privacy-ca-valencia.html", el: "privacy-el.html", sv: "privacy-sv.html", uk: "privacy-uk.html", bg: "privacy-bg.html", fil: "privacy-fil.html", tr: "privacy-tr.html", ru: "privacy-ru.html", hu: "privacy-hu.html", cs: "privacy-cs.html", da: "privacy-da.html", nb: "privacy-nb.html", fi: "privacy-fi.html" };
if (PAGINA_PRIVACIDAD[IDIOMA]) {
  document.getElementById("enlace-privacidad").href = PAGINA_PRIVACIDAD[IDIOMA];
}

const URL_BACKEND = EN_DESARROLLO_LOCAL ? "http://127.0.0.1:8000" : "/api";

// Número de parada que vamos a consultar
let STOP_ID = null;

// Código de estación de Metro actualmente seleccionada (formato CRTM,
// ej. "est_90_58"). Separado de STOP_ID porque Metro usa su propio
// endpoint y su propio intervalo de refresco.
let STOP_ID_METRO = null;

// Estación de Cercanías ("cer_18000"). Tercer id excluyente con los otros
// dos: su endpoint trae llegadas Y posiciones en una sola respuesta.
let STOP_ID_CERCANIAS = null;

let marcadoresTrenesActuales = [];

// Guardamos aquí todas las paradas descargadas, para poder
// buscarlas localmente sin volver a llamar al backend.
let TODAS_LAS_PARADAS = [];

// Las mismas paradas indexadas por id. El recorrido de una línea llega
// como lista de ids, y para seleccionar una hace falta su objeto completo
// (coordenadas y marcador), así que sin este índice habría que recorrer
// todas las paradas en cada clic.
let PARADAS_POR_ID = new Map();

// Número y colores oficiales de cada línea de Metro, indexados por su
// código ("4__2___"). Son 13 líneas y no cambian nunca, así que se piden
// UNA sola vez al arrancar en vez de por cada estación que se selecciona.
let COLORES_LINEAS_METRO = {};

// Todas las líneas de las tres redes, sin su recorrido: número, nombre,
// fuente y color. Se piden una vez al arrancar para poder filtrarlas
// mientras se escribe, igual que se hace con las paradas. El recorrido de
// cada una se pide aparte, solo al elegirla.
let TODAS_LAS_LINEAS = [];

// Las mismas líneas indexadas por id ("EMT-027"). Los favoritos se guardan
// como ids, así que al pintarlos hay que recuperar cada línea entera.
let LINEAS_POR_ID = new Map();

// Qué líneas paran en cada parada (id de parada -> ids de línea). Llega
// después del callejero; hasta entonces las fichas salen sin distintivos.
let LINEAS_DE_PARADA = new Map();

// Las redes marcadas en los chips: "EMT", "CRTM", "METRO", "CERCANIAS",
// "BICIMAD". Vacío es «Todos». Se pueden marcar varias a la vez (decisión de
// Abril, 2026-12-10): cada toque enciende o apaga una. Se pregunta con
// redActiva(), nunca mirando el conjunto a mano: vacío significa TODAS.
const redesActivas = new Set();
const REDES_DE_LOS_CHIPS = ["EMT", "CRTM", "METRO", "CERCANIAS", "BICIMAD"];

function redActiva(red) {
  return redesActivas.size === 0 || redesActivas.has(red);
}

// Interruptor independiente del modo: se cruzan, no se sustituyen.
let soloAccesibles = false;

// Creamos el mapa centrado en Madrid. Zoom 14 muestra ya el detalle
// de la ciudad (barrios, calles principales) en vez de toda la
// Comunidad de Madrid, que se veía vacía con el estilo minimalista.
//
// Con «reducir movimiento» el mapa salta en vez de deslizarse. El CSS no llega
// hasta aquí: Leaflet mueve el mapa por JS, y todo desplazamiento animado
// (setView, fitBounds, teclado) acaba pasando por panBy.
const MENOS_MOVIMIENTO = matchMedia("(prefers-reduced-motion: reduce)").matches;
const mapa = L.map("mapa", {
  // España entera; más lejos no hay nada que ver (js/provincias.js).
  minZoom: 5,
  ...(MENOS_MOVIMIENTO
    ? { zoomAnimation: false, fadeAnimation: false, markerZoomAnimation: false, inertia: false }
    : {}),
});
// Sin el «Leaflet» y su bandera: su licencia (BSD) no pide enseñarlo, y va en
// assets/leaflet/LICENSE.txt. Las citas de los datos del mapa sí se quedan.
mapa.attributionControl.setPrefix(false);
if (MENOS_MOVIMIENTO) {
  const panBy = mapa.panBy;
  mapa.panBy = (salto, opciones) => panBy.call(mapa, salto, { ...opciones, animate: false });
}
mapa.setView([40.4168, -3.7038], 14);

// Safari en iOS solo aplica :active si hay alguien escuchando toques. El panel
// ya escucha; los botones que flotan sobre el mapa están fuera de él.
document.getElementById("controles-mapa").addEventListener("touchstart", () => {}, { passive: true });

// CartoDB "Voyager": más detalle y calidez que Positron (colores
// suaves en parques/agua, nombres de barrio) sin llegar a la
// densidad del OSM estándar.
//
// LA CLAVE NO ES UN SECRETO, y por eso está aquí a la vista. Una clave de
// tiles tiene que llegar al navegador de cada visitante para que el mapa se
// pinte: esconderla es imposible por definición. Es un identificador público,
// no una credencial; se protege restringiéndola por dominio en el panel de
// CARTO, no ocultándola en el código. (El .env es para lo contrario: las
// credenciales de EMT, que solo ve el servidor.)
//
// CARTO empezó a exigirla en agosto de 2026, y la forma de fallar es
// traicionera: sin clave el servidor NO devuelve un error, devuelve un 200
// con un PNG que lleva "API KEY REQUIRED" estampado dentro. Nada en el código
// se entera. Se descubrió mirando una captura de pantalla.
//
// El parámetro es "key". Comprobado uno a uno: "api_key" y "apikey" se
// aceptan sin rechistar y devuelven el tile marcado igual que sin clave.
const CLAVE_CARTO = "cb1_2nzp_1_af682cf3cc1f5e7888bc6f0c";

const urlDeTeselas = (estilo) =>
  `https://{s}.basemaps.cartocdn.com/rastertiles/${estilo}/{z}/{x}/{y}{r}.png?key=${CLAVE_CARTO}`;

// Hasta este zoom se ven en gris las provincias que faltan, y las teselas van
// sin letras porque el gris las cortaría (js/provincias.js).
const ZOOM_PROVINCIAS = 9;

const teselasDelMapa = [
  { claro: "voyager", oscuro: "dark_all", zooms: { minZoom: ZOOM_PROVINCIAS + 1 } },
  { claro: "voyager_nolabels", oscuro: "dark_nolabels", zooms: { maxZoom: ZOOM_PROVINCIAS } },
].map(({ claro, oscuro, zooms }) => {
  const url = () => urlDeTeselas(enOscuro() ? oscuro : claro);
  const capa = L.tileLayer(url(), {
    attribution: "&copy; OpenStreetMap contributors &copy; CARTO",
    ...zooms,
  }).addTo(mapa);
  document.addEventListener("cambiodetema", () => capa.setUrl(url()));
  return capa;
});

// Nivel de zoom a partir del cual se muestran las paradas. Por debajo
// de este nivel, Madrid entera tendría miles de puntos superpuestos,
// así que las ocultamos hasta que el usuario haga zoom a un barrio.
const ZOOM_MINIMO_PARADAS = 15;

// Guardamos aquí cada círculo de parada junto con su marcador Leaflet,
// para poder añadirlo o quitarlo del mapa según el zoom actual.
let marcadoresParadas = [];

// Las paradas del mapa son las teselas de red del kit de marca, las mismas
// de las fichas y de los filtros: un cuadrado en el color de la red con el
// icono en blanco. Sustituyeron a los PNG de autobús y al rombo de Metro,
// que con zoom 17 se amontonaban unos encima de otros; un cuadrado pequeño
// ocupa menos y se lee igual.
//
// Centradas sobre la coordenada y no apoyadas por la base como un pin: una
// tesela marca un punto, no un objeto que se posa encima.
//
// La parada elegida es la misma tesela más grande y con un aro naranja de
// marca. Se probó un nodo naranja redondo y se descartó: se confundía con el
// punto de «mi ubicación».
function crearIconoTesela(archivo, lado, clase) {
  return L.icon({
    iconUrl: `assets/${archivo}`,
    iconSize: [lado, lado],
    iconAnchor: [lado / 2, lado / 2],
    className: clase,
  });
}

// Los iconos se crean UNA sola vez y se reutilizan para todas las
// paradas/estaciones. Nunca se crea un icono nuevo por parada.
const ICONOS = Object.fromEntries(
  [
    ["EMT", "tesela-emt.svg"],
    ["CRTM", "tesela-interurbano.svg"],
    ["METRO", "tesela-metro.svg"],
    ["METRO_LIGERO", "tesela-metro-ligero.svg"],
    ["CERCANIAS", "tesela-cercanias.svg"],
  ].map(([fuente, archivo]) => [
    fuente,
    {
      normal: crearIconoTesela(archivo, 22, "parada-tesela"),
      seleccionado: crearIconoTesela(archivo, 34, "parada-elegida"),
    },
  ])
);

// Metro Ligero viaja como fuente "METRO" con "ligero": true, porque usa la
// misma API y los mismos endpoints que Metro y debe comportarse igual en todo
// (llegadas, filtro, vista de línea). Solo se distingue en lo que se VE —su
// tesela y el nombre de la red— y en el planificador, que es solo de Metro.
// Vale igual para paradas que para líneas.
function redDe(cosa) {
  return cosa.ligero ? "METRO_LIGERO" : cosa.fuente;
}

// Las estaciones que entran en el planificador: Metro, Metro Ligero y Cercanías.
const esPlanificable = (parada) => parada.fuente === "METRO" || parada.fuente === "CERCANIAS";

// Dado el campo "fuente" de una parada ("EMT" o "CRTM"), devuelve el
// icono normal correspondiente. Si algún día llega una fuente nueva
// que no esperamos, usamos EMT como valor por defecto en vez de romper.
function iconoNormalPara(parada) {
  return ICONOS[redDe(parada)]?.normal ?? ICONOS.EMT.normal;
}

function iconoSeleccionadoPara(parada) {
  return ICONOS[redDe(parada)]?.seleccionado ?? ICONOS.EMT.seleccionado;
}

// Guardamos qué parada está resaltada ahora, para poder devolverla
// a su estilo normal cuando el usuario seleccione otra distinta.
let paradaSeleccionada = null;

// Opacidad de las paradas que NO son la seleccionada, mientras hay alguna
// seleccionada. Con zoom 17 el mapa se llena de iconos de parada que
// compiten con los vehículos, que es lo que de verdad se está mirando.
// Atenuarlas en vez de ocultarlas conserva la referencia de qué hay
// alrededor, y se deshace solo con volver al buscador.
const OPACIDAD_PARADA_ATENUADA = 0.35;

// Los vehículos (autobuses y trenes) van por encima de los iconos de
// parada, para que no queden tapados por ellos. Por debajo del marcador
// de ubicación, que usa 1000.
const Z_INDEX_VEHICULOS = 500;

// Si ya llegó el callejero entero. Sirve para que la carga rápida de las
// paradas cercanas no pise a la completa si esta se adelanta.
let callejeroCompleto = false;

async function dibujarParadas() {
  let paradas;

  // La única petición sin la que la aplicación no es nada: si falla, el
  // mapa se queda sin un solo marcador. Antes ni siquiera se capturaba, así
  // que con el backend apagado quedaba un mapa vacío y perfectamente
  // silencioso, indistinguible de una zona sin paradas.
  try {
    paradas = await pedirJson(`${URL_BACKEND}/paradas`);
  } catch (error) {
    console.error("No se pudieron cargar las paradas:", error);
    mostrarAvisoConexion(
      t("error.sinServidor")
    );
    return;
  }

  callejeroCompleto = true;
  pintarParadas(paradas);

  // Después del callejero y no a la vez: no hace falta para arrancar, y
  // compitiendo con él retrasaría la primera pintura del mapa.
  cargarLineasDeParadas();
}

async function cargarLineasDeParadas() {
  try {
    const mapa = await pedirJson(`${URL_BACKEND}/paradas/lineas`);
    LINEAS_DE_PARADA = new Map(Object.entries(mapa));
    actualizarResultadosBusqueda();
    pintarBotonIncidencias(); // ya se sabe qué líneas paran en tus paradas
  } catch (error) {
    // Sin esto las fichas salen como antes, sin distintivos: no hay nada
    // que avisar.
    console.error("No se pudieron cargar las líneas de cada parada:", error);
  }
}

// Las líneas que paran en una parada, en orden natural (5, 27, 150) y con
// sus colores, o [] si no se sabe.
function lineasDeLaParada(idParada) {
  return (LINEAS_DE_PARADA.get(idParada) ?? [])
    .map((id) => LINEAS_POR_ID.get(id))
    .filter(Boolean)
    .sort((a, b) => a.numero.localeCompare(b.numero, "es", { numeric: true }));
}

// Los distintivos bajo el nombre de una parada. Cinco como mucho y «+N»
// por el resto: Cibeles tiene catorce, y catorce chips son una segunda
// línea entera que empuja la siguiente ficha fuera de la pantalla.
const MAXIMO_CHIPS_EN_FICHA = 5;

function crearChipsDeParada(lineas, codigo = null) {
  if (lineas.length === 0 && !codigo) {
    return null;
  }

  const fila = document.createElement("span");
  fila.className = "lineas-de-parada";
  fila.setAttribute("aria-hidden", "true"); // van en la etiqueta del botón

  if (codigo) {
    const texto = document.createElement("span");
    texto.className = "codigo-en-ficha";
    texto.textContent = codigo;
    fila.appendChild(texto);
  }

  lineas.slice(0, MAXIMO_CHIPS_EN_FICHA).forEach((linea) => {
    const chip = document.createElement("span");
    chip.className = "chip-linea";
    chip.textContent = linea.numero;
    const fondo = colorSeguro(linea.color);
    if (fondo) {
      chip.style.backgroundColor = `#${fondo}`;
      chip.style.color = `#${colorSeguro(linea.colorTexto) ?? "FFFFFF"}`;
    }
    fila.appendChild(chip);
  });

  const resto = lineas.length - MAXIMO_CHIPS_EN_FICHA;
  if (resto > 0) {
    const mas = document.createElement("span");
    mas.className = "chips-mas";
    mas.textContent = `+${resto}`;
    fila.appendChild(mas);
  }

  return fila;
}

// --- ARRANQUE RÁPIDO ---
//
// /paradas son las de todas las redes: unos 260 KB comprimidos, y hasta que
// no llegan no hay ni marcadores ni buscador. Con buena cobertura no se nota;
// de pie en una marquesina bajo un edificio, sí.
//
// Si ya sabemos dónde está la persona, se piden antes las 40 de alrededor
// —unos 4 KB— y con eso ya puede tocar su parada. El callejero completo sigue
// viajando por detrás y lo sustituye al llegar; hace falta igual, porque el
// buscador tiene que poder encontrar una parada del otro lado de la ciudad.
//
// La posición se manda redondeada a DECIMALES_ZONA_CERCANA, nunca la exacta:
// la página de privacidad promete que la ubicación no sale del dispositivo, y
// antes salía con todos sus decimales en la URL (y por tanto en los logs del
// servidor y en la caché del CDN). Con 2 decimales el servidor solo ve una
// celda de ~1,1 × 0,85 km; con 3 serían ~110 × 85 m, que ya señala un portal.
//
// El orden no empeora: el backend devuelve 100 paradas alrededor del centro
// de la celda y paradasCercanas() las reordena aquí con la posición exacta.
// Medido con las 13.533 paradas y 400 posiciones al azar: la más cercana y
// las 10 primeras salen idénticas a las de la posición exacta en 400/400. Con
// las 40 de antes fallaba la más cercana en 8 y alguna de las 10 en 60.
const DECIMALES_ZONA_CERCANA = 2;

async function dibujarParadasCercanas(lat, lon) {
  const latZona = lat.toFixed(DECIMALES_ZONA_CERCANA);
  const lonZona = lon.toFixed(DECIMALES_ZONA_CERCANA);

  try {
    const cercanas = await pedirJson(
      `${URL_BACKEND}/paradas/cerca?lat=${latZona}&lon=${lonZona}`
    );

    // Si el callejero entero se adelantó, esto ya no aporta nada y pintarlo
    // solo quitaría marcadores buenos para poner un subconjunto.
    if (!callejeroCompleto) {
      pintarParadas(cercanas);
    }
  } catch (error) {
    // Sin aviso en pantalla: es un atajo, y si falla queda el camino normal.
    console.error("No se pudieron cargar las paradas cercanas:", error);
  }
}

function pintarParadas(paradas) {
  // Se rehace desde cero en vez de añadir: así la lista completa sustituye
  // limpiamente a las cercanas sin dejar marcadores duplicados encima.
  marcadoresParadas.forEach((marcador) => mapa.removeLayer(marcador));
  marcadoresParadas = [];

  TODAS_LAS_PARADAS = paradas;
  PARADAS_POR_ID = new Map(paradas.map((parada) => [parada.id, parada]));

  paradas.forEach((parada) => {
    // OJO: ya no usamos ".addTo(mapa)" aquí. Creamos el marcador pero
    // no lo añadimos todavía — eso lo decide actualizarVisibilidadParadas().
    const marcador = L.marker([parada.lat, parada.lon], {
      icon: iconoNormalPara(parada),
    });

    marcador.on("click", () => {
      seleccionarParada(parada);
    });

    // Guardamos el marcador dentro de la propia parada. Así, cuando
    // seleccionarParada() se llama desde el buscador (que solo tiene
    // los datos, no el marcador), igualmente podemos encontrarlo.
    parada.circuloEnMapa = marcador;

    // Y guardamos la referencia inversa: el marcador necesita saber
    // de qué parada es para poder consultar su "fuente" al filtrar,
    // sin tener que buscar en el array de paradas cada vez.
    marcador.parada = parada;

    marcadoresParadas.push(marcador);
  });

  // Una vez creados todos los círculos, decidimos cuáles mostrar
  // según el zoom con el que arrancó el mapa.
  actualizarVisibilidadParadas();

  // Igual que con las líneas: las paradas favoritas se guardan por id y no
  // se pueden pintar hasta tener aquí la lista completa.
  actualizarResultadosBusqueda();
}

// Añade o quita los marcadores de parada del mapa según el zoom Y el
// área visible actual. Antes solo filtrábamos por zoom: al cruzar
// ZOOM_MINIMO_PARADAS, todas las paradas se recorrían igual, pero
// con circleMarker (forma vectorial barata) no se notaba el coste.
// Ahora cada parada es una imagen PNG, más cara de crear/posicionar,
// así que añadir potencialmente miles de golpe causaba el lag al
// cruzar el zoom. getBounds() nos da el rectángulo visible actual;
// con eso, solo se añaden las paradas que realmente se ven en pantalla
// (normalmente decenas, no miles), sin tocar la lógica de zoom.
function actualizarVisibilidadParadas() {
  const zoomActual = mapa.getZoom();
  const zoomSuficiente = zoomActual >= ZOOM_MINIMO_PARADAS;
  const limitesVisibles = mapa.getBounds();

  marcadoresParadas.forEach((marcador) => {
    const estaEnElMapa = mapa.hasLayer(marcador);
    const dentroDeVista = limitesVisibles.contains(marcador.getLatLng());

    // Cada marcador necesita saber a qué parada pertenece para poder
    // consultar su "fuente". Lo guardamos en el siguiente paso, al
    // crear el marcador en dibujarParadas().
    // Se reutiliza la del buscador en vez de repetir la comparación aquí:
    // eran dos copias de la misma regla y al añadir el filtro de accesibles
    // habría quedado el mapa enseñando paradas que la lista ya no enseñaba.
    const pasaElFiltro =
      pasaElFiltroDeModo(marcador.parada) &&
      (!planificadorVisible || esPlanificable(marcador.parada));

    const debeVerse = zoomSuficiente && dentroDeVista && pasaElFiltro;

    if (debeVerse && !estaEnElMapa) {
      marcador.addTo(mapa);
    } else if (!debeVerse && estaEnElMapa) {
      mapa.removeLayer(marcador);
    }

    // La opacidad se decide aquí, y no al seleccionar la parada, porque
    // los marcadores entran y salen del mapa constantemente al moverlo:
    // uno que aparece en pantalla estando ya seleccionada otra parada
    // tiene que nacer atenuado, no a plena opacidad.
    if (debeVerse) {
      const esLaSeleccionada = marcador.parada === paradaSeleccionada;
      const debeAtenuarse = paradaSeleccionada !== null && !esLaSeleccionada;
      marcador.setOpacity(debeAtenuarse ? OPACIDAD_PARADA_ATENUADA : 1);
    }
  });

  // Las bicis siguen las mismas reglas de zoom, filtro y vista que las
  // paradas, así que se reevalúan en los mismos momentos.
  actualizarBicimad();
}

// Reevaluamos qué paradas mostrar tanto al hacer zoom (zoomend) como
// al arrastrar el mapa (moveend) — si no escucháramos moveend, al
// desplazarte sin cambiar de zoom las paradas nuevas que entran en
// pantalla no aparecerían hasta el siguiente zoom.
mapa.on("zoomend", actualizarVisibilidadParadas);
mapa.on("moveend", actualizarVisibilidadParadas);

// --- Referencias a los elementos del DOM que vamos a manipular ---
const inputBuscar = document.getElementById("input-buscar");
const listaResultados = document.getElementById("lista-resultados");
const vistaBusqueda = document.getElementById("vista-busqueda");
const vistaLlegadas = document.getElementById("vista-llegadas");
const vistaIncidencias = document.getElementById("vista-incidencias");
const vistaInformacion = document.getElementById("vista-informacion");
const vistaRutaMetro = document.getElementById("vista-ruta-metro");
const vistaAjustes = document.getElementById("vista-ajustes");
const botonIrDesde = document.getElementById("boton-ir-desde");
const botonCompartir = document.getElementById("boton-compartir");

// Las líneas dibujadas de la ruta de Metro que se está viendo. Se declara
// aquí arriba y no con el resto del planificador porque mostrarVista() las
// borra al salir de la vista, y se la llama al arrancar, mucho antes de que
// el intérprete llegue a esa sección.
let capasRutaMetro = [];

// Con el planificador delante el mapa solo enseña estaciones de Metro: con
// zoom, los cientos de marcadores de autobús tapaban la ruta dibujada.
let planificadorVisible = false;
const nombreParadaActual = document.getElementById("nombre-parada-actual");
const codigoParadaActual = document.getElementById("codigo-parada-actual");
const iconoParadaActual = document.getElementById("icono-parada-actual");
const chipsLineas = document.getElementById("chips-lineas");
const tituloSeccion = document.getElementById("titulo-seccion");
const listaLlegadas = document.getElementById("lista-llegadas");
const botonVolver = document.getElementById("boton-volver");
const botonFavoritoParada = document.getElementById("boton-favorito-parada");
const botonFavoritoLinea = document.getElementById("boton-favorito-linea");
const vistaLinea = document.getElementById("vista-linea");
const botonVolverLinea = document.getElementById("boton-volver-linea");
const distintivoLinea = document.getElementById("distintivo-linea");
const nombreLinea = document.getElementById("nombre-linea");
const fuenteLinea = document.getElementById("fuente-linea");
const sentidosLinea = document.getElementById("sentidos-linea");
const tituloRecorrido = document.getElementById("titulo-recorrido");
const listaRecorrido = document.getElementById("lista-recorrido");
const subtituloHeader = document.getElementById("subtitulo-header");
const avisoConexion = document.getElementById("aviso-conexion");
const botonesFiltro = document.querySelectorAll(".filtro-boton");
const botonAccesibles = document.getElementById("filtro-accesibles");
// Su doble dentro del planificador, para el móvil: solo reenvía la pulsación.
const botonAccesiblesRuta = document.getElementById("ruta-accesibles");
botonAccesiblesRuta.addEventListener("click", () => botonAccesibles.click());

const notaAccesibles = document.getElementById("nota-accesibles");
// Lo justo para leer tres líneas sin prisa.
const SEGUNDOS_NOTA_ACCESIBLES = 8;
let temporizadorNotaAccesibles = null;
notaAccesibles.addEventListener("click", () => {
  clearTimeout(temporizadorNotaAccesibles);
  notaAccesibles.hidden = true;
});

botonAccesibles.addEventListener("click", () => {
  soloAccesibles = !soloAccesibles;

  [botonAccesibles, botonAccesiblesRuta].forEach((boton) => {
    boton.classList.toggle("activo", soloAccesibles);
    boton.setAttribute("aria-pressed", String(soloAccesibles));
  });

  // La nota aparece al encender el filtro, que es cuando desaparecen los
  // autobuses y hace falta decir por qué. Pero solo un rato: es un globo
  // sobre el mapa, y quedarse fijo tapaba paradas (reportado el 2026-12-09).
  // Se quita antes si se toca.
  clearTimeout(temporizadorNotaAccesibles);
  notaAccesibles.hidden = !soloAccesibles;
  if (soloAccesibles) {
    temporizadorNotaAccesibles = setTimeout(() => (notaAccesibles.hidden = true), SEGUNDOS_NOTA_ACCESIBLES * 1000);
  }

  actualizarVisibilidadParadas();
  actualizarResultadosBusqueda();
});

// Un solo listener sirve para todos los chips: leemos data-filtro del botón
// pulsado en vez de tener una función distinta por botón.
botonesFiltro.forEach((boton) => {
  boton.addEventListener("click", () => {
    const red = boton.dataset.filtro;
    if (red === "todos") {
      redesActivas.clear();
    } else if (redesActivas.has(red)) {
      redesActivas.delete(red);
    } else {
      redesActivas.add(red);
    }
    // Marcarlas todas es lo mismo que «Todos», y así se enseña: si no, había
    // dos formas de decir lo mismo y «Todos» apagado parecía otra cosa.
    if (redesActivas.size === REDES_DE_LOS_CHIPS.length) {
      redesActivas.clear();
    }

    // aria-pressed además del resaltado: sin él, un lector de pantalla
    // anuncia todos igual y el estado activo, que aquí se comunica solo con
    // elevación y color, no llega de ninguna forma.
    botonesFiltro.forEach((b) => {
      const activo = b.dataset.filtro === "todos" ? redesActivas.size === 0 : redesActivas.has(b.dataset.filtro);
      b.classList.toggle("activo", activo);
      b.setAttribute("aria-pressed", String(activo));
    });

    actualizarVisibilidadParadas();

    // Los resultados del buscador también dependen del modo activo, así
    // que hay que rehacerlos: si estabas viendo líneas de EMT y cambias a
    // Metro, las de EMT deben desaparecer de la lista.
    actualizarResultadosBusqueda();
  });
});


// Los colores de línea se cargan una vez al arrancar. Si esta petición
// fallara, COLORES_LINEAS_METRO se queda vacío y los chips simplemente no
// se pintan: es información decorativa, no debe impedir que se vean los
// tiempos de llegada.
async function cargarColoresLineasMetro() {
  try {
    COLORES_LINEAS_METRO = await pedirJson(`${URL_BACKEND}/metro/lineas/colores`);
  } catch (error) {
    console.error("No se pudieron cargar los colores de las líneas:", error);
  }
}


// Las líneas también se cargan una vez al arrancar. Si la petición falla o
// el backend no tiene los GTFS pesados, la lista queda vacía y el buscador
// simplemente no ofrece líneas; buscar paradas sigue funcionando.
async function cargarLineas() {
  try {
    TODAS_LAS_LINEAS = await pedirJson(`${URL_BACKEND}/lineas`);
    LINEAS_POR_ID = new Map(TODAS_LAS_LINEAS.map((linea) => [linea.id, linea]));

    // Las líneas favoritas no se pueden pintar hasta que llega esta lista,
    // así que repintamos el buscador ahora que ya la tenemos.
    actualizarResultadosBusqueda();
  } catch (error) {
    console.error("No se pudieron cargar las líneas:", error);
  }
}
