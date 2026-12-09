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
const PAGINA_PRIVACIDAD = { en: "privacy.html", fr: "confidentialite.html", it: "privacy-it.html", pt: "privacy-pt.html", de: "privacy-de.html", "zh-Hans": "privacy-zh.html", pl: "privacy-pl.html", ja: "privacy-ja.html", nl: "privacy-nl.html", ko: "privacy-ko.html", ro: "privacy-ro.html", ar: "privacy-ar.html" };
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
// las 13.533 paradas en cada clic.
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

// Filtro de fuente activo: "todos", "EMT" (urbano) o "CRTM" (interurbano).
// Lo consulta actualizarVisibilidadParadas() para decidir qué paradas
// dibujar, junto con el zoom y el área visible.
let filtroActivo = "todos";

// Interruptor independiente del modo: se cruzan, no se sustituyen.
let soloAccesibles = false;

// Creamos el mapa centrado en Madrid. Zoom 14 muestra ya el detalle
// de la ciudad (barrios, calles principales) en vez de toda la
// Comunidad de Madrid, que se veía vacía con el estilo minimalista.
const mapa = L.map("mapa").setView([40.4168, -3.7038], 14);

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

L.tileLayer(
  `https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=${CLAVE_CARTO}`,
  {
    attribution: "&copy; OpenStreetMap contributors &copy; CARTO",
  }
).addTo(mapa);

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
// /paradas son las 13.533 de las tres redes: 254 KB comprimidos, y hasta que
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
    // sin tener que buscar en el array de 13.533 paradas cada vez.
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
// ZOOM_MINIMO_PARADAS, las ~13.533 paradas se recorrían igual, pero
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

// --- BICIMAD (capa del mapa y lista del panel) ---
//
// Marcadores con un globo que dice cuántas bicis y anclajes libres hay y,
// con el chip «BiciMAD», la lista de las estaciones más cercanas en el panel
// (2026-12-08: con el chip puesto el panel salía vacío y parecía roto). Sin
// favoritos ni ficha propia, a propósito (ver docs/bicimad.md): se añadirán
// si de verdad se usa.
//
// No hay temporizador. Se pide al mover el mapa, como mucho una vez por
// minuto y solo con la capa a la vista: quien no hace zoom a un barrio no
// gasta ni una petición en bicis.
const ICONO_BICIMAD = crearIconoTesela("tesela-bicimad.svg", 22, "parada-tesela");
const MS_VALIDEZ_BICIMAD = 60000;

// id -> marcador. Los marcadores se crean una sola vez y al refrescar solo se
// cambia su "estacion": si se rehicieran, el globo abierto se cerraría en
// cuanto el propio globo desplaza el mapa para caber y dispara un refresco.
const marcadoresBicimad = new Map();
let bicimadPedidoEn = 0;
let bicimadActualizado = null; // epoch del feed, en segundos
let bicimadFallo = false; // la última petición falló: la lista lo dice

function bicimadDebeVerse() {
  // Con «Todos» va junto a las paradas; con su chip (decisión de la autora,
  // 2026-12-07) va sola: ninguna parada pasa el filtro «BICIMAD».
  return (
    mapa.getZoom() >= ZOOM_MINIMO_PARADAS &&
    (filtroActivo === "todos" || filtroActivo === "BICIMAD") &&
    !planificadorVisible
  );
}

// La lista del panel solo existe con el chip puesto y el buscador delante.
function listaBicimadVisible() {
  return filtroActivo === "BICIMAD" && vistaVisibleAhora() === "busqueda";
}

// Como mucho una vez por minuto. La comparten la capa del mapa y la lista.
async function pedirBicimad() {
  if (Date.now() - bicimadPedidoEn > MS_VALIDEZ_BICIMAD) {
    // Se apunta ANTES de la espera: moveend llega a ráfagas y, si no, cada
    // evento del arrastre lanzaría su propia petición.
    bicimadPedidoEn = Date.now();
    try {
      const datos = await pedirJson(`${URL_BACKEND}/bicimad`);
      bicimadActualizado = datos.actualizado;
      bicimadFallo = false;
      datos.estaciones.forEach((estacion) => {
        let marcador = marcadoresBicimad.get(estacion.id);
        if (!marcador) {
          marcador = L.marker([estacion.lat, estacion.lon], { icon: ICONO_BICIMAD });
          // Función y no contenido fijo: Leaflet la llama al abrir el globo,
          // así que enseña el último dato y su antigüedad de ese momento.
          marcador.bindPopup(() => globoBicimad(marcador.estacion));
          marcadoresBicimad.set(estacion.id, marcador);
        }
        marcador.estacion = estacion;
      });
    } catch (error) {
      // Sin aviso de conexión: ese aviso habla de los tiempos de llegada, y
      // que falle BiciMAD no los hace viejos. Se conservan los marcadores
      // que hubiera y se reintenta en el siguiente minuto.
      console.warn("BiciMAD no responde:", error);
      bicimadFallo = true;
    }
    // También si falló: la lista deja de decir «Cargando».
    if (listaBicimadVisible()) actualizarResultadosBusqueda();
  }
}

async function actualizarBicimad() {
  if (bicimadDebeVerse()) await pedirBicimad();

  // Sin ubicación, la lista ordena por el centro del mapa: al moverlo cambia.
  if (!ubicacionUsuario && listaBicimadVisible()) actualizarResultadosBusqueda();

  // Después de la espera, con el mapa como esté AHORA: si se alejó el zoom
  // mientras llegaba la respuesta, no hay que pintar nada.
  const debeVerse = bicimadDebeVerse();
  const limites = mapa.getBounds();
  marcadoresBicimad.forEach((marcador) => {
    const ver = debeVerse && limites.contains(marcador.getLatLng());
    if (ver && !mapa.hasLayer(marcador)) {
      marcador.addTo(mapa);
    } else if (!ver && mapa.hasLayer(marcador)) {
      mapa.removeLayer(marcador);
    }
    if (ver) {
      marcador.setOpacity(paradaSeleccionada !== null ? OPACIDAD_PARADA_ATENUADA : 1);
    }
  });
}

// Lo que dice una estación, en líneas: lo usan el globo y la lista.
function disponibilidadBicimad(estacion) {
  if (!estacion.alquila && !estacion.devuelve) return [t("bicimad.fueraDeServicio")];
  if (estacion.bicis === null || estacion.anclajes === null) return [t("bicimad.desconocida")];
  // La virtual no tiene anclajes: su «0 bicis · 0 anclajes» parecía una base
  // vacía y llena a la vez. Y su recuento de bicis tampoco vale: el 9-12-2026
  // daba 0 disponibles con una bici aparcada en su zona.
  const lineas = estacion.virtual
    ? [t("bicimad.virtual")]
    : [t("bicimad.disponibles", { bicis: estacion.bicis, anclajes: estacion.anclajes })];
  if (!estacion.alquila) lineas.push(t("bicimad.noAlquila"));
  if (!estacion.devuelve) lineas.push(t("bicimad.noDevuelve"));
  // Llena no es «no puedes devolver»: BiciMAD deja aparcarla junto a la base,
  // dentro del perímetro de su GPS (bicimad.com, «bicimad en 8 tips», 7).
  else if (!estacion.virtual && estacion.anclajes === 0) lineas.push(t("bicimad.llena"));
  // El feed avanza cada pocos segundos, pero una estación puede llevar horas
  // sin dar dato propio y repetir sus últimos números (3 en servicio el
  // 9-12-2026, de 1,4 a 3,6 h).
  const horas = estacion.reportado ? Math.floor((Date.now() / 1000 - estacion.reportado) / 3600) : 0;
  if (horas >= 1) lineas.push(t("bicimad.sinDatoPropio", { n: horas }));
  return lineas;
}

// «Actualizado hace N min» del feed y, si la última petición falló, que no
// responde: sin eso la lista seguía enseñando números viejos como buenos.
function frescuraBicimad() {
  const partes = [];
  if (bicimadFallo) partes.push(t("bicimad.sinDatos"));
  if (bicimadActualizado) {
    const minutos = Math.floor((Date.now() / 1000 - bicimadActualizado) / 60);
    const hace = minutos < 1 ? t("llegadas.ahoraMismo") : t("llegadas.haceMinutos", { n: minutos });
    partes.push(t("llegadas.actualizado", { hace }));
  }
  return partes.join(" · ");
}

function globoBicimad(estacion) {
  const globo = document.createElement("div");
  const linea = (texto) => globo.append(document.createElement("br"), texto);

  globo.append(estacion.nombre);
  disponibilidadBicimad(estacion).forEach(linea);

  const frescura = frescuraBicimad();
  if (frescura) linea(frescura);

  return globo;
}

// Ocho y no las cinco de «Cerca de ti»: aquí no hay favoritos ni recientes
// detrás, y una estación vacía obliga a mirar la siguiente.
const MAXIMO_ESTACIONES_BICIMAD = 8;

// Las más cercanas a ti o, sin ubicación, al centro del mapa. Lo escrito en
// el buscador filtra por nombre.
function pintarEstacionesBicimad(texto) {
  const estaciones = [...marcadoresBicimad.values()].map((marcador) => marcador.estacion);
  if (estaciones.length === 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t(bicimadFallo ? "bicimad.sinDatos" : "bicimad.cargando")));
    pedirBicimad();
    return;
  }

  const centroMapa = mapa.getCenter();
  const desde = ubicacionUsuario ?? { lat: centroMapa.lat, lon: centroMapa.lng };
  const elegidas = estaciones
    .filter((estacion) => estacion.nombre.toLowerCase().includes(texto))
    .map((estacion) => ({ estacion, metros: distanciaEnMetros(desde, estacion) }))
    .sort((a, b) => a.metros - b.metros)
    .slice(0, MAXIMO_ESTACIONES_BICIMAD)
    .map((x) => x.estacion);

  if (elegidas.length === 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.sinResultados")));
    return;
  }

  const grupo = ubicacionUsuario ? t("grupo.cerca") : t("bicimad.cercaDelMapa");
  const frescura = frescuraBicimad();
  listaResultados.appendChild(encabezadoDeGrupo(frescura ? `${grupo} · ${frescura}` : grupo));
  elegidas.forEach((estacion) => listaResultados.appendChild(crearResultadoBicimad(estacion)));
}

function crearResultadoBicimad(estacion) {
  const item = document.createElement("li");
  const texto = document.createElement("span");
  texto.className = "texto";

  const nombre = document.createElement("span");
  nombre.className = "titulo";
  nombre.textContent = estacion.nombre;
  texto.appendChild(nombre);

  const disponibilidad = disponibilidadBicimad(estacion).join(" · ");
  const linea = document.createElement("span");
  linea.className = "disponibilidad-bicimad";
  linea.textContent = disponibilidad;
  texto.appendChild(linea);

  const distancia = crearEtiquetaDistancia(estacion);
  if (distancia) texto.appendChild(distancia);

  const partes = [estacion.nombre, disponibilidad];
  const metros = distanciaAndando(estacion);
  if (metros !== null) partes.push(t("ficha.distanciaAria", { distancia: describirDistancia(metros) }));

  const boton = crearBotonDeResultado(
    () => verEstacionBicimad(estacion),
    t("bicimad.estacionAria", { partes: partes.join(", ") })
  );
  const icono = document.createElement("img");
  icono.className = "resultado-icono";
  icono.src = "assets/tesela-bicimad.svg";
  icono.alt = "";
  boton.append(icono, texto);
  item.appendChild(boton);
  return item;
}

// La lleva al mapa con su globo abierto. En móvil la hoja baja para que se
// vea el mapa.
function verEstacionBicimad(estacion) {
  if (consultaMovil.matches) fijarEstadoHoja("recogida");
  mapa.setView([estacion.lat, estacion.lon], Math.max(mapa.getZoom(), 17));
  const marcador = marcadoresBicimad.get(estacion.id);
  if (!mapa.hasLayer(marcador)) marcador.addTo(mapa);
  marcador.openPopup();
}

dibujarParadas();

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

cargarColoresLineasMetro();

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

cargarLineas();

// --- Referencias a los elementos del DOM que vamos a manipular ---
const inputBuscar = document.getElementById("input-buscar");
const listaResultados = document.getElementById("lista-resultados");
const vistaBusqueda = document.getElementById("vista-busqueda");
const vistaLlegadas = document.getElementById("vista-llegadas");
const vistaIncidencias = document.getElementById("vista-incidencias");
const vistaInformacion = document.getElementById("vista-informacion");
const vistaRutaMetro = document.getElementById("vista-ruta-metro");
const botonIrDesde = document.getElementById("boton-ir-desde");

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

const notaAccesibles = document.getElementById("nota-accesibles");

botonAccesibles.addEventListener("click", () => {
  soloAccesibles = !soloAccesibles;

  botonAccesibles.classList.toggle("activo", soloAccesibles);
  botonAccesibles.setAttribute("aria-pressed", String(soloAccesibles));

  // La nota solo aparece con el filtro puesto, que es cuando desaparecen los
  // autobuses y hace falta decir por qué.
  notaAccesibles.hidden = !soloAccesibles;

  actualizarVisibilidadParadas();
  actualizarResultadosBusqueda();
});

// Un solo listener sirve para los tres botones: leemos data-filtro
// del botón pulsado en vez de tener una función distinta por botón.
botonesFiltro.forEach((boton) => {
  boton.addEventListener("click", () => {
    filtroActivo = boton.dataset.filtro;

    // Solo un botón puede estar "activo" (resaltado) a la vez.
    //
    // aria-pressed además del resaltado: sin él, un lector de pantalla
    // anuncia los cuatro igual y el estado activo, que aquí se comunica solo
    // con elevación y color, no llega de ninguna forma.
    botonesFiltro.forEach((b) => {
      b.classList.remove("activo");
      b.setAttribute("aria-pressed", "false");
    });
    boton.classList.add("activo");
    boton.setAttribute("aria-pressed", "true");

    actualizarVisibilidadParadas();

    // Los resultados del buscador también dependen del modo activo, así
    // que hay que rehacerlos: si estabas viendo líneas de EMT y cambias a
    // Metro, las de EMT deben desaparecer de la lista.
    actualizarResultadosBusqueda();
  });
});

// --- FAVORITOS ---
//
// Se guardan en localStorage, no en el backend: no hay usuarios ni base de
// datos, así que son los favoritos de ESTE navegador y no viajan a otro
// dispositivo. Cuando exista la persistencia en PostgreSQL del roadmap,
// este módulo es lo único que habría que cambiar: el resto de la interfaz
// solo llama a esFavorito() y alternarFavorito().
//
// Guardamos únicamente ids ("EMT-027", "est_4_323"), nunca el objeto
// entero: nombres y coordenadas cambian con cada volcado GTFS, mientras
// que el id es lo único estable entre volcados.
const CLAVE_FAVORITOS = "moom:favoritos";

// Las últimas paradas consultadas. Se guardan SOLO los ids, por el mismo
// motivo que los favoritos: nombres y coordenadas cambian con cada volcado
// GTFS.
//
// Existe porque quien usa esto a diario se mueve entre unas pocas paradas
// —la de casa, la del trabajo, la del cambio— y tenía que buscarlas otra vez
// en cada visita.
const CLAVE_RECIENTES = "moom:recientes";

// Tres. Es el número de paradas entre las que se mueve alguien con una rutina
// (ida, vuelta y el trasbordo); con más, la lista deja de ser un atajo y pasa
// a ser otra cosa que hay que leer.
// Tres: cuántas se enseñan, y también cuántas se guardan POR RED. Es entre
// las que se mueve alguien con una rutina; con más deja de ser un atajo.
const MAXIMO_RECIENTES = 3;

// La clave anterior guardaba una sola parada. Se borra al escribir la nueva
// para no dejar basura en el navegador de quien ya la tuviera.
const CLAVE_ANTIGUA_ULTIMA_PARADA = "moom:ultima-parada";

function idsRecientes() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_RECIENTES));
    return Array.isArray(guardado) ? guardado : [];
  } catch (error) {
    // JSON corrupto, o localStorage no disponible (navegación privada).
    return [];
  }
}

function recordarParadaReciente(id) {
  try {
    // La recién mirada va primero, y si ya estaba en la lista se mueve arriba
    // en vez de duplicarse.
    const enOrden = [id, ...idsRecientes().filter((otro) => otro !== id)];

    // Se recortan TRES POR RED, no tres en total, y ese es el arreglo.
    //
    // Guardando solo tres en total, quien mirase tres autobuses seguidos se
    // quedaba sin recientes de Metro aunque hubiera consultado una estación
    // un rato antes: al filtrar por Metro no salía nada. Reportado en uso.
    //
    // La lista sigue siendo UNA y ordenada por lo más reciente, así que
    // "Todos" enseña las tres últimas de verdad, sean de donde sean. El tope
    // por red solo decide qué se tira cuando sobra.
    const cuantas = {};
    const ids = enOrden.filter((otro) => {
      const parada = PARADAS_POR_ID.get(otro);
      // Un id que ya no existe se conserva: puede volver con el próximo
      // volcado, y al pintar ya se omite.
      const red = parada ? parada.fuente : "desconocida";
      cuantas[red] = (cuantas[red] ?? 0) + 1;
      return cuantas[red] <= MAXIMO_RECIENTES;
    });

    localStorage.setItem(CLAVE_RECIENTES, JSON.stringify(ids));
    localStorage.removeItem(CLAVE_ANTIGUA_ULTIMA_PARADA);
  } catch (error) {
    // Almacenamiento lleno o bloqueado. No es motivo para romper nada:
    // simplemente no habrá atajo la próxima vez.
    console.error("No se pudieron recordar las paradas recientes:", error);
  }
}

// Los ids que ya no existen se omiten, igual que en los favoritos: un volcado
// GTFS nuevo puede renumerar una parada.
function paradasRecientes() {
  return idsRecientes()
    .map((id) => PARADAS_POR_ID.get(id))
    .filter(Boolean);
}

// Conjuntos separados porque los ids de línea y de parada son de espacios
// distintos y se pintan de forma distinta.
//
// "lineasEnParada" son las líneas marcadas DENTRO de una parada, como
// "72|27": en esa parada, sus llegadas suben arriba. Va el número que pinta
// el distintivo y no nuestro id de línea porque es lo único que traen igual
// las cuatro redes (Metro y Cercanías no tienen id de línea en la llegada).
// Sin sentido, a propósito: decisión de Abril, la línea entera.
let FAVORITOS = { paradas: new Set(), lineas: new Set(), lineasEnParada: new Set() };

function cargarFavoritos() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_FAVORITOS)) ?? {};
    FAVORITOS = {
      paradas: new Set(guardado.paradas ?? []),
      lineas: new Set(guardado.lineas ?? []),
      lineasEnParada: new Set(guardado.lineasEnParada ?? []),
    };
  } catch (error) {
    // JSON corrupto, o localStorage no disponible (navegación privada de
    // Safari, cookies bloqueadas). Los favoritos se quedan solo en memoria
    // durante esta sesión, que es mejor que impedir que arranque el resto.
    console.error("No se pudieron leer los favoritos guardados:", error);
  }
}

function guardarFavoritos() {
  try {
    localStorage.setItem(
      CLAVE_FAVORITOS,
      JSON.stringify({
        paradas: [...FAVORITOS.paradas],
        lineas: [...FAVORITOS.lineas],
        lineasEnParada: [...FAVORITOS.lineasEnParada],
      })
    );
  } catch (error) {
    console.error("No se pudieron guardar los favoritos:", error);
  }
}

cargarFavoritos();

// "tipo" es "paradas", "lineas" o "lineasEnParada", la clave de FAVORITOS.
function esFavorito(tipo, id) {
  return FAVORITOS[tipo].has(id);
}

function alternarFavorito(tipo, id) {
  const guardados = FAVORITOS[tipo];

  if (guardados.has(id)) {
    guardados.delete(id);
  } else {
    guardados.add(id);
  }

  guardarFavoritos();
  pintarBotonIncidencias(); // un favorito nuevo puede hacer que un aviso te afecte
  return guardados.has(id);
}

