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
// «Salir a las…» y «Llegar antes de…» (2026-12-23) valen para hoy y mañana y
// van con horarios, sin nada en vivo: ver `para` en backend/endpoints/ruta.py.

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
const selectorModoHora = document.getElementById("ruta-modo-hora");
const inputHoraRuta = document.getElementById("ruta-hora");
const listaSugerencias = document.getElementById("ruta-sugerencias");

const estadoRuta = {
  // Los cortes (obras, huelgas): ids de línea y de estación. Se mandan a
  // /ruta, que los quita de la red antes de buscar.
  cerradas: new Set(),
  tachadas: new Set(),
  // Tramos que el CRTM da por cortados y la persona usa igualmente, por si el
  // aviso está mal. Solo en esta visita: guardarlo la mandaría por un corte de
  // verdad semanas después.
  reabiertos: new Set(),
  // De los que se evitan, los que cambian esta ruta (los dice /ruta).
  tramosEvitados: [],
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

// Los portales elegidos en esta pestaña, por su clave «portal-N». Solo en
// memoria: un portal suele ser tu casa o tu trabajo, y en la dirección de la
// página se quedaba en el historial, se sincronizaba con la cuenta del
// navegador y viajaba en cualquier enlace copiado (auditoría de seguridad,
// hallazgo 8). El precio: al recargar, ese extremo se vacía.
const PORTALES_DE_ESTA_PESTANA = new Map();

// Para la dirección de la página: la estación por su id, tu ubicación como
// «aqui» (sin coordenadas: la posición no se escribe en ningún sitio), un
// lugar de lugares.json por sus coordenadas, que son públicas, y un portal
// por su clave de esta pestaña.
function claveDeExtremo(extremo) {
  if (!extremo) return null;
  if (extremo.tipo === "estacion") return extremo.parada.id;
  if (extremo.tipo === "aqui") return "aqui";
  if (extremo.portal) {
    for (const [clave, guardado] of PORTALES_DE_ESTA_PESTANA) {
      if (guardado === extremo) return clave;
    }
    const clave = `portal-${PORTALES_DE_ESTA_PESTANA.size + 1}`;
    PORTALES_DE_ESTA_PESTANA.set(clave, extremo);
    return clave;
  }
  return `l:${extremo.lat.toFixed(5)},${extremo.lon.toFixed(5)}`;
}

async function extremoDeClave(clave) {
  if (!clave) return null;
  if (clave === "aqui") return { tipo: "aqui" };
  if (clave.startsWith("portal-")) return PORTALES_DE_ESTA_PESTANA.get(clave) ?? null;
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

// --- RUTAS RECIENTES (decisión de Abril, 2026-12-11) ---
//
// Las tres últimas que se calcularon, en localStorage, como las paradas
// recientes. Salen bajo los campos mientras falta el origen o el destino.
// Se guarda lo justo para rehacer cada extremo: la estación por su id, «Tu
// ubicación» sin coordenadas, y un lugar o calle de lugares.json por su
// nombre y sus coordenadas, que son públicos. Los portales NO se guardan:
// suelen ser tu casa o tu trabajo (ver PORTALES_DE_ESTA_PESTANA).
const CLAVE_RUTAS_RECIENTES = "moom:rutas-recientes";
const MAXIMO_RUTAS_RECIENTES = 3;

function extremoParaGuardar(extremo) {
  if (extremo.tipo === "estacion") return { id: extremo.parada.id };
  if (extremo.tipo === "aqui") return { aqui: true };
  if (extremo.portal) return null;
  return { nombre: extremo.nombre, lat: extremo.lat, lon: extremo.lon, zona: extremo.zona ?? null };
}

function extremoGuardado(guardado) {
  if (guardado?.aqui) return { tipo: "aqui" };
  if (guardado?.id) {
    // Una estación que ya no existe tras un volcado se omite al pintar.
    const parada = PARADAS_POR_ID.get(guardado.id);
    return parada && esPlanificable(parada) ? { tipo: "estacion", parada } : null;
  }
  if (guardado?.nombre) return { tipo: "lugar", ...guardado };
  return null;
}

function rutasRecientesGuardadas() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_RUTAS_RECIENTES));
    return Array.isArray(guardado) ? guardado : [];
  } catch (error) {
    // JSON corrupto, o localStorage no disponible (navegación privada).
    return [];
  }
}

