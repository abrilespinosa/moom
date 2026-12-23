// --- A PIE HASTA LAS ESTACIONES DE ALREDEDOR ---
//
// Desde tu ubicación o hasta un lugar no hay una estación obvia: se mandan a
// /ruta las de alrededor, cada una con su paseo por las calles, y RAPTOR
// escoge. 1,5 km en línea recta son ~25 minutos andando con el rodeo; más
// lejos ya no se va a pie. Si no hay ninguna tan cerca (las afueras), las
// tres más próximas, para que salga algo y se vea cuánto hay que andar.
const RADIO_ESTACIONES_CERCA = 1500;
const MAXIMO_ESTACIONES_CERCA = 8;
const PARADAS_BUS_CERCA = 4;
// El tope que acepta /ruta (_estaciones_con_paseo): un paseo más largo
// tumba la petición entera.
const PASEO_MAXIMO = 3 * 3600;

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
  // Con el filtro de accesibles, las ocho más cercanas de las que valen: si
  // no, podían ser las ocho inaccesibles y no salía ruta.
  const cercanas = estacionesPlanificables()
    .filter((parada) => !soloAccesibles || esAccesible(parada))
    .map((parada) => [parada, distanciaEnMetros(punto, parada)])
    .sort((a, b) => a[1] - b[1]);
  let elegidas = cercanas.filter(([, metros]) => metros <= RADIO_ESTACIONES_CERCA).slice(0, MAXIMO_ESTACIONES_CERCA);
  // Y las paradas de autobús más cercanas, siempre (decisión de Abril,
  // 2026-12-09, opción B): a un pueblo sin tren no se llegaba andando a su
  // parada. Cuatro bastan: desde cada una RAPTOR alcanza las de alrededor
  // por los pasillos de 300 m. Son mucho más densas que las estaciones, así
  // que el servidor sabe mejor dónde estás; privacidad.html lo dice.
  const paradasBus = TODAS_LAS_PARADAS.filter((parada) => parada.fuente === "EMT" || parada.fuente === "CRTM")
    .map((parada) => [parada, distanciaEnMetros(punto, parada)])
    .sort((a, b) => a[1] - b[1])
    .slice(0, PARADAS_BUS_CERCA)
    .filter(([, metros]) => metros <= RADIO_ESTACIONES_CERCA);
  // Sin nada a mano (las afueras), las tres estaciones más próximas, para
  // que salga algo y se vea cuánto hay que andar. Solo si tampoco hay
  // autobús: en Majadahonda eran paseos de 3 h que el backend rechaza
  // (máximo 3 h), y con ellos se perdía la petición entera, autobuses
  // incluidos (reportado el 2026-12-09).
  if (elegidas.length === 0 && paradasBus.length === 0) elegidas = cercanas.slice(0, 3);
  elegidas = [...elegidas, ...paradasBus];
  const accesos = await cargarAccesos();
  const ahora = segundosDeSalida();
  return Promise.all(
    elegidas.map(async ([parada, metros]) => {
      // Abierto cuando llegas andando, no ahora. Hacia el destino se mira
      // también con la hora de ahora: la de llegada no se sabe hasta tener la
      // ruta (ponytail: un acceso que cierra mientras viajas no se ve).
      const llegas = ahora + (metros * RODEO_CALLEJERO / VELOCIDAD_ANDANDO) * 3600;
      // Qué boca tiene el ascensor no viene en los datos, así que con el
      // filtro se va al centro de la estación en vez de elegir una al azar.
      const entrada = soloAccesibles ? parada : entradaMasCercana(punto, parada, accesos, llegas);
      const paseo = await caminoAndando(punto, entrada);
      // Al minuto y hacia arriba: varios paseos exactos juntos dirían dónde
      // estás con unos metros de error, y la posición no sale del móvil
      // (privacidad.html). Hacia arriba porque es mejor llegar con margen.
      const segundos = Math.ceil((paseo.metros / VELOCIDAD_ANDANDO) * 60) * 60;
      return { parada, segundos, paseo };
    })
  ).then((paseos) => paseos.filter(({ segundos }) => segundos <= PASEO_MAXIMO));
}

