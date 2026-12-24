// --- CERCANÍAS ---
//
// Una sola petición trae los trenes del panel y su posición para el mapa (ver
// /cercanias/estacion en backend/endpoints/cercanias.py). A diferencia de Metro y bus, se enseñan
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
//   sin directo  17:50 / Según horario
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
    // Leaflet mete la cadena como HTML; el destino viene de fuera.
    marcador.bindTooltip(escaparHTML(t("tren.sentido", { destino: tren.destino ?? "" })));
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
