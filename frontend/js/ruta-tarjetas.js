// --- PLANIFICADOR: PINTAR LAS RUTAS ---
//
// Las tarjetas, la espina de la ruta abierta y su dibujo en el mapa. Los datos
// los deja ruta-calculo.js en estadoRuta.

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

// Un portal no va en la dirección (ver PORTALES_DE_ESTA_PESTANA): el enlace
// llegaría cojo. Y «hasta mi ubicación» llevaría a la de quien lo abre.
const botonCompartirRuta = document.getElementById("boton-compartir-ruta");

function sePuedeCompartirLaRuta() {
  const { origen, destino, rutas } = estadoRuta;
  return Boolean(rutas.length && origen && destino && !origen.portal && !destino.portal && destino.tipo !== "aqui");
}

function pintarRutas() {
  botonCompartirRuta.hidden = !sePuedeCompartirLaRuta();
  botonCompartirRuta.textContent = t("compartir.ruta");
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
      if (paso.linea.fuente === "EMT") {
        avisosDeLineaEmt(paso.linea.numero, paso.salida).forEach((aviso) => texto.appendChild(avisoDeLineaEnRuta(aviso)));
      }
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

// Un desvío no se puede quitar de la ruta (ver paradasSuprimidasA), pero sí
// decirlo. En español como lo publica la EMT, igual que en la vista de avisos.
function avisoDeLineaEnRuta(aviso) {
  const titulo = `EMT: ${aviso.titulo.replace(/\.?\s*Afectadas?\b.*$/, "")}`;
  const nodo = elemento(aviso.masInfo ? "a" : "span", "ruta-aviso-linea", titulo);
  nodo.lang = "es";
  nodo.dir = "auto";
  if (aviso.masInfo) {
    nodo.href = aviso.masInfo;
    nodo.target = "_blank";
    nodo.rel = "noopener noreferrer";
  }
  return nodo;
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

function limpiarRutaEnMapa() {
  capasRutaMetro.forEach((capa) => mapa.removeLayer(capa));
  capasRutaMetro = [];
}