// --- OTRA HORA ---
//
// Un datetime-local no lleva zona horaria: lo que se elige es la hora del
// reloj de Madrid, y así se manda. Por eso todo aquí son textos
// «AAAA-MM-DDTHH:MM» y nunca un Date, que la leería en la zona del móvil.
function limitesDeHora() {
  const { fecha, segundos } = ahoraEnMadrid();
  const dosCifras = (n) => String(Math.floor(n)).padStart(2, "0");
  // A mediodía en UTC, sumar un día no tropieza con ningún cambio de hora.
  const manana = new Date(Date.parse(`${fecha}T12:00:00Z`) + 24 * 3600 * 1000).toISOString().slice(0, 10);
  return {
    desde: `${fecha}T${dosCifras(segundos / 3600)}:${dosCifras((segundos / 60) % 60)}`,
    hasta: `${manana}T23:59`,
  };
}

// La hora elegida, o null si se sale ahora. Fuera de hoy y mañana se lleva al
// límite más cercano: escribiéndola a mano, min y max no la frenan.
function horaElegida() {
  if (selectorModoHora.value === "ahora") return null;
  const { desde, hasta } = limitesDeHora();
  const elegida = inputHoraRuta.value;
  const valida = !elegida || elegida < desde ? desde : elegida > hasta ? hasta : elegida;
  if (valida !== elegida) inputHoraRuta.value = valida;
  return valida;
}

function segundosDeSalida() {
  const elegida = horaElegida();
  if (!elegida) return ahoraEnMadrid().segundos;
  const [horas, minutosElegidos] = elegida.slice(11).split(":").map(Number);
  return horas * 3600 + minutosElegidos * 60;
}

selectorModoHora.addEventListener("change", () => {
  const { desde, hasta } = limitesDeHora();
  inputHoraRuta.min = desde;
  inputHoraRuta.max = hasta;
  inputHoraRuta.hidden = selectorModoHora.value === "ahora";
  calcularRutaMetro();
});
inputHoraRuta.addEventListener("change", calcularRutaMetro);

// El filtro de accesibles del mapa también manda aquí (decisión de Abril,
// 2026-12-23). app.js ya ha cambiado soloAccesibles: su escucha va antes.
botonAccesibles.addEventListener("click", () => {
  if (planificadorVisible) calcularRutaMetro();
});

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

const ESPERA_DE_CORTES = 3000;

function cortesDeEstaRuta() {
  return cortesDelDia((horaElegida() ?? ahoraEnMadrid().fecha).slice(0, 10));
}

// Encima de las rutas: qué tramo se ha evitado, hasta cuándo, el aviso oficial
// y cómo usarlo igualmente. Solo si cambia ESTA ruta, o si la persona lo ha
// reabierto: entonces tiene que ver que va contra el aviso.
function pintarCortes() {
  cortesDeEstaRuta().forEach((aviso) => {
    const clave = claveDeCorte(aviso);
    const reabierto = estadoRuta.reabiertos.has(clave);
    if (!reabierto && !estadoRuta.tramosEvitados.includes(clave)) return;

    const caja = elemento("div", "ruta-corte");
    const titulo = elemento("p", "ruta-corte-titulo");
    const linea = LINEAS_POR_ID.get(aviso.corte.linea);
    if (linea) titulo.appendChild(chipDeRuta(linea));
    const nombre = (id) => PARADAS_POR_ID.get(id)?.nombre ?? id;
    titulo.appendChild(elemento("span", "", `${nombre(aviso.corte.desde)} – ${nombre(aviso.corte.hasta)}`));
    caja.appendChild(titulo);
    caja.appendChild(elemento("p", "", t(reabierto ? "corte.usado" : "corte.evitado")));
    if (aviso.empieza && aviso.termina) {
      const fecha = (dia) => dia.split("-").map(Number).reverse().join("/");
      caja.appendChild(elemento("p", "", `${fecha(aviso.empieza)} – ${fecha(aviso.termina)}`));
    }

    const boton = elemento("button", "ruta-corte-boton", t(reabierto ? "corte.evitar" : "corte.usar"));
    boton.type = "button";
    boton.addEventListener("click", () => {
      reabierto ? estadoRuta.reabiertos.delete(clave) : estadoRuta.reabiertos.add(clave);
      calcularRutaMetro();
    });
    caja.appendChild(boton);
    if (aviso.masInfo) {
      const enlace = elemento("a", "", t("avisos.verWeb"));
      enlace.href = aviso.masInfo;
      enlace.target = "_blank";
      enlace.rel = "noopener noreferrer";
      caja.appendChild(enlace);
    }
    resultadoRuta.appendChild(caja);
  });
}