// La estrella va en SVG y no como carácter (★/☆) para que herede el color
// del CSS y pueda pasar de contorno a relleno con una clase, sin cambiar el
// texto del botón.
// Los colores de línea se interpolan dentro de un atributo style de una
// plantilla que acaba en innerHTML. Un valor con una comilla dentro cerraría
// el atributo y permitiría añadir otros — por ejemplo un onerror — así que
// se comprueba que sea exactamente lo que dice ser: seis dígitos
// hexadecimales, que es como el GTFS escribe los colores (sin la almohadilla).
//
// Hoy esos valores salen del GTFS y de la API del CRTM, o sea que no los
// controla nadie de fuera; esto es para que siga siendo verdad si mañana
// cambia la procedencia. Ante cualquier cosa rara devuelve null, y quien
// llama ya sabe caer al color por defecto.
// Texto que viene de fuera (las APIs de EMT y CRTM, o el volcado GTFS) y que
// se mete en una plantilla que acaba en innerHTML. Sin escapar, un «<» en un
// destino o en un nombre de parada se interpretaría como marcado: hoy no
// pasa, pero no depende de nosotros que no pase. Lo que se pueda construir
// con textContent, mejor así; esto es para las plantillas que ya existen.
function escaparHTML(texto) {
  return String(texto ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function colorSeguro(valor) {
  return /^[0-9A-Fa-f]{6}$/.test(valor ?? "") ? valor : null;
}

const ESTRELLA_SVG = `
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M12 3.6l2.6 5.28 5.83.85-4.22 4.11.997 5.8L12 16.9l-5.21 2.74.996-5.8-4.22-4.11 5.83-.85z" />
  </svg>
`;

function pintarEstadoFavorito(boton, guardado) {
  const etiqueta = guardado ? t("favoritos.quitar") : t("favoritos.guardar");

  boton.classList.toggle("activo", guardado);
  boton.setAttribute("aria-pressed", guardado ? "true" : "false");
  // El botón no tiene texto, solo el dibujo de la estrella, así que sin
  // aria-label un lector de pantalla lo anunciaría como "botón" a secas.
  boton.setAttribute("aria-label", etiqueta);
  boton.title = etiqueta;
}

// Deja un botón listo para alternar el favorito de un elemento concreto.
//
// Se asigna "onclick" en vez de addEventListener a propósito: los dos
// botones de cabecera son los MISMOS elementos para todas las paradas y
// líneas, así que se preparan de nuevo en cada selección. Con
// addEventListener se irían acumulando manejadores de las paradas
// anteriores y un solo clic guardaría varias a la vez.
function prepararBotonFavorito(boton, tipo, id) {
  boton.innerHTML = ESTRELLA_SVG;
  pintarEstadoFavorito(boton, esFavorito(tipo, id));

  boton.onclick = (evento) => {
    // En una fila del buscador, el clic en la estrella no debe abrir además
    // la parada o la línea.
    evento.stopPropagation();

    pintarEstadoFavorito(boton, alternarFavorito(tipo, id));

    // Repinta siempre, sin preguntar qué vista se ve. Antes lo condicionaba a
    // vistaBusqueda.style.display, o sea al estilo EN LÍNEA, que es el mismo
    // patrón que ya ha fallado tres veces en este archivo; y además marcar la
    // estrella desde la ficha de una parada dejaba la lista sin actualizar.
    // Pintar una lista de veinte filas que está oculta no cuesta nada.
    actualizarResultadosBusqueda();
  };

  return boton;
}

function crearBotonFavorito(tipo, id) {
  const boton = document.createElement("button");
  boton.className = "boton-favorito";
  return prepararBotonFavorito(boton, tipo, id);
}

// --- Lógica del buscador ---
//
// Un único cuadro busca a la vez líneas y paradas, y ambos respetan el
// filtro de modo activo. Las líneas van primero porque son muchas menos y
// la búsqueda por número suele ser más precisa: quien escribe "27" casi
// siempre quiere la línea 27, no las paradas cuyo código lleva un 27.

const MAXIMO_LINEAS = 8;
const MAXIMO_PARADAS = 12;

function pasaElFiltroDeModo(elemento) {
  if (filtroActivo !== "todos" && elemento.fuente !== filtroActivo) {
    return false;
  }

  // La accesibilidad se COMPONE con el modo en vez de sustituirlo. Cuando era
  // un quinto botón excluyente, activarlo hacía desaparecer EMT y CRTM
  // enteros, y quien buscaba una parada de bus accesible leía "no hay
  // ninguna" en lugar de "ese dato no existe fuera del Metro".
  //
  // Las líneas no llevan el campo, así que con el interruptor puesto salen
  // solo paradas. Es lo correcto: una línea accesible no significa nada.
  if (soloAccesibles) {
    return esAccesible(elemento);
  }

  return true;
}

function buscarLineas(texto) {
  const coincidencias = TODAS_LAS_LINEAS.filter(
    (linea) =>
      pasaElFiltroDeModo(linea) &&
      (linea.numero.toLowerCase().startsWith(texto) ||
        linea.nombre.toLowerCase().includes(texto))
  );

  // El número exacto primero: buscando "27" interesa más la línea 27 que
  // la 270, aunque las dos empiecen igual.
  coincidencias.sort((a, b) => {
    const exactaA = a.numero.toLowerCase() === texto ? 0 : 1;
    const exactaB = b.numero.toLowerCase() === texto ? 0 : 1;
    return exactaA - exactaB || a.numero.localeCompare(b.numero, "es", { numeric: true });
  });

  return coincidencias.slice(0, MAXIMO_LINEAS);
}

function buscarParadas(texto) {
  const coincidencias = TODAS_LAS_PARADAS.filter(
    (parada) =>
      pasaElFiltroDeModo(parada) &&
      (parada.nombre.toLowerCase().includes(texto) || parada.id.includes(texto))
  );

  // Sabiendo dónde está el usuario, entre las paradas que coinciden va
  // primero la que tiene más cerca. Buscar "sol" desde Chamberí y desde
  // Vallecas debería dar un primer resultado distinto.
  //
  // Se ordena ANTES de recortar a MAXIMO_PARADAS: al revés se quedaría con
  // las doce primeras del archivo y las ordenaría entre ellas, que es
  // justamente no ordenar nada.
  if (ubicacionUsuario) {
    coincidencias.sort(
      (a, b) => distanciaEnMetros(ubicacionUsuario, a) - distanciaEnMetros(ubicacionUsuario, b)
    );
  }

  return coincidencias.slice(0, MAXIMO_PARADAS);
}

// Las paradas más cercanas, sin buscar nada. Es lo que enseña el panel
// cuando ya sabemos dónde estás: de pie en la calle, lo que quieres es
// "qué tengo alrededor", no escribir un nombre.
//
// Cinco y no MAXIMO_PARADAS (12): con doce la lista empujaba a los recientes
// muy abajo, y para elegir acera o sentido sobran. Decidido por la autora.
const MAXIMO_CERCANAS = 5;

function paradasCercanas() {
  return TODAS_LAS_PARADAS.filter(pasaElFiltroDeModo)
    .map((parada) => ({ parada, metros: distanciaEnMetros(ubicacionUsuario, parada) }))
    .sort((a, b) => a.metros - b.metros)
    .slice(0, MAXIMO_CERCANAS)
    .map((x) => x.parada);
}

function encabezadoDeGrupo(texto) {
  const item = document.createElement("li");
  item.className = "grupo-resultados";
  item.textContent = texto;
  return item;
}

// Lo pulsable de un resultado es un <button> de verdad, no el <li> con un
// listener encima.
//
// No es purismo: un <li> con addEventListener("click") es INALCANZABLE con
// teclado. No recibe foco, no responde a Enter y un lector de pantalla no lo
// anuncia como algo que se pueda activar. Es decir, la función central de la
// aplicación —elegir una parada— era imposible sin ratón.
//
// El botón es hermano de la estrella de favorito, no su padre: un botón
// dentro de otro botón es HTML inválido y los navegadores lo deshacen.
function crearBotonDeResultado(alPulsar, etiqueta) {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "resultado-principal";

  // El texto visible ya dice el nombre, pero no siempre dice QUÉ va a pasar
  // al pulsarlo. Esto lo hace explícito para quien no ve la pantalla.
  if (etiqueta) {
    boton.setAttribute("aria-label", etiqueta);
  }

  boton.addEventListener("click", alPulsar);
  return boton;
}

// Nombre legible de cada red, para distinguir en los resultados una línea
// de otra con el mismo número: la 1 existe en EMT y en Metro a la vez.
const NOMBRE_DE_FUENTE = {
  EMT: t("red.EMT"),
  CRTM: t("red.CRTM"),
  METRO: t("red.METRO"),
  METRO_LIGERO: t("red.METRO_LIGERO"),
  CERCANIAS: t("red.CERCANIAS"),
};

// El código de marquesina solo existe en autobús. En Metro y en Cercanías el
// id es interno ("323", "18000") y no está escrito en ningún sitio.
function llevaCodigo(parada) {
  return parada.fuente === "EMT" || parada.fuente === "CRTM";
}

function crearResultadoDeLinea(linea) {
  const item = document.createElement("li");
  item.className = "resultado-linea";

  const fondo = colorSeguro(linea.color);
  const estilo = fondo
    ? ` style="background-color:#${fondo}; color:#${
        colorSeguro(linea.colorTexto) ?? "FFFFFF"
      }"`
    : "";

  const fuente = NOMBRE_DE_FUENTE[redDe(linea)] ?? linea.fuente;

  const boton = crearBotonDeResultado(
    () => seleccionarLinea(linea),
    t("ficha.linea", { numero: linea.numero, nombre: linea.nombre, red: fuente })
  );
  boton.innerHTML = `
    <span class="tarjeta-linea"${estilo}>${escaparHTML(linea.numero)}</span>
    <span class="texto">
      <span class="titulo">${escaparHTML(linea.nombre)}</span>
      <span class="subtitulo">${fuente}</span>
    </span>
  `;
  item.appendChild(boton);

  // La estrella va en cada resultado, no solo en la lista de favoritos: así
  // se puede guardar una línea nada más encontrarla, sin tener que abrirla.
  item.appendChild(crearBotonFavorito("lineas", linea.id));

  return item;
}

// El código que se enseña de una parada: el que está escrito en la
// marquesina, no el id interno del GTFS.
//
// Las paradas de la EMT ya vienen con su número pelado ("72"), pero las
// del CRTM llevan el prefijo del volcado ("par_8_09568") y las estaciones
// de Metro otro parecido ("est_4_323"). Ese prefijo indica el modo de
// transporte y le sirve al backend para saber a qué API preguntar, pero
// para quien mira la pantalla es ruido: en la parada pone 09568.
function codigoDeParada(parada) {
  return parada.id.replace(/^[a-z]+_\d+_/, "");
}

// --- DISTANCIA ANDANDO ---
//
// Dónde está el usuario, si nos lo ha dejado saber. Se rellena al pulsar el
// botón de ubicación y no al cargar: pedir el permiso de geolocalización
// nada más abrir es intrusivo, y además los navegadores lo bloquean si no
// viene de un gesto de la persona.
let ubicacionUsuario = null;

// Velocidad a pie, en metros por hora. 4,5 km/h y no los 5 de un paseo en
// llano: por ciudad se anda más lento de lo que dice el cálculo, entre
// semáforos, esperas para cruzar y aceras llenas.
const VELOCIDAD_ANDANDO = 4500;

// Lo que se camina de más respecto a la línea recta, por rodear manzanas.
//
// El número es un juicio, no una medida, y conviene decirlo: no encontré
// forma de sacar rutas a pie reales para calibrarlo (el servidor público de
// OSRM solo trae perfil de coche, y devolvía 2.189 m para un paseo de 900 m
// porque respeta los sentidos únicos). Lo que sí comprobé es que Sol ->
// Cibeles son 895 m en línea recta y el paseo por Alcalá es prácticamente
// eso, o sea que por una avenida recta el rodeo es casi cero.
//
// Pero ese es el mejor caso. En trayectos cortos —los que importan aquí, ir
// a la parada de al lado— el rodeo pesa mucho más: 100 m en recta pueden ser
// 200 andando si hay que dar la vuelta a la manzana.
//
// Se queda en 1,25 y errando por arriba a propósito: decir 7 minutos cuando
// son 5 hace esperar un poco; decir 5 cuando son 7 hace perder el autobús.
const RODEO_CALLEJERO = 1.25;

function distanciaEnMetros(desde, hasta) {
  // Fórmula del semiverseno. Sobre distancias de barrio una aproximación
  // plana valdría igual, pero esto no es más caro y no obliga a razonar
  // sobre a partir de qué distancia deja de servir.
  const RADIO_TIERRA = 6371000;
  const aRadianes = (grados) => (grados * Math.PI) / 180;

  const dLat = aRadianes(hasta.lat - desde.lat);
  const dLon = aRadianes(hasta.lon - desde.lon);

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(aRadianes(desde.lat)) *
      Math.cos(aRadianes(hasta.lat)) *
      Math.sin(dLon / 2) ** 2;

  return RADIO_TIERRA * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

// Distancia a pie estimada hasta una parada, o null si no sabemos dónde
// está el usuario. Devolver null y no 0 importa: quien llama tiene que
// poder distinguir "no lo sé" de "lo tienes encima".
function distanciaAndando(parada) {
  if (!ubicacionUsuario) {
    return null;
  }

  return distanciaEnMetros(ubicacionUsuario, parada) * RODEO_CALLEJERO;
}

function describirDistancia(metros) {
  const minutos = Math.round(metros / VELOCIDAD_ANDANDO * 60);

  // Por debajo de un minuto el número sobra y encima suena raro ("0 min").
  const tiempo = minutos < 1 ? t("distancia.alLado") : duracionLegible(minutos);

  return `${distanciaLegible(metros)} · ${tiempo}`;
}

function distanciaLegible(metros) {
  return metros < 1000
    ? `${Math.round(metros / 10) * 10} m` // redondeado a 10m: es una estimación, no un GPS
    : `${(metros / 1000).toFixed(1)} km`;
}

function crearEtiquetaDistancia(parada) {
  const metros = distanciaAndando(parada);

  if (metros === null) {
    return null;
  }

  const etiqueta = document.createElement("span");
  etiqueta.className = "distancia-andando";
  etiqueta.textContent = describirDistancia(metros);
  etiqueta.title = t("distancia.titulo");
  return etiqueta;
}

function crearResultadoDeParada(parada, { conTiempo = false } = {}) {
  const item = document.createElement("li");

  // El nombre va dentro de un span y no suelto como texto para que pueda
  // truncar con puntos suspensivos cuando no cabe junto a la estrella.
  const texto = document.createElement("span");
  texto.className = "texto";

  const nombre = document.createElement("span");
  nombre.className = "titulo";
  // Solo el nombre: el código va en la fila de debajo. Detrás del nombre lo
  // cortaba («Cibeles - Casa De América (pa…»), y en Metro ni siquiera es un
  // código de marquesina sino un id interno («323»).
  nombre.textContent = parada.nombre;
  texto.appendChild(nombre);

  // La distancia va debajo del nombre, en la línea del subtítulo, y solo
  // aparece si hemos podido calcularla.
  const distancia = crearEtiquetaDistancia(parada);
  if (distancia) {
    texto.appendChild(distancia);
  }

  // Las líneas que paran, para saber si te sirve antes de abrirla.
  const lineas = lineasDeLaParada(parada.id);
  // El código solo en autobús, que es donde está escrito en la marquesina y
  // sirve para buscarla.
  const codigo = llevaCodigo(parada) ? t("ficha.codigo", { codigo: codigoDeParada(parada) }) : null;
  const chips = crearChipsDeParada(lineas, codigo);
  if (chips) {
    texto.appendChild(chips);
  }

  const fuente = NOMBRE_DE_FUENTE[redDe(parada)] ?? parada.fuente;

  // El nombre accesible se compone A MANO con todo lo que lleva la ficha, y
  // esa es la parte importante: un aria-label explícito SUSTITUYE al
  // contenido, no lo acompaña. Como el botón lleva dentro el icono, el
  // nombre, la distancia andando y el distintivo de accesibilidad con su
  // .solo-lector, poner solo el nombre en la etiqueta silenciaba los otros
  // tres. La píldora de silla de ruedas —hecha justo para quien depende de
  // ella— era inaudible con lector de pantalla.
  const partes = [parada.nombre, fuente];
  if (llevaCodigo(parada)) partes.push(t("ficha.codigoAria", { codigo: codigoDeParada(parada) }));
  if (lineas.length > 0) {
    partes.push(t("ficha.lineasAria", { lineas: lineas.map((linea) => linea.numero).join(", ") }));
  }

  const grado = GRADOS_DE_ACCESIBILIDAD[parada.accesibilidad];
  if (grado && esAccesible(parada)) {
    partes.push(grado.texto.toLowerCase());
  }

  const metros = distanciaAndando(parada);
  if (metros !== null) {
    partes.push(t("ficha.distanciaAria", { distancia: describirDistancia(metros) }));
  }

  const boton = crearBotonDeResultado(
    () => seleccionarParada(parada),
    t("ficha.parada", { partes: partes.join(", ") })
  );

  // El icono de la red, en el mismo hueco de 34px donde las líneas llevan su
  // número. Sin él, con el filtro en "Todos" —que es el que sale al abrir, y
  // donde viven favoritos, recientes y "Cerca de ti"— no había forma de saber
  // si "Atocha" era una parada de bus o una estación de Metro.
  //
  // Icono y no texto: son los mismos tres del mapa, de la cabecera del panel
  // y de los filtros, así que ya están aprendidos, y la línea de debajo la
  // ocupa la distancia andando.
  const icono = document.createElement("img");
  icono.className = "resultado-icono";
  icono.src = `assets/${ICONO_CABECERA_POR_FUENTE[redDe(parada)] ?? ICONO_CABECERA_POR_FUENTE.EMT}`;
  icono.alt = "";
  boton.appendChild(icono);

  boton.appendChild(texto);

  // A la derecha del nombre, no debajo: el dato sirve para ELEGIR estación, y
  // antes solo se veía al abrir el panel, o sea después de haber elegido.
  const accesibilidad = crearDistintivoAccesibilidadCompacto(parada);
  if (accesibilidad) {
    boton.appendChild(accesibilidad);
  }

  if (conTiempo) {
    const hueco = document.createElement("span");
    hueco.className = "tiempo-favorito";
    hueco.dataset.parada = parada.id;
    boton.appendChild(hueco);
    rellenarTiempoFavorito(hueco);
  }

  item.appendChild(boton);

  // Las estaciones de Metro llevan «Cómo llegar»: abre el planificador con
  // ella de DESTINO, que es la pregunta normal («quiero ir a Sol»). Hermano
  // de la estrella y no hijo del botón principal: un botón dentro de otro es
  // HTML inválido.
  if (esPlanificable(parada)) {
    const ruta = document.createElement("button");
    ruta.type = "button";
    ruta.className = "boton-ruta";
    ruta.title = t("ficha.comoLlegar", { nombre: parada.nombre });
    ruta.setAttribute("aria-label", ruta.title);
    ruta.innerHTML = SVG_RUTA;
    ruta.addEventListener("click", () => irEnMetroA(parada));
    item.appendChild(ruta);
  }

  item.appendChild(crearBotonFavorito("paradas", parada.id));

  return item;
}

// Con el buscador vacío, el panel enseña lo que hay guardado en vez de
// quedarse en blanco. Respeta el filtro de modo activo, igual que los
// resultados de búsqueda: si estás en "Metro", no aparecen tus paradas de
// bus favoritas.
//
// Los ids guardados que ya no existen (un volcado GTFS que renumera una
// parada, o las líneas cuando el backend no tiene los GTFS pesados) se
// omiten al pintar, pero NO se borran de localStorage: pueden volver a
// existir con el siguiente volcado.
function pintarFavoritos() {
  const lineas = [...FAVORITOS.lineas]
    .map((id) => LINEAS_POR_ID.get(id))
    .filter((linea) => linea && pasaElFiltroDeModo(linea));

  const paradas = [...FAVORITOS.paradas]
    .map((id) => PARADAS_POR_ID.get(id))
    .filter((parada) => parada && pasaElFiltroDeModo(parada));

  // Sin favoritos no se pinta nada aquí: la pista que explica la estrella
  // la pone actualizarResultadosBusqueda al FINAL, para no empujar hacia
  // abajo lo cercano y lo reciente, que sí son datos.
  if (lineas.length === 0 && paradas.length === 0) {
    return [];
  }

  listaResultados.appendChild(encabezadoDeGrupo(t("grupo.favoritos")));
  lineas.forEach((l) => listaResultados.appendChild(crearResultadoDeLinea(l)));
  paradas.forEach((p, i) =>
    listaResultados.appendChild(
      crearResultadoDeParada(p, { conTiempo: i < MAXIMO_FAVORITOS_CON_TIEMPO })
    )
  );
  return paradas;
}

// --- TIEMPOS EN LOS FAVORITOS ---
//
// Quien guarda una parada la consulta casi siempre para lo mismo: cuánto
// falta para el próximo. Con esto lo ve sin abrirla.
//
// Solo las tres primeras, y como mucho una petición por parada cada 30 s:
// la EMT tiene cuota diaria, y el backend ya cachea 30 s por parada, así que
// pedir más a menudo no traería nada nuevo.
const MAXIMO_FAVORITOS_CON_TIEMPO = 3;
const VALIDEZ_TIEMPO_FAVORITO = 30000;
const TIEMPOS_DE_FAVORITOS = new Map(); // id -> { pedido, promesa }

// La llegada más próxima de una parada de cualquier red, o null si no viene
// ninguna. Cada red responde con su formato (ver actualizarAutobuses y
// actualizarTiemposMetro); aquí se reducen las tres a lo mismo.
async function proximaLlegadaDe(parada) {
  if (parada.fuente === "CERCANIAS") {
    const datos = await pedirJson(`${URL_BACKEND}/cercanias/estacion/${parada.id}`);
    // Los que no vienen (cancelados, sin parada aquí) no son «el próximo».
    const tren = (datos.trenes ?? []).find((t) => t.estado === "en_vivo" || t.estado === "programado");
    return tren
      ? {
          segundos: Math.max(0, (tren.estimada ?? tren.programada) - Date.now() / 1000),
          linea: tren.numero,
          destino: tren.destino,
        }
      : null;
  }

  const url =
    parada.fuente === "METRO"
      ? `${URL_BACKEND}/metro/parada/${parada.id}`
      : `${URL_BACKEND}/parada/${parada.id}`;
  const datos = await pedirJson(url);

  const candidatas = datos.llegadas
    ? datos.llegadas.map((grupo) => ({
        segundos: Math.min(...grupo.tiempos.map(minutosHastaLlegada)),
        linea: grupo.linea,
        destino: grupo.destino,
      }))
    : (datos?.data?.[0]?.Arrive ?? []).map((bus) => ({
        segundos: bus.estimateArrive,
        linea: bus.line,
        destino: bus.destination,
      }));

  return candidatas.reduce(
    (mejor, llegada) => (!mejor || llegada.segundos < mejor.segundos ? llegada : mejor),
    null
  );
}

async function rellenarTiempoFavorito(hueco) {
  const id = hueco.dataset.parada;
  let entrada = TIEMPOS_DE_FAVORITOS.get(id);

  if (!entrada || Date.now() - entrada.pedido > VALIDEZ_TIEMPO_FAVORITO) {
    const parada = PARADAS_POR_ID.get(id);
    entrada = { pedido: Date.now(), promesa: proximaLlegadaDe(parada) };
    TIEMPOS_DE_FAVORITOS.set(id, entrada);
  }

  let llegada;
  try {
    llegada = await entrada.promesa;
  } catch {
    // Sin tiempo no pasa nada: la ficha sigue sirviendo para abrir la
    // parada, y ahí sí se avisa del fallo de conexión.
    TIEMPOS_DE_FAVORITOS.delete(id);
    return;
  }

  // Se pudo repintar la lista mientras se esperaba.
  if (!hueco.isConnected) {
    return;
  }

  hueco.innerHTML = "";
  if (!llegada) {
    hueco.textContent = t("favoritos.sinLlegadas");
    return;
  }

  const { valor, unidad } = formatearEspera(llegada.segundos);
  const tiempo = document.createElement("b");
  tiempo.textContent = unidad ? `${valor} ${unidad}` : valor;
  // «Llegando» son letras: más pequeñas y en ámbar, igual que en llegadas.
  tiempo.classList.toggle("es-texto", !unidad);
  const detalle = document.createElement("small");
  detalle.textContent = `${llegada.linea} · ${llegada.destino}`;
  hueco.append(tiempo, detalle);
}

function actualizarResultadosBusqueda() {
  const texto = inputBuscar.value.toLowerCase().trim();
  listaResultados.innerHTML = "";

  // Con el chip de BiciMAD ninguna parada ni línea pasa el filtro: lo que se
  // enseña son estaciones de bicis.
  if (filtroActivo === "BICIMAD") {
    pintarEstacionesBicimad(texto);
    return;
  }

  if (texto === "") {
    // Primero los favoritos, después lo cercano y al final lo reciente.
    //
    // Hasta el 2026-12-04 lo cercano iba primero («la parada de al lado es
    // más útil que una favorita a tres barrios») y los favoritos al final.
    // Cambió porque los favoritos enseñan ya el próximo tiempo: son la
    // respuesta directa a lo que se viene a mirar, sin abrir nada. Decidido
    // por la autora.
    const favoritas = pintarFavoritos();
    let yaListadas = [...favoritas];

    if (ubicacionUsuario) {
      // Sin repetir las que ya han salido como favoritas.
      const cercanas = paradasCercanas().filter((p) => !yaListadas.includes(p));

      if (cercanas.length > 0) {
        listaResultados.appendChild(encabezadoDeGrupo(t("grupo.cerca")));
        cercanas.forEach((p) => listaResultados.appendChild(crearResultadoDeParada(p)));
        yaListadas = [...yaListadas, ...cercanas];
      }
    }

    // Las recientes van DESPUÉS de lo cercano: si sabemos dónde estás, lo que
    // tienes al lado manda. Y se omite la que ya haya salido arriba (favorita
    // o cercana), que es lo que ocurre justamente en el caso más común —estás
    // en tu parada de siempre— y repetirla sería ruido.
    // Se recorta DESPUÉS de filtrar, no antes: con el filtro en Metro
    // interesan las tres últimas de Metro, no las tres últimas de todo que
    // además sean de Metro, que es lo que fallaba.
    const recientes = paradasRecientes()
      .filter((parada) => pasaElFiltroDeModo(parada) && !yaListadas.includes(parada))
      .slice(0, MAXIMO_RECIENTES);

    if (recientes.length > 0) {
      listaResultados.appendChild(encabezadoDeGrupo(t("grupo.recientes")));
      recientes.forEach((p) => listaResultados.appendChild(crearResultadoDeParada(p)));
    }

    // La pista solo si no hay NINGÚN favorito guardado: con el filtro de red
    // puesto puede que no salga ninguno aquí, pero haberlos, los hay.
    if (FAVORITOS.paradas.size === 0 && FAVORITOS.lineas.size === 0) {
      const pista = document.createElement("li");
      pista.className = "pista-favoritos";
      pista.textContent = t("favoritos.pista");
      listaResultados.appendChild(pista);
    }
    return;
  }

  const lineas = buscarLineas(texto);
  const paradas = buscarParadas(texto);

  if (lineas.length === 0 && paradas.length === 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.sinResultados")));
    return;
  }

  if (lineas.length > 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.lineas")));
    lineas.forEach((l) => listaResultados.appendChild(crearResultadoDeLinea(l)));
  }

  if (paradas.length > 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.paradas")));
    paradas.forEach((p) => listaResultados.appendChild(crearResultadoDeParada(p)));
  }
}

inputBuscar.addEventListener("input", actualizarResultadosBusqueda);

// El panel tiene tres pantallas y solo una visible a la vez: el buscador,
// el recorrido de una línea y las llegadas de una parada.
function mostrarVista(nombre) {
  // La vista activa, para el CSS: en móvil la banda naranja se reduce al
  // tirador fuera de la búsqueda, y la hoja recogida es más alta en llegadas.
  document.body.dataset.vista = nombre;

  vistaBusqueda.style.display = nombre === "busqueda" ? "block" : "none";

  // La lista se repinta al entrar, no solo al buscar. Los favoritos y los
  // recientes cambian mientras se está en OTRA vista —se marca la estrella
  // desde la ficha de la parada, o se consulta una parada, que la mete en
  // recientes—, y al volver la lista seguía mostrando lo de antes hasta
  // recargar la página. Reportado en uso real.
  //
  // Va aquí y no en cada botón "Volver" porque hay varias formas de llegar al
  // buscador y la próxima que se añada nacería con el mismo fallo.
  if (nombre === "busqueda") {
    actualizarResultadosBusqueda();
  }

  // En la vista de búsqueda el subtítulo sobra: dice "Busca una parada o una
  // línea" justo encima de un campo cuyo placeholder dice "Buscar parada o
  // línea...". Eran 39px con su margen, gastados en repetir. En las otras
  // cuatro vistas sí hace de título y se queda.
  // En llegadas también sobra: decía «Próximas llegadas» encima de la ficha
  // de la parada, que ya dice de sobra dónde estás, y bajaba la primera
  // llegada 39px más.
  subtituloHeader.hidden = nombre === "busqueda" || nombre === "llegadas";
  vistaLinea.style.display = nombre === "linea" ? "flex" : "none";
  vistaLlegadas.style.display = nombre === "llegadas" ? "flex" : "none";
  vistaIncidencias.style.display = nombre === "incidencias" ? "flex" : "none";
  vistaInformacion.style.display = nombre === "informacion" ? "flex" : "none";
  vistaRutaMetro.style.display = nombre === "rutaMetro" ? "flex" : "none";

  colocarBuscador(nombre);

  // La altura recogida depende de la vista (60vh en llegadas, 46vh en el
  // resto), pero la posición la fija un transform en línea: sin recolocar,
  // al volver de unas llegadas la hoja se quedaba alta y tapaba el botón de
  // ubicación. También coloca el pie al arrancar, que si no esperaba al
  // primer arrastre y salía fuera de la pantalla.
  if (consultaMovil.matches) {
    fijarEstadoHoja(posicionHoja);
  }

  // El foco pasa al título de la vista nueva. Sin esto, con lector de
  // pantalla o teclado no se notaba el cambio: el foco se quedaba en el
  // botón pulsado, que ya ni se ve. Se espera a que acabe el código que ha
  // cambiado de vista, porque casi siempre rellena el título después.
  // En la búsqueda no: enfocar el buscador en móvil abriría el teclado.
  const TITULO_DE_VISTA = {
    llegadas: "nombre-parada-actual",
    linea: "nombre-linea",
    incidencias: "titulo-incidencias",
  };
  if (TITULO_DE_VISTA[nombre]) {
    queueMicrotask(() =>
      document.getElementById(TITULO_DE_VISTA[nombre]).focus({ preventScroll: true })
    );
  }

  // La ruta de un autobús solo tiene sentido con sus llegadas delante, y el
  // trazado de una línea, con su recorrido.
  if (nombre !== "llegadas") {
    quitarRutaDeLlegada();
  }
  if (nombre !== "linea") {
    quitarLineaDelMapa();
  }

  // La ruta dibujada solo tiene sentido con su panel delante: sin él, son
  // rayas de colores sobre el mapa que nadie sabe de dónde salen.
  if (nombre !== "rutaMetro") {
    limpiarRutaEnMapa();
  }
  if (planificadorVisible !== (nombre === "rutaMetro")) {
    planificadorVisible = nombre === "rutaMetro";
    actualizarVisibilidadParadas();
  }
}

// Desde dónde se llegó al panel de llegadas. Sirve para que "Volver"
// regrese al recorrido de la línea cuando se entró por ahí, en vez de
// mandar siempre al buscador y obligar a buscar la línea otra vez.
let vistaDeOrigen = "busqueda";

// Se llama al hacer clic en el mapa, al elegir un resultado de búsqueda y
// al pulsar una parada del recorrido de una línea. Centraliza el cambio de
// vista para no repetir código.
function seleccionarParada(parada, origen = "busqueda") {
  vistaDeOrigen = origen;
  // Solo una de las dos puede estar "activa" a la vez. Si seleccionas
  // una estación de Metro, STOP_ID de bus se limpia, y viceversa, para
  // que los dos intervalos (actualizarAutobuses / actualizarTiemposMetro)
  // no sigan refrescando datos de una parada que ya no se está viendo.
  STOP_ID = parada.fuente === "EMT" || parada.fuente === "CRTM" ? parada.id : null;
  STOP_ID_METRO = parada.fuente === "METRO" ? parada.id : null;
  STOP_ID_CERCANIAS = parada.fuente === "CERCANIAS" ? parada.id : null;

  // Limpiamos SIEMPRE los vehículos de los dos modos, no solo los del que
  // acabamos de abandonar.
  //
  // Cada poller borra sus propios marcadores antes de redibujarlos, pero
  // esa limpieza está DESPUÉS de su salida temprana: al pasar de una
  // parada de bus a una de Metro, STOP_ID se acaba de poner a null, así
  // que actualizarAutobuses() sale por el "return" del principio y nunca
  // llega a borrar nada. Los autobuses de la parada anterior se quedaban
  // en el mapa hasta pulsar "Volver a buscar" (y lo mismo con los trenes
  // al hacer el cambio contrario).
  //
  // Limpiar aquí los dos es seguro: justo al final de esta función se
  // llama al poller del modo elegido, que vuelve a dibujar los suyos.
  limpiarMarcadoresAutobuses();
  limpiarMarcadoresTrenes();
  limpiarChipsLineas();

  // Si había una parada resaltada de antes, le devolvemos su icono
  // normal antes de resaltar la nueva.
  if (paradaSeleccionada && paradaSeleccionada.circuloEnMapa) {
    paradaSeleccionada.circuloEnMapa.setIcon(iconoNormalPara(paradaSeleccionada));
  }

  // Resaltamos la parada recién elegida, si su marcador está dibujado
  // en el mapa (puede no estarlo si el zoom actual es muy bajo).
  if (parada.circuloEnMapa) {
    parada.circuloEnMapa.setIcon(iconoSeleccionadoPara(parada));
  }
  paradaSeleccionada = parada;
  recordarParadaReciente(parada.id);
  quitarRutaDeLlegada(); // era de la parada anterior
  cerrarAfluenciaEnParada(); // igual

  // La dirección de esta parada. Es lo que permite guardarla en marcadores o
  // en la pantalla de inicio y abrir directamente en sus llegadas, en vez de
  // buscarla otra vez cada mañana.
  escribirRuta(RUTAS.parada(parada.id));

  // Centramos el mapa en la parada elegida, con buen zoom
  mapa.setView([parada.lat, parada.lon], 17);

  // Y reevaluamos la opacidad de todas las paradas visibles: acaba de
  // cambiar cuál es la seleccionada. No basta con el "moveend" que
  // dispara setView, porque si vuelves a elegir la misma parada el mapa
  // no se mueve y ese evento no llega.
  actualizarVisibilidadParadas();

  mostrarVista("llegadas");
  subtituloHeader.textContent = t("subtitulo.llegadas");

  // En móvil la hoja recogida es más alta en llegadas (ver --hoja-recogida
  // en style.css), así que se vuelve a colocar, y la parada se sube a la
  // franja de mapa que queda VISIBLE encima de la hoja: centrada en el mapa
  // entero quedaba justo en el borde de la hoja, medio tapada.
  if (consultaMovil.matches) {
    fijarEstadoHoja("recogida");
    mapa.setView([parada.lat, parada.lon], 17, { animate: false });
    mapa.panBy([0, alturaRecogidaEnPixeles() / 2], { animate: false });
  }

  pintarCabeceraParada(parada);

  // La fila de encima de las llegadas ya no es un título («Tiempos reales»)
  // sino la frescura del dato. Hasta que llegue la primera respuesta, vacía.
  ultimaRespuestaLlegadas = null;
  pintarFrescura();

  // Aviso de que se está pidiendo, antes de lanzar la petición.
  //
  // La API del CRTM tarda entre medio segundo y cinco en devolver los
  // tiempos de espera (medido), y hasta ahora el panel se quedaba vacío
  // todo ese rato, que es exactamente lo que parece una aplicación rota.
  // Esto solo se pinta al SELECCIONAR: los refrescos posteriores ya tienen
  // tarjetas en pantalla y sustituirlas por un mensaje sería un parpadeo.
  mostrarMensajeEnPanel(
    parada.fuente === "METRO" || parada.fuente === "CERCANIAS"
      ? t("llegadas.buscandoTrenes")
      : t("llegadas.buscandoBuses")
  );

  // Limpiamos el buscador para la próxima vez que se use. Repintar la lista
  // en vez de vaciarla deja los favoritos ya puestos para cuando se vuelva.
  inputBuscar.value = "";
  actualizarResultadosBusqueda();

  // Las estaciones de Metro usan un endpoint y un formato de respuesta
  // distintos a las paradas de bus (EMT/CRTM), así que necesitamos
  // distinguirlas aquí y llamar a la función de actualización correcta.
  if (parada.fuente === "METRO") {
    actualizarTiemposMetro();
    actualizarTrenesMetro();
  } else if (parada.fuente === "CERCANIAS") {
    actualizarCercanias();
  } else {
    actualizarAutobuses();
  }
}

// Botón para salir del panel de llegadas. Vuelve al recorrido de la línea
// si se entró desde ahí, y al buscador en cualquier otro caso.
// Deja de mirar la parada actual y vuelve a de donde se vino. Es una función
// y no el cuerpo del botón porque ahora también entra por aquí la navegación
// por URL: dos caminos haciendo "lo mismo" acaban haciendo cosas parecidas.
function soltarLaParadaYVolver(destino = vistaDeOrigen) {
  STOP_ID = null;
  STOP_ID_METRO = null;
  STOP_ID_CERCANIAS = null;
  mostrarVista(destino);
  subtituloHeader.textContent =
    destino === "linea"
      ? t("subtitulo.linea")
      : t("subtitulo.buscar");

  // Quitamos el resaltado, ya no hay una parada "activa"
  if (paradaSeleccionada && paradaSeleccionada.circuloEnMapa) {
    paradaSeleccionada.circuloEnMapa.setIcon(iconoNormalPara(paradaSeleccionada));
  }
  paradaSeleccionada = null;

  // Ya no hay parada seleccionada, así que todas vuelven a plena opacidad.
  actualizarVisibilidadParadas();

  // Limpiamos las tarjetas de la parada anterior...
  listaLlegadas.innerHTML = "";

  // ...y también los marcadores de bus que quedaban en el mapa.
  limpiarMarcadoresAutobuses();
  limpiarMarcadoresTrenes();
  limpiarChipsLineas();
}

botonVolver.addEventListener("click", () => {
  soltarLaParadaYVolver();
  escribirRuta(vistaDeOrigen === "linea" ? RUTAS.linea(lineaActual?.id ?? "") : RUTAS.busqueda());
});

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
    throw new Error(`${respuesta.status} al pedir ${url}`);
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

function marcarLlegadasFrescas() {
  ultimaRespuestaLlegadas = Date.now();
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

function crearTarjetaLlegada({
  etiqueta,
  destino,
  tiempos,
  color,
  colorTexto,
  idLinea = null,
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
// no en un diccionario como los de Metro porque las 354 líneas del GTFS del
// CRTM comparten exactamente este color, igual que las 236 de la EMT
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
    tiempos: grupo.tiempos.map(minutosHastaLlegada).sort((a, b) => a - b),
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

// El código NaviLens es una retícula de cuadros de colores sobre negro. Se
// dibuja en vez de usar el logotipo de la marca: es una señal de "aquí hay
// uno", no un uso de su identidad.
const SVG_NAVILENS = `
  <svg viewBox="0 0 24 24" aria-hidden="true" width="13" height="13">
    <rect x="3" y="3" width="7" height="7" rx="1.5" fill="currentColor" />
    <rect x="14" y="3" width="7" height="7" rx="1.5" fill="currentColor" opacity="0.55" />
    <rect x="3" y="14" width="7" height="7" rx="1.5" fill="currentColor" opacity="0.55" />
    <rect x="14" y="14" width="7" height="7" rx="1.5" fill="currentColor" />
  </svg>`;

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

      const iconoLinea = L.divIcon({
        className: "icono-bus",
        html: `<div class="circulo-bus">${bus.line}</div>`,
        iconSize: [30, 30],
      });

      const marcador = L.marker([lat, lon], {
        icon: iconoLinea,
        zIndexOffset: Z_INDEX_VEHICULOS,
      }).addTo(mapa);
      marcador.bindPopup(textoDelGlobo(bus));

      marcadoresActuales.push(marcador);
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
    marcarLlegadasFrescas();
    listaLlegadas.innerHTML = "";

    if (tarjetas.length === 0) {
      mostrarMensajeEnPanel(t("llegadas.sinBuses"));
      return;
    }

    tarjetas.forEach((tarjeta) => {
      // Sin color: las 236 líneas de la EMT comparten el mismo azul, que ya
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
// minutos restantes desde ahora. A diferencia de bus (que da segundos
// restantes directamente), Metro da la hora exacta de llegada, así que
// calculamos la diferencia contra el reloj del navegador.
function minutosHastaLlegada(horaISO) {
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
          html: `<div class="circulo-tren" style="background-color:#${color}; color:#${colorTexto};">${numeroLinea}</div>`,
          iconSize: [28, 28],
        });

        const marcador = L.marker([latitude, longitude], {
          icon: iconoTren,
          zIndexOffset: Z_INDEX_VEHICULOS,
        }).addTo(mapa);
        marcador.bindTooltip(t("tren.sentido", { destino }));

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


// --- CERCANÍAS ---
//
// Una sola petición trae los trenes del panel y su posición para el mapa (ver
// /cercanias/estacion en main.py). A diferencia de Metro y bus, se enseñan
// HORAS y no cuenta atrás: es lo que se eligió para poder tachar la hora del
// horario y poner al lado la nueva, que es como se lee un retraso en los
// paneles de las estaciones.

// En la hora de Madrid aunque el móvil esté en otra: el horario es de aquí.
const FORMATO_HORA_MADRID = new Intl.DateTimeFormat("es-ES", {
  timeZone: "Europe/Madrid",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function horaDeMadrid(segundosEpoch) {
  return FORMATO_HORA_MADRID.format(new Date(segundosEpoch * 1000));
}

// Lo que falta, como en las otras redes («7 min», «Llegando»), y la hora del
// reloj solo a partir de los 60 minutos. La hora en Madrid y no la del móvil,
// por eso no se usa la rama de la hora de formatearEspera().
function esperaCercanias(segundosEpoch) {
  const segundos = segundosEpoch - Date.now() / 1000;
  if (segundos >= 3600) return horaDeMadrid(segundosEpoch);
  const { valor, unidad } = formatearEspera(segundos);
  return unidad ? `${valor} ${unidad}` : valor;
}

// Un tren, en su tarjeta. Lo que no está tachado sale en minutos si falta
// menos de una hora («7 min»), y si no, como hora. Cuatro casos:
//   en hora      17:50
//   con retraso  ~17:42~ 17:47 / Retraso de 5 min      (tachada en rojo)
//   sin directo  17:50 / Programado · sin confirmar
//   no viene     ~17:50~ / Cancelado  (o «No para aquí»)
function crearTarjetaCercanias(tren) {
  const item = document.createElement("li");
  item.className = "tarjeta-bus tarjeta-cercanias";

  const fondo = colorSeguro(tren.color);
  const estilo = fondo
    ? ` style="background-color:#${fondo}; color:#${colorSeguro(tren.colorTexto) ?? "FFFFFF"}"`
    : "";

  const prevista = horaDeMadrid(tren.programada);
  const noViene = tren.estado === "cancelado" || tren.estado === "no_para";
  const conRetraso = tren.estado === "en_vivo" && tren.retraso > 0;

  // <s> no se anuncia en los lectores de pantalla: sin el texto oculto, «17:42
  // 17:47» se oye como dos trenes.
  const tachada = `<s class="hora-tachada"><span class="solo-lector">${t("cercanias.horaPrevista")} </span>${prevista}</s>`;
  let hora;
  let nota = "";
  if (noViene) {
    hora = tachada;
    nota = `<span class="nota-cercanias nota-roja">${t(tren.estado === "cancelado" ? "cercanias.cancelado" : "cercanias.noPara")}</span>`;
  } else if (conRetraso) {
    hora = `${tachada} <span class="hora-cercanias">${esperaCercanias(tren.estimada)}</span>`;
    nota = `<span class="nota-cercanias nota-roja">${t("cercanias.retraso", { n: tren.retraso })}</span>`;
  } else {
    // En hora, adelantado (raro) o sin directo: una sola hora, la mejor que hay.
    hora = `<span class="hora-cercanias">${esperaCercanias(tren.estimada ?? tren.programada)}</span>`;
    if (tren.estado === "programado") {
      nota = `<span class="nota-cercanias">${t("cercanias.programado")}</span>`;
    }
  }

  // «¿Llego?», igual que en las otras redes, con la hora que de verdad vale.
  const andando = segundosAndandoALaParadaActual();
  const falta = (tren.estimada ?? tren.programada) - Date.now() / 1000;
  const noLlegas = !noViene && andando !== null && falta < andando;
  if (noLlegas) item.classList.add("no-llegas");
  if (noViene) item.classList.add("no-viene");

  item.innerHTML = `
    <div class="tarjeta-linea"${estilo}>${escaparHTML(tren.numero ?? "")}</div>
    <div class="tarjeta-info">
      <div class="tarjeta-destino">${escaparHTML(tren.destino ?? "")}</div>
      <div class="tiempo-proximo es-hora">${hora}${
        noLlegas ? `<span class="nota-no-llegas">${t("llegadas.perderTren")}</span>` : ""
      }</div>
      ${nota ? `<div class="tarjeta-tiempos">${nota}</div>` : ""}
    </div>
  `;
  anadirEstrellaDeLinea(item, tren.numero);
  return item;
}

function pintarTrenesCercanias(trenes) {
  limpiarMarcadoresTrenes();
  trenes.forEach((tren) => {
    if (!tren.posicion) return;
    const color = colorSeguro(tren.color) ?? "D10002";
    const colorTexto = colorSeguro(tren.colorTexto) ?? "FFFFFF";
    const icono = L.divIcon({
      className: "icono-bus",
      html: `<div class="circulo-tren circulo-cercanias" style="background-color:#${color}; color:#${colorTexto};">${escaparHTML(tren.numero ?? "")}</div>`,
      iconSize: [28, 28],
    });
    const marcador = L.marker([tren.posicion.lat, tren.posicion.lon], {
      icon: icono,
      zIndexOffset: Z_INDEX_VEHICULOS,
    }).addTo(mapa);
    marcador.bindTooltip(t("tren.sentido", { destino: tren.destino ?? "" }));
    marcadoresTrenesActuales.push(marcador);
  });
}

// Encima de los trenes, porque cambian lo que significan: con la C5 cortada
// el próximo tren de la C5 puede no llegar nunca a donde vas. Los de línea
// llevan su número delante; los de la estación (su ascensor) no lo necesitan.
function ponerAvisosCercanias(avisos = []) {
  const items = avisos.map((aviso) => {
    const item = document.createElement("li");
    item.className = "aviso-cercanias";
    const delante = [
      aviso.estado === "programada" ? t("avisos.programada") : null,
      aviso.lineas.length ? aviso.lineas.join(", ") : null,
    ].filter(Boolean);
    item.textContent = [...delante, aviso.texto].join(" · ");
    return item;
  });
  listaLlegadas.prepend(...items);
}

async function actualizarCercanias() {
  if (STOP_ID_CERCANIAS === null) {
    return;
  }
  const estacionPedida = STOP_ID_CERCANIAS;

  try {
    const datos = await pedirJson(`${URL_BACKEND}/cercanias/estacion/${estacionPedida}`);

    if (!siguesMirando(null, null, estacionPedida)) {
      return;
    }
    ocultarAvisoConexion();

    if (!datos.horarioDisponible) {
      limpiarMarcadoresTrenes();
      mostrarMensajeEnPanel(t("cercanias.sinHorario"));
      ponerAvisosCercanias(datos.avisos);
      return;
    }

    marcarLlegadasFrescas();
    listaLlegadas.innerHTML = "";
    if (datos.trenes.length === 0) {
      mostrarMensajeEnPanel(t("llegadas.sinTrenes"));
    } else {
      datos.trenes.forEach((tren) => listaLlegadas.appendChild(crearTarjetaCercanias(tren)));
      subirLineasFavoritas();
    }
    ponerAvisosCercanias(datos.avisos);
    // Solo los que vienen hacia aquí con dato en vivo traen posición: son los
    // mismos trenes del panel, no todos los de la línea.
    pintarTrenesCercanias(datos.trenes);
  } catch (error) {
    console.error("Error al actualizar Cercanías:", error);
    // Lo que hay en pantalla se queda: unos tiempos de hace un rato informan
    // más que un panel vacío, mientras el aviso diga que no están al día.
    mostrarAvisoConexion(t("error.cercanias"));
  }
}


// --- ANCHO DEL PANEL ---
//
// El panel y el mapa son dos columnas de un grid cuya primera medida es la
// variable CSS --ancho-panel. Arrastrar el divisor solo cambia esa
// variable: el navegador recoloca las dos columnas y no hay que tocar
// tamaños a mano en ningún sitio.
const divisor = document.getElementById("divisor");
const panel = document.getElementById("panel");

const ANCHO_PANEL_POR_DEFECTO = 380;
const ANCHO_PANEL_MINIMO = 300; // por debajo, los filtros no caben en una fila
const ANCHO_MAPA_MINIMO = 320; // que el mapa nunca quede reducido a nada
const CLAVE_ANCHO_PANEL = "moom:ancho-panel";

let anchoPanel = ANCHO_PANEL_POR_DEFECTO;

function aplicarAnchoPanel(ancho) {
  // El máximo depende del tamaño de la ventana, así que se recalcula cada
  // vez en vez de guardarse: al reducir la ventana, un panel que antes
  // cabía puede dejar de caber.
  const maximo = Math.max(
    ANCHO_PANEL_MINIMO,
    window.innerWidth - ANCHO_MAPA_MINIMO
  );

  anchoPanel = Math.min(Math.max(Math.round(ancho), ANCHO_PANEL_MINIMO), maximo);
  document.body.style.setProperty("--ancho-panel", `${anchoPanel}px`);

  // Leaflet mide el contenedor una sola vez y guarda ese tamaño. Si el mapa
  // cambia de ancho sin que cambie la ventana —justo lo que pasa aquí— no
  // se entera y deja franjas grises sin tiles hasta el siguiente zoom.
  mapa.invalidateSize();
}

function guardarAnchoPanel() {
  try {
    localStorage.setItem(CLAVE_ANCHO_PANEL, String(anchoPanel));
  } catch (error) {
    console.error("No se pudo guardar el ancho del panel:", error);
  }
}

try {
  const guardado = Number(localStorage.getItem(CLAVE_ANCHO_PANEL));
  aplicarAnchoPanel(guardado > 0 ? guardado : ANCHO_PANEL_POR_DEFECTO);
} catch (error) {
  console.error("No se pudo leer el ancho del panel:", error);
}

// setPointerCapture hace que el divisor siga recibiendo los eventos aunque
// el puntero se salga de él, que es lo normal al arrastrar rápido. Sin eso
// habría que escuchar en document y acordarse de dejar de hacerlo.
divisor.addEventListener("pointerdown", (evento) => {
  evento.preventDefault(); // no seleccionar texto del panel al arrastrar
  divisor.setPointerCapture(evento.pointerId);
  divisor.classList.add("arrastrando");
});

divisor.addEventListener("pointermove", (evento) => {
  if (!divisor.hasPointerCapture(evento.pointerId)) {
    return;
  }
  // El borde exterior cambia en árabe; el margen del body cuenta en ambos casos.
  const limites = panel.getBoundingClientRect();
  const rtl = document.documentElement.dir === "rtl";
  aplicarAnchoPanel(rtl ? limites.right - evento.clientX : evento.clientX - limites.left);
});

divisor.addEventListener("pointerup", (evento) => {
  divisor.releasePointerCapture(evento.pointerId);
  divisor.classList.remove("arrastrando");
  guardarAnchoPanel();
});

// Con el divisor enfocado, las flechas lo mueven de 16 en 16 píxeles.
divisor.addEventListener("keydown", (evento) => {
  const paso = { ArrowLeft: -16, ArrowRight: 16 }[evento.key];
  if (paso === undefined) {
    return;
  }
  evento.preventDefault();
  aplicarAnchoPanel(anchoPanel + (document.documentElement.dir === "rtl" ? -paso : paso));
  guardarAnchoPanel();
});

divisor.addEventListener("dblclick", () => {
  aplicarAnchoPanel(ANCHO_PANEL_POR_DEFECTO);
  guardarAnchoPanel();
});

// Al cambiar el tamaño de la ventana hay que volver a acotar: el panel
// guardado puede ser más ancho de lo que cabe ahora.
window.addEventListener("resize", () => aplicarAnchoPanel(anchoPanel));

// --- BOTÓN "MI UBICACIÓN" ---
const botonUbicacion = document.getElementById("boton-ubicacion");

// Guardamos el marcador de ubicación para poder moverlo en vez de
// crear uno nuevo cada vez que el usuario pulse el botón otra vez.
let marcadorUbicacion = null;

const iconoUbicacion = L.divIcon({
  className: "icono-ubicacion",
  html: '<div class="halo-ubicacion"><div class="punto-ubicacion"></div></div>',
  iconSize: [36, 36],
  iconAnchor: [18, 18], // centrado, a diferencia de los buses (que anclan por la base)
});

botonUbicacion.addEventListener("click", () => {
  // geolocation puede no existir en navegadores muy antiguos o en
  // contextos no seguros (http:// que no sea localhost).
  if (!navigator.geolocation) {
    alert(t("error.sinGeolocalizacion"));
    return;
  }

  navigator.geolocation.getCurrentPosition(
    (posicion) => usarUbicacion(posicion),
    // Error: permiso denegado, GPS no disponible, timeout, etc.
    (error) => {
      console.error("Error de geolocalización:", error);
      alert(t("error.ubicacion"));
    }
  );
});

// Lo que se hace con una posición, venga del botón o de la comprobación
// silenciosa al abrir. Está extraído para que las dos entradas hagan
// exactamente lo mismo.
function usarUbicacion(posicion) {
  const lat = posicion.coords.latitude;
  const lon = posicion.coords.longitude;

  // Se guarda para poder calcular distancias a pie. A partir de aquí, las
  // fichas de parada llevan cuánto se tarda en llegar.
  ubicacionUsuario = { lat, lon };

  // Si el callejero completo todavía viene de camino, se piden las de
  // alrededor para poder empezar ya. Ver dibujarParadasCercanas().
  if (!callejeroCompleto) {
    dibujarParadasCercanas(lat, lon);
  }

  // Lo que hubiera en pantalla se pintó sin distancias, así que se rehace.
  // Es también lo que hace aparecer el grupo "Cerca de ti".
  actualizarResultadosBusqueda();

  if (marcadorUbicacion) {
    marcadorUbicacion.setLatLng([lat, lon]);
  } else {
    marcadorUbicacion = L.marker([lat, lon], {
      icon: iconoUbicacion,
      zIndexOffset: 1000, // por encima de las paradas, para que no quede tapado
    }).addTo(mapa);
  }

  mapa.setView([lat, lon], 16);
}

// --- UBICACIÓN YA CONCEDIDA ---
//
// Seguimos sin PEDIR el permiso al cargar: hacerlo de entrada es intrusivo y
// los navegadores lo bloquean sin un gesto. Pero si la persona YA lo concedió
// en una visita anterior, preguntarle otra vez con un botón es hacerle repetir
// una decisión que ya tomó.
//
// permissions.query no muestra ningún diálogo: solo dice en qué estado está.
// Si es "granted" —y solo entonces— se localiza sola y la aplicación abre
// directamente en "Cerca de ti", que es la pantalla correcta para quien está
// de pie en una parada. Con "prompt" o "denied" no se hace nada.
async function usarUbicacionSiYaEstabaConcedida() {
  if (!navigator.geolocation || !navigator.permissions) {
    return;
  }

  try {
    const permiso = await navigator.permissions.query({ name: "geolocation" });

    if (permiso.state !== "granted") {
      return;
    }

    navigator.geolocation.getCurrentPosition(usarUbicacion, (error) => {
      // Sin alert: esto no lo ha pedido nadie, así que un aviso modal por
      // algo que ocurre solo sería una interrupción injustificada.
      console.error("No se pudo releer la ubicación ya concedida:", error);
    });
  } catch (error) {
    // Safari no admitió durante años el nombre "geolocation" en
    // permissions.query. Si falla, se sigue sin ubicación y queda el botón.
    console.error("permissions.query no disponible:", error);
  }
}

usarUbicacionSiYaEstabaConcedida();
// --- HOJA INFERIOR (SOLO MÓVIL) ---
//
// En pantalla estrecha el panel deja de ser una columna y pasa a ser una
// hoja que sube desde abajo. La geometría (cuánto mide y cuánto asoma
// recogida) vive en el CSS, en --hoja-alto y --hoja-recogida; aquí solo se
// lee, para no tener los mismos números escritos en dos sitios.
//
// Tres posiciones de reposo, de abajo arriba: mínima (solo la banda, para
// ver el mapa entero mientras se sigue un autobús o una ruta), recogida y
// desplegada. La mínima la pidió la autora el 2026-12-07: antes eran dos y
// arrastrar hacia abajo desde la recogida no hacía nada. Puntos intermedios
// libres siguen sin existir: obligan a recordar dónde se dejó la hoja.
// La misma condición que abre el bloque de la hoja en style.css, palabra por
// palabra. Está duplicada porque CSS y JS no pueden compartir una consulta de
// medios: si cambia una hay que cambiar la otra, o el diseño pasará a modo
// hoja en tamaños donde el arrastre ya no responde (o al revés).
//
// Incluye las tabletas en vertical hasta 1024px: con el grid de tres
// columnas, a 820px el mapa se quedaba en 406px.
const CONSULTA_HOJA =
  "(max-width: 768px), (max-width: 1024px) and (orientation: portrait)";

const consultaMovil = window.matchMedia(CONSULTA_HOJA);
const cabeceraPanel = document.getElementById("panel-header");
const pieLegal = document.getElementById("pie-legal");

// "minima" | "recogida" | "desplegada", en este orden de abajo arriba.
const POSICIONES_HOJA = ["minima", "recogida", "desplegada"];
let posicionHoja = "recogida";
let arrastreHoja = null;

function alturaRecogidaEnPixeles() {
  const valor = getComputedStyle(document.body)
    .getPropertyValue("--hoja-recogida")
    .trim();

  const numero = parseFloat(valor);

  // La declaración está en vh para que se adapte a cada teléfono, así que
  // hay que convertirla; se acepta px por si algún día se cambia.
  return valor.endsWith("vh") ? (numero / 100) * window.innerHeight : numero;
}

// Cuánto hay que bajar la hoja para dejarla recogida: su alto total menos
// lo que debe seguir asomando.
function topeRecogido() {
  return Math.max(0, panel.offsetHeight - alturaRecogidaEnPixeles());
}

// En la mínima asoma solo la banda, más el hueco de la barra de gestos del
// iPhone (el padding-bottom del panel): sin él la banda quedaría debajo.
function alturaMinimaEnPixeles() {
  return cabeceraPanel.offsetHeight + parseFloat(getComputedStyle(panel).paddingBottom || 0);
}

function desplazamientoDe(posicion) {
  if (posicion === "desplegada") return 0;
  if (posicion === "recogida") return topeRecogido();
  return Math.max(0, panel.offsetHeight - alturaMinimaEnPixeles());
}

function colocarHoja(desplazamiento) {
  // Se escribe el transform DIRECTAMENTE en el panel, y no una variable CSS
  // en <body>.
  //
  // Antes era `document.body.style.setProperty("--hoja-y", ...)`, y eso
  // obliga al navegador a reevaluar si CADA descendiente de body usa esa
  // variable. Debajo de body cuelga el contenedor del mapa con sus
  // marcadores, así que era un recálculo de estilos del árbol entero... en
  // cada pointermove del arrastre, que es justo el gesto donde el dedo está
  // encima y cualquier fotograma perdido se nota.
  //
  // La variable --hoja-y sigue en el CSS: da la posición de reposo inicial
  // antes de que este código llegue a ejecutarse. A partir de ahí manda el
  // estilo en línea, que es más específico.
  panel.style.transform = `translateY(${desplazamiento}px)`;

  // El pie va sticky al fondo del panel, y con la hoja bajada ese fondo cae
  // fuera de la pantalla: en el iPhone, Planos y Privacidad solo salían
  // desplegándola. Se sube lo mismo que baja la hoja, hasta la recogida; en
  // la mínima se queda ahí, fuera de la vista, en vez de tapar la banda.
  pieLegal.style.bottom = `${Math.min(desplazamiento, topeRecogido())}px`;
}

function fijarEstadoHoja(posicion) {
  posicionHoja = posicion;
  panel.classList.toggle("desplegada", posicion === "desplegada");
  colocarHoja(desplazamientoDe(posicion));
  // El botón de ubicación va pegado encima de la hoja recogida (CSS). En la
  // mínima se quedaría flotando a media pantalla, así que baja con ella.
  botonUbicacion.style.bottom =
    posicion === "minima" ? `${alturaMinimaEnPixeles() + 16}px` : "";
}

// Un paso arriba (+1) o abajo (-1), sin salirse de los extremos.
function posicionVecina(posicion, paso) {
  const i = POSICIONES_HOJA.indexOf(posicion) + paso;
  return POSICIONES_HOJA[Math.min(Math.max(i, 0), POSICIONES_HOJA.length - 1)];
}

// El selector de idioma vive dentro de la banda, que es el tirador. Sin
// excluirlo, tocarlo capturaba el puntero y su click plegaba o desplegaba la
// hoja mientras el sistema abría el menú: el menú salía anclado donde el
// control ESTABA, desplazado a un lado y encima de la lista.
function esDelSelectorDeIdioma(evento) {
  return evento.target.closest("#selector-idioma") !== null;
}

// Tras un arrastre el navegador puede mandar también un click a la cabecera,
// y ese click volvía a alternar la hoja: arrastrar arriba la desplegaba y el
// click la recogía al momento. Se recuerda si el último gesto fue arrastre.
let ultimoGestoFueArrastre = false;

function terminarArrastreHoja() {
  panel.classList.remove("arrastrando");
  arrastreHoja = null;
}

// Las tres fases del arrastre, compartidas por la banda (eventos de puntero)
// y por el contenido de la hoja (eventos táctiles, ver más abajo).
function empezarArrastreHoja(y) {
  arrastreHoja = {
    yInicial: y,
    posicionInicial: posicionHoja,
    desplazamientoInicial: desplazamientoDe(posicionHoja),
  };
  panel.classList.add("arrastrando");
}

function moverArrastreHoja(y) {
  const recorrido = y - arrastreHoja.yInicial;

  // Acotado a los topes: sin esto la hoja se puede arrastrar fuera de la
  // pantalla por arriba o por abajo.
  const desplazamiento = Math.min(
    Math.max(arrastreHoja.desplazamientoInicial + recorrido, 0),
    desplazamientoDe("minima")
  );

  colocarHoja(desplazamiento);
}

// Devuelve el recorrido, para que la banda sepa si fue toque o arrastre.
function soltarArrastreHoja(y) {
  const recorrido = y - arrastreHoja.yInicial;

  // Se queda en la posición más cercana a donde se soltó, así que un
  // arrastre largo puede saltarse la del medio. Pero un empujón corto cuenta
  // como un paso en su sentido aunque no haya llegado a la mitad, que es como
  // se comporta cualquier hoja de este tipo. El umbral de 60px evita que un
  // toque con temblor cuente como arrastre.
  const soltada = arrastreHoja.desplazamientoInicial + recorrido;
  let destino = POSICIONES_HOJA.reduce((mejor, p) =>
    Math.abs(desplazamientoDe(p) - soltada) < Math.abs(desplazamientoDe(mejor) - soltada) ? p : mejor
  );
  if (Math.abs(recorrido) > 60 && destino === arrastreHoja.posicionInicial) {
    destino = posicionVecina(destino, recorrido < 0 ? 1 : -1);
  } else if (Math.abs(recorrido) <= 60) {
    destino = arrastreHoja.posicionInicial;
  }
  fijarEstadoHoja(destino);
  terminarArrastreHoja();
  return recorrido;
}

cabeceraPanel.addEventListener("pointerdown", (evento) => {
  // En táctil un arrastre a veces NO trae click: sin esto, el aviso se
  // quedaba puesto y se tragaba el siguiente toque.
  ultimoGestoFueArrastre = false;
  if (!consultaMovil.matches || esDelSelectorDeIdioma(evento)) {
    return; // en escritorio la cabecera no es un tirador
  }

  empezarArrastreHoja(evento.clientY);
  cabeceraPanel.setPointerCapture(evento.pointerId);
});

cabeceraPanel.addEventListener("pointermove", (evento) => {
  if (arrastreHoja) {
    moverArrastreHoja(evento.clientY);
  }
});

cabeceraPanel.addEventListener("pointerup", (evento) => {
  if (!arrastreHoja) {
    return;
  }

  const recorrido = soltarArrastreHoja(evento.clientY);

  // 8px: por debajo es el temblor de un toque, que sí debe alternar.
  ultimoGestoFueArrastre = Math.abs(recorrido) > 8;
  cabeceraPanel.releasePointerCapture(evento.pointerId);
});

// Arrastrar desde la LISTA, no solo desde la banda (iPhone, 2026-12-07: la
// autora deslizaba sobre las fichas y la hoja no se movía). Es la regla de
// las hojas de iOS: hacia arriba, la hoja sube hasta desplegarse antes de
// que la lista haga scroll; hacia abajo, la lista hace scroll hasta arriba
// del todo y a partir de ahí baja la hoja.
//
// Eventos táctiles y no de puntero a propósito: el contenido necesita
// touch-action normal para poder hacer scroll, y con él Safari manda
// pointercancel en cuanto decide que el gesto es scroll. touchmove, en
// cambio, se puede cancelar con preventDefault (de ahí passive: false), y
// eso es lo que le quita el gesto al scroll cuando lo coge la hoja.
let toqueLista = null;

// Hacia abajo, la hoja solo coge el gesto si no queda scroll que deshacer.
// Se mira toda la cadena y no solo el panel: Información y Rutas en Metro
// hacen scroll en su propia vista.
function todoArribaDelTodo(elemento) {
  for (let nodo = elemento; nodo && nodo !== document.body; nodo = nodo.parentElement) {
    if (nodo.scrollTop > 0) {
      return false;
    }
  }
  return true;
}

panel.addEventListener("touchstart", (evento) => {
  toqueLista = null;
  if (!consultaMovil.matches || evento.touches.length !== 1 || cabeceraPanel.contains(evento.target)) {
    return; // la banda va por sus eventos de puntero
  }
  const dedo = evento.touches[0];
  toqueLista = { x: dedo.clientX, y: dedo.clientY, decidido: false };
}, { passive: true });

panel.addEventListener("touchmove", (evento) => {
  if (!toqueLista) {
    return;
  }
  const dedo = evento.touches[0];

  if (!toqueLista.decidido) {
    const dx = dedo.clientX - toqueLista.x;
    const dy = dedo.clientY - toqueLista.y;
    // 6px antes de decidir, para no confundir un toque con un arrastre.
    if (Math.abs(dy) < 6 && Math.abs(dx) < 6) {
      return;
    }
    const laCogeLaHoja =
      Math.abs(dy) > Math.abs(dx) && // las filas de chips se deslizan en horizontal
      (dy < 0 ? posicionHoja !== "desplegada" : todoArribaDelTodo(evento.target));
    if (!laCogeLaHoja) {
      toqueLista = null; // el gesto es del scroll hasta que se suelte
      return;
    }
    toqueLista.decidido = true;
    empezarArrastreHoja(toqueLista.y); // desde donde se apoyó el dedo, no desde el umbral
  }

  evento.preventDefault();
  moverArrastreHoja(dedo.clientY);
}, { passive: false });

function soltarToqueLista(evento) {
  if (toqueLista?.decidido && arrastreHoja) {
    soltarArrastreHoja(evento.changedTouches[0].clientY);
  }
  toqueLista = null;
}

panel.addEventListener("touchend", soltarToqueLista);
panel.addEventListener("touchcancel", () => {
  if (toqueLista?.decidido && arrastreHoja) {
    fijarEstadoHoja(arrastreHoja.posicionInicial);
    terminarArrastreHoja();
  }
  toqueLista = null;
});

// Si el sistema se queda el gesto (una llamada, el centro de control), llega
// pointercancel y no pointerup. Sin esto la hoja se quedaba a medio camino,
// sin transición, y arrastreHoja seguía puesto: el click de abajo dejaba de
// responder hasta el siguiente toque.
cabeceraPanel.addEventListener("pointercancel", () => {
  if (arrastreHoja) {
    fijarEstadoHoja(arrastreHoja.posicionInicial);
    terminarArrastreHoja();
  }
});

// Un toque limpio en la cabecera, sin arrastre: desde la recogida despliega,
// y desde las otras dos vuelve a la recogida, que es la de uso normal.
cabeceraPanel.addEventListener("click", (evento) => {
  if (ultimoGestoFueArrastre) {
    ultimoGestoFueArrastre = false;
    return;
  }
  if (consultaMovil.matches && !arrastreHoja && !esDelSelectorDeIdioma(evento)) {
    fijarEstadoHoja(posicionHoja === "recogida" ? "desplegada" : "recogida");
  }
});

// Al cruzar el punto de ruptura cambian tanto el tamaño del mapa como su
// posicionamiento, y Leaflet mide su contenedor una sola vez: sin esto
// quedan franjas grises sin tiles, igual que al arrastrar el divisor.
consultaMovil.addEventListener("change", (evento) => {
  if (evento.matches) {
    fijarEstadoHoja("recogida");
  } else {
    botonUbicacion.style.bottom = "";
    // En escritorio el panel no se desplaza, así que se quita el transform en
    // línea: si no, al volver a móvil quedaría fijado un desplazamiento
    // medido con la ventana de otro tamaño.
    panel.style.removeProperty("transform");
    pieLegal.style.removeProperty("bottom");
    panel.classList.remove("desplegada");
  }

  mapa.invalidateSize();
});

// --- EL BUSCADOR FLOTANTE (móvil) ---
//
// En móvil el buscador sale de la hoja y flota arriba, sobre el mapa, como en
// la maqueta del kit. Dentro de la hoja recogida se comía 56px de los ~390
// que asoman; fuera, la hoja enseña una ficha más y el campo queda siempre a
// mano. Se MUEVE el mismo nodo (no se clona) para que sus escuchadores, su
// etiqueta y su valor sigan siendo uno solo.
//
// Solo con la vista de búsqueda abierta: en llegadas o en un recorrido, un
// campo flotando encima diría que se puede buscar desde ahí, y escribir
// tendría que cambiar de vista por debajo sin que se vea.
//
// La llama mostrarVista, así que también corre al arrancar (el primer
// mostrarVista("busqueda") está después de consultaMovil).
const filaBuscador = document.querySelector(".fila-buscador");
const buscadorFlotante = document.getElementById("buscador-flotante");

function colocarBuscador(vista = vistaVisibleAhora()) {
  const enMovil = consultaMovil.matches;

  if (enMovil) {
    if (filaBuscador.parentElement !== buscadorFlotante) {
      buscadorFlotante.appendChild(filaBuscador);
    }
  } else if (filaBuscador.parentElement !== vistaBusqueda) {
    vistaBusqueda.prepend(filaBuscador);
  }

  buscadorFlotante.hidden = !(enMovil && vista === "busqueda");

  // En la búsqueda del móvil, el botón de ubicación va DENTRO del buscador:
  // pegado encima de la hoja recogida, la desplegada lo tapaba (reportado el
  // 2026-12-08), y el buscador flotante no lo tapa nunca. En las otras vistas
  // no hay buscador y vuelve a flotar sobre el mapa. getElementById y no la
  // constante: esto corre al arrancar, antes de que exista.
  const boton = document.getElementById("boton-ubicacion");
  if (enMovil && vista === "busqueda") {
    if (boton.parentElement !== buscadorFlotante) buscadorFlotante.appendChild(boton);
  } else if (boton.parentElement === buscadorFlotante) {
    buscadorFlotante.after(boton);
  }
}

// Al escribir en el buscador flotante, la hoja sube para enseñar los
// resultados: recogida, quedarían tapados por el teclado.
inputBuscar.addEventListener("focus", () => {
  if (consultaMovil.matches) {
    fijarEstadoHoja("desplegada");
  }
});

consultaMovil.addEventListener("change", () => colocarBuscador());

// Al girar el teléfono cambia innerHeight y con él los dos topes.
window.addEventListener("resize", () => {
  if (consultaMovil.matches) {
    fijarEstadoHoja(posicionHoja);
  }
});

// --- EL RELOJ ---
//
// Un único temporizador mueve los tres refrescos, en vez de tres setInterval
// independientes. Cada fuente conserva su ritmo —EMT cada 10s, Metro cada
// 20s, acompasados al ritmo real al que cambia cada API— pero quien decide
// cuándo toca es este reloj y no el navegador.
//
// El motivo no es la elegancia. Es que un setInterval suelto no se puede
// parar: seguía pidiendo llegadas cada 10 segundos con el teléfono en el
// bolsillo y la pantalla apagada. Para quien está en la calle eso es batería
// en el peor momento, y para el proyecto es cuota diaria de EMT gastada en
// respuestas que nadie llega a ver.
const PASO_DEL_RELOJ = 10000;

let ciclos = 0;
let relojDeRefrescos = null;

function unCicloDeRefresco() {
  ciclos += 1;

  // Que el «hace N s» avance aunque la respuesta tarde o falle.
  pintarFrescura();

  // Los tiempos de los favoritos, si están a la vista. Cada uno respeta sus
  // 30 s, así que la mayoría de pasos no piden nada.
  if (!document.hidden) {
    document.querySelectorAll(".tiempo-favorito").forEach(rellenarTiempoFavorito);
  }

  // El de bus va a cada paso; los de Metro, uno de cada dos.
  actualizarAutobuses();

  if (ciclos % (INTERVALO_REFRESCO_METRO / PASO_DEL_RELOJ) === 0) {
    actualizarTiemposMetro();
    actualizarTrenesMetro();
    // Al ritmo de Metro: el backend guarda el directo de Renfe 15 s y el
    // feed ya llega con ~10 s de antigüedad.
    actualizarCercanias();
  }
}

function arrancarReloj() {
  if (relojDeRefrescos === null) {
    relojDeRefrescos = setInterval(unCicloDeRefresco, PASO_DEL_RELOJ);
  }
}

function pararReloj() {
  clearInterval(relojDeRefrescos);
  relojDeRefrescos = null;
}

// Con la pestaña oculta o el teléfono bloqueado no hay nada que refrescar:
// nadie lo está mirando. Al volver se refresca INMEDIATAMENTE y sin esperar
// al siguiente paso, porque lo que había en pantalla es justo de antes de
// guardarse el móvil y es lo primero que la persona va a leer.
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    pararReloj();
  } else {
    unCicloDeRefresco();
    arrancarReloj();
  }
});

arrancarReloj();

// --- CONCHA SIN CONEXIÓN ---
//
// Registra el service worker que guarda la interfaz para que abra al instante
// y funcione sin cobertura. Los detalles y, sobre todo, los motivos de su
// estrategia están en sw.js.
//
// Va al final y sin bloquear nada: si falla, la aplicación funciona igual que
// antes. Y se registra después de "load" para no competir por ancho de banda
// con las paradas y los tiempos, que es lo que la persona está esperando.
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch((error) => {
      // Falla en contextos no seguros (http:// que no sea localhost) y en
      // navegación privada de algunos navegadores. No es motivo de aviso.
      console.error("No se pudo registrar el service worker:", error);
    });
  });
}

// --- HORARIOS DE PASO ---
//
// Se piden aparte de /linea/{id} y solo al desplegarlos: el recorrido se mira
// siempre al abrir una línea, la tabla de horarios casi nunca, y en una
// interurbana son cincuenta filas.
//
// LO IMPORTANTE de esta parte es que las tres redes publican cosas DISTINTAS y
// el panel no puede fingir lo contrario:
//
// - El CRTM da horas de paso reales, así que se enseña la tabla de salidas.
// - EMT y Metro solo publican FRECUENCIAS. Enseñar "pasa a las 7:03" sería
//   inventárselo, así que se enseñan las franjas con su intervalo.
//
// Y hay 101 líneas del CRTM cuyo volcado no distingue laborable de sábado ni
// de domingo. En esas se avisa, en vez de dar a entender que solo hay un
// horario.
const detallesHorarios = document.getElementById("horarios-linea");
const contenidoHorarios = document.getElementById("contenido-horarios");

// Los horarios ya traídos, por id de línea. Son estáticos, así que una vez
// pedidos no hace falta volver a pedirlos al plegar y desplegar.
const horariosCacheados = new Map();

function pintarHorarios(datos) {
  contenidoHorarios.innerHTML = "";

  // Si el CRTM publica la hoja oficial de esta línea, es lo que se enseña: la
  // misma que reparten en papel, con el diagrama del recorrido y las notas al
  // pie, y con los tipos de día incluso en las líneas cuyo GTFS no los
  // distingue. La tabla que construimos nosotros solo aparece donde no hay
  // imagen, que hoy es Metro.
  if (datos.imagenes) {
    pintarImagenesDeHorario(datos.imagenes, datos);
    return;
  }

  if (!datos.disponible || datos.sentidos.length === 0) {
    contenidoHorarios.innerHTML =
      `<p class="horarios-vacio">${t("horarios.sinDatos")}</p>`;
    return;
  }

  if (datos.sinTiposDeDia) {
    const aviso = document.createElement("p");
    aviso.className = "horarios-aviso";
    aviso.textContent = t("horarios.sinTiposDeDia");
    contenidoHorarios.appendChild(aviso);
  }

  datos.sentidos.forEach((sentido) => {
    const bloque = document.createElement("div");
    bloque.className = "horario-sentido";

    const destino = document.createElement("h3");
    destino.className = "horario-destino";
    destino.textContent = t("horarios.hacia", { destino: sentido.destino || t("horarios.otroExtremo") });
    bloque.appendChild(destino);

    sentido.dias.forEach((dia) => {
      const titulo = document.createElement("div");
      titulo.className = "horario-dias";
      titulo.textContent = diasEnIdioma(dia.dias);
      bloque.appendChild(titulo);

      if (datos.tipo === "horas") {
        const lista = document.createElement("ul");
        lista.className = "horario-salidas";

        dia.salidas.forEach((hora) => {
          const item = document.createElement("li");
          item.textContent = hora;
          lista.appendChild(item);
        });

        bloque.appendChild(lista);
      } else {
        const lista = document.createElement("ul");
        lista.className = "horario-franjas";

        dia.franjas.forEach((franja) => {
          const item = document.createElement("li");
          item.innerHTML =
            `<span class="franja-horas">${escaparHTML(franja.desde)}–${escaparHTML(franja.hasta)}</span>` +
            `<span class="franja-cada">${t("horarios.cada", { n: escaparHTML(franja.cada) })}</span>`;
          lista.appendChild(item);
        });

        bloque.appendChild(lista);
      }
    });

    contenidoHorarios.appendChild(bloque);
  });
}

// Las dos hojas oficiales, con un selector de sentido. Se enseña una sola:
// verlas a la vez en un panel estrecho no cabe, y el viajero solo va en una
// dirección.
function pintarImagenesDeHorario(imagenes, datos) {
  const selector = document.createElement("div");
  selector.className = "selector-sentido-horario";

  const marco = document.createElement("div");
  marco.className = "marco-horario";

  const imagen = document.createElement("img");
  imagen.className = "imagen-horario";
  // loading="lazy" no vale aquí: el bloque está plegado, así que cuando se
  // despliega la imagen ya se necesita. Lo que sí importa es el tamaño: son
  // entre 300 y 800 KB, y quien mira esto suele estar con datos móviles.
  imagen.decoding = "async";

  const enlace = document.createElement("a");
  enlace.className = "enlace-horario";
  enlace.target = "_blank";
  enlace.rel = "noopener";
  enlace.textContent = t("horarios.abrirHoja");

  function mostrar(indice) {
    const elegida = imagenes[indice];

    imagen.src = elegida.url;
    imagen.alt = t("horarios.hojaAlt", { sentido: elegida.sentido.toLowerCase() });
    enlace.href = elegida.url;

    [...selector.children].forEach((boton, i) =>
      boton.classList.toggle("activo", i === indice)
    );
  }

  imagenes.forEach((im, i) => {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton-sentido-horario";
    boton.textContent = im.sentido;
    boton.addEventListener("click", () => mostrar(i));
    selector.appendChild(boton);
  });

  // Si la imagen no carga, se dice sin afirmar POR QUÉ: desde aquí no se puede
  // distinguir una hoja que el Consorcio no publica de una caída suya o de un
  // problema de red de quien mira. Inventar la causa sería peor que no darla.
  //
  // El enlace se deja a la vista precisamente para este caso: aunque la imagen
  // no se pueda incrustar, abrirla en otra pestaña suele funcionar.
  imagen.addEventListener("error", () => {
    marco.innerHTML = `<p class="horarios-vacio">${t("horarios.hojaError")}</p>`;
  });

  contenidoHorarios.appendChild(selector);
  marco.appendChild(imagen);
  contenidoHorarios.appendChild(marco);
  contenidoHorarios.appendChild(enlace);

  mostrar(0);
}

async function cargarHorarios(linea) {
  if (horariosCacheados.has(linea.id)) {
    pintarHorarios(horariosCacheados.get(linea.id));
    return;
  }

  contenidoHorarios.innerHTML = `<p class="horarios-vacio">${t("horarios.buscando")}</p>`;

  try {
    const datos = await pedirJson(
      `${URL_BACKEND}/linea/${encodeURIComponent(linea.id)}/horarios`
    );

    horariosCacheados.set(linea.id, datos);
    pintarHorarios(datos);
  } catch (error) {
    console.error("No se pudieron cargar los horarios:", error);
    contenidoHorarios.innerHTML =
      `<p class="horarios-vacio">${t("horarios.error")}</p>`;
  }
}

// Se piden al desplegar, no al abrir la línea.
detallesHorarios.addEventListener("toggle", () => {
  if (detallesHorarios.open && lineaActual) {
    cargarHorarios(lineaActual);
  }
});

// --- AFLUENCIA (beta, solo EMT) ---
//
// Lo concurrida que suele ir la línea, hora a hora, en el día elegido. Es una
// predicción por histórico (scripts/precalcular_afluencia.py), en viajeros
// por autobús: las subidas de la línea divididas entre los autobuses que
// circulaban. El nivel se mide contra la propia línea, así que «concurrida» en
// una línea poco usada es su hora punta, no un autobús a reventar.
//
// Arriba de todo va lo que manda sobre el histórico, en este orden: un aviso
// de la EMT que mencione la línea, y si no, la nota de un día de cortes
// (Orgullo, Maratón, cabalgata). Esos días el nivel ENGAÑA: baja porque la
// línea va desviada o no pasa, no porque haya poca gente.
const detallesAfluencia = document.getElementById("afluencia-linea");
const contenidoAfluencia = document.getElementById("contenido-afluencia");

// Por línea y fecha: un día ya pedido no cambia.
const afluenciaCacheada = new Map();

// Se pinta en dos sitios —la vista de línea y, desplegada, bajo una tarjeta de
// llegada— y cada uno lleva su propio día y hora elegidos. Cada sitio es un
// objeto así:
//   caja      el elemento donde se pinta
//   fecha     el día elegido, o null = hoy
//   hora      la hora elegida, o null = la actual
//   vigente() si la respuesta que llega todavía es la que se está mirando
const afluenciaDeLinea = {
  caja: contenidoAfluencia,
  fecha: null,
  hora: null,
  vigente: (linea) => lineaActual?.id === linea.id,
};

const NIVELES = ["tranquila", "normal", "concurrida"];

// La fecha y la hora en Madrid, sea cual sea la zona del dispositivo: un
// turista con el móvil en hora de Nueva York sigue esperando aquí.
function ahoraEnMadrid() {
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Madrid",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "numeric",
      minute: "numeric",
      second: "numeric",
      hourCycle: "h23",
    })
      .formatToParts(new Date())
      .map((p) => [p.type, p.value])
  );
  const hora = Number(partes.hour);
  return {
    fecha: `${partes.year}-${partes.month}-${partes.day}`,
    hora,
    // Desde la medianoche de Madrid, para /ruta.
    segundos: hora * 3600 + Number(partes.minute) * 60 + Number(partes.second),
  };
}

