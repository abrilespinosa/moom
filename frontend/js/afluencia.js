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