async function calcularRutaMetro() {
  // El número sube ANTES de cualquier salida temprana: si no, un cálculo que
  // termina sin pedir nada (falta un extremo) dejaba viva la respuesta del
  // anterior, que llegaba y pintaba la ruta de un destino ya borrado.
  const numero = ++ultimoCalculoRuta;
  pintarTachadas();
  const { origen, destino } = estadoRuta;

  if (!origen || !destino) {
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.eligeEstaciones"));
    pintarRutasRecientes();
    return;
  }
  if (origen.tipo === "estacion" && destino.tipo === "estacion" && origen.parada.id === destino.parada.id) {
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.mismaEstacion"));
    return;
  }

  escribirRuta(RUTAS.rutaMetro(claveDeExtremo(origen), claveDeExtremo(destino)));

  if (origen.tipo === "aqui" && !ubicacionUsuario) {
    pedirUbicacionParaRuta();
    return;
  }

  // Los paseos van ANTES de pedir la ruta: un tren que sale antes de que
  // llegues a la estación no te sirve. Las celdas de calles se piden del
  // propio sitio y la posición no sale del dispositivo: a /ruta solo van
  // estaciones y segundos.
  // Y los cortes: al abrir un enlace a una ruta aún no han llegado. Con tope,
  // que la web del CRTM puede tardar; si llegan después, se recalcula.
  let cortesATiempo = false;
  const [salidas, llegadas] = await Promise.all([
    estacionesConPaseo(origen),
    estacionesConPaseo(destino),
    Promise.race([cortesListos.then(() => (cortesATiempo = true)), new Promise((sigue) => setTimeout(sigue, ESPERA_DE_CORTES))]),
  ]);
  if (numero !== ultimoCalculoRuta) return;
  if (!cortesATiempo) {
    cortesListos.then(() => {
      if (numero === ultimoCalculoRuta && planificadorVisible && cortesAvisados.length) calcularRutaMetro();
    });
  }
  if (salidas.length === 0 || llegadas.length === 0) {
    limpiarRutaEnMapa();
    pintarMensajeRuta(t("ruta.sinCamino"));
    return;
  }

  const lista = (paseos) => paseos.map(({ parada, segundos }) => `${parada.id}:${segundos}`).join(",");
  const { fecha, segundos } = ahoraEnMadrid();
  const parametros = new URLSearchParams({
    origen: lista(salidas),
    destino: lista(llegadas),
    fecha,
    segundos: String(segundos),
    modo_tachadas: casillaPaso.checked ? "paso" : "corte",
  });
  if (soloAccesibles) parametros.set("accesible", "true");
  const para = horaElegida();
  if (para) {
    parametros.set("para", para);
    parametros.set("llegar", String(selectorModoHora.value === "llegar"));
  }
  if (estadoRuta.cerradas.size) parametros.set("cerradas", [...estadoRuta.cerradas].join(","));
  const tramos = cortesDeEstaRuta().map(claveDeCorte).filter((clave) => !estadoRuta.reabiertos.has(clave));
  if (tramos.length) parametros.set("tramos", tramos.join(","));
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
  recordarRutaReciente(origen, destino);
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
  estadoRuta.rutas = rutasConBici(datos.rutas, datos.rutasBici ?? []);
  estadoRuta.ahora = datos.ahora;
  estadoRuta.pendientes = datos.pendientes;
  estadoRuta.cercanias = datos.cercanias;
  estadoRuta.tramosEvitados = datos.tramosEvitados ?? [];

  const claves = datos.rutas.map(claveDeRuta);
  if (!estadoRuta.elegidaPorTi || !claves.includes(estadoRuta.abierta)) {
    estadoRuta.abierta = claves[0] ?? null;
    estadoRuta.elegidaPorTi = false;
  }
  pintarRutas();
}

