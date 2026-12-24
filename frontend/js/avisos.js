// --- AVISOS DE SERVICIO (EMT, CRTM y Renfe) ---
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
      const [desde, hasta] = [incidencia.desde, incidencia.hasta].map(fechaDeEmt);
      cuando.textContent = `${incidencia.desde.slice(0, 5)} · ${desde.slice(11)}–${hasta.slice(11)}`;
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

    item.append(cabecera, titulo);
    if (incidencia.descripcion) item.appendChild(descripcion);

    if (incidencia.masInfo) {
      const enlace = document.createElement("a");
      enlace.className = "incidencia-enlace";
      enlace.href = incidencia.masInfo;
      enlace.target = "_blank";
      enlace.rel = "noopener";
      enlace.textContent = t(incidencia.red ? "avisos.verWeb" : "avisos.verPdf");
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
  // Los de Renfe y el CRTM ya traen sus líneas (ver cargarIncidencias).
  if (aviso.red) return new Set(aviso.lineas);
  const texto = `${aviso.titulo}. ${aviso.descripcion}`;
  const lineas = new Set();
  for (const lista of texto.matchAll(LISTA_DE_LINEAS)) {
    lista[1].split(/\s*(?:,|\by\b|\be\b)\s*/).forEach((n) => n && lineas.add(n));
  }
  return lineas;
}

function paradasDelAviso(aviso) {
  if (aviso.red) return new Set();
  const texto = `${aviso.titulo}. ${aviso.descripcion}`;
  return new Set([...texto.matchAll(/parada\s+(\d+)/g)].map((m) => m[1]));
}

// «7/12/2026 9:00:00» -> «2026-12-07 09:00», que se compara como texto. La EMT
// no pone cero delante de la hora. "" si no se entiende.
function fechaDeEmt(texto) {
  const [, dia, mes, ano, hora, minuto] = /^(\d+)\/(\d+)\/(\d+) (\d+):(\d+)/.exec(texto ?? "") ?? [];
  const dos = (n) => n.padStart(2, "0");
  return ano ? `${ano}-${dos(mes)}-${dos(dia)} ${dos(hora)}:${minuto}` : "";
}

// Los avisos de la EMT que valen a una hora de Madrid («2026-12-07 09:00»).
// Sin fechas no se sabe, así que esos no entran.
let avisosEmt = [];
function avisosEmtA(momento) {
  return avisosEmt.filter((aviso) => {
    const desde = fechaDeEmt(aviso.desde), hasta = fechaDeEmt(aviso.hasta);
    return desde && hasta && desde <= momento && momento <= hasta;
  });
}

function avisosDeLineaEmt(numero, epoch) {
  const momento = new Date(epoch * 1000).toLocaleString("sv", { timeZone: "Europe/Madrid" }).slice(0, 16);
  return avisosEmtA(momento).filter(
    (aviso) => /todas las l[íi]neas/i.test(`${aviso.titulo} ${aviso.descripcion}`) || lineasDelAviso(aviso).has(numero)
  );
}