function nivelDe(valor, [bajo, alto]) {
  if (valor == null) return null;
  return valor <= bajo ? "tranquila" : valor <= alto ? "normal" : "concurrida";
}

function nombreDelEvento(evento) {
  // Los festivos traen su nombre oficial, que es nombre propio y no se
  // traduce; el resto tiene texto propio en cada idioma.
  return evento.nombre ?? t(`afluencia.evento.${evento.clave}`);
}

// Los avisos EN CURSO de la EMT que mencionan esta línea. Reutiliza la misma
// lectura del texto que el botón de avisos del buscador.
function avisosDeLaLinea(numero) {
  return (incidenciasCargadas?.incidencias ?? []).filter(
    (aviso) =>
      aviso.red !== "CERCANIAS" && aviso.estado === "en_curso" && lineasDelAviso(aviso).has(numero)
  );
}

// La hora más cercana (a dos como mucho) en que suele ir más holgada. Si hay
// empate, la de después: es la que todavía se puede coger.
function horaMasTranquila(valores, umbrales, hora) {
  const actual = NIVELES.indexOf(nivelDe(valores[hora], umbrales));
  let mejor = null;
  for (const distancia of [1, 2]) {
    for (const h of [hora + distancia, hora - distancia]) {
      const nivel = NIVELES.indexOf(nivelDe(valores[h], umbrales));
      if (mejor === null && nivel !== -1 && nivel < actual) mejor = h;
    }
  }
  return mejor;
}