// Las de BiciMAD entre las demás, por hora de llegada (decisión de Abril,
// opción B), pero nunca la primera: la bici es una opción extra.
function rutasConBici(rutas, enBici) {
  const todas = [...rutas, ...enBici].sort((a, b) => a.llegada - b.llegada);
  const primera = todas.findIndex((ruta) => !enBici.includes(ruta));
  if (primera > 0) todas.unshift(...todas.splice(primera, 1));
  return todas;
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
  pintarCortes();

  if (soloAccesibles) {
    resultadoRuta.appendChild(elemento("p", "ruta-nota", t("ruta.soloAccesibles")));
  }

  if (!estadoRuta.cercanias) {
    resultadoRuta.appendChild(elemento("p", "ruta-nota", t("ruta.sinCercanias")));
  }

  if (rutas.length === 0 && !estadoRuta.pendientes) {
    limpiarRutaEnMapa();
    const cortes = estadoRuta.cerradas.size + estadoRuta.tachadas.size;
    resultadoRuta.appendChild(
      elemento("p", "ruta-mensaje", t(cortes > 0 ? "ruta.sinCaminoConCortes" : soloAccesibles ? "ruta.sinCaminoAccesible" : horaElegida() ? "ruta.sinCaminoEntonces" : "ruta.sinCamino"))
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
      // En el móvil, elegir una ruta es verla sobre el mapa; y tocar su
      // resumen desde allí, volver a sus pasos a pantalla completa.
      if (consultaMovil.matches) {
        if (rutaEnMapa()) {
          verPasosDeLaRuta();
          return;
        }
        estadoRuta.abierta = clave;
        estadoRuta.elegidaPorTi = true;
        verRutaEnMapa(true);
        return;
      }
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

  // Antes de encuadrar: el encuadre deja libre lo que tapa la hoja.
  if (rutaEnMapa()) ajustarHojaAlResumen();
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
    const siguiente = ruta.pasos[i + 1];

    if (paso.tipo === "tren") {
      // En autobús, el número de la marquesina (decisión de Abril, A2): en
      // Plaza de Castilla hay veinte paradas con el mismo nombre. Y sin
      // «cambia de andén», que en una parada de autobús no hay.
      const subida = PARADAS_POR_ID.get(paso.desde.id);
      const enBus = subida && llevaCodigo(subida);
      const nombre = enBus ? `${t("ficha.codigo", { codigo: codigoDeParada(subida) })} · ${paso.desde.nombre}` : paso.desde.nombre;
      const titulo = anterior?.tipo === "tren" && !enBus ? `${nombre} · ${t("ruta.cambiaDeAnden")}` : nombre;
      const texto = fila(horaDePaso(paso), "ruta-tren", titulo, paso.linea.color);
      // El cambio dentro del mismo intercambiador va aquí, no en un nodo
      // propio: si no, «Intercambiador de Plaza Castilla» salía dos veces
      // seguidas (reportado el 2026-12-09).
      if (anterior?.tipo === "pasillo" && enElMismoSitio(anterior)) {
        texto.appendChild(elemento("small", "", textoDePasillo(anterior, true)));
      }

      const linea = elemento("span", "ruta-linea");
      linea.appendChild(chipDeRuta(paso.linea));
      linea.appendChild(document.createTextNode(t("ruta.hacia", { destino: paso.hacia })));
      texto.appendChild(linea);

      const detalle = elemento("small", "");
      detalle.appendChild(estadoDePaso(paso));
      // En bici no hay paradas: cuánto se tarda pedaleando.
      detalle.appendChild(document.createTextNode(" · "));
      detalle.appendChild(
        paso.linea.id === "BICIMAD"
          ? document.createTextNode(duracionLegible(minutos(paso.llegada - paso.salida)))
          : paradasDelTramo(paso)
      );
      if (paso.estimada) detalle.appendChild(document.createTextNode(` · ${t("ruta.estimado")}`));
      texto.appendChild(detalle);
      return;
    }

    if (siguiente?.tipo === "tren" && enElMismoSitio(paso)) return;
    const calle = paso.porLaCalle === true;
    const texto = fila(
      horaDeMadrid(paso.llegada - paso.segundos),
      calle ? "ruta-pasillo ruta-calle" : "ruta-pasillo",
      paso.desde.nombre
    );
    texto.appendChild(elemento("small", calle ? "ruta-sal-a-la-calle" : "", textoDePasillo(paso, false)));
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

// «N paradas», que se despliega con las intermedias (pedido por Abril el
// 2026-12-18). El backend ya mandaba el recorrido; antes solo servía para
// dibujar el tramo en el mapa. Sin subida ni bajada, que ya son filas de la
// espina, y sin los ids que el volcado ya no tenga. Lo que esté abierto se
// apunta aparte porque pintarRutas() rehace la espina cuando llegan los
// tiempos afinados, y el desplegable se cerraba solo.
const tramosDesplegados = new Set();

function paradasDelTramo(paso) {
  const texto = t("ruta.nParadas", { n: paso.paradas });
  const intermedias = paso.recorrido
    .slice(1, -1)
    .map((id) => PARADAS_POR_ID.get(id)?.nombre)
    .filter(Boolean);
  if (intermedias.length === 0) return document.createTextNode(texto);

  const clave = `${paso.linea.id}|${paso.desde.id}|${paso.hasta.id}`;
  const detalles = elemento("details", "ruta-paradas");
  detalles.open = tramosDesplegados.has(clave);
  detalles.addEventListener("toggle", () => {
    if (detalles.open) tramosDesplegados.add(clave);
    else tramosDesplegados.delete(clave);
  });
  detalles.appendChild(elemento("summary", "", texto));
  const lista = elemento("ol", "");
  intermedias.forEach((nombre) => lista.appendChild(elemento("li", "", nombre)));
  detalles.appendChild(lista);
  return detalles;
}

// Un pasillo entre redes. Solo se afirma lo que dice pasillos.csv: «Sal a la
// calle» cuando no hay forma de hacerlo por dentro, «por dentro» cuando sí, y
// si no se sabe, solo que se va andando. `soloRed`: dentro del mismo sitio el
// nombre ya está en el nodo, así que se dice a qué red se cambia («Por dentro
// hasta Metro»).
function textoDePasillo(paso, soloRed) {
  const tiempo = duracionLegible(minutos(paso.segundos));
  // Con su red detrás: de Colonia Jardín (Metro) se va a Colonia Jardín
  // (Metro Ligero), y sin ella el paso decía «andando hasta» donde ya estás.
  const llegada = PARADAS_POR_ID.get(paso.hasta.id);
  // A una parada de autobús, con su número: «Cibeles» son nueve postes.
  // ponytail: «cruza a la de enfrente» (B2) necesita saber qué acera es
  // cada parada, y el GTFS de la EMT no trae direcciones.
  const estacion = !llegada
    ? paso.hasta.nombre
    : llevaCodigo(llegada)
      ? `${t("ficha.codigo", { codigo: codigoDeParada(llegada) })} · ${paso.hasta.nombre}`
      : soloRed
        ? t(`red.${redDe(llegada)}`)
        : nombreEnRuta(llegada);
  const datos = { tiempo, estacion };
  if (paso.porLaCalle === true) return t("ruta.salALaCalle", datos);
  return paso.porLaCalle === false ? t("ruta.porDentro", datos) : t("ruta.andandoA", datos);
}

// Un cambio entre dos sitios que son el mismo: el mismo nombre sin las
// palabras de relleno («Intercambiador de Plaza Castilla» y «Plaza de
// Castilla»), sin salir a la calle. «Por dentro» no basta: de Colón se va
// por dentro a Recoletos, y ese nombre no se puede perder.
const PALABRAS_DE_RELLENO = new Set(["de", "del", "la", "el", "los", "las", "intercambiador", "estacion"]);
function nombreComparable(nombre) {
  return nombre
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((palabra) => palabra && !PALABRAS_DE_RELLENO.has(palabra));
}
function enElMismoSitio(paso) {
  if (paso.porLaCalle === true) return false;
  const [a, b] = [paso.desde.nombre, paso.hasta.nombre].map(nombreComparable);
  if (!a.length || !b.length) return false;
  // Palabra a palabra, una dentro de la otra: «Sol» y «Puerta del Sol» sí,
  // «Sol» y «Solana» no.
  const [corto, largo] = a.length <= b.length ? [a, b] : [b, a];
  return corto.every((palabra) => largo.includes(palabra));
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
  // Las estaciones de BiciMAD no están en PARADAS_POR_ID: traen su posición.
  const deLaRuta = new Map(ruta.pasos.flatMap((paso) => [paso.desde, paso.hasta]).filter((e) => e.lat != null).map((e) => [e.id, e]));
  const sitio = (id) => PARADAS_POR_ID.get(id) ?? deLaRuta.get(id);
  const coordenadas = (ids) =>
    ids
      .map(sitio)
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
      if (/^(EMT|CRTM)-/.test(paso.linea.id) && camino.length > 1) {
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
      const parada = sitio(id);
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
botonCompartir.addEventListener("click", async () => {
  const url = location.href;
  const title = nombreParadaActual.textContent;
  try {
    if (navigator.share) {
      await navigator.share({ title, url });
      return;
    }
    await navigator.clipboard.writeText(url);
    botonCompartir.textContent = t("compartir.copiado");
  } catch (error) {
    // Cerrar el menú sin elegir también llega aquí, y no es un fallo.
    if (error.name !== "AbortError") console.error("No se pudo compartir la parada:", error);
  }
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