// Las paradas que una línea se salta, como «EMT-037:1381». Es lo único de los
// avisos de la EMT que se puede quitar de las rutas: de los 34 del 24-12-2026,
// dos suprimen una parada, y los desvíos solo nombran calles, sin decir qué
// paradas pierden. Los traslados no cuentan: la parada sigue al lado. Y si un
// aviso suprime más de una, no se sabe qué línea pierde cuál.
function paradasSuprimidasA(momento) {
  return avisosEmtA(momento).flatMap((aviso) => {
    const paradas = [...aviso.descripcion.matchAll(/suprimen?\s+(?:provisionalmente\s+)?la\s+parada\s+(\d+)/g)];
    if (paradas.length !== 1) return [];
    return [...lineasDelAviso(aviso)]
      .map((numero) => idDeLineaDeBus("EMT", numero))
      .filter(Boolean)
      .map((linea) => `${linea}:${paradas[0][1]}`);
  });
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

  const mias = Object.fromEntries(["EMT", "CRTM", "METRO", "CERCANIAS"].map((red) => [red, tusLineas(red)]));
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

// --- TRAMOS SIN SERVICIO (petición de Abril, 2026-12-23) ---
//
// Los avisos del CRTM que cortan un tramo de Metro traen `corte`, y los de
// Renfe, `cortes`, uno por línea (los saca el backend, y solo si los entiende
// del todo). El planificador los quita de la red. `cortesListos` son las tres
// peticiones (con la EMT, por sus paradas suprimidas), para no calcular una
// ruta sin saberlos.
let cortesAvisados = [];
let cortesListos = Promise.resolve();

function cargarCortes() {
  const crtm = pedirJson(`${URL_BACKEND}/crtm/avisos`);
  const renfe = pedirJson(`${URL_BACKEND}/cercanias/avisos`);
  const emt = pedirJson(`${URL_BACKEND}/incidencias`);
  // Sin avisos se planifica como siempre; el error ya lo cuenta quien llama.
  cortesListos = Promise.allSettled([crtm, renfe, emt]).then(([metro, cercanias, bus]) => {
    avisosEmt = bus.value?.incidencias ?? [];
    // Renfe da segundos y el CRTM días; «sv» escribe AAAA-MM-DD.
    const dia = (epoch) => epoch && new Date(epoch * 1000).toLocaleDateString("sv", { timeZone: "Europe/Madrid" });
    cortesAvisados = [
      ...(metro.value?.avisos ?? []).filter((aviso) => aviso.corte),
      ...(cercanias.value?.avisos ?? []).flatMap((aviso) =>
        (aviso.cortes ?? []).map((corte) => ({
          corte, red: "CERCANIAS", texto: aviso.texto, empieza: dia(aviso.desde), termina: dia(aviso.hasta),
        }))
      ),
    ];
    // La ficha puede haberse pintado antes de saberlos.
    ponerCortesDeMetro();
  });
  return { crtm, renfe, emt };
}

function claveDeCorte({ corte }) {
  return `${corte.linea}:${corte.desde}:${corte.hasta}`;
}

// Los que valen ese día («AAAA-MM-DD»): planificando para mañana cuenta mañana.
// Sin fecha de fin, mientras se siga publicando.
function cortesDelDia(dia) {
  return cortesAvisados.filter(
    ({ empieza, termina }) => (!empieza || empieza <= dia) && (!termina || dia <= termina)
  );
}

// En la ficha de una estación de Metro del tramo cortado, encima de los
// tiempos: la API del CRTM sigue dando trenes por donde su propio aviso dice
// que no hay servicio (Cuzco hacia Puerta del Sur, visto el 23 y el 24-12-2026).
// No se borran: no se sabe cuál de los dos acierta.
function ponerCortesDeMetro() {
  listaLlegadas.querySelectorAll(".aviso-corte").forEach((aviso) => aviso.remove());
  const avisos = cortesDelDia(ahoraEnMadrid().fecha)
    .filter(({ corte }) => corte.estaciones?.includes(STOP_ID_METRO))
    .map(({ corte }) => {
      const item = document.createElement("li");
      item.className = "aviso-cercanias aviso-corte";
      const nombre = (id) => PARADAS_POR_ID.get(id)?.nombre ?? id;
      const numero = LINEAS_POR_ID.get(corte.linea)?.numero;
      item.textContent = [numero && `L${numero}`, `${nombre(corte.desde)} – ${nombre(corte.hasta)}`, t("corte.ficha")]
        .filter(Boolean)
        .join(" · ");
      return item;
    });
  listaLlegadas.prepend(...avisos);
}

async function cargarIncidencias() {
  // Por separado: que falle una fuente no esconde los avisos de la otra.
  const cortes = cargarCortes();
  const [emt, renfe, crtm] = await Promise.allSettled([
    cortes.emt,
    cortes.renfe,
    cortes.crtm,
  ]);
  if (emt.status === "rejected") console.error("No se pudieron cargar los avisos de la EMT:", emt.reason);
  if (renfe.status === "rejected") console.error("No se pudieron cargar los avisos de Renfe:", renfe.reason);
  if (crtm.status === "rejected") console.error("No se pudieron cargar los avisos del CRTM:", crtm.reason);
  if ([emt, renfe, crtm].every((fuente) => fuente.status === "rejected")) return;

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
    // De los interurbanos del CRTM solo hay título y enlace.
    const delCrtm = (crtm.value?.avisos ?? []).map((aviso) => ({ ...aviso, descripcion: aviso.texto ?? "" }));
    const incidencias = [...(emt.value?.incidencias ?? []), ...delCrtm, ...deLinea].sort(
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
  escribirRuta(rutaDeVista(vistaAntesDeIncidencias));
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
  if (getComputedStyle(vistaAjustes).display !== "none") return "ajustes";
  return "busqueda";
}