function parrafo(clase, texto) {
  const p = document.createElement("p");
  p.className = clase;
  p.textContent = texto;
  return p;
}

function pintarAfluencia(linea, datos, sitio) {
  if (!datos.disponible) {
    sitio.caja.replaceChildren(parrafo("horarios-vacio", t("afluencia.sinDatos")));
    return;
  }

  const ahora = ahoraEnMadrid();
  const esHoy = datos.fecha === ahora.fecha;
  const hora = sitio.hora ?? ahora.hora;
  // De madrugada, un búho todavía circula con el servicio del día anterior.
  const valor = datos.porAutobus[hora] ?? (hora < 7 ? datos.madrugada[hora] : null);
  const nivel = nivelDe(valor, datos.umbrales);
  const partes = [];

  // 1. Lo que manda sobre el histórico.
  const avisos = esHoy ? avisosDeLaLinea(linea.numero) : [];
  if (avisos.length > 0) {
    const aviso = parrafo("afluencia-aviso", t("afluencia.hayAvisos") + " ");
    const enlace = document.createElement("button");
    enlace.type = "button";
    enlace.className = "afluencia-enlace";
    enlace.textContent = t("afluencia.verAviso");
    enlace.addEventListener("click", () => botonIncidencias.click());
    aviso.appendChild(enlace);
    partes.push(aviso);
  } else if (datos.evento?.cortes) {
    partes.push(
      parrafo("afluencia-aviso", t("afluencia.cortes", { evento: nombreDelEvento(datos.evento) }))
    );
  }

  // 2. El titular.
  partes.push(
    parrafo(
      "afluencia-titular",
      nivel
        ? t("afluencia.titular", { hora: hora % 24, nivel: t(`afluencia.nivel.${nivel}`) })
        : t("afluencia.sinServicio", { hora: hora % 24 })
    )
  );

  // 3. El día.
  const etiqueta = document.createElement("label");
  etiqueta.className = "afluencia-dia";
  etiqueta.textContent = t("afluencia.dia");
  const selector = document.createElement("input");
  selector.type = "date";
  selector.min = ahora.fecha;
  selector.value = datos.fecha;
  selector.addEventListener("change", () => {
    if (!selector.value) return;
    sitio.fecha = selector.value;
    sitio.hora = null;
    cargarAfluencia(linea, sitio);
  });
  etiqueta.appendChild(selector);
  partes.push(etiqueta);

  // 4. Las barras: una por hora con servicio, alto por viajeros por autobús
  // y color por nivel. Son botones: tocar una cambia el titular a esa hora.
  const maximo = Math.max(...datos.porAutobus.filter((v) => v != null));
  const barras = document.createElement("div");
  barras.className = "afluencia-barras";
  barras.setAttribute("role", "group");
  barras.setAttribute("aria-label", t("afluencia.barrasEtiqueta"));
  datos.porAutobus.forEach((v, h) => {
    if (v == null) return;
    const barra = document.createElement("button");
    barra.type = "button";
    barra.className = `nivel-${nivelDe(v, datos.umbrales)}`;
    barra.classList.toggle("elegida", h === hora);
    barra.setAttribute("aria-pressed", String(h === hora));
    barra.setAttribute(
      "aria-label",
      t("afluencia.barra", { hora: h % 24, nivel: t(`afluencia.nivel.${nivelDe(v, datos.umbrales)}`) })
    );
    barra.style.setProperty("--alto", `${(v / maximo) * 100}%`);
    barra.innerHTML = `<span class="columna"><span class="barra"></span></span>
      <span class="etiqueta">${h % 3 === 0 ? h % 24 : ""}</span>`;
    barra.addEventListener("click", () => {
      sitio.hora = h;
      pintarAfluencia(linea, datos, sitio);
      sitio.caja.querySelector(".afluencia-barras .elegida")?.focus();
    });
    barras.appendChild(barra);
  });
  partes.push(barras);

  const leyenda = document.createElement("p");
  leyenda.className = "afluencia-leyenda";
  leyenda.innerHTML = NIVELES.map(
    (n) => `<span class="nivel-${n}"><i></i>${t(`afluencia.nivel.${n}`)}</span>`
  ).join("");
  partes.push(leyenda);

  // 5. La sugerencia.
  const mejor = nivel ? horaMasTranquila(datos.porAutobus, datos.umbrales, hora) : null;
  if (mejor !== null) {
    partes.push(parrafo("afluencia-sugerencia", t("afluencia.sugerencia", { hora: mejor % 24 })));
  }

  // 6. Qué mide y de dónde sale.
  partes.push(
    parrafo(
      "afluencia-nota",
      t("afluencia.nota", {
        perfil:
          datos.perfil === "evento"
            ? t("afluencia.perfil.evento", { evento: nombreDelEvento(datos.evento) })
            : t(`afluencia.perfil.${datos.perfil}`),
        desde: datos.desde.slice(0, 4),
        hasta: datos.hasta.slice(0, 4),
      })
    )
  );

  sitio.caja.replaceChildren(...partes);
}

async function cargarAfluencia(linea, sitio) {
  const fecha = sitio.fecha ?? ahoraEnMadrid().fecha;
  const clave = `${linea.id}|${fecha}`;

  if (!afluenciaCacheada.has(clave)) {
    sitio.caja.replaceChildren(parrafo("horarios-vacio", t("afluencia.buscando")));
    try {
      afluenciaCacheada.set(
        clave,
        await pedirJson(
          `${URL_BACKEND}/linea/${encodeURIComponent(linea.id)}/afluencia?fecha=${fecha}`
        )
      );
    } catch (error) {
      console.error("No se pudo cargar la afluencia:", error);
      sitio.caja.replaceChildren(parrafo("horarios-vacio", t("afluencia.error")));
      return;
    }
  }

  // Misma carrera que los pollers: si mientras tanto se cambió de línea o de
  // día, esta respuesta ya no es la que se está mirando.
  if (sitio.vigente(linea) && (sitio.fecha ?? ahoraEnMadrid().fecha) === fecha) {
    pintarAfluencia(linea, afluenciaCacheada.get(clave), sitio);
  }
}

detallesAfluencia.addEventListener("toggle", () => {
  if (detallesAfluencia.open && lineaActual) {
    cargarAfluencia(lineaActual, afluenciaDeLinea);
  }
});

// --- AFLUENCIA DESDE UNA PARADA ---
//
// Cada tarjeta de llegada de la EMT lleva un botón que despliega la afluencia
// de su línea debajo de ella misma, para no tener que ir a la vista de línea.
// Decidido por la autora el 2026-12-05 entre esto, un bloque plegable al pie
// de las llegadas y un enlace a la vista de línea.
//
// Solo una abierta a la vez, y la caja es UN nodo que se reutiliza: las
// tarjetas se rehacen enteras cada 10 s, y si la caja se rehiciera con ellas
// se perdería el día elegido y se cerraría el calendario a medio usar.
const afluenciaEnParada = {
  caja: document.createElement("div"),
  fecha: null,
  hora: null,
  clave: null, // `${idLinea}|${destino}` de la tarjeta que la tiene abierta
  vigente: (linea) => afluenciaEnParada.clave?.startsWith(`${linea.id}|`) ?? false,
};
afluenciaEnParada.caja.className = "caja-afluencia";

function cerrarAfluenciaEnParada() {
  afluenciaEnParada.clave = null;
  afluenciaEnParada.caja.remove();
}