function recordarRutaReciente(origen, destino) {
  const nueva = { origen: extremoParaGuardar(origen), destino: extremoParaGuardar(destino) };
  if (!nueva.origen || !nueva.destino) return;
  // La recién calculada va primero; si ya estaba, sube en vez de repetirse.
  const igual = JSON.stringify(nueva);
  const rutas = [nueva, ...rutasRecientesGuardadas().filter((r) => JSON.stringify(r) !== igual)];
  try {
    localStorage.setItem(CLAVE_RUTAS_RECIENTES, JSON.stringify(rutas.slice(0, MAXIMO_RUTAS_RECIENTES)));
  } catch (error) {
    // Almacenamiento lleno o bloqueado: no habrá atajo, nada más.
    console.error("No se pudo recordar la ruta reciente:", error);
  }
}

// --- CASA Y TRABAJO (decisión de Abril, 2026-12-23) ---
//
// Lo primero que se ofrece en los dos campos, antes de escribir. Aquí SÍ se
// guarda el portal, a diferencia de en las rutas recientes: lo pide la persona
// al añadirlo, no ocurre solo. Nunca sale de localStorage; privacidad.html (y
// sus 28 traducciones) lo dice, y se borra en Ajustes.
const CLAVE_SITIOS = "moom:sitios";
const SITIOS = {
  casa: { nombre: "sitio.casa", anadir: "sitio.anadirCasa", borrar: "borrar-casa" },
  trabajo: { nombre: "sitio.trabajo", anadir: "sitio.anadirTrabajo", borrar: "borrar-trabajo" },
};
// { campo, cual } mientras se busca la dirección que se va a guardar.
let sitioPorGuardar = null;

function sitiosGuardados() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_SITIOS)) ?? {};
  } catch (error) {
    // JSON corrupto, o localStorage no disponible (navegación privada).
    return {};
  }
}

// `extremo` null lo borra.
function guardarSitio(cual, extremo) {
  const sitios = sitiosGuardados();
  delete sitios[cual];
  if (extremo) {
    const { nombre, lat, lon, zona = null, portal = false } = extremo;
    sitios[cual] = extremo.tipo === "estacion" ? { id: extremo.parada.id } : { nombre, lat, lon, zona, portal };
  }
  try {
    if (Object.keys(sitios).length) localStorage.setItem(CLAVE_SITIOS, JSON.stringify(sitios));
    else localStorage.removeItem(CLAVE_SITIOS);
  } catch (error) {
    // Almacenamiento lleno o bloqueado: la ruta se calcula igual.
    console.error("No se pudo guardar el sitio:", error);
  }
}

// Casa y Trabajo para la lista: el sitio guardado con su nombre, o
// { anadir } si falta (o si su estación ya no existe tras un volcado).
function sugerenciasDeSitios() {
  const sitios = sitiosGuardados();
  return Object.entries(SITIOS).map(([cual, textos]) => {
    const extremo = extremoGuardado(sitios[cual]);
    return extremo ? { ...extremo, sitio: t(textos.nombre) } : { anadir: cual, sitio: t(textos.anadir) };
  });
}

function empezarAGuardarSitio(campo, cual) {
  sitioPorGuardar = { campo, cual };
  campo.value = "";
  campo.placeholder = t(SITIOS[cual].anadir);
  campo.focus();
  pintarSugerencias(campo);
}

function dejarDeGuardarSitio() {
  if (!sitioPorGuardar) return;
  const { campo } = sitioPorGuardar;
  campo.placeholder = t(campo.dataset.tPlaceholder);
  sitioPorGuardar = null;
}

function pintarBorrarSitios() {
  const sitios = sitiosGuardados();
  Object.entries(SITIOS).forEach(([cual, { borrar }]) => {
    document.getElementById(borrar).parentElement.hidden = !sitios[cual];
  });
}

Object.entries(SITIOS).forEach(([cual, { borrar }]) => {
  document.getElementById(borrar).addEventListener("click", () => {
    guardarSitio(cual, null);
    pintarBorrarSitios();
    // El botón desaparece bajo el foco: se deja en el título de la vista.
    document.getElementById("titulo-ajustes").focus();
  });
});

