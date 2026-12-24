// --- PLANIFICADOR: PEDIR LA RUTA ---
//
// Qué se le pide a /ruta (hora, líneas cerradas, estaciones tachadas, cortes)
// y qué se hace con lo que contesta. Lo pinta ruta-tarjetas.js.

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
  // Nunca mientras se escribe: tecleando «18:30», con el 1 el campo vale las
  // 01:xx, que ya han pasado, y corregirlo ahí borraba lo escrito. No había
  // forma de poner la hora con el teclado (reportado el 2026-12-23).
  if (valida !== elegida && document.activeElement !== inputHoraRuta) inputHoraRuta.value = valida;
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
  // Con la hora puesta aunque falte el origen o el destino.
  horaElegida();
  calcularRutaMetro();
});

// El campo avisa en cada cifra: se espera a que se pare de escribir para no
// pedir una ruta por tecla.
const PAUSA_AL_ESCRIBIR_HORA = 600;
let esperaDeHora = null;
inputHoraRuta.addEventListener("change", () => {
  clearTimeout(esperaDeHora);
  esperaDeHora = setTimeout(calcularRutaMetro, PAUSA_AL_ESCRIBIR_HORA);
});
// Al salir del campo sí se corrige lo que se haya quedado fuera de límites.
inputHoraRuta.addEventListener("blur", horaElegida);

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
    const deRenfe = aviso.red === "CERCANIAS";
    caja.appendChild(elemento("p", "", t((reabierto ? "corte.usado" : "corte.evitado") + (deRenfe ? "Renfe" : ""))));
    // Renfe no enlaza a ninguna página, y su texto dice cómo seguir (el
    // autobús que pone en lugar del tren). Llega en español.
    if (deRenfe) {
      const texto = elemento("p", "", aviso.texto);
      texto.dir = "auto";
      caja.appendChild(texto);
    }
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
  document.getElementById("boton-compartir-ruta").hidden = true;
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
      if (numero === ultimoCalculoRuta && planificadorVisible && (cortesAvisados.length || avisosEmt.length)) calcularRutaMetro();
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
  const ahoraMismo = new Date().toLocaleString("sv", { timeZone: "Europe/Madrid" }).slice(0, 16);
  const suprimidas = paradasSuprimidasA(para ? para.replace("T", " ") : ahoraMismo);
  if (suprimidas.length) parametros.set("sin_parada", suprimidas.join(","));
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