function crearBotonAfluencia(idLinea, destino, item) {
  const linea = LINEAS_POR_ID.get(idLinea);
  const clave = `${idLinea}|${destino}`;
  const abierta = afluenciaEnParada.clave === clave;

  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "boton-afluencia";
  boton.innerHTML = SVG_AFLUENCIA;
  boton.title = t("afluencia.verEnParada", { linea: linea.numero });
  boton.setAttribute("aria-label", boton.title);
  boton.setAttribute("aria-expanded", String(abierta));

  boton.addEventListener("click", () => {
    const yaAbierta = afluenciaEnParada.clave === clave;
    listaLlegadas
      .querySelectorAll(".boton-afluencia[aria-expanded='true']")
      .forEach((b) => b.setAttribute("aria-expanded", "false"));
    cerrarAfluenciaEnParada();
    if (yaAbierta) return;

    afluenciaEnParada.clave = clave;
    afluenciaEnParada.fecha = null;
    afluenciaEnParada.hora = null;
    boton.setAttribute("aria-expanded", "true");
    item.appendChild(afluenciaEnParada.caja);
    cargarAfluencia(linea, afluenciaEnParada);
  });

  if (abierta) item.appendChild(afluenciaEnParada.caja);
  return boton;
}

// --- INCIDENCIAS DE LA EMT ---
//
// El botón solo aparece si hay algo que contar, y solo cuenta lo que está EN
// CURSO. La API devuelve un arrastre de semanas —hoy, 20 de 21 ya habían
// pasado— así que un contador de "21 avisos" sería ruido puro.
//
// Aun así, la lista completa se enseña al entrar, con el estado de cada una.
// Saber que el desvío de tu línea YA TERMINÓ también es información: explica
// por qué el autobús venía raro esta mañana.
const botonIncidencias = document.getElementById("boton-incidencias");
const vistaIncidenciasLista = document.getElementById("lista-incidencias");
const tituloIncidencias = document.getElementById("titulo-incidencias");
const botonVolverIncidencias = document.getElementById("boton-volver-incidencias");

const ESTADOS_DE_INCIDENCIA = {
  en_curso: { texto: t("avisos.enCurso"), clase: "en-curso" },
  programada: { texto: t("avisos.programada"), clase: "programada" },
  terminada: { texto: t("avisos.terminada"), clase: "terminada" },
  desconocida: { texto: t("avisos.sinFechas"), clase: "desconocida" },
};

let incidenciasCargadas = null;

// De dónde se venía al entrar en incidencias, para que Volver no mande siempre
// al buscador. Mismo criterio que vistaDeOrigen en las llegadas.
let vistaAntesDeIncidencias = "busqueda";

function pintarIncidencias(datos) {
  const enCurso = datos.enCurso;
  const programadas = datos.programadas ?? 0;

  // En curso y programados se cuentan aparte porque no significan lo mismo:
  // uno está pasando y el otro todavía se puede esquivar saliendo antes.
  const partes = [];

  if (enCurso > 0) {
    partes.push(t("avisos.nEnCurso", { n: enCurso }));
  }

  if (programadas > 0) {
    // "1 aviso programado" cuando va solo; si acompaña a los de en curso,
    // basta "1 programado" para no repetir la palabra.
    partes.push(
      partes.length
        ? t("avisos.nProgramados", { n: programadas })
        : t("avisos.nAvisosProgramados", { n: programadas })
    );
  }

  tituloIncidencias.textContent = partes.length
    ? partes.join(" · ")
    : t("avisos.ninguno");

  vistaIncidenciasLista.innerHTML = "";

  // En inglés se avisa de que el texto de cada aviso sigue en español: es
  // el que publican la EMT y Renfe, y una traducción automática podría equivocar una
  // calle o una hora, que es justo lo que importa en un desvío.
  if (t("avisos.enEspanol")) {
    const nota = document.createElement("li");
    nota.className = "incidencias-idioma";
    nota.textContent = t("avisos.enEspanol");
    vistaIncidenciasLista.appendChild(nota);
  }

  datos.incidencias.forEach((incidencia) => {
    const estado = ESTADOS_DE_INCIDENCIA[incidencia.estado] ?? ESTADOS_DE_INCIDENCIA.desconocida;

    const item = document.createElement("li");
    item.className = `incidencia incidencia-${estado.clase}`;

    const cabecera = document.createElement("div");
    cabecera.className = "incidencia-cabecera";

    const marca = document.createElement("span");
    marca.className = "incidencia-estado";
    marca.textContent = estado.texto;
    cabecera.appendChild(marca);

    if (incidencia.desde) {
      const cuando = document.createElement("span");
      cuando.className = "incidencia-fechas";
      // Solo día y hora: el año sobra para algo que dura unas horas.
      cuando.textContent = `${incidencia.desde.slice(0, 5)} · ${incidencia.desde.slice(11, 16)}–${incidencia.hasta.slice(11, 16)}`;
      cabecera.appendChild(cuando);
    }

    const titulo = document.createElement("h3");
    titulo.className = "incidencia-titulo";
    titulo.dir = "auto";
    titulo.textContent = incidencia.titulo;

    const descripcion = document.createElement("p");
    descripcion.className = "incidencia-descripcion";
    descripcion.dir = "auto";
    descripcion.textContent = incidencia.descripcion;

    item.append(cabecera, titulo, descripcion);

    if (incidencia.masInfo) {
      const enlace = document.createElement("a");
      enlace.className = "incidencia-enlace";
      enlace.href = incidencia.masInfo;
      enlace.target = "_blank";
      enlace.rel = "noopener";
      enlace.textContent = t("avisos.verPdf");
      item.appendChild(enlace);
    }

    vistaIncidenciasLista.appendChild(item);
  });
}

// --- AVISOS QUE TE AFECTAN ---
//
// «3 avisos de servicio» salía siempre, afectaran o no, y un aviso que casi
// nunca va contigo se deja de leer. Si alguno toca tus favoritos, el botón
// lo dice («1 aviso en tus líneas · 27») y va en ámbar; si no, se queda
// pero en gris, porque sigue pudiendo interesar y esconderlo sería apostar a
// que el texto se ha leído bien.
//
// La EMT no da las líneas como datos sino dentro del texto: «las líneas 55,
// N16 y N26 trasladan…», «la línea 37 suprime la parada 1381». Se sacan con
// una expresión probada contra sus 49 avisos de diciembre de 2026: solo las
// listas que van justo detrás de «línea(s)», así que el «número 61» de una
// dirección o el «13 de noviembre» de una fecha no cuentan.
const TOKEN_LINEA = "(?:[A-Z]{0,2}\\d{1,3}[A-Z]?|[A-Z]{1,2})";
const LISTA_DE_LINEAS = new RegExp(
  `l[íi]neas?\\s+(${TOKEN_LINEA}(?:\\s*(?:,|y|e)\\s*${TOKEN_LINEA})*)\\b`,
  "g"
);

function lineasDelAviso(aviso) {
  // Los de Renfe ya traen sus líneas como dato (ver cargarIncidencias).
  if (aviso.red === "CERCANIAS") return new Set(aviso.lineas);
  const texto = `${aviso.titulo}. ${aviso.descripcion}`;
  const lineas = new Set();
  for (const lista of texto.matchAll(LISTA_DE_LINEAS)) {
    lista[1].split(/\s*(?:,|\by\b|\be\b)\s*/).forEach((n) => n && lineas.add(n));
  }
  return lineas;
}

function paradasDelAviso(aviso) {
  if (aviso.red === "CERCANIAS") return new Set();
  const texto = `${aviso.titulo}. ${aviso.descripcion}`;
  return new Set([...texto.matchAll(/parada\s+(\d+)/g)].map((m) => m[1]));
}

// Los números de las líneas de una red que te importan: las favoritas y las
// que paran en tus paradas favoritas. Por red y no todas juntas porque los
// números se repiten: la C1 es una circular de la EMT y una línea de
// Cercanías, y un aviso de la una no va con quien usa la otra.
function tusLineas(fuente) {
  const numeros = new Set();
  FAVORITOS.lineas.forEach((id) => {
    const linea = LINEAS_POR_ID.get(id);
    if (linea?.fuente === fuente) numeros.add(linea.numero);
  });
  FAVORITOS.paradas.forEach((id) => {
    lineasDeLaParada(id)
      .filter((linea) => linea.fuente === fuente)
      .forEach((linea) => numeros.add(linea.numero));
  });
  return numeros;
}

function pintarBotonIncidencias() {
  if (!incidenciasCargadas) {
    return;
  }

  const vigentes = incidenciasCargadas.incidencias.filter(
    (aviso) => aviso.estado === "en_curso" || aviso.estado === "programada"
  );

  if (vigentes.length === 0) {
    botonIncidencias.hidden = true;
    return;
  }

  const mias = { EMT: tusLineas("EMT"), CERCANIAS: tusLineas("CERCANIAS") };
  const afectadas = new Set();
  let teAfectan = 0;

  vigentes.forEach((aviso) => {
    const lineas = [...lineasDelAviso(aviso)].filter((n) => mias[aviso.red ?? "EMT"].has(n));
    const parada = [...paradasDelAviso(aviso)].some((n) => FAVORITOS.paradas.has(n));
    if (lineas.length > 0 || parada) {
      teAfectan += 1;
      lineas.forEach((n) => afectadas.add(n));
    }
  });

  botonIncidencias.hidden = false;
  botonIncidencias.classList.toggle("te-afecta", teAfectan > 0);

  if (teAfectan > 0) {
    const numeros = [...afectadas].slice(0, 3).join(", ");
    botonIncidencias.textContent =
      t("avisos.enTusLineas", { n: teAfectan }) +
      (numeros ? ` · ${numeros}` : "");
  } else {
    botonIncidencias.textContent =
      t("avisos.deServicio", { n: vigentes.length });
  }
}

// Los avisos de Renfe de Madrid, de línea y de estación (/cercanias/avisos).
// Los de línea entran en la vista de avisos con los de la EMT; los de estación
// (casi todos ascensores) solo salen en la ficha de su estación, que los trae
// en su propia respuesta: a quien no pasa por Zarzaquemada no le importa su
// ascensor (decisión de Abril, 2026-12-09).
let avisosCercanias = [];

const ORDEN_DE_ESTADO = { en_curso: 0, programada: 1, desconocida: 2, terminada: 3 };

async function cargarIncidencias() {
  // Por separado: que falle una fuente no esconde los avisos de la otra.
  const [emt, renfe] = await Promise.allSettled([
    pedirJson(`${URL_BACKEND}/incidencias`),
    pedirJson(`${URL_BACKEND}/cercanias/avisos`),
  ]);
  if (emt.status === "rejected") console.error("No se pudieron cargar los avisos de la EMT:", emt.reason);
  if (renfe.status === "rejected") console.error("No se pudieron cargar los avisos de Renfe:", renfe.reason);
  if (emt.status === "rejected" && renfe.status === "rejected") return;

  try {
    avisosCercanias = renfe.value?.avisos ?? [];
    const deLinea = avisosCercanias
      .filter((aviso) => aviso.lineas.length > 0)
      .map((aviso) => ({
        titulo: `${t("filtros.cercanias")} ${aviso.lineas.join(", ")}`,
        descripcion: aviso.texto,
        estado: aviso.estado,
        red: "CERCANIAS",
        lineas: aviso.lineas,
      }));
    const incidencias = [...(emt.value?.incidencias ?? []), ...deLinea].sort(
      (a, b) => (ORDEN_DE_ESTADO[a.estado] ?? 9) - (ORDEN_DE_ESTADO[b.estado] ?? 9)
    );
    const cuantas = (estado) => incidencias.filter((i) => i.estado === estado).length;
    incidenciasCargadas = {
      incidencias,
      enCurso: cuantas("en_curso"),
      programadas: cuantas("programada"),
    };

    // El botón cuenta lo que está pasando Y lo que va a pasar; los terminados
    // se quedan fuera. Con cero, la aplicación se calla: un aviso permanente
    // que nunca avisa de nada deja de leerse.
    //
    // Al principio solo contaba los EN CURSO, y el primer día en producción
    // eso dejó inalcanzable una manifestación programada que afectaba a 21
    // líneas: estaba en la lista, pero sin botón no había forma de abrirla.
    // Un corte que todavía puedes esquivar es justo lo que quieres saber
    // esperando en la parada.
    pintarBotonIncidencias();
  } catch (error) {
    // Sin aviso en pantalla: esto es información añadida, y que falle no debe
    // ensuciar el panel de quien solo quiere saber cuándo pasa su autobús.
    console.error("No se pudieron cargar las incidencias:", error);
  }
}

botonIncidencias.addEventListener("click", () => {
  if (!incidenciasCargadas) {
    return;
  }

  const actual = vistaVisibleAhora();

  // Misma guarda que en planos, por si el botón vuelve a salir de la vista de
  // búsqueda algún día.
  if (actual !== "incidencias") {
    vistaAntesDeIncidencias = actual;
  }

  pintarIncidencias(incidenciasCargadas);
  mostrarVista("incidencias");
  subtituloHeader.textContent = t("subtitulo.avisos");
  escribirRuta(RUTAS.avisos());
});

botonVolverIncidencias.addEventListener("click", () => {
  escribirRuta(RUTAS.busqueda());
  mostrarVista(vistaAntesDeIncidencias);
  subtituloHeader.textContent =
    vistaAntesDeIncidencias === "linea"
      ? t("subtitulo.linea")
      : vistaAntesDeIncidencias === "llegadas"
      ? t("subtitulo.llegadas")
      : t("subtitulo.buscar");
});

// Cuál de las vistas se está viendo AHORA. La usan los botones de avisos y de
// planos para saber a dónde tiene que devolver su "Volver".
//
// Mide con getComputedStyle y no con elemento.style, y esa es toda la
// historia: style solo lee el atributo EN LÍNEA, que está vacío hasta que
// mostrarVista() lo escribe la primera vez. Las vistas arrancan ocultas desde
// style.css, así que recién cargada la página "" !== "none" daba verdadero y
// esto contestaba "llegadas" sin que hubiera ninguna parada abierta: pulsar
// Avisos y luego Volver dejaba una ficha de llegadas vacía. Solo fallaba la
// primera vez, porque después ya había estilos en línea que leer.
function vistaVisibleAhora() {
  if (getComputedStyle(vistaLlegadas).display !== "none") return "llegadas";
  if (getComputedStyle(vistaLinea).display !== "none") return "linea";
  if (getComputedStyle(vistaIncidencias).display !== "none") return "incidencias";
  if (getComputedStyle(vistaInformacion).display !== "none") return "informacion";
  if (getComputedStyle(vistaRutaMetro).display !== "none") return "rutaMetro";
  return "busqueda";
}

// El estado inicial se declara aquí, no se deja implícito en el CSS.
//
// Hasta ahora la vista de arranque la decidía style.css (las otras cuatro
// nacen con display:none) y mostrarVista() no llegaba a ejecutarse nunca,
// así que todo lo que esa función ajusta —el subtítulo, y antes los
// filtros— se quedaba como estuviera en el HTML. Es la misma raíz que el
// "Volver" que se quedaba muerto la primera vez: preguntarle al DOM por un
// estado que nadie había escrito todavía.
mostrarVista("busqueda");

cargarIncidencias();