// Debajo del mensaje de «elige origen y destino», con las fichas de las
// sugerencias. Tocar una la calcula saliendo ahora.
function pintarRutasRecientes() {
  const rutas = rutasRecientesGuardadas()
    .map((r) => ({ origen: extremoGuardado(r.origen), destino: extremoGuardado(r.destino) }))
    .filter((r) => r.origen && r.destino);
  if (rutas.length === 0) return;
  const lista = elemento("ul", "ruta-sugerencias ruta-recientes");
  lista.appendChild(elemento("li", "grupo-sugerencias", t("grupo.recientes")));
  rutas.forEach(({ origen, destino }) => {
    const item = elemento("li");
    const boton = elemento("button");
    boton.type = "button";
    const flecha = document.documentElement.dir === "rtl" ? "←" : "→";
    boton.appendChild(elemento("span", "", `${etiquetaDeExtremo(origen)} ${flecha} ${etiquetaDeExtremo(destino)}`));
    boton.addEventListener("click", () => abrirRutaMetro({ origen, destino }));
    item.appendChild(boton);
    lista.appendChild(item);
  });
  resultadoRuta.appendChild(lista);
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
// Si lo que se ve es la lista de antes de escribir (Casa, Trabajo…).
let sugerenciasSinConsulta = false;

async function pintarSugerencias(campo) {
  campoDeSugerencias = campo;
  const consulta = normalizarDestino(campo.value.trim());
  const esOrigen = campo === inputRutaOrigen;
  // Mientras carga el archivo de lugares no puede quedarse la lista de antes
  // de escribir: un Intro rápido elegiría Casa en vez de lo que se busca.
  if (consulta && sugerenciasSinConsulta) {
    listaSugerencias.innerHTML = "";
    listaSugerencias.hidden = true;
  }
  const lugares = consulta.length >= 2 ? await cargarLugares() : [];
  // Mientras llegaba el archivo se pudo seguir escribiendo o salir del campo.
  if (campoDeSugerencias !== campo || normalizarDestino(campo.value.trim()) !== consulta) return;

  sugerenciasSinConsulta = !consulta;
  const grupos = [];
  if (esOrigen && !sitioPorGuardar && (!consulta || normalizarDestino(t("ruta.tuUbicacion")).includes(consulta))) {
    grupos.push([null, [{ tipo: "aqui" }]]);
  }
  if (!consulta && !sitioPorGuardar) {
    grupos.push([null, sugerenciasDeSitios()]);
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

  // Combobox con lista de opciones: el foco se queda en el campo y las
  // flechas mueven la opción activa (aria-activedescendant, en ruta-vista.js).
  // Antes los campos decían «combobox» pero Flecha abajo saltaba a una lista
  // de botones sueltos: el lector anunciaba un control y se manejaba otro.
  // Siguen siendo <button> para no tocar el arreglo de Safari ni el CSS.
  listaSugerencias.innerHTML = "";
  campo.removeAttribute("aria-activedescendant");
  let numero = 0;
  grupos.forEach(([titulo, extremos]) => {
    if (extremos.length === 0) return;
    if (titulo) {
      const encabezado = elemento("li", "grupo-sugerencias", titulo);
      encabezado.setAttribute("role", "presentation");
      listaSugerencias.appendChild(encabezado);
    }
    extremos.forEach((extremo) => {
      const item = elemento("li");
      item.setAttribute("role", "presentation");
      const boton = elemento("button");
      boton.type = "button";
      boton.id = `sugerencia-${numero++}`;
      boton.tabIndex = -1;
      boton.setAttribute("role", "option");
      boton.setAttribute("aria-selected", "false");
      const nombre = extremo.anadir ? null : extremo.tipo === "estacion" ? extremo.parada.nombre : etiquetaDeExtremo(extremo);
      boton.appendChild(elemento("span", "", extremo.sitio ?? nombre));
      const detalle = extremo.sitio ? nombre : extremo.tipo === "estacion" ? t(`red.${redDe(extremo.parada)}`) : extremo.zona;
      if (detalle) boton.appendChild(elemento("small", "", detalle));
      boton.addEventListener("click", () =>
        extremo.anadir ? empezarAGuardarSitio(campo, extremo.anadir) : elegirExtremo(campo, extremo)
      );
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
  dejarDeGuardarSitio();
  listaSugerencias.hidden = true;
  [inputRutaOrigen, inputRutaDestino].forEach((campo) => {
    campo.setAttribute("aria-expanded", "false");
    campo.removeAttribute("aria-activedescendant");
  });
}

function elegirExtremo(campo, extremo) {
  if (sitioPorGuardar?.campo === campo) guardarSitio(sitioPorGuardar.cual, extremo);
  estadoRuta[campo === inputRutaOrigen ? "origen" : "destino"] = extremo;
  campo.value = etiquetaDeExtremo(extremo);
  cerrarSugerencias();
  calcularRutaMetro();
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