// --- PLANOS Y TARIFAS ---
//
// Información de referencia: lo que no cambia cada diez segundos pero hace
// falta justo cuando no te sabes la red o no sabes qué billete comprar.
//
// TODO SON ENLACES, no copias. Los planos son PDF de entre 1,6 y 6,2 MB y
// pertenecen a Metro y al CRTM: rehospedarlos sería un problema de derechos y
// además obligaría a rehacerlo con cada versión nueva. Se enlaza a los
// canales oficiales, que ya están declarados en la página de privacidad.
//
// EL PESO SE DICE SIEMPRE. Seis megas en la calle, con datos móviles, no es
// un detalle: es la diferencia entre abrirlo y arrepentirse. Medido con curl,
// no estimado.
//
// OJO con los nombres de archivo: "planometrocartografico_mar2026.pdf" lleva
// la fecha dentro, así que ese enlace caducará cuando publiquen el siguiente.
// Los otros dos tienen nombre estable. Si uno deja de responder, el arreglo
// es ir a la página de planos de Metro y coger la URL nueva.
const PLANOS = [
  {
    titulo: { es: "Plano de Metro y Metro Ligero", en: "Metro and Light Rail map", fr: "Plan du Metro et du Metro Ligero", it: "Mappa di Metro e Metro Ligero", pt: "Mapa do Metro e do Metro Ligero", de: "Netzplan für Metro und Metro Ligero", "zh-Hans": "Metro 和 Metro Ligero 线路图", pl: "Mapa Metro i Metro Ligero", ja: "Metro・Metro Ligero路線図", nl: "Kaart van Metro en Metro Ligero", ko: "Metro 및 Metro Ligero 노선도", ro: "Harta Metro și Metro Ligero", ar: "خريطة Metro وMetro Ligero" },
    detalle: { es: "El esquemático de toda la red, con las zonas tarifarias", en: "Diagram of the whole network, with the fare zones", fr: "Le schéma de tout le réseau, avec les zones tarifaires", it: "Schema di tutta la rete, con le zone tariffarie", pt: "Esquema de toda a rede, com as zonas tarifárias", de: "Das gesamte Netz mit den Tarifzonen", "zh-Hans": "全网示意图，标有票价分区", pl: "Schemat całej sieci ze strefami taryfowymi", ja: "運賃ゾーン付きの全体路線図", nl: "Schema van het hele netwerk, met de tariefzones", ko: "요금 구역이 표시된 전체 노선도", ro: "Schema întregii rețele, cu zonele tarifare", ar: "مخطط الشبكة بالكامل مع مناطق التعرفة" },
    peso: "PDF · 6,2 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/planoesquematico_0.pdf",
  },
  {
    titulo: { es: "Plano de Metro sobre callejero", en: "Metro map on the street map", fr: "Plan du Metro sur le plan des rues", it: "Mappa del Metro su stradario", pt: "Mapa do Metro sobre a rede de ruas", de: "Metroplan mit Stadtkarte", "zh-Hans": "Metro 街道线路图", pl: "Metro na planie miasta", ja: "市街地図付きMetro路線図", nl: "Metrokaart op de plattegrond", ko: "시가지 지도 위의 Metro 노선도", ro: "Harta Metro pe planul străzilor", ar: "خريطة Metro فوق خريطة الشوارع" },
    detalle: { es: "Las mismas líneas, pero situadas sobre el mapa de la ciudad", en: "The same lines, placed on the city map", fr: "Les mêmes lignes, placées sur le plan de la ville", it: "Le stesse linee sulla mappa della città", pt: "As mesmas linhas sobre o mapa da cidade", de: "Dieselben Linien auf dem Stadtplan", "zh-Hans": "在城市地图上标出相同线路", pl: "Te same linie na mapie ulic", ja: "同じ路線を市街地図上に表示", nl: "Dezelfde lijnen op de stadsplattegrond", ko: "같은 노선을 시가지 지도에 표시", ro: "Aceleași linii pe harta orașului", ar: "الخطوط نفسها على خريطة المدينة" },
    peso: "PDF · 3,6 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/planometrocartografico_mar2026.pdf",
  },
  {
    titulo: { es: "Plano turístico", en: "Tourist map", fr: "Plan touristique", it: "Mappa turistica", pt: "Mapa turístico", de: "Touristenplan", "zh-Hans": "旅游地图", pl: "Mapa turystyczna", ja: "観光マップ", nl: "Toeristenkaart", ko: "관광 지도", ro: "Hartă turistică", ar: "خريطة سياحية" },
    detalle: { es: "Con los museos y las zonas de interés señalados", en: "With museums and places of interest marked", fr: "Avec les musées et les lieux d’intérêt indiqués", it: "Con musei e luoghi di interesse segnalati", pt: "Com museus e locais de interesse assinalados", de: "Mit Museen und Sehenswürdigkeiten", "zh-Hans": "标有博物馆和景点", pl: "Z zaznaczonymi muzeami i atrakcjami", ja: "美術館や観光スポットを掲載", nl: "Met musea en bezienswaardigheden", ko: "박물관과 명소 표시", ro: "Cu muzee și obiective turistice marcate", ar: "توضح المتاحف والأماكن السياحية" },
    peso: "PDF · 1,6 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/Planoturistico.pdf",
  },
  {
    titulo: { es: "Planos de autobuses urbanos (EMT)", en: "City bus maps (EMT)", fr: "Plans des bus urbains (EMT)", it: "Mappe dei bus urbani (EMT)", pt: "Mapas dos autocarros urbanos (EMT)", de: "Stadtbuspläne (EMT)", "zh-Hans": "市区公交线路图（EMT）", pl: "Mapy autobusów miejskich (EMT)", ja: "市内バス路線図（EMT）", nl: "Kaarten van de stadsbussen (EMT)", ko: "시내버스 노선도 (EMT)", ro: "Hărți ale autobuzelor urbane (EMT)", ar: "خرائط حافلات المدينة (EMT)" },
    detalle: { es: "La red de la EMT, en la web del Consorcio", en: "The EMT network, on the Consorcio's website", fr: "Le réseau de l’EMT, sur le site du Consorcio", it: "La rete EMT sul sito del Consorcio", pt: "A rede da EMT, no site do Consorcio", de: "Das EMT-Netz auf der Website des Consorcio", "zh-Hans": "马德里交通联盟网站上的 EMT 公交网络", pl: "Sieć EMT na stronie Consorcio", ja: "ConsorcioのサイトにあるEMT路線網", nl: "Het EMT-netwerk op de website van Consorcio", ko: "Consorcio 웹사이트의 EMT 노선망", ro: "Rețeaua EMT, pe site-ul Consorcio", ar: "شبكة EMT على موقع Consorcio" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/autobuses-emt/planos/",
  },
  {
    titulo: { es: "Planos de autobuses interurbanos", en: "Intercity bus maps", fr: "Plans des bus interurbains", it: "Mappe dei bus extraurbani", pt: "Mapas dos autocarros interurbanos", de: "Regionalbuspläne", "zh-Hans": "城际公交线路图", pl: "Mapy autobusów podmiejskich", ja: "郊外バス路線図", nl: "Kaarten van de streekbussen", ko: "광역버스 노선도", ro: "Hărți ale autobuzelor interurbane", ar: "خرائط حافلات الضواحي" },
    detalle: { es: "Los verdes, los que salen de Madrid", en: "The green buses that leave Madrid", fr: "Les bus verts qui sortent de Madrid", it: "I bus verdi che escono da Madrid", pt: "Os verdes, que saem de Madrid", de: "Die grünen Busse, die aus Madrid hinausfahren", "zh-Hans": "驶出马德里市区的绿色公交车", pl: "Zielone autobusy kursujące poza Madryt", ja: "マドリード市外へ向かう緑色のバス", nl: "De groene bussen die Madrid uit rijden", ko: "마드리드 시외로 가는 초록색 버스", ro: "Autobuzele verzi care ies din Madrid", ar: "الحافلات الخضراء التي تتجه خارج مدريد" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/autobuses-interurbanos/planos/",
  },
  {
    titulo: { es: "Plano de Cercanías", en: "Cercanías commuter rail map", fr: "Plan des trains de banlieue Cercanías", it: "Mappa di Cercanías", pt: "Mapa de Cercanías", de: "Cercanías-Netzplan", "zh-Hans": "Cercanías 线路图", pl: "Mapa Cercanías", ja: "Cercanías路線図", nl: "Kaart van Cercanías", ko: "Cercanías 노선도", ro: "Harta Cercanías", ar: "خريطة Cercanías" },
    detalle: { es: "La red de trenes de cercanías de Renfe", en: "Renfe's commuter rail network", fr: "Le réseau de trains de banlieue de la Renfe", it: "La rete ferroviaria suburbana di Renfe", pt: "A rede de comboios suburbanos da Renfe", de: "Das Nahverkehrsnetz von Renfe", "zh-Hans": "Renfe 市郊铁路网络", pl: "Sieć kolei podmiejskiej Renfe", ja: "Renfeの近郊鉄道網", nl: "Het voorstadsspoornet van Renfe", ko: "Renfe의 통근 철도 노선망", ro: "Rețeaua feroviară suburbană Renfe", ar: "شبكة قطارات الضواحي التابعة لـ Renfe" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/cercanias-renfe/planos/",
  },
  {
    titulo: { es: "Planos por municipio", en: "Maps by town", fr: "Plans par commune", it: "Mappe per comune", pt: "Mapas por município", de: "Pläne nach Gemeinde", "zh-Hans": "各市镇交通图", pl: "Mapy według gmin", ja: "自治体別の路線図", nl: "Kaarten per gemeente", ko: "지자체별 노선도", ro: "Hărți pe localități", ar: "خرائط حسب البلدية" },
    detalle: { es: "El transporte de un municipio concreto, en un solo plano", en: "Transport in one town, on a single map", fr: "Les transports d’une commune, sur un seul plan", it: "I trasporti di un comune su un’unica mappa", pt: "Os transportes de cada município num só mapa", de: "Der Nahverkehr einer Gemeinde auf einem einzigen Plan", "zh-Hans": "一张图查看某个市镇的公共交通", pl: "Transport w danej gminie na jednej mapie", ja: "自治体ごとの公共交通を1枚の地図に掲載", nl: "Het openbaar vervoer in een gemeente op één kaart", ko: "한 장의 지도에서 지자체별 대중교통 보기", ro: "Transportul din fiecare localitate pe o singură hartă", ar: "النقل العام في البلدية على خريطة واحدة" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/info-por-municipio/planos",
  },
];

// Los precios salen del BOCM del 31-12-2025, que es la fuente oficial, y
// están cruzados con la nota de prensa de la Comunidad de Madrid: las dos
// coinciden en los abonos, en el de 10 viajes y en la Tarjeta Azul.
//
// LLEVAN FECHA A LA VISTA A PROPÓSITO. Cambian al menos una vez al año —en
// 2025 cambiaron dos veces— y aquí no hay forma de enterarse solo. Un precio
// viejo sin fecha es una mentira; con la fecha delante, sigue informando.
// Al actualizarlos hay que tocar también "info.vigencia" en textos.js.

const TARIFAS = [
  {
    grupo: { es: "Un viaje suelto", en: "Single ticket", fr: "Un trajet simple", it: "Biglietto singolo", pt: "Bilhete simples", de: "Einzelfahrt", "zh-Hans": "单程票", pl: "Bilet jednorazowy", ja: "片道きっぷ", nl: "Enkele rit", ko: "1회권", ro: "O călătorie", ar: "تذكرة رحلة واحدة" },
    filas: [
      { que: { es: "Autobús de la EMT", en: "EMT city bus", fr: "Bus urbain de l’EMT", it: "Bus urbano EMT", pt: "Autocarro da EMT", de: "Stadtbus der EMT", "zh-Hans": "EMT 公交", pl: "Autobus EMT", ja: "EMTのバス", nl: "EMT-bus", ko: "EMT 버스", ro: "Autobuz EMT", ar: "حافلة EMT" }, precio: "1,50 €" },
      { que: { es: "Metro, zona A", en: "Metro, zone A", fr: "Metro, zone A", it: "Metro, zona A", pt: "Metro, zona A", de: "Metro, Zone A", "zh-Hans": "Metro A 区", pl: "Metro, strefa A", ja: "Metro、ゾーンA", nl: "Metro, zone A", ko: "Metro A 구역", ro: "Metro, zona A", ar: "Metro، المنطقة A" }, precio: "1,50 € a 2,00 €", nota: { es: "según cuántas estaciones", en: "depending on the number of stations", fr: "selon le nombre de stations", it: "in base al numero di stazioni", pt: "consoante o número de estações", de: "je nach Anzahl der Stationen", "zh-Hans": "视乘坐站数而定", pl: "zależnie od liczby stacji", ja: "利用駅数によって異なります", nl: "afhankelijk van het aantal stations", ko: "이용하는 역 수에 따라 다름", ro: "în funcție de numărul de stații", ar: "حسب عدد المحطات" } },
      { que: { es: "Metro + Metro Ligero (combinado)", en: "Metro + Light Rail (combined)", fr: "Metro + Metro Ligero (combiné)", it: "Metro + Metro Ligero (combinato)", pt: "Metro + Metro Ligero (combinado)", de: "Metro + Metro Ligero (Kombiticket)", "zh-Hans": "Metro + Metro Ligero（联票）", pl: "Metro + Metro Ligero (bilet łączony)", ja: "Metro + Metro Ligero（共通きっぷ）", nl: "Metro + Metro Ligero (combinatiekaartje)", ko: "Metro + Metro Ligero (통합권)", ro: "Metro + Metro Ligero (bilet combinat)", ar: "Metro وMetro Ligero (تذكرة مشتركة)" }, precio: "3,00 €" },
      { que: { es: "Autobús interurbano", en: "Intercity bus", fr: "Bus interurbain", it: "Bus extraurbano", pt: "Autocarro interurbano", de: "Regionalbus", "zh-Hans": "城际公交", pl: "Autobus podmiejski", ja: "郊外バス", nl: "Streekbus", ko: "광역버스", ro: "Autobuz interurban", ar: "حافلة الضواحي" }, precio: "1,50 € a 3,00 €", nota: { es: "según las zonas que cruces", en: "depending on the zones you cross", fr: "selon les zones traversées", it: "in base alle zone attraversate", pt: "consoante as zonas atravessadas", de: "je nach durchfahrenen Tarifzonen", "zh-Hans": "视途经的票价分区而定", pl: "zależnie od stref na trasie", ja: "通過するゾーンによって異なります", nl: "afhankelijk van de zones op je route", ko: "통과하는 구역에 따라 다름", ro: "în funcție de zonele traversate", ar: "حسب المناطق التي تمر بها" } },
      { que: { es: "Exprés Aeropuerto (EMT)", en: "Airport Express (EMT)", fr: "Exprés Aeropuerto (EMT)", it: "Exprés Aeropuerto (EMT)", pt: "Exprés Aeropuerto (EMT)", de: "Exprés Aeropuerto (EMT)", "zh-Hans": "Exprés Aeropuerto（EMT）", pl: "Exprés Aeropuerto (EMT)", ja: "Exprés Aeropuerto（EMT）", nl: "Exprés Aeropuerto (EMT)", ko: "Exprés Aeropuerto (EMT)", ro: "Exprés Aeropuerto (EMT)", ar: "Exprés Aeropuerto (EMT)" }, precio: "5,00 €" },
    ],
  },
  {
    grupo: { es: "Diez viajes", en: "Ten trips", fr: "Dix trajets", it: "Dieci viaggi", pt: "Dez viagens", de: "Zehn Fahrten", "zh-Hans": "十次票", pl: "Dziesięć przejazdów", ja: "10回券", nl: "Tien ritten", ko: "10회권", ro: "Zece călătorii", ar: "عشر رحلات" },
    filas: [
      { que: { es: "Metro zona A, EMT y ML1", en: "Metro zone A, EMT and ML1", fr: "Metro zone A, EMT et ML1", it: "Metro zona A, EMT e ML1", pt: "Metro zona A, EMT e ML1", de: "Metro Zone A, EMT und ML1", "zh-Hans": "Metro A 区、EMT 和 ML1", pl: "Metro w strefie A, EMT i ML1", ja: "MetroのゾーンA、EMT、ML1", nl: "Metro zone A, EMT en ML1", ko: "Metro A 구역, EMT 및 ML1", ro: "Metro zona A, EMT și ML1", ar: "Metro في المنطقة A وEMT وML1" }, precio: "7,30 €", nota: { es: "el antiguo Metrobús", en: "the former Metrobús", fr: "l’ancien Metrobús", it: "l’ex Metrobús", pt: "o antigo Metrobús", de: "früher Metrobús", "zh-Hans": "原 Metrobús", pl: "dawny Metrobús", ja: "旧Metrobús", nl: "voorheen Metrobús", ko: "이전 명칭 Metrobús", ro: "fostul Metrobús", ar: "المعروفة سابقًا باسم Metrobús" } },
      { que: { es: "MetroEste, MetroNorte y MetroSur", en: "MetroEste, MetroNorte and MetroSur", fr: "MetroEste, MetroNorte et MetroSur", it: "MetroEste, MetroNorte e MetroSur", pt: "MetroEste, MetroNorte e MetroSur", de: "MetroEste, MetroNorte und MetroSur", "zh-Hans": "MetroEste、MetroNorte 和 MetroSur", pl: "MetroEste, MetroNorte i MetroSur", ja: "MetroEste、MetroNorte、MetroSur", nl: "MetroEste, MetroNorte en MetroSur", ko: "MetroEste, MetroNorte 및 MetroSur", ro: "MetroEste, MetroNorte și MetroSur", ar: "MetroEste وMetroNorte وMetroSur" }, precio: "6,70 €" },
      { que: { es: "Combinado Metro", en: "Metro combined", fr: "Combiné Metro", it: "Biglietto combinato Metro", pt: "Combinado Metro", de: "Metro-Kombiticket", "zh-Hans": "Metro 联票", pl: "Bilet łączony Metro", ja: "Metro共通きっぷ", nl: "Metro-combinatiekaartje", ko: "Metro 통합권", ro: "Bilet combinat Metro", ar: "تذكرة Metro المشتركة" }, precio: "10,90 €" },
    ],
  },
  {
    grupo: { es: "Abono de 30 días", en: "30-day pass", fr: "Abonnement 30 jours", it: "Abbonamento di 30 giorni", pt: "Passe de 30 dias", de: "30-Tage-Abo", "zh-Hans": "30 天通票", pl: "Bilet 30-dniowy", ja: "30日間定期券", nl: "30-dagenabonnement", ko: "30일 정기권", ro: "Abonament pentru 30 de zile", ar: "اشتراك لمدة 30 يومًا" },
    filas: [
      { que: { es: "Zona A", en: "Zone A", fr: "Zone A", it: "Zona A", pt: "Zona A", de: "Zone A", "zh-Hans": "A 区", pl: "Strefa A", ja: "ゾーンA", nl: "Zone A", ko: "A 구역", ro: "Zona A", ar: "المنطقة A" }, precio: "32,70 €" },
      { que: { es: "Zona B1", en: "Zone B1", fr: "Zone B1", it: "Zona B1", pt: "Zona B1", de: "Zone B1", "zh-Hans": "B1 区", pl: "Strefa B1", ja: "ゾーンB1", nl: "Zone B1", ko: "B1 구역", ro: "Zona B1", ar: "المنطقة B1" }, precio: "38,20 €" },
      { que: { es: "Zona B2", en: "Zone B2", fr: "Zone B2", it: "Zona B2", pt: "Zona B2", de: "Zone B2", "zh-Hans": "B2 区", pl: "Strefa B2", ja: "ゾーンB2", nl: "Zone B2", ko: "B2 구역", ro: "Zona B2", ar: "المنطقة B2" }, precio: "43,20 €" },
      { que: { es: "Zonas B3, C1 y C2", en: "Zones B3, C1 and C2", fr: "Zones B3, C1 et C2", it: "Zone B3, C1 e C2", pt: "Zonas B3, C1 e C2", de: "Zonen B3, C1 und C2", "zh-Hans": "B3、C1 和 C2 区", pl: "Strefy B3, C1 i C2", ja: "ゾーンB3、C1、C2", nl: "Zones B3, C1 en C2", ko: "B3, C1 및 C2 구역", ro: "Zonele B3, C1 și C2", ar: "المناطق B3 وC1 وC2" }, precio: "49,20 €" },
      { que: { es: "Abono Joven, hasta 25 años", en: "Youth pass, up to age 25", fr: "Abono Joven, jusqu’à 25 ans", it: "Abono Joven, fino a 25 anni", pt: "Abono Joven, até aos 25 anos", de: "Abono Joven, bis 25 Jahre", "zh-Hans": "Abono Joven（25 岁及以下）", pl: "Abono Joven, do 25. roku życia włącznie", ja: "Abono Joven（25歳まで）", nl: "Abono Joven, tot en met 25 jaar", ko: "Abono Joven (만 25세 이하)", ro: "Abono Joven, până la 25 de ani inclusiv", ar: "Abono Joven، حتى سن 25 عامًا" }, precio: "10,00 €", nota: { es: "cualquier zona", en: "any zone", fr: "toutes zones", it: "tutte le zone", pt: "qualquer zona", de: "alle Zonen", "zh-Hans": "所有分区", pl: "dowolna strefa", ja: "全ゾーン", nl: "alle zones", ko: "모든 구역", ro: "orice zonă", ar: "جميع المناطق" } },
      { que: { es: "Tarjeta Azul", en: "Tarjeta Azul (Blue Card)", fr: "Tarjeta Azul (carte bleue)", it: "Tarjeta Azul", pt: "Tarjeta Azul", de: "Tarjeta Azul", "zh-Hans": "Tarjeta Azul", pl: "Tarjeta Azul", ja: "Tarjeta Azul", nl: "Tarjeta Azul", ko: "Tarjeta Azul", ro: "Tarjeta Azul", ar: "Tarjeta Azul" }, precio: "3,70 €" },
    ],
  },
  {
    grupo: { es: "Gratis", en: "Free", fr: "Gratuit", it: "Gratis", pt: "Grátis", de: "Kostenlos", "zh-Hans": "免费", pl: "Bezpłatnie", ja: "無料", nl: "Gratis", ko: "무료", ro: "Gratuit", ar: "مجاني" },
    filas: [
      { que: { es: "De 7 a 14 años", en: "Ages 7 to 14", fr: "De 7 à 14 ans", it: "Da 7 a 14 anni", pt: "Dos 7 aos 14 anos", de: "7 bis 14 Jahre", "zh-Hans": "7 至 14 岁", pl: "Wiek od 7 do 14 lat", ja: "7〜14歳", nl: "Van 7 tot en met 14 jaar", ko: "만 7~14세", ro: "Între 7 și 14 ani", ar: "من 7 إلى 14 عامًا" }, precio: "0 €" },
      { que: { es: "Menores de 7 años", en: "Under 7", fr: "Moins de 7 ans", it: "Sotto i 7 anni", pt: "Menores de 7 anos", de: "Unter 7 Jahren", "zh-Hans": "7 岁以下", pl: "Dzieci poniżej 7 lat", ja: "7歳未満", nl: "Jonger dan 7 jaar", ko: "만 7세 미만", ro: "Sub 7 ani", ar: "دون 7 أعوام" }, precio: "0 €" },
    ],
  },
];

const ENLACES_DE_TARIFAS = [
  {
    titulo: { es: "Todos los precios, en el CRTM", en: "All prices, on the CRTM website", fr: "Tous les prix, sur le site du CRTM", it: "Tutti i prezzi sul sito del CRTM", pt: "Todos os preços, no site do CRTM", de: "Alle Preise beim CRTM", "zh-Hans": "CRTM 完整票价", pl: "Wszystkie ceny na stronie CRTM", ja: "CRTMの全運賃", nl: "Alle tarieven bij CRTM", ko: "CRTM 전체 요금", ro: "Toate tarifele, pe site-ul CRTM", ar: "الأسعار الكاملة لدى CRTM" },
    detalle: { es: "Incluye familias numerosas, discapacidad y el resto de zonas", en: "Includes large families, disability and the other zones", fr: "Avec familles nombreuses, handicap et les autres zones", it: "Include famiglie numerose, disabilità e le altre zone", pt: "Inclui famílias numerosas, pessoas com deficiência e as restantes zonas", de: "Auch für kinderreiche Familien, Menschen mit Behinderung und weitere Tarifzonen", "zh-Hans": "含多子女家庭、残障人士及其他分区的票价", pl: "Także dla rodzin wielodzietnych, osób z niepełnosprawnościami i pozostałych stref", ja: "多子世帯、障害のある方、その他のゾーンの運賃も掲載", nl: "Ook voor grote gezinnen, mensen met een beperking en de overige zones", ko: "다자녀 가구, 장애인 및 기타 구역 요금 포함", ro: "Include și tarifele pentru familii numeroase, persoane cu dizabilități și alte zone", ar: "يشمل الأسر الكبيرة والأشخاص ذوي الإعاقة وبقية المناطق" },
    url: "https://www.crtm.es/billetes-y-tarifas/",
  },
  {
    titulo: { es: "La tarifa oficial (BOCM)", en: "The official fares (BOCM)", fr: "Les tarifs officiels (BOCM)", it: "Le tariffe ufficiali (BOCM)", pt: "As tarifas oficiais (BOCM)", de: "Offizieller Tarif (BOCM)", "zh-Hans": "官方票价（BOCM）", pl: "Oficjalna taryfa (BOCM)", ja: "公式運賃（BOCM）", nl: "Het officiële tarief (BOCM)", ko: "공식 요금 (BOCM)", ro: "Tariful oficial (BOCM)", ar: "التعرفة الرسمية (BOCM)" },
    detalle: { es: "El boletín del que salen estas cifras", en: "The official bulletin these prices come from (in Spanish)", fr: "Le bulletin officiel d’où viennent ces prix (en espagnol)", it: "Il bollettino ufficiale da cui provengono questi prezzi", pt: "O boletim oficial em que estes preços foram publicados", de: "Das Amtsblatt, in dem diese Preise veröffentlicht wurden", "zh-Hans": "公布这些票价的官方公报", pl: "Dziennik urzędowy, w którym ogłoszono ceny", ja: "この運賃を掲載した官報", nl: "Het publicatieblad waarin deze tarieven staan", ko: "요금이 게재된 관보", ro: "Buletinul oficial în care sunt publicate tarifele", ar: "الجريدة الرسمية التي نُشرت فيها الأسعار" },
    peso: "PDF · 0,15 MB",
    url: "https://www.crtm.es/media/s1qi0nmo/bocm-20251231-precios_transporte.pdf",
  },
];

// Precios y pesos se escriben una vez, en formato español («1,50 €»,
// «6,2 MB»), y se adaptan al leerlos. En inglés cambian el separador decimal
// y la posición del euro. Francés, italiano, alemán y polaco conservan la coma y el euro al
// final; el separador del intervalo se adapta al idioma.
function cifraEnIdioma(texto) {
  if (IDIOMA === "fr" && texto) return texto.replace(/ a (\d)/g, " à $1").replace(" MB", " Mo");
  if ((IDIOMA === "it" || IDIOMA === "pl" || IDIOMA === "ro") && texto) return texto.replace(/€ a (\d)/g, "€ – $1");
  if (IDIOMA === "nl" && texto) return texto.replace(/€ a (\d)/g, "€ tot $1").replace(/([\d,]+) €/g, "€ $1");
  if (IDIOMA === "de" && texto) return texto.replace(/€ a (\d)/g, "€ bis $1");
  if (IDIOMA === "zh-Hans" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€ 至 $1");
  }
  if (IDIOMA === "ja" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€〜$1");
  }
  if (IDIOMA === "ko" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€ ~ $1");
  }
  if (IDIOMA === "ar" && texto) {
    return texto
      .replace(/€ a (\d)/g, "€ إلى $1")
      .replace(/\d+(?:,\d+)? €/g, "\u2066$&\u2069");
  }
  if (IDIOMA !== "en" || !texto) return texto;
  return texto
    .replace(/(\d+),(\d+) €/g, "€$1.$2")
    .replace(/(\d+) €/g, "€$1")
    .replace(/(\d),(\d)/g, "$1.$2")
    .replace(/ a €/g, " to €");
}

// Las fuentes de lo que se afirma sobre accesibilidad. Van enlazadas porque
// son afirmaciones sobre accesibilidad y quien dependa de ellas tiene derecho
// a comprobarlas, no a creerme.
const ENLACES_DE_ACCESIBILIDAD = [
  {
    titulo: { es: "Accesibilidad en el transporte público", en: "Public transport accessibility", fr: "Accessibilité des transports publics", it: "Accessibilità del trasporto pubblico", pt: "Acessibilidade nos transportes públicos", de: "Barrierefreiheit im Nahverkehr", "zh-Hans": "公共交通无障碍信息", pl: "Dostępność transportu publicznego", ja: "公共交通のバリアフリー情報", nl: "Toegankelijkheid van het openbaar vervoer", ko: "대중교통의 교통약자 편의", ro: "Accesibilitatea transportului public", ar: "إتاحة الوصول في النقل العام" },
    detalle: { es: "Comunidad de Madrid: flota de autobuses interurbanos 100% accesible", en: "Comunidad de Madrid: 100% accessible interurban bus fleet", fr: "Comunidad de Madrid : flotte de bus interurbains 100 % accessible", it: "Comunidad de Madrid: flotta di bus extraurbani interamente accessibile", pt: "Comunidad de Madrid: frota de autocarros interurbanos 100% acessível", de: "Comunidad de Madrid: Alle Regionalbusse sind barrierefrei", "zh-Hans": "据马德里自治区政府，所有城际公交车均提供无障碍设施", pl: "Według władz Wspólnoty Madrytu wszystkie autobusy podmiejskie są dostępne", ja: "マドリード州によると、郊外バスは全車両がバリアフリー対応", nl: "Regio Madrid: alle streekbussen zijn toegankelijk", ko: "마드리드 지방정부에 따르면 모든 광역버스 차량 이용 가능", ro: "Comunitatea Madrid: toate autobuzele interurbane sunt accesibile", ar: "بحسب إقليم مدريد، جميع حافلات الضواحي مهيأة" },
    url: "https://www.comunidad.madrid/transporte/accesibilidad-transporte-publico",
  },
  {
    titulo: { es: "Accesibilidad de Metro de Madrid", en: "Madrid Metro accessibility", fr: "Accessibilité du Metro de Madrid", it: "Accessibilità di Metro de Madrid", pt: "Acessibilidade do Metro de Madrid", de: "Barrierefreiheit bei Metro de Madrid", "zh-Hans": "Metro de Madrid 无障碍信息", pl: "Dostępność Metro de Madrid", ja: "Metro de Madridのバリアフリー", nl: "Toegankelijkheid van Metro de Madrid", ko: "Metro de Madrid의 교통약자 편의", ro: "Accesibilitate la Metro de Madrid", ar: "إتاحة الوصول في Metro de Madrid" },
    detalle: { es: "La lista oficial de estaciones, de donde salen los distintivos", en: "The official list of stations the badges come from", fr: "La liste officielle des stations, source des pictogrammes", it: "L’elenco ufficiale delle stazioni da cui provengono le indicazioni di accessibilità", pt: "Lista oficial de estações usada para as indicações de acessibilidade", de: "Die offizielle Stationsliste, auf der die Kennzeichnungen beruhen", "zh-Hans": "无障碍标识所依据的官方车站名单", pl: "Oficjalna lista stacji, na której oparto oznaczenia", ja: "バリアフリー表示の根拠となる公式駅リスト", nl: "De officiële lijst van stations waarop de aanduidingen zijn gebaseerd", ko: "편의시설 표시에 사용한 공식 역 목록", ro: "Lista oficială a stațiilor folosită pentru marcajele de accesibilitate", ar: "القائمة الرسمية للمحطات التي تستند إليها رموز الإتاحة" },
    url: "https://www.metromadrid.es/es/accesibilidad",
  },
  {
    titulo: { es: "Plano de Cercanías Madrid (Renfe)", en: "Cercanías Madrid map (Renfe)", fr: "Plan des Cercanías de Madrid (Renfe)", it: "Mappa di Cercanías Madrid (Renfe)", pt: "Mapa de Cercanías Madrid (Renfe)", de: "Netzplan für Cercanías Madrid (Renfe)", "zh-Hans": "Cercanías Madrid 线路图（Renfe）", pl: "Mapa Cercanías Madrid (Renfe)", ja: "Cercanías Madrid路線図（Renfe）", nl: "Kaart van Cercanías Madrid (Renfe)", ko: "Cercanías Madrid 노선도 (Renfe)", ro: "Harta Cercanías Madrid (Renfe)", ar: "خريطة Cercanías Madrid (Renfe)" },
    detalle: { es: "Enero de 2025, con las estaciones accesibles marcadas", en: "January 2025, with accessible stations marked", fr: "Janvier 2025, avec les stations accessibles indiquées", it: "Gennaio 2025, con le stazioni accessibili segnalate", pt: "Janeiro de 2025, com as estações acessíveis assinaladas", de: "Januar 2025, mit Kennzeichnung barrierefreier Stationen", "zh-Hans": "2025 年 1 月版，标出无障碍车站", pl: "Wydanie ze stycznia 2025 r. z oznaczonymi dostępnymi stacjami", ja: "2025年1月版。バリアフリー対応駅を掲載", nl: "Januari 2025, met aanduiding van toegankelijke stations", ko: "2025년 1월판, 교통약자 이용 가능 역 표시", ro: "Ediția din ianuarie 2025, cu stațiile accesibile marcate", ar: "طبعة يناير 2025، توضح المحطات المهيأة" },
    peso: "PDF · 1,8 MB",
    url: "https://www.renfe.com/content/dam/renfe/es/Viajeros/Secciones/Cercanias/Mapas/2025/Mapa_Madrid_Cercanias.pdf",
  },
  {
    titulo: { es: "Accesibilidad de la EMT", en: "EMT accessibility", fr: "Accessibilité de l’EMT", it: "Accessibilità dell’EMT", pt: "Acessibilidade da EMT", de: "Barrierefreiheit bei der EMT", "zh-Hans": "EMT 无障碍信息", pl: "Dostępność EMT", ja: "EMTのバリアフリー", nl: "Toegankelijkheid van EMT", ko: "EMT의 교통약자 편의", ro: "Accesibilitatea EMT", ar: "إتاحة الوصول في EMT" },
    detalle: { es: "Flota, rampas y medidas para personas con movilidad reducida", en: "Fleet, ramps and measures for people with reduced mobility", fr: "Flotte, rampes et mesures pour les personnes à mobilité réduite", it: "Flotta, rampe e misure per le persone a mobilità ridotta", pt: "Frota, rampas e medidas para pessoas com mobilidade reduzida", de: "Fahrzeuge, Rampen und Hilfen für Menschen mit eingeschränkter Mobilität", "zh-Hans": "车辆、坡道及行动不便人士的辅助措施", pl: "Pojazdy, pochylnie i udogodnienia dla osób o ograniczonej mobilności", ja: "車両、スロープ、移動に不自由のある方への対応", nl: "Bussen, oprijplaten en voorzieningen voor mensen met beperkte mobiliteit", ko: "차량, 경사판 및 이동이 불편한 승객을 위한 지원", ro: "Vehicule, rampe și facilități pentru persoane cu mobilitate redusă", ar: "المركبات والمنحدرات وتجهيزات الركاب محدودي الحركة" },
    url: "https://www.emtmadrid.es/Empresa/RSC/Accesibilidad",
  },
  {
    titulo: { es: "NaviLens en las paradas de la EMT", en: "NaviLens at EMT stops", fr: "NaviLens aux arrêts de l’EMT", it: "NaviLens alle fermate EMT", pt: "NaviLens nas paragens da EMT", de: "NaviLens an den EMT-Haltestellen", "zh-Hans": "EMT 站点的 NaviLens", pl: "NaviLens na przystankach EMT", ja: "EMT停留所のNaviLens", nl: "NaviLens bij EMT-haltes", ko: "EMT 정류장의 NaviLens", ro: "NaviLens în stațiile EMT", ar: "NaviLens في محطات EMT" },
    detalle: { es: "La nota que anunció el despliegue, de marzo de 2023", en: "The March 2023 announcement of the rollout", fr: "L’annonce du déploiement, de mars 2023", it: "Il comunicato di lancio, di marzo 2023", pt: "O comunicado de lançamento, de março de 2023", de: "Mitteilung zur Einführung vom März 2023", "zh-Hans": "2023 年 3 月发布的启用公告", pl: "Komunikat z marca 2023 r. o wdrożeniu", ja: "2023年3月の導入発表", nl: "De aankondiging van de invoering uit maart 2023", ko: "2023년 3월 도입 발표", ro: "Anunțul lansării din martie 2023", ar: "إعلان الإطلاق في مارس 2023" },
    url: "https://www.emtmadrid.es/Noticias/EMT-instala-codigos-NaviLens-en-sus-paradas-para-m.aspx",
  },
];

const botonInformacion = document.getElementById("boton-informacion");
const contenidoInformacion = document.getElementById("contenido-informacion");
const botonVolverInformacion = document.getElementById("boton-volver-informacion");

let vistaAntesDeInformacion = "busqueda";

// Se pinta una sola vez y se reutiliza: son datos fijos, no hay nada que
// refrescar y volver a construir el DOM en cada visita no aporta nada.
let informacionPintada = false;

function crearEnlaceExterno({ titulo, detalle, peso, url }) {
  const item = document.createElement("li");
  item.className = "ficha-enlace";

  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.target = "_blank";
  // noopener siempre que se abre en pestaña nueva: sin él, la página de
  // destino recibe una referencia a la nuestra por window.opener.
  enlace.rel = "noopener";

  const texto = document.createElement("span");
  texto.className = "ficha-texto";

  const nombre = document.createElement("span");
  nombre.className = "ficha-titulo";
  nombre.textContent = enIdioma(titulo);
  texto.appendChild(nombre);

  if (detalle) {
    const sub = document.createElement("span");
    sub.className = "ficha-detalle";
    sub.textContent = enIdioma(detalle);
    texto.appendChild(sub);
  }

  enlace.appendChild(texto);

  if (peso) {
    const etiqueta = document.createElement("span");
    etiqueta.className = "ficha-peso";
    etiqueta.textContent = cifraEnIdioma(peso);
    enlace.appendChild(etiqueta);
  }

  // El icono de "se abre fuera" es decorativo; lo que cuenta para un lector
  // de pantalla es esta parte del nombre accesible.
  const aviso = document.createElement("span");
  aviso.className = "solo-lector";
  aviso.textContent = t("info.pestanaNueva");
  enlace.appendChild(aviso);

  item.appendChild(enlace);
  return item;
}

function pintarInformacion() {
  if (informacionPintada) {
    return;
  }

  contenidoInformacion.innerHTML = "";

  const titulo = document.createElement("h2");
  titulo.className = "informacion-titulo";
  titulo.textContent = t("info.planos");
  contenidoInformacion.appendChild(titulo);

  const listaPlanos = document.createElement("ul");
  listaPlanos.className = "lista-fichas";
  PLANOS.forEach((p) => listaPlanos.appendChild(crearEnlaceExterno(p)));
  contenidoInformacion.appendChild(listaPlanos);

  const tituloTarifas = document.createElement("h2");
  tituloTarifas.className = "informacion-titulo";
  tituloTarifas.textContent = t("info.tarifas");
  contenidoInformacion.appendChild(tituloTarifas);

  const vigencia = document.createElement("p");
  vigencia.className = "informacion-vigencia";
  vigencia.textContent = t("info.vigencia");
  contenidoInformacion.appendChild(vigencia);

  TARIFAS.forEach((bloque) => {
    const encabezado = document.createElement("h3");
    encabezado.className = "tarifa-grupo";
    encabezado.textContent = enIdioma(bloque.grupo);
    contenidoInformacion.appendChild(encabezado);

    const lista = document.createElement("ul");
    lista.className = "lista-tarifas";

    bloque.filas.forEach((fila) => {
      const item = document.createElement("li");
      item.className = "tarifa";

      const que = document.createElement("span");
      que.className = "tarifa-que";
      que.textContent = enIdioma(fila.que);

      if (fila.nota) {
        const nota = document.createElement("span");
        nota.className = "tarifa-nota";
        nota.textContent = enIdioma(fila.nota);
        que.appendChild(nota);
      }

      const precio = document.createElement("span");
      precio.className = "tarifa-precio";
      precio.textContent = cifraEnIdioma(fila.precio);

      item.append(que, precio);
      lista.appendChild(item);
    });

    contenidoInformacion.appendChild(lista);
  });

  const listaEnlaces = document.createElement("ul");
  listaEnlaces.className = "lista-fichas";
  ENLACES_DE_TARIFAS.forEach((e) => listaEnlaces.appendChild(crearEnlaceExterno(e)));
  contenidoInformacion.appendChild(listaEnlaces);

  const tituloAcceso = document.createElement("h2");
  tituloAcceso.className = "informacion-titulo";
  tituloAcceso.textContent = t("info.accesibilidad");
  contenidoInformacion.appendChild(tituloAcceso);

  const explicacion = document.createElement("div");
  explicacion.className = "bloque-accesibilidad";
  explicacion.innerHTML = t("info.accesibilidad.html");
  contenidoInformacion.appendChild(explicacion);

  const listaAcceso = document.createElement("ul");
  listaAcceso.className = "lista-fichas";
  ENLACES_DE_ACCESIBILIDAD.forEach((e) => listaAcceso.appendChild(crearEnlaceExterno(e)));
  contenidoInformacion.appendChild(listaAcceso);

  informacionPintada = true;
}

botonInformacion.addEventListener("click", () => {
  const actual = vistaVisibleAhora();

  // Nunca apuntar el "Volver" a la vista de la que no se ha salido. El botón
  // vive en el pie, así que se puede pulsar estando ya en planos; sin esta
  // guarda, vistaAntesDeInformacion pasaba a valer "informacion" y Volver
  // dejaba de hacer nada. Sin historial de navegador, la única salida era
  // recargar.
  if (actual !== "informacion") {
    vistaAntesDeInformacion = actual;
  }
  pintarInformacion();
  mostrarVista("informacion");
  subtituloHeader.textContent = t("subtitulo.planos");
  escribirRuta(RUTAS.planos());
});

botonVolverInformacion.addEventListener("click", () => {
  escribirRuta(RUTAS.busqueda());
  mostrarVista(vistaAntesDeInformacion);
  subtituloHeader.textContent =
    vistaAntesDeInformacion === "busqueda"
      ? t("subtitulo.buscar")
      : subtituloHeader.textContent;
});

// --- PLANIFICADOR (Metro, Metro Ligero y Cercanías) ---
//
// "Cómo llegar": de una estación a otra de las tres redes, saliendo ahora.
// Lo calcula /ruta (backend/planificador.py, explicado en
// docs/planificador.md); aquí solo se recogen los datos y se pinta.
//
// Diseño elegido por Abril (2026-12-08, maquetas enlazadas en el doc):
// - se entra por el botón «Cómo llegar» junto al buscador, y también desde
//   la ficha de una estación y desde el icono de ruta de los resultados;
// - las rutas son tarjetas bajo el mapa, de la que llega antes a la que
//   llega después, y al pulsar una se despliega en su sitio (la espina);
// - primero las rápidas y, si el backend dice "pendientes", se piden las
//   completas y se reordena: la mejor siempre arriba;
// - punto verde = hora en vivo; «≈» = aproximada (Metro sin dato en vivo:
//   se supone que el tren acaba de irse); «Sal a la calle» solo cuando el
//   transbordo no se puede hacer por dentro de la estación.
//
// No hay «Llegar a las…»: el backend no sabe buscar hacia atrás y no se
// enseña lo que no se puede cumplir.

const inputRutaOrigen = document.getElementById("ruta-origen");
const inputRutaDestino = document.getElementById("ruta-destino");
const listaEstacionesRuta = document.getElementById("ruta-estaciones");
const botonIntercambiar = document.getElementById("ruta-intercambiar");
const resultadoRuta = document.getElementById("ruta-resultado");
const botonVolverRuta = document.getElementById("boton-volver-ruta");
const botonComoLlegar = document.getElementById("boton-como-llegar");
const ajustesRuta = document.getElementById("ruta-ajustes");
const grupoLineasRuta = document.getElementById("ruta-lineas");
const inputTachar = document.getElementById("ruta-tachar");
const botonTachar = document.getElementById("ruta-boton-tachar");
const listaTachadas = document.getElementById("ruta-tachadas");
const casillaPaso = document.getElementById("ruta-paso");
const listaSugerencias = document.getElementById("ruta-sugerencias");

const estadoRuta = {
  // Los cortes (obras, huelgas): ids de línea y de estación. Se mandan a
  // /ruta, que los quita de la red antes de buscar.
  cerradas: new Set(),
  tachadas: new Set(),
  rutas: [],
  // Hora (epoch) a la que se pidió: las duraciones se cuentan desde aquí.
  ahora: 0,
  pendientes: false,
  cercanias: true,
  // De dónde y adónde: un «extremo» es { tipo: "estacion", parada },
  // { tipo: "aqui" } (tu ubicación) o { tipo: "lugar", nombre, lat, lon,
  // zona } (de frontend/datos/lugares.json). null mientras no se elige.
  origen: null,
  destino: null,
  // Estación -> { parada, segundos, paseo } de las que se mandaron a /ruta:
  // de ahí salen el primer y el último paso de la espina y su punteado.
  paseosOrigen: new Map(),
  paseosDestino: new Map(),
  // Clave de la tarjeta desplegada, y si la eligió la persona: entonces se
  // respeta aunque lleguen las completas y cambie el orden.
  abierta: null,
  elegidaPorTi: false,
};

// A dónde devuelve "Volver". Si se entró desde la ficha de una estación se
// vuelve a abrirla, porque al entrar aquí se suelta (si no, sus llegadas se
// seguirían pidiendo cada diez segundos con nadie mirándolas).
let vistaAntesDeRuta = "busqueda";
let paradaAntesDeRuta = null;

// Cada cálculo lleva un número, y solo se pinta la respuesta del último:
// cambiar de estación mientras llega la completa no puede pintar la vieja.
let ultimoCalculoRuta = 0;

function estacionesPlanificables() {
  return TODAS_LAS_PARADAS.filter(esPlanificable);
}

// Sol es una estación de Metro y otra de Cercanías con el mismo nombre, y el
// campo no las distinguiría: las que no son de Metro llevan su red detrás.
function nombreEnRuta(parada) {
  const red = redDe(parada);
  return red === "METRO" ? parada.nombre : `${parada.nombre} (${t(`red.${red}`)})`;
}

// El campo guarda el nombre tal como se lee; aquí se traduce a la estación.
// <datalist> es el autocompletado del propio navegador: sin código propio de
// lista desplegable, y accesible de serie.
function estacionPorNombre(texto) {
  const buscado = texto.trim().toLowerCase();
  if (!buscado) {
    return null;
  }
  return estacionesPlanificables().find((parada) => nombreEnRuta(parada).toLowerCase() === buscado) ?? null;
}

// --- LUGARES Y CALLES (llegar a un sitio, no a una parada) ---
//
// frontend/datos/lugares.json, de scripts/precalcular_lugares.py: 14.000
// lugares y 46.000 tramos de calle de OpenStreetMap con su barrio o pueblo.
// Se busca AQUÍ, en el navegador (decisión de Abril, 2026-12-09): lo que se
// escribe no sale del móvil. Son 0,87 MB comprimidos y se piden la primera vez
// que se escribe en origen o destino, no al cargar la página.
let lugaresCargados = null;

function cargarLugares() {
  lugaresCargados ??= fetch("datos/lugares.json")
    .then((respuesta) => (respuesta.ok ? respuesta.json() : Promise.reject(respuesta.status)))
    .then(({ zonas, lugares }) =>
      lugares.map(([nombre, lat, lon, clase, zona, conocido]) => ({
        nombre, lat, lon, clase, conocido: conocido === 1,
        zona: zona === null ? null : zonas[zona],
        clave: normalizarDestino(nombre),
      }))
    )
    .catch((error) => {
      // Sin lugares el planificador sigue con estaciones; y se reintenta la
      // próxima vez en vez de quedarse sin ellos hasta recargar.
      console.error("No se pudo cargar la lista de lugares:", error);
      lugaresCargados = null;
      return [];
    });
  return lugaresCargados;
}

// Lo que más se busca para ir en transporte resta, y lo que casi nunca se
// busca así suma: con «Atocha», el monumento antes que el hotel de al lado.
// Se suma al coste de mejoresLugares(); el aeropuerto, a 13 km de Sol, tiene
// que ganar a los parques «de Barajas» que hay más cerca.
const AJUSTE_POR_TIPO = {
  transporte: -4, museo: -1, monumento: -1, parque: -1, hospital: -1,
  hotel: 3, culto: 2, compras: 1,
};

// Sin saber dónde estás, se ordena por cercanía a la Puerta del Sol: quien
// busca «Plaza Mayor» quiere la de Madrid y no la de Perales de Tajuña, que
// casa igual de bien.
const SOL = { lat: 40.4168, lon: -3.7038 };

// El tipo de vía no cuenta al comparar: «alcala» empieza igual que «Calle de
// Alcalá», y «calle mayor» sigue encontrando «Calle Mayor».
const TIPO_DE_VIA =
  /^(calle|avenida|plaza|paseo|glorieta|ronda|camino|carretera|travesia|costanilla|cuesta|plazuela|pasaje|callejon) (de |del |de la |de los |de las )?/;

// Qué tal casa un nombre ya normalizado con lo escrito: 0 si es justo eso,
// 1 si empieza igual o alguna palabra empieza igual, 2 si solo lo contiene;
// null si no casa. Todas las palabras escritas tienen que estar: «prado
// museo» encuentra el Museo del Prado.
function encaje(clave, consulta, palabras) {
  if (!palabras.every((palabra) => clave.includes(palabra))) return null;
  const sinVia = clave.replace(TIPO_DE_VIA, "");
  if (clave === consulta || sinVia === consulta) return 0;
  if (sinVia.startsWith(consulta) || clave.startsWith(consulta)) return 1;
  return clave.split(/[\s-]+/).some((palabra) => palabra.startsWith(palabras[0])) ? 1 : 2;
}

// Coste: la distancia en escala logarítmica (de 1 a 2 km pesa lo mismo que de
// 10 a 20) más lo que penalizan el encaje y el tipo. En línea recta, a
// partir de pocos kilómetros ya todo «está lejos» y lo que decide es lo bien
// que casa: lo exacto gana a lo parecido, y lo que solo contiene lo escrito
// («Montemayor» con «mayor») casi nunca sube.
// Los repetidos con el mismo nombre y barrio (los tramos de un parque, de
// una calle) salen una sola vez.
function mejoresLugares(lugares, consulta, cuantos) {
  const palabras = consulta.split(/\s+/).filter(Boolean);
  const referencia = ubicacionUsuario ?? SOL;
  const encontrados = [];
  for (const lugar of lugares) {
    const nivel = encaje(lugar.clave, consulta, palabras);
    if (nivel === null) continue;
    const kilometros = distanciaEnMetros(referencia, lugar) / 1000;
    // Conocido = con Wikipedia o Wikidata en OpenStreetMap: el Museo del
    // Prado antes que una placa de la misma calle.
    const coste =
      2 * Math.log2(1 + kilometros) + [0, 3, 8][nivel] + (AJUSTE_POR_TIPO[lugar.clase] ?? 0) - (lugar.conocido ? 3 : 0);
    encontrados.push([coste, lugar]);
  }
  encontrados.sort((a, b) => a[0] - b[0]);

  const vistos = new Set();
  const elegidos = [];
  for (const [, lugar] of encontrados) {
    const repetido = `${lugar.clave}|${lugar.zona}`;
    if (vistos.has(repetido)) continue;
    vistos.add(repetido);
    elegidos.push(lugar);
    if (elegidos.length === cuantos) break;
  }
  return elegidos;
}

function etiquetaDeExtremo(extremo) {
  if (!extremo) return "";
  if (extremo.tipo === "estacion") return nombreEnRuta(extremo.parada);
  if (extremo.tipo === "aqui") return t("ruta.tuUbicacion");
  return extremo.nombre;
}

// Para la dirección de la página: la estación por su id, tu ubicación como
// «aqui» (sin coordenadas: la posición no se escribe en ningún sitio) y un
// lugar por las suyas, que son públicas.
function claveDeExtremo(extremo) {
  if (!extremo) return null;
  if (extremo.tipo === "estacion") return extremo.parada.id;
  if (extremo.tipo === "aqui") return "aqui";
  const coordenadas = `l:${extremo.lat.toFixed(5)},${extremo.lon.toFixed(5)}`;
  // Un portal no está en lugares.json: su nombre va en la dirección para
  // poder recargar. Solo en la almohadilla, que no sale del navegador.
  return extremo.portal ? `${coordenadas},${extremo.nombre}` : coordenadas;
}

async function extremoDeClave(clave) {
  if (!clave) return null;
  if (clave === "aqui") return { tipo: "aqui" };
  const coordenadas = clave.match(/^l:(-?\d+\.\d+),(-?\d+\.\d+)(?:,(.+))?$/);
  if (coordenadas) {
    const [lat, lon] = [Number(coordenadas[1]), Number(coordenadas[2])];
    if (coordenadas[3]) return { tipo: "lugar", portal: true, nombre: coordenadas[3], lat, lon, zona: null };
    const lugar = (await cargarLugares()).find(
      (l) => Math.abs(l.lat - lat) < 1e-5 && Math.abs(l.lon - lon) < 1e-5
    );
    return { tipo: "lugar", nombre: lugar?.nombre ?? `${lat}, ${lon}`, lat, lon, zona: lugar?.zona ?? null };
  }
  const parada = PARADAS_POR_ID.get(clave);
  return parada && esPlanificable(parada) ? { tipo: "estacion", parada } : null;
}

// --- NÚMEROS DE PORTAL (CartoCiudad, por el backend) ---
//
// Lo único que no está en lugares.json. Solo cuando lo escrito lleva un
// número: entonces, y solo entonces, el texto sale del navegador hacia
// /direcciones, que pregunta a CartoCiudad (privacidad.html lo dice). Tu
// posición no se manda. Se espera a que dejes de teclear un momento.
const PAUSA_DIRECCIONES_MS = 400;
const direccionesPorConsulta = new Map(); // texto -> [{nombre, zona, lat, lon}]
let temporizadorDirecciones = null;

const llevaNumero = (texto) => /\d/.test(texto);

function pedirDirecciones(campo, texto) {
  clearTimeout(temporizadorDirecciones);
  temporizadorDirecciones = setTimeout(async () => {
    try {
      const { direcciones } = await pedirJson(`${URL_BACKEND}/direcciones?${new URLSearchParams({ q: texto })}`);
      direccionesPorConsulta.set(texto, direcciones);
    } catch (error) {
      // Sin direcciones siguen los demás grupos; la próxima tecla reintenta.
      console.error("No se pudieron buscar direcciones:", error);
      return;
    }
    if (campoDeSugerencias === campo && campo.value.trim() === texto) pintarSugerencias(campo);
  }, PAUSA_DIRECCIONES_MS);
}

// CartoCiudad escribe sin tildes y con el tipo de vía pelado («CALLE ALCALA
// 120», «PASEO PRADO 8»). Si la calle está en lugares.json, se usa su nombre
// de OpenStreetMap: «Calle de Alcalá 120», «Paseo del Prado 8».
function nombreDePortal(direccion, calles) {
  const [, calle, numero] = direccion.nombre.match(/^(.*?) (\d+.*)$/) ?? [];
  if (!calle) return direccion.nombre;
  // Mismo tipo de vía y mismo nombre, y el tramo más cercano al portal: hay
  // una «Avenida de Alcalá» en otro pueblo, y Calles Mayores en decenas.
  const normalizada = normalizarDestino(calle);
  const [tipo] = normalizada.split(" ");
  const buscada = normalizada.replace(TIPO_DE_VIA, "");
  let mejor = null;
  let menor = 2000;
  for (const l of calles) {
    // Sin tipo en OpenStreetMap también vale: allí es «Gran Vía» a secas, y
    // CartoCiudad la llama «Calle Gran Via».
    const sinVia = l.clave.replace(TIPO_DE_VIA, "");
    if (sinVia !== buscada || (sinVia !== l.clave && !l.clave.startsWith(`${tipo} `))) continue;
    const metros = distanciaEnMetros(direccion, l);
    if (metros < menor) [mejor, menor] = [l, metros];
  }
  return mejor ? `${mejor.nombre} ${numero}` : direccion.nombre;
}

// La lista bajo los campos: «Tu ubicación» (solo en el origen), y las
// estaciones, lugares y calles que casan, en grupos.
let campoDeSugerencias = null;

async function pintarSugerencias(campo) {
  campoDeSugerencias = campo;
  const consulta = normalizarDestino(campo.value.trim());
  const esOrigen = campo === inputRutaOrigen;
  const lugares = consulta.length >= 2 ? await cargarLugares() : [];
  // Mientras llegaba el archivo se pudo seguir escribiendo o salir del campo.
  if (campoDeSugerencias !== campo || normalizarDestino(campo.value.trim()) !== consulta) return;

  const grupos = [];
  if (esOrigen && (!consulta || normalizarDestino(t("ruta.tuUbicacion")).includes(consulta))) {
    grupos.push([null, [{ tipo: "aqui" }]]);
  }
  if (consulta.length >= 2) {
    const palabras = consulta.split(/\s+/).filter(Boolean);
    const estaciones = estacionesPlanificables()
      .map((parada) => [encaje(normalizarDestino(nombreEnRuta(parada)), consulta, palabras), parada])
      .filter(([nivel]) => nivel !== null)
      .sort((a, b) => a[0] - b[0] || a[1].nombre.length - b[1].nombre.length)
      .slice(0, 4)
      .map(([, parada]) => ({ tipo: "estacion", parada }));
    const sitios = mejoresLugares(lugares.filter((l) => l.clase !== "calle"), consulta, 5);
    const todasLasCalles = lugares.filter((l) => l.clase === "calle");
    const calles = mejoresLugares(todasLasCalles, consulta, 4);
    // Con número se busca un portal: van primero, que es lo que se pide.
    const texto = campo.value.trim();
    if (llevaNumero(texto)) {
      const portales = direccionesPorConsulta.get(texto);
      if (portales === undefined) pedirDirecciones(campo, texto);
      grupos.push([
        t("ruta.grupo.direcciones"),
        (portales ?? []).map((d) => ({ tipo: "lugar", portal: true, ...d, nombre: nombreDePortal(d, todasLasCalles) })),
      ]);
    }
    grupos.push(
      [t("ruta.grupo.estaciones"), estaciones],
      [t("ruta.grupo.lugares"), sitios.map((l) => ({ tipo: "lugar", ...l }))],
      [t("ruta.grupo.calles"), calles.map((l) => ({ tipo: "lugar", ...l }))]
    );
  }

  listaSugerencias.innerHTML = "";
  grupos.forEach(([titulo, extremos]) => {
    if (extremos.length === 0) return;
    if (titulo) listaSugerencias.appendChild(elemento("li", "grupo-sugerencias", titulo));
    extremos.forEach((extremo) => {
      const item = elemento("li");
      const boton = elemento("button");
      boton.type = "button";
      boton.appendChild(elemento("span", "", extremo.tipo === "estacion" ? extremo.parada.nombre : etiquetaDeExtremo(extremo)));
      const detalle = extremo.tipo === "estacion" ? t(`red.${redDe(extremo.parada)}`) : extremo.zona;
      if (detalle) boton.appendChild(elemento("small", "", detalle));
      boton.addEventListener("click", () => elegirExtremo(campo, extremo));
      item.appendChild(boton);
      listaSugerencias.appendChild(item);
    });
  });
  const hay = listaSugerencias.children.length > 0;
  listaSugerencias.hidden = !hay;
  campo.setAttribute("aria-expanded", String(hay));
}

function cerrarSugerencias() {
  campoDeSugerencias = null;
  listaSugerencias.hidden = true;
  [inputRutaOrigen, inputRutaDestino].forEach((campo) => campo.setAttribute("aria-expanded", "false"));
}

function elegirExtremo(campo, extremo) {
  estadoRuta[campo === inputRutaOrigen ? "origen" : "destino"] = extremo;
  campo.value = etiquetaDeExtremo(extremo);
  cerrarSugerencias();
  calcularRutaMetro();
}

// --- A PIE HASTA LAS ESTACIONES DE ALREDEDOR ---
//
// Desde tu ubicación o hasta un lugar no hay una estación obvia: se mandan a
// /ruta las de alrededor, cada una con su paseo por las calles, y RAPTOR
// escoge. 1,5 km en línea recta son ~25 minutos andando con el rodeo; más
// lejos ya no se va a pie. Si no hay ninguna tan cerca (las afueras), las
// tres más próximas, para que salga algo y se vea cuánto hay que andar.
const RADIO_ESTACIONES_CERCA = 1500;
const MAXIMO_ESTACIONES_CERCA = 8;

// --- ACCESOS DE METRO ---
//
// El paseo va hasta la boca de Metro abierta más cercana, no al centro de la
// estación: en las grandes, las bocas están a 100 o 200 m unas de otras, y
// algunas cierran antes que Metro (Moncloa, Princesa pares, a las 21:40).
// frontend/datos/accesos_metro.json, de scripts/precalcular_accesos.py:
// {estación: [[lat, lon, nombre, abre, cierra]]}, con abre y cierra en
// segundos desde la medianoche de Madrid, o null si abre lo que abre Metro.
// Solo Metro: Metro Ligero y Cercanías no traen accesos en sus datos.
let accesosCargados = null;

function cargarAccesos() {
  accesosCargados ??= fetch("datos/accesos_metro.json")
    .then((respuesta) => (respuesta.ok ? respuesta.json() : Promise.reject(respuesta.status)))
    .catch((error) => {
      // Sin accesos se anda al centro de la estación, como antes.
      console.error("No se pudieron cargar los accesos de Metro:", error);
      accesosCargados = null;
      return {};
    });
  return accesosCargados;
}

// Abierto a `segundos` desde la medianoche de Madrid. Un cierre pasada la
// medianoche se escribe como más de 24 h (0:30 -> 88200), así que la 0:10 se
// mira también como 24:10.
function accesoAbierto([, , , abre, cierra], segundos) {
  if (abre === null) return true;
  return [segundos, segundos + 24 * 3600].some((s) => abre <= s && s < cierra);
}

// La boca abierta más cercana a `punto` en línea recta, o la estación misma
// si no hay datos de sus accesos o están todos cerrados (entonces la estación
// está cerrada, y eso ya lo sabe el planificador).
// ponytail: el GTFS no trae todas las bocas (Méndez Álvaro, una de tres); si
// falta la buena, el paseo sale algo más largo de lo que es.
function entradaMasCercana(punto, parada, accesos, segundos) {
  const abiertos = (accesos[parada.id] ?? []).filter((acceso) => accesoAbierto(acceso, segundos));
  if (abiertos.length === 0) return parada;
  const [lat, lon, nombre] = abiertos
    .map((acceso) => [acceso, distanciaEnMetros(punto, { lat: acceso[0], lon: acceso[1] })])
    .sort((a, b) => a[1] - b[1])[0][0];
  return { lat, lon, nombre };
}

// ponytail: un caminoAndando por estación rehace el grafo de las celdas cada
// vez (8 veces las mismas); si se nota, un Dijkstra desde el punto a todas.
async function estacionesConPaseo(extremo) {
  if (extremo.tipo === "estacion") {
    return [{ parada: extremo.parada, segundos: 0, paseo: null }];
  }
  const punto = extremo.tipo === "aqui" ? ubicacionUsuario : extremo;
  const cercanas = estacionesPlanificables()
    .map((parada) => [parada, distanciaEnMetros(punto, parada)])
    .sort((a, b) => a[1] - b[1]);
  let elegidas = cercanas.filter(([, metros]) => metros <= RADIO_ESTACIONES_CERCA).slice(0, MAXIMO_ESTACIONES_CERCA);
  if (elegidas.length === 0) elegidas = cercanas.slice(0, 3);
  const accesos = await cargarAccesos();
  const ahora = ahoraEnMadrid().segundos;
  return Promise.all(
    elegidas.map(async ([parada, metros]) => {
      // Abierto cuando llegas andando, no ahora. Hacia el destino se mira
      // también con la hora de ahora: la de llegada no se sabe hasta tener la
      // ruta (ponytail: un acceso que cierra mientras viajas no se ve).
      const llegas = ahora + (metros * RODEO_CALLEJERO / VELOCIDAD_ANDANDO) * 3600;
      const paseo = await caminoAndando(punto, entradaMasCercana(punto, parada, accesos, llegas));
      // Al minuto y hacia arriba: varios paseos exactos juntos dirían dónde
      // estás con unos metros de error, y la posición no sale del móvil
      // (privacidad.html). Hacia arriba porque es mejor llegar con margen.
      const segundos = Math.ceil((paseo.metros / VELOCIDAD_ANDANDO) * 60) * 60;
      return { parada, segundos, paseo };
    })
  );
}

function pedirUbicacionParaRuta() {
  if (!navigator.geolocation) {
    pintarMensajeRuta(t("ruta.sinUbicacion"));
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (posicion) => {
      usarUbicacion(posicion);
      calcularRutaMetro();
    },
    (error) => {
      // Sin alert: el mensaje va donde iba a ir la ruta.
      console.error("Sin ubicación para la ruta:", error);
      pintarMensajeRuta(t("ruta.sinUbicacion"));
    }
  );
}

// Las líneas de las tres redes que se pueden cerrar: Metro (con Metro
// Ligero) y Cercanías, en ese orden y por número.
function lineasCerrables() {
  const orden = { METRO: 0, METRO_LIGERO: 1, CERCANIAS: 2 };
  return TODAS_LAS_LINEAS.filter((linea) => redDe(linea) in orden).sort(
    (a, b) =>
      orden[redDe(a)] - orden[redDe(b)] ||
      String(a.numero).localeCompare(String(b.numero), "es", { numeric: true })
  );
}

function pintarLineasCerrables() {
  grupoLineasRuta.innerHTML = "";

  // Toda la EMT de una vez, primero: 238 líneas no caben en chips (decisión
  // de Abril, 2026-12-09). El backend entiende "EMT" como la red entera.
  const sinEmt = estadoRuta.cerradas.has("EMT");
  const chipEmt = elemento("button", "chip-linea chip-cerrable", "EMT");
  chipEmt.type = "button";
  chipEmt.style.backgroundColor = "#0178BC"; // el azul de la EMT, como en el mapa
  chipEmt.style.color = "#FFFFFF";
  chipEmt.classList.toggle("cerrada", sinEmt);
  chipEmt.setAttribute("aria-pressed", String(sinEmt));
  chipEmt.title = t(sinEmt ? "ruta.reabrirEmt" : "ruta.cerrarEmt");
  chipEmt.addEventListener("click", () => {
    sinEmt ? estadoRuta.cerradas.delete("EMT") : estadoRuta.cerradas.add("EMT");
    pintarLineasCerrables();
    calcularRutaMetro();
  });
  grupoLineasRuta.appendChild(chipEmt);

  lineasCerrables().forEach((linea) => {
    const cerrada = estadoRuta.cerradas.has(linea.id);
    const chip = elemento("button", "chip-linea chip-cerrable", linea.numero);
    chip.type = "button";
    // Inline: los colores salen del GTFS, uno por línea.
    if (colorSeguro(linea.color)) chip.style.backgroundColor = `#${colorSeguro(linea.color)}`;
    if (colorSeguro(linea.colorTexto)) chip.style.color = `#${colorSeguro(linea.colorTexto)}`;
    chip.classList.toggle("cerrada", cerrada);
    chip.setAttribute("aria-pressed", String(cerrada));
    chip.title = t(cerrada ? "ruta.reabrirLinea" : "ruta.cerrarLinea", { numero: linea.numero });
    chip.addEventListener("click", () => {
      cerrada ? estadoRuta.cerradas.delete(linea.id) : estadoRuta.cerradas.add(linea.id);
      pintarLineasCerrables();
      calcularRutaMetro();
    });
    grupoLineasRuta.appendChild(chip);
  });
}

function pintarTachadas() {
  listaTachadas.innerHTML = "";

  estadoRuta.tachadas.forEach((id) => {
    const parada = PARADAS_POR_ID.get(id);
    const boton = elemento("button", "ruta-tachada", `${parada ? nombreEnRuta(parada) : id} ✕`);
    boton.type = "button";
    boton.title = t("ruta.reabrirEstacion");
    boton.addEventListener("click", () => {
      estadoRuta.tachadas.delete(id);
      calcularRutaMetro();
    });
    listaTachadas.appendChild(boton);
  });

  // Con los ajustes plegados no se ve que haya algo cortado, y una ruta rara
  // sin explicación parece un fallo. El resumen lo cuenta.
  const cortes = estadoRuta.cerradas.size + estadoRuta.tachadas.size;
  ajustesRuta.querySelector("summary").textContent =
    cortes > 0 ? t("ruta.ajustesActivos", { n: cortes }) : t("ruta.ajustes");
}

function tacharEstacion() {
  const estacion = estacionPorNombre(inputTachar.value);
  if (!estacion) return;
  estadoRuta.tachadas.add(estacion.id);
  inputTachar.value = "";
  calcularRutaMetro();
}

function rellenarEstacionesRuta() {
  if (listaEstacionesRuta.options.length > 0) {
    return;
  }
  estacionesPlanificables()
    .map(nombreEnRuta)
    .sort((a, b) => a.localeCompare(b, "es"))
    .forEach((nombre) => {
      const opcion = document.createElement("option");
      opcion.value = nombre;
      listaEstacionesRuta.appendChild(opcion);
    });
}

async function calcularRutaMetro() {
  pintarTachadas();
  const { origen, destino } = estadoRuta;

  if (!origen || !destino) {
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.eligeEstaciones"));
    return;
  }
  if (origen.tipo === "estacion" && destino.tipo === "estacion" && origen.parada.id === destino.parada.id) {
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.mismaEstacion"));
    return;
  }

  escribirRuta(RUTAS.rutaMetro(claveDeExtremo(origen), claveDeExtremo(destino)));
  const numero = ++ultimoCalculoRuta;

  if (origen.tipo === "aqui" && !ubicacionUsuario) {
    pedirUbicacionParaRuta();
    return;
  }

  // Los paseos van ANTES de pedir la ruta: un tren que sale antes de que
  // llegues a la estación no te sirve. Las celdas de calles se piden del
  // propio sitio y la posición no sale del dispositivo: a /ruta solo van
  // estaciones y segundos.
  const [salidas, llegadas] = await Promise.all([estacionesConPaseo(origen), estacionesConPaseo(destino)]);
  if (numero !== ultimoCalculoRuta) return;

  const lista = (paseos) => paseos.map(({ parada, segundos }) => `${parada.id}:${segundos}`).join(",");
  const { fecha, segundos } = ahoraEnMadrid();
  const parametros = new URLSearchParams({
    origen: lista(salidas),
    destino: lista(llegadas),
    fecha,
    segundos: String(segundos),
    modo_tachadas: casillaPaso.checked ? "paso" : "corte",
  });
  if (estadoRuta.cerradas.size) parametros.set("cerradas", [...estadoRuta.cerradas].join(","));
  if (estadoRuta.tachadas.size) parametros.set("tachadas", [...estadoRuta.tachadas].join(","));

  let datos;
  try {
    datos = await pedirJson(`${URL_BACKEND}/ruta?${parametros}`);
  } catch (error) {
    if (numero !== ultimoCalculoRuta) return;
    console.error("No se pudo calcular la ruta:", error);
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.error"));
    return;
  }
  if (numero !== ultimoCalculoRuta) return;

  estadoRuta.paseosOrigen = new Map(salidas.map((s) => [s.parada.id, s]));
  estadoRuta.paseosDestino = new Map(llegadas.map((s) => [s.parada.id, s]));
  estadoRuta.elegidaPorTi = false;
  recibirRutas(datos);

  // Faltaban trenes en vivo por llegar: se piden todos y se reordena. Si
  // falla, se quedan las rápidas, que son correctas, y se quita el aviso.
  if (datos.pendientes) {
    parametros.set("completa", "true");
    let completas = null;
    try {
      completas = await pedirJson(`${URL_BACKEND}/ruta?${parametros}`);
    } catch (error) {
      console.error("No llegaron las rutas completas:", error);
    }
    if (numero !== ultimoCalculoRuta) return;
    recibirRutas(completas ?? { ...datos, pendientes: false });
  }
}

function recibirRutas(datos) {
  estadoRuta.rutas = datos.rutas;
  estadoRuta.ahora = datos.ahora;
  estadoRuta.pendientes = datos.pendientes;
  estadoRuta.cercanias = datos.cercanias;

  const claves = datos.rutas.map(claveDeRuta);
  if (!estadoRuta.elegidaPorTi || !claves.includes(estadoRuta.abierta)) {
    estadoRuta.abierta = claves[0] ?? null;
    estadoRuta.elegidaPorTi = false;
  }
  pintarRutas();
}

// Dos respuestas traen objetos distintos para la misma ruta: se reconoce
// por sus trenes y dónde se coge cada uno.
function claveDeRuta(ruta) {
  return ruta.pasos.map((paso) => `${paso.linea?.id ?? "a pie"}@${paso.desde.id}`).join(">");
}

function pintarMensajeRuta(texto) {
  resultadoRuta.innerHTML = "";
  const parrafo = document.createElement("p");
  parrafo.className = "ruta-mensaje";
  parrafo.textContent = texto;
  resultadoRuta.appendChild(parrafo);
}

function minutos(segundos) {
  return Math.max(1, Math.round(segundos / 60));
}

// Un elemento con clase y texto. textContent y nunca innerHTML con datos:
// los nombres vienen del volcado y de la API, y no se inyectan como HTML.
function elemento(etiqueta, clase, texto) {
  const nodo = document.createElement(etiqueta);
  if (clase) nodo.className = clase;
  if (texto !== undefined) nodo.textContent = texto;
  return nodo;
}

// Las líneas de las tres redes con su color del GTFS. crearChipLinea solo
// conoce las de Metro.
function chipDeRuta(linea) {
  const chip = elemento("span", "chip-linea", linea.numero ?? "?");
  if (colorSeguro(linea.color)) chip.style.backgroundColor = `#${colorSeguro(linea.color)}`;
  if (colorSeguro(linea.colorTexto)) chip.style.color = `#${colorSeguro(linea.colorTexto)}`;
  return chip;
}

// «≈» delante cuando la hora sale de la frecuencia y no de un tren de verdad.
function horaDePaso(paso) {
  return `${paso.aproximado ? "≈ " : ""}${horaDeMadrid(paso.salida)}`;
}

// Cómo se sabe la hora de un tren: en vivo (punto verde), aproximada (Metro
// sin dato en vivo) o del horario (Cercanías sin noticias de Renfe).
function estadoDePaso(paso) {
  const nodo = elemento("span", "ruta-estado");
  if (paso.enVivo) {
    nodo.appendChild(elemento("span", "punto-en-vivo"));
    nodo.appendChild(document.createTextNode(t("ruta.enVivo")));
  } else {
    nodo.textContent = paso.aproximado ? t("ruta.horaAproximada") : t("ruta.segunHorario");
  }
  return nodo;
}

function pintarRutas() {
  resultadoRuta.innerHTML = "";
  const { rutas } = estadoRuta;

  if (!estadoRuta.cercanias) {
    resultadoRuta.appendChild(elemento("p", "ruta-nota", t("ruta.sinCercanias")));
  }

  if (rutas.length === 0 && !estadoRuta.pendientes) {
    limpiarRutaEnMapa();
    const cortes = estadoRuta.cerradas.size + estadoRuta.tachadas.size;
    resultadoRuta.appendChild(
      elemento("p", "ruta-mensaje", t(cortes > 0 ? "ruta.sinCaminoConCortes" : "ruta.sinCamino"))
    );
    return;
  }

  const lista = elemento("ol", "ruta-tarjetas");
  rutas.forEach((ruta) => {
    const clave = claveDeRuta(ruta);
    const abierta = clave === estadoRuta.abierta;
    const trenes = ruta.pasos.filter((paso) => paso.tipo === "tren");

    const tarjeta = elemento("li", "ruta-tarjeta");
    tarjeta.classList.toggle("abierta", abierta);

    const cabecera = elemento("button", "ruta-cabecera");
    cabecera.type = "button";
    cabecera.setAttribute("aria-expanded", String(abierta));

    const fila = elemento("span", "ruta-cabecera-fila");
    fila.appendChild(
      elemento("span", "ruta-llegada", `${ruta.aproximada ? "≈ " : ""}${horaDeMadrid(ruta.llegada)}`)
    );
    fila.appendChild(
      elemento(
        "span",
        "ruta-duracion",
        t("ruta.duracion", { tiempo: duracionLegible(minutos(ruta.llegada - estadoRuta.ahora)), n: ruta.trenes })
      )
    );
    cabecera.appendChild(fila);

    const chips = elemento("span", "ruta-chips");
    trenes.forEach((paso) => chips.appendChild(chipDeRuta(paso.linea)));
    cabecera.appendChild(chips);

    const primero = trenes[0];
    if (primero) {
      const sale = elemento("span", "ruta-primer-tren");
      if (primero.enVivo) sale.appendChild(elemento("span", "punto-en-vivo"));
      sale.appendChild(
        document.createTextNode(t("ruta.saleDe", { estacion: primero.desde.nombre, hora: horaDePaso(primero) }))
      );
      cabecera.appendChild(sale);
    }

    cabecera.addEventListener("click", () => {
      estadoRuta.abierta = abierta ? null : clave;
      estadoRuta.elegidaPorTi = true;
      pintarRutas();
    });

    tarjeta.appendChild(cabecera);
    if (abierta) tarjeta.appendChild(espinaDeRuta(ruta));
    lista.appendChild(tarjeta);
  });
  resultadoRuta.appendChild(lista);

  if (estadoRuta.pendientes) {
    const aviso = elemento("div", "ruta-afinando");
    aviso.setAttribute("role", "status");
    aviso.appendChild(elemento("strong", "", t("ruta.afinando")));
    aviso.appendChild(elemento("small", "", t("ruta.afinandoDetalle")));
    resultadoRuta.appendChild(aviso);
  }

  const enMapa = rutas.find((ruta) => claveDeRuta(ruta) === estadoRuta.abierta) ?? rutas[0];
  if (enMapa) dibujarRutaEnMapa(enMapa);
}

// La ruta abierta: una fila por estación con la hora a la izquierda, y cada
// tramo pintado del color de su línea, como en el plano.
function espinaDeRuta(ruta) {
  const pasos = elemento("ol", "ruta-pasos");

  const fila = (hora, clase, titulo, color) => {
    const item = elemento("li", `ruta-paso ${clase}`);
    if (colorSeguro(color)) item.style.setProperty("--color-tramo", `#${colorSeguro(color)}`);
    item.appendChild(elemento("span", "ruta-hora", hora));
    const texto = elemento("div", "ruta-paso-texto");
    texto.appendChild(elemento("strong", "", titulo));
    item.appendChild(texto);
    pasos.appendChild(item);
    return texto;
  };

  // «Andando hasta …» con su tiempo, y si el camino no salió de las calles,
  // que la distancia es aproximada.
  const andando = (destino, { segundos, paseo }) =>
    `${t("ruta.andandoHasta", { estacion: destino })} · ${duracionLegible(minutos(segundos))}${paseo.aproximado ? t("ruta.aproximada") : ""}`;

  const salida = estadoRuta.paseosOrigen.get(ruta.pasos[0].desde.id);
  if (salida?.paseo) {
    const texto = fila(horaDeMadrid(estadoRuta.ahora), "ruta-andando", etiquetaDeExtremo(estadoRuta.origen));
    texto.appendChild(elemento("small", "", andando(ruta.pasos[0].desde.nombre, salida)));
  }

  ruta.pasos.forEach((paso, i) => {
    const anterior = ruta.pasos[i - 1];

    if (paso.tipo === "tren") {
      // En autobús, el número de la marquesina (decisión de Abril, A2): en
      // Plaza de Castilla hay veinte paradas con el mismo nombre. Y sin
      // «cambia de andén», que en una parada de autobús no hay.
      const subida = PARADAS_POR_ID.get(paso.desde.id);
      const enBus = subida && llevaCodigo(subida);
      const nombre = enBus ? `${t("ficha.codigo", { codigo: codigoDeParada(subida) })} · ${paso.desde.nombre}` : paso.desde.nombre;
      const titulo = anterior?.tipo === "tren" && !enBus ? `${nombre} · ${t("ruta.cambiaDeAnden")}` : nombre;
      const texto = fila(horaDePaso(paso), "ruta-tren", titulo, paso.linea.color);

      const linea = elemento("span", "ruta-linea");
      linea.appendChild(chipDeRuta(paso.linea));
      linea.appendChild(document.createTextNode(t("ruta.hacia", { destino: paso.hacia })));
      texto.appendChild(linea);

      const detalle = elemento("small", "");
      detalle.appendChild(estadoDePaso(paso));
      const resto = [t("ruta.nParadas", { n: paso.paradas })];
      if (paso.estimada) resto.push(t("ruta.estimado"));
      detalle.appendChild(document.createTextNode(` · ${resto.join(" · ")}`));
      texto.appendChild(detalle);
      return;
    }

    // Un pasillo entre redes. Solo se afirma lo que dice pasillos.csv: «Sal
    // a la calle» cuando no hay forma de hacerlo por dentro, «por dentro»
    // cuando sí, y si no se sabe, solo que se va andando.
    const tiempo = duracionLegible(minutos(paso.segundos));
    // Con su red detrás: de Colonia Jardín (Metro) se va a Colonia Jardín
    // (Metro Ligero), y sin ella el paso decía «andando hasta» donde ya estás.
    const llegada = PARADAS_POR_ID.get(paso.hasta.id);
    // A una parada de autobús, con su número: «Cibeles» son nueve postes.
    // ponytail: «cruza a la de enfrente» (B2) necesita saber qué acera es
    // cada parada, y el GTFS de la EMT no trae direcciones.
    const destinoPasillo = !llegada
      ? paso.hasta.nombre
      : llevaCodigo(llegada)
        ? `${t("ficha.codigo", { codigo: codigoDeParada(llegada) })} · ${paso.hasta.nombre}`
        : nombreEnRuta(llegada);
    const datos = { tiempo, estacion: destinoPasillo };
    const calle = paso.porLaCalle === true;
    const texto = fila(
      horaDeMadrid(paso.llegada - paso.segundos),
      calle ? "ruta-pasillo ruta-calle" : "ruta-pasillo",
      paso.desde.nombre
    );
    texto.appendChild(
      elemento(
        "small",
        calle ? "ruta-sal-a-la-calle" : "",
        calle ? t("ruta.salALaCalle", datos) : paso.porLaCalle === false ? t("ruta.porDentro", datos) : t("ruta.andandoA", datos)
      )
    );
  });

  // Hasta un lugar, la última estación es un paso más y el final es el sitio,
  // con la hora de llegada a él (decisión de Abril, 2026-12-09).
  const ultimo = ruta.pasos[ruta.pasos.length - 1];
  const aprox = ruta.aproximada ? "≈ " : "";
  const llegada = estadoRuta.paseosDestino.get(ultimo.hasta.id);
  if (llegada?.paseo) {
    const texto = fila(`${aprox}${horaDeMadrid(ruta.llegada - ruta.paseoFinal)}`, "ruta-andando", ultimo.hasta.nombre);
    texto.appendChild(elemento("small", "", andando(etiquetaDeExtremo(estadoRuta.destino), llegada)));
    fila(`${aprox}${horaDeMadrid(ruta.llegada)}`, "ruta-fin", etiquetaDeExtremo(estadoRuta.destino));
  } else {
    fila(`${aprox}${horaDeMadrid(ruta.llegada)}`, "ruta-fin", ultimo.hasta.nombre);
  }

  return pasos;
}

// El tramo de la forma de la línea (/linea/{id}/forma) entre la primera y la
// última parada de `camino`, en el sentido que pasa por las dos en ese orden.
// null si no tiene forma o ninguna pasa a menos de 100 m de las dos.
async function tramoPorLasCalles(idLinea, camino) {
  const { sentidos } = await pedirJson(`${URL_BACKEND}/linea/${encodeURIComponent(idLinea)}/forma`);
  const [desde, hasta] = [camino[0], camino[camino.length - 1]].map(([lat, lon]) => ({ lat, lon }));
  const metros = (punto, parada) => distanciaEnMetros({ lat: punto[0], lon: punto[1] }, parada);
  const masCerca = (puntos, parada, desdeIndice) => {
    let mejor = desdeIndice;
    for (let i = desdeIndice; i < puntos.length; i++) {
      if (metros(puntos[i], parada) < metros(puntos[mejor], parada)) mejor = i;
    }
    return mejor;
  };
  let elegido = null;
  Object.values(sentidos).forEach((puntos) => {
    const i = masCerca(puntos, desde, 0);
    const j = masCerca(puntos, hasta, i);
    const error = Math.max(metros(puntos[i], desde), metros(puntos[j], hasta));
    if (j > i && error < 100 && (!elegido || error < elegido.error)) {
      elegido = { error, tramo: [camino[0], ...puntos.slice(i, j + 1), camino[camino.length - 1]] };
    }
  });
  return elegido?.tramo ?? null;
}

function dibujarRutaEnMapa(ruta) {
  limpiarRutaEnMapa();
  const puntos = [];
  const coordenadas = (ids) =>
    ids
      .map((id) => PARADAS_POR_ID.get(id))
      .filter(Boolean)
      .map((parada) => [parada.lat, parada.lon]);
  const punteado = (camino) =>
    capasRutaMetro.push(
      L.polyline(camino, { color: "#69707e", weight: 4, dashArray: "1 8", lineCap: "round" }).addTo(mapa)
    );

  const salida = estadoRuta.paseosOrigen.get(ruta.pasos[0].desde.id);
  const llegada = estadoRuta.paseosDestino.get(ruta.pasos[ruta.pasos.length - 1].hasta.id);
  [salida, llegada].forEach((extremo) => {
    if (!extremo?.paseo) return;
    punteado(extremo.paseo.puntos);
    puntos.push(...extremo.paseo.puntos);
  });
  // El sitio al que vas, en tinta: tu ubicación ya tiene su marcador.
  if (estadoRuta.destino?.tipo === "lugar") {
    const { lat, lon } = estadoRuta.destino;
    capasRutaMetro.push(
      L.circleMarker([lat, lon], { radius: 8, color: "#1f2937", weight: 4, fillColor: "#ffffff", fillOpacity: 1 }).addTo(mapa)
    );
  }

  ruta.pasos.forEach((paso) => {
    if (paso.tipo === "tren") {
      const camino = coordenadas(paso.recorrido);
      const trazo = L.polyline(camino, { color: `#${colorSeguro(paso.linea.color) ?? "888888"}`, weight: 7, opacity: 0.9 }).addTo(mapa);
      capasRutaMetro.push(trazo);
      puntos.push(...camino);
      // El autobús, por sus calles (decisión de Abril, D1). Primero de parada
      // a parada, y se cambia cuando llega la forma, si sigue siendo esta ruta.
      if (paso.linea.id.startsWith("EMT-") && camino.length > 1) {
        const capas = capasRutaMetro;
        tramoPorLasCalles(paso.linea.id, camino)
          .then((tramo) => tramo && capas === capasRutaMetro && trazo.setLatLngs(tramo))
          .catch((error) => console.error("Sin la forma del autobús:", error));
      }
    } else {
      const camino = coordenadas([paso.desde.id, paso.hasta.id]);
      punteado(camino);
      puntos.push(...camino);
    }
  });

  // Los nodos del kit: origen y destino en el color de su línea, y los
  // cambios en tinta, que es donde se pasa de una a otra.
  const trenes = ruta.pasos.filter((paso) => paso.tipo === "tren");
  trenes.forEach((paso, i) => {
    const extremos = [[paso.desde.id, i === 0], [paso.hasta.id, i === trenes.length - 1]];
    extremos.forEach(([id, esExtremo]) => {
      const parada = PARADAS_POR_ID.get(id);
      if (!parada) return;
      capasRutaMetro.push(
        L.circleMarker([parada.lat, parada.lon], {
          radius: 7,
          color: esExtremo ? `#${colorSeguro(paso.linea.color) ?? "888888"}` : "#1f2937",
          weight: 4,
          fillColor: "#ffffff",
          fillOpacity: 1,
        }).addTo(mapa)
      );
    });
  });

  // En móvil, por encima de la hoja: encuadrada en el mapa entero, media
  // ruta quedaba tapada por las tarjetas.
  if (puntos.length > 1) {
    const hoja = consultaMovil.matches ? alturaRecogidaEnPixeles() : 0;
    mapa.fitBounds(puntos, { paddingTopLeft: [40, 40], paddingBottomRight: [40, 40 + hoja] });
  }
}

// --- RUTAS EN METRO DESDE EL BUSCADOR ---
//
// El icono de ruta de cada estación abre el planificador con ella de
// destino y, si sabemos dónde estás, con tu estación más cercana de origen.
// Entonces el primer paso de la ruta es el paseo hasta ella, por las calles.

// Tres barras de alturas distintas: la forma de la gráfica que despliega.
const SVG_AFLUENCIA = `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"
  fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 20v-6M12 20V8M18 20v-9"/></svg>`;

const SVG_RUTA = `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"
  fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
  stroke-linejoin="round"><circle cx="6" cy="5" r="2"/><path d="M6 7v4a4 4 0 0 0 4 4h4a4 4 0 0 1 4 4"/><circle cx="18" cy="19" r="2"/></svg>`;

// Sale desde donde estás si lo sabemos; si no, el origen queda por elegir
// (y «Tu ubicación» es lo primero que se ofrece al escribir en él).
function irEnMetroA(destino) {
  abrirRutaMetro({
    origen: ubicacionUsuario ? { tipo: "aqui" } : null,
    destino: destino ? { tipo: "estacion", parada: destino } : null,
  });
}

// --- A PIE, POR LAS CALLES ---
//
// El camino andando se calcula EN EL NAVEGADOR, sobre las calles peatonales
// de OpenStreetMap troceadas en celdas de 0,01° (unos 1,1 × 0,85 km), que
// genera scripts/precalcular_peatonal.py en frontend/datos/peatonal/.
//
// Por eso y no con un servicio de rutas: la página de privacidad promete que
// la posición exacta nunca sale del dispositivo. Lo único que sale es qué
// celdas se piden, que es la misma precisión de ~1 km que ya manda
// /paradas/cerca. Solo hay celdas a menos de 1,6 km de alguna estación.
const celdasPeatonales = new Map(); // "4042_-370" -> Promise<{v: [...]}>

// Pasado este número de celdas (unos 3 × 4 km) no se busca camino: quien
// está tan lejos no va a ir andando, y el cálculo se haría notar.
const MAXIMO_CELDAS_PASEO = 30;

function cargarCeldaPeatonal(clave) {
  if (!celdasPeatonales.has(clave)) {
    celdasPeatonales.set(
      clave,
      fetch(`datos/peatonal/${clave}.json`)
        .then((respuesta) => (respuesta.ok ? respuesta.json() : { v: [] }))
        .catch(() => ({ v: [] }))
    );
  }
  return celdasPeatonales.get(clave);
}

// Las coordenadas van en enteros de 1e-5 grados y, dentro de cada vía, como
// diferencias con el punto anterior: así cada celda pesa una fracción.
function decodificarVia(via) {
  const puntos = [];
  let lat = 0;
  let lon = 0;
  for (let i = 0; i < via.length; i += 2) {
    lat += via[i];
    lon += via[i + 1];
    puntos.push([lat, lon]);
  }
  return puntos;
}

// Metros entre dos puntos en enteros de 1e-5 grados. Aproximación plana: en
// tramos de calle el error es de milímetros.
function metrosEntre(a, b) {
  const dy = (a[0] - b[0]) * 1.1132;
  const dx = (a[1] - b[1]) * 1.1132 * Math.cos((a[0] / 1e5) * (Math.PI / 180));
  return Math.hypot(dx, dy);
}

// Dijkstra con un montículo binario. Devuelve los índices del camino o null.
function caminoMasCorto(vecinos, inicio, fin) {
  const distancia = new Float64Array(vecinos.length).fill(Infinity);
  const previo = new Int32Array(vecinos.length).fill(-1);
  const monticulo = [[0, inicio]];
  distancia[inicio] = 0;

  const subir = (i) => {
    while (i > 0) {
      const padre = (i - 1) >> 1;
      if (monticulo[padre][0] <= monticulo[i][0]) break;
      [monticulo[padre], monticulo[i]] = [monticulo[i], monticulo[padre]];
      i = padre;
    }
  };
  const bajar = (i) => {
    for (;;) {
      const izq = 2 * i + 1;
      const der = izq + 1;
      let menor = i;
      if (izq < monticulo.length && monticulo[izq][0] < monticulo[menor][0]) menor = izq;
      if (der < monticulo.length && monticulo[der][0] < monticulo[menor][0]) menor = der;
      if (menor === i) break;
      [monticulo[menor], monticulo[i]] = [monticulo[i], monticulo[menor]];
      i = menor;
    }
  };

  while (monticulo.length > 0) {
    const [d, nodo] = monticulo[0];
    const ultimo = monticulo.pop();
    if (monticulo.length > 0) {
      monticulo[0] = ultimo;
      bajar(0);
    }
    if (d > distancia[nodo]) continue;
    if (nodo === fin) break;
    for (const [vecino, metros] of vecinos[nodo]) {
      const nueva = d + metros;
      if (nueva < distancia[vecino]) {
        distancia[vecino] = nueva;
        previo[vecino] = nodo;
        monticulo.push([nueva, vecino]);
        subir(monticulo.length - 1);
      }
    }
  }

  if (distancia[fin] === Infinity) {
    return null;
  }
  const camino = [];
  for (let nodo = fin; nodo !== -1; nodo = previo[nodo]) camino.push(nodo);
  return camino.reverse();
}

// El paseo de `desde` a `hasta` ({lat, lon}): { metros, puntos, aproximado }.
// Si no hay celdas o no se encuentra camino, la estimación de siempre (línea
// recta con el rodeo de RODEO_CALLEJERO), marcada como aproximada.
async function caminoAndando(desde, hasta) {
  const aproximado = {
    metros: distanciaEnMetros(desde, hasta) * RODEO_CALLEJERO,
    puntos: [[desde.lat, desde.lon], [hasta.lat, hasta.lon]],
    aproximado: true,
  };

  const celda = (grados) => Math.floor(grados * 100);
  const filas = [Math.min(celda(desde.lat), celda(hasta.lat)) - 1, Math.max(celda(desde.lat), celda(hasta.lat)) + 1];
  const columnas = [Math.min(celda(desde.lon), celda(hasta.lon)) - 1, Math.max(celda(desde.lon), celda(hasta.lon)) + 1];
  const claves = [];
  for (let f = filas[0]; f <= filas[1]; f++) {
    for (let c = columnas[0]; c <= columnas[1]; c++) claves.push(`${f}_${c}`);
  }
  if (claves.length > MAXIMO_CELDAS_PASEO) {
    return aproximado;
  }

  const celdas = await Promise.all(claves.map(cargarCeldaPeatonal));

  // Los cruces se reconocen porque dos vías comparten el mismo punto exacto,
  // también entre celdas distintas: el script parte las vías por los bordes
  // conservando el punto del corte en las dos.
  const indice = new Map();
  const nodos = [];
  const vecinos = [];
  const nodo = (punto) => {
    const clave = `${punto[0]},${punto[1]}`;
    let i = indice.get(clave);
    if (i === undefined) {
      i = nodos.length;
      indice.set(clave, i);
      nodos.push(punto);
      vecinos.push([]);
    }
    return i;
  };
  celdas.forEach(({ v }) =>
    v.forEach((via) => {
      const puntos = decodificarVia(via);
      for (let i = 1; i < puntos.length; i++) {
        const a = nodo(puntos[i - 1]);
        const b = nodo(puntos[i]);
        const metros = metrosEntre(puntos[i - 1], puntos[i]);
        vecinos[a].push([b, metros]);
        vecinos[b].push([a, metros]);
      }
    })
  );
  if (nodos.length === 0) {
    return aproximado;
  }

  const enEnteros = (p) => [Math.round(p.lat * 1e5), Math.round(p.lon * 1e5)];
  const masCercano = (punto) => {
    let mejor = 0;
    let menor = Infinity;
    nodos.forEach((n, i) => {
      const m = metrosEntre(n, punto);
      if (m < menor) {
        menor = m;
        mejor = i;
      }
    });
    return [mejor, menor];
  };

  const origen = enEnteros(desde);
  const destino = enEnteros(hasta);
  const [inicio, hastaInicio] = masCercano(origen);
  const [fin, desdeFin] = masCercano(destino);
  const camino = caminoMasCorto(vecinos, inicio, fin);
  if (!camino) {
    return aproximado;
  }

  let metros = hastaInicio + desdeFin;
  for (let i = 1; i < camino.length; i++) metros += metrosEntre(nodos[camino[i - 1]], nodos[camino[i]]);

  const puntos = [origen, ...camino.map((i) => nodos[i]), destino].map(([la, lo]) => [la / 1e5, lo / 1e5]);
  return { metros, puntos, aproximado: false };
}

function limpiarRutaEnMapa() {
  capasRutaMetro.forEach((capa) => mapa.removeLayer(capa));
  capasRutaMetro = [];
}

// origen y destino son extremos (ver estadoRuta) o null para dejarlo vacío.
async function abrirRutaMetro({ origen = null, destino = null } = {}) {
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

botonVolverRuta.addEventListener("click", () => {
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
    estadoRuta[cual] = null;
    pintarSugerencias(campo);
  });
  campo.addEventListener("focus", () => pintarSugerencias(campo));
  campo.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") cerrarSugerencias();
    // Flecha abajo baja a la lista, como en cualquier autocompletado.
    if (evento.key === "ArrowDown" && !listaSugerencias.hidden) {
      evento.preventDefault();
      listaSugerencias.querySelector("button")?.focus();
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
botonComoLlegar.addEventListener("click", () => irEnMetroA(null));

botonTachar.addEventListener("click", tacharEstacion);
inputTachar.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter") tacharEstacion();
});
casillaPaso.addEventListener("change", calcularRutaMetro);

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
  // Con origen y destino cuando ya los hay; sin ellos, la vista vacía.
  rutaMetro: (origen, destino) =>
    origen && destino
      ? `#/como-llegar/${encodeURIComponent(origen)}/${encodeURIComponent(destino)}`
      : "#/como-llegar",
  busqueda: () => "#/",
};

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
  };
}

async function irADondeDigaLaRuta() {
  const { tipo, id, otroId } = leerRuta();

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

// Y al abrir: si el enlace trae una parada, se abre en ella.
irADondeDigaLaRuta();
