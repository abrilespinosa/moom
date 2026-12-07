// --- IDIOMAS: ESPAÑOL, INGLÉS, FRANCÉS E ITALIANO ---
//
// Moom también la usan turistas, que en Madrid se mueven casi siempre en
// Metro y no leen español. Todo el texto de la interfaz sale de aquí, con
// t("clave"); app.js no lleva texto visible escrito a pelo.
//
// Lo que NO se traduce, a propósito: los nombres propios (paradas, destinos,
// líneas), que son los que el viajero ve escritos en la calle, y el texto de
// los avisos de la EMT, que llega en español de su API.
//
// Va en un archivo aparte, cargado antes de app.js, para que traducir no
// obligue a tocar la lógica.

const TEXTOS = {
  es: {
    "pagina.titulo": "Moom — Transporte de Madrid en tiempo real",
    "idioma.elegir": "Idioma",

    // Cabecera y buscador
    "subtitulo.buscar": "Busca una parada o una línea",
    "subtitulo.llegadas": "Próximas llegadas",
    "subtitulo.linea": "Recorrido de la línea",
    "subtitulo.avisos": "Avisos de servicio de la EMT",
    "subtitulo.planos": "Planos y tarifas",
    "subtitulo.ruta": "Cómo llegar en Metro",
    "buscador.etiqueta": "Buscar una parada o una línea",
    "buscador.placeholder": "Buscar parada o línea...",
    "filtros.grupo": "Filtrar por red",
    "filtros.todos": "Todos",
    "filtros.todos.titulo": "Todos los modos",
    "filtros.urbano": "Urbano",
    "filtros.urbano.titulo": "Autobús urbano (EMT)",
    "filtros.interurbano": "Interurbano",
    "filtros.interurbano.titulo": "Autobús interurbano (CRTM)",
    "filtros.metro": "Metro",
    "filtros.metro.titulo": "Metro y Metro Ligero",
    "filtros.cercanias": "Cercanías",
    "filtros.cercanias.titulo": "Cercanías Renfe",
    "filtros.bicimad": "BiciMAD",
    "filtros.bicimad.titulo": "Estaciones de BiciMAD",
    "accesibles.etiqueta": "Accesible",
    "accesibles.aria": "Ver solo estaciones de Metro y Cercanías accesibles",
    "accesibles.titulo": "Solo estaciones de Metro y Cercanías accesibles",
    "accesibles.nota":
      "Solo Metro y Cercanías publican si cada estación es accesible. <strong>Los autobuses de la EMT y los interurbanos son accesibles en toda la flota</strong>, pero del bordillo y la acera de cada parada no hay dato.",

    // Grupos de resultados
    "grupo.favoritos": "Favoritos",
    "grupo.cerca": "Cerca de ti",
    "grupo.recientes": "Recientes",
    "grupo.sinResultados": "Sin resultados",
    "grupo.lineas": "Líneas",
    "grupo.paradas": "Paradas",
    "favoritos.pista":
      "Aquí aparecerán tus paradas y líneas favoritas. Guárdalas con la estrella.",
    "favoritos.quitar": "Quitar de favoritos",
    "favoritos.guardar": "Guardar en favoritos",
    "favoritos.sinLlegadas": "Sin llegadas",

    // Redes
    "red.EMT": "Bus urbano",
    "red.CRTM": "Bus interurbano",
    "red.METRO": "Metro",
    "red.METRO_LIGERO": "Metro Ligero",
    "red.CERCANIAS": "Cercanías",

    // Fichas de resultado
    "ficha.linea": ({ numero, nombre, red }) => `Línea ${numero}, ${nombre}, ${red}. Ver su recorrido.`,
    "ficha.parada": ({ partes }) => `${partes}. Ver próximas llegadas.`,
    "ficha.codigo": ({ codigo }) => `Parada ${codigo}`,
    "ficha.codigoAria": ({ codigo }) => `parada ${codigo}`,
    "ficha.lineasAria": ({ lineas }) => `líneas ${lineas}`,
    "ficha.distanciaAria": ({ distancia }) => `a ${distancia}`,
    "ficha.comoLlegar": ({ nombre }) => `Cómo llegar a ${nombre} en Metro`,
    "distancia.alLado": "aquí al lado",
    "distancia.titulo": "Tiempo andando aproximado, en línea recta más un margen",

    // Avisos de conexión
    "error.sinServidor":
      "No se ha podido conectar con el servidor, así que el mapa está vacío. Comprueba tu conexión y recarga la página.",
    "error.llegadas":
      "No se han podido actualizar las llegadas. Los tiempos que ves pueden estar desfasados.",
    "error.tiemposMetro":
      "No se han podido actualizar los tiempos. Los que ves pueden estar desfasados.",
    "error.trenes": "No se ha podido actualizar la posición de los trenes.",
    "error.cercanias": "No se han podido actualizar los trenes de Cercanías.",
    "cercanias.horaPrevista": "Hora prevista",
    "cercanias.retraso": ({ n }) => `Retraso de ${n} min`,
    "cercanias.programado": "Programado · sin confirmar",
    "cercanias.cancelado": "Cancelado",
    "cercanias.noPara": "No para aquí",
    "cercanias.sinHorario": "El horario de Cercanías no está al día ahora mismo. Inténtalo más tarde.",
    "error.recorrido": "No se ha podido cargar el recorrido de esta línea.",
    "error.sinGeolocalizacion": "Tu navegador no admite geolocalización.",
    "error.ubicacion": "No se pudo obtener tu ubicación. Revisa los permisos del navegador.",

    // Llegadas
    "llegadas.buscandoTrenes": "Buscando próximos trenes…",
    "llegadas.buscandoBuses": "Buscando próximas llegadas…",
    "llegadas.sinBuses": "No hay autobuses en camino ahora mismo.",
    "llegadas.sinTrenes": "No hay trenes en camino ahora mismo.",
    "llegadas.errorParada": "No se pudieron obtener las llegadas de esta parada.",
    "llegadas.errorEstacion": "No se pudieron obtener los tiempos de esta estación.",
    "llegadas.llegando": "Llegando",
    "llegadas.estaLlegando": "Está llegando",
    "llegadas.min": "min",
    "llegadas.luego": "Luego",
    "llegadas.perderAutobus": "Podrías perder este autobús",
    "llegadas.perderTren": "Podrías perder este tren",
    "llegadas.ahoraMismo": "ahora mismo",
    "llegadas.haceSegundos": ({ n }) => `hace ${n} s`,
    "llegadas.haceMinutos": ({ n }) => `hace ${n} min`,
    "llegadas.actualizado": ({ hace }) => `Actualizado ${hace}`,
    "llegadas.tuTardas": ({ tiempo }) => `A ${tiempo} a pie`,
    "llegadas.verRuta": "Ver la ruta de este autobús en el mapa",
    "llegadas.quitarRuta": "Quitar la ruta del mapa",
    "llegadas.verRecorridoLinea": ({ numero }) => `Ver el recorrido de la línea ${numero}`,
    "llegadas.linea": ({ numero }) => `Línea ${numero}`,
    "globo.llegaEn": ({ tiempo }) => `Llega en ${tiempo}`,
    "globo.llegaA": ({ hora }) => `Llega a las ${hora}`,
    "globo.linea": ({ linea, destino }) => `Línea ${linea} → ${destino}`,
    "bicimad.disponibles": ({ bicis, anclajes }) =>
      `${bicis} ${bicis === 1 ? "bici" : "bicis"} · ${anclajes} ${anclajes === 1 ? "anclaje libre" : "anclajes libres"}`,
    "bicimad.fueraDeServicio": "Fuera de servicio",
    "bicimad.desconocida": "Disponibilidad desconocida",
    "bicimad.noAlquila": "No se pueden coger bicis",
    "bicimad.noDevuelve": "No admite devoluciones",
    "tren.sentido": ({ destino }) => `Sentido ${destino}`,
    "volver": "Volver",
    "volver.corto": "Volver",
    "volver.aBuscar": "Volver a buscar",
    "comoLlegarDesdeAqui": "Cómo llegar desde aquí en Metro",

    // Accesibilidad de estaciones
    "acc.universal": "Accesibilidad universal",
    "acc.universal.detalle": "Ascensor o rampa, con medidas complementarias",
    "acc.ascensor": "Con ascensor o rampa",
    "acc.ascensor.detalle": "Sin medidas complementarias de accesibilidad",
    "acc.medidas": "Sin ascensor ni rampa",
    "acc.medidas.detalle": "Tiene medidas complementarias, pero no ascensor ni rampa",
    "acc.cercaniasTrenes": "Estación y trenes accesibles",
    "acc.cercaniasTrenes.detalle": "Según el plano de Renfe",
    "acc.cercaniasEstacion": "Estación accesible",
    "acc.cercaniasEstacion.detalle": "No todos los trenes lo son: consúltalo en Renfe",

    // Línea
    "linea.paradas": ({ n }) => `${n} paradas`,
    "linea.hacia": ({ destino }) => `Hacia ${destino}`,
    "linea.sentido": ({ n }) => `Sentido ${n}`,
    "linea.sinRecorrido": "Recorrido no disponible",
    "linea.sinRecorrido.texto":
      "Los datos abiertos de esta línea no incluyen su lista de paradas. Sus paradas sí están en el mapa y sus tiempos de llegada funcionan con normalidad.",
    "linea.paradaAria": ({ n, nombre }) => `Parada ${n}, ${nombre}. Ver próximas llegadas.`,
    "linea.paradaFueraDelMapa": "Esta parada no está en el mapa",
    "horarios.titulo": "Horarios de paso",
    "horarios.sinDatos": "Los datos abiertos no incluyen horarios para esta línea.",
    "horarios.sinTiposDeDia":
      "Los datos abiertos de esta línea no distinguen entre días laborables, sábados y domingos, así que estas son todas sus salidas juntas.",
    "horarios.hacia": ({ destino }) => `Hacia ${destino}`,
    "horarios.otroExtremo": "el otro extremo",
    "horarios.cada": ({ n }) => `cada ${n} min`,
    "horarios.abrirHoja": "Abrir la hoja a tamaño completo ↗",
    "horarios.hojaAlt": ({ sentido }) =>
      `Hoja de horarios oficial del Consorcio para el sentido ${sentido} de esta línea.`,
    "horarios.hojaError":
      "No se ha podido cargar la hoja de este sentido. Prueba a abrirla en una pestaña nueva.",
    "horarios.buscando": "Buscando horarios…",
    "horarios.error": "No se han podido cargar los horarios.",
    "afluencia.titulo": "Afluencia · beta",
    "afluencia.verEnParada": ({ linea }) => `Afluencia de la línea ${linea} (beta)`,
    "afluencia.titular": ({ hora, nivel }) => `A las ${hora}:00 suele ir ${nivel}`,
    "afluencia.sinServicio": ({ hora }) => `A las ${hora}:00 no suele haber servicio`,
    "afluencia.nivel.tranquila": "tranquila",
    "afluencia.nivel.normal": "normal",
    "afluencia.nivel.concurrida": "concurrida",
    "afluencia.dia": "Día",
    "afluencia.barrasEtiqueta": "Afluencia por hora; elige una hora",
    "afluencia.barra": ({ hora, nivel }) => `${hora}:00, ${nivel}`,
    "afluencia.sugerencia": ({ hora }) => `A las ${hora}:00 suele ir más tranquila.`,
    "afluencia.hayAvisos": "Hoy hay avisos de la EMT para esta línea: puede ir desviada.",
    "afluencia.verAviso": "Ver aviso",
    "afluencia.cortes": ({ evento }) =>
      `${evento}: suele haber calles cortadas en el centro y la línea puede ir desviada o no pasar por tu parada. Ese día la afluencia de abajo engaña.`,
    "afluencia.evento.nochebuena": "Nochebuena",
    "afluencia.evento.nochevieja": "Nochevieja",
    "afluencia.evento.vispera-reyes": "5 de enero, cabalgata de Reyes",
    "afluencia.evento.semana-santa": "Semana Santa",
    "afluencia.evento.lunes-de-pascua": "Lunes de Pascua",
    "afluencia.evento.puente": "Puente",
    "afluencia.evento.orgullo": "Orgullo, día de la manifestación",
    "afluencia.evento.maraton": "Maratón de Madrid",
    "afluencia.perfil.evento": ({ evento }) => `ese mismo día en otros años (${evento})`,
    "afluencia.perfil.LA": "los laborables de estas mismas semanas",
    "afluencia.perfil.SA": "los sábados de estas mismas semanas",
    "afluencia.perfil.FE": "los domingos y festivos de estas mismas semanas",
    "afluencia.nota": ({ perfil, desde, hasta }) =>
      `Estimación con datos abiertos de la EMT de ${desde} a ${hasta}, a partir de ${perfil}. Compara los viajeros que suben con los autobuses que circulan, en toda la línea: no es la ocupación de un autobús concreto.`,
    "afluencia.sinDatos": "La EMT no publica viajeros de esta línea.",
    "afluencia.buscando": "Calculando…",
    "afluencia.error": "No se ha podido cargar la afluencia.",

    // Avisos de servicio
    "avisos.enCurso": "En curso",
    "avisos.programada": "Programada",
    "avisos.terminada": "Ya terminada",
    "avisos.sinFechas": "Sin fechas",
    "avisos.nEnCurso": ({ n }) => (n === 1 ? "1 aviso en curso" : `${n} avisos en curso`),
    "avisos.nProgramados": ({ n }) => (n === 1 ? "1 programado" : `${n} programados`),
    "avisos.nAvisosProgramados": ({ n }) =>
      n === 1 ? "1 aviso programado" : `${n} avisos programados`,
    "avisos.ninguno": "Ningún aviso activo ahora mismo",
    "avisos.verPdf": "Ver el aviso oficial (PDF) ↗",
    "avisos.enTusLineas": ({ n }) => (n === 1 ? "1 aviso en tus líneas" : `${n} avisos en tus líneas`),
    "avisos.deServicio": ({ n }) => (n === 1 ? "1 aviso de servicio" : `${n} avisos de servicio`),
    "avisos.enEspanol": "",

    // Planos y tarifas
    "info.planos": "Planos",
    "info.tarifas": "Billetes y tarifas",
    "info.accesibilidad": "Accesibilidad",
    "info.pestanaNueva": " (se abre en una pestaña nueva)",
    "info.vigencia": "Precios vigentes desde el 1 de enero de 2026",
    "info.web": "Web",
    "info.accesibilidad.html": `
      <p>En <strong>Metro</strong>, cada estación dice si tiene ascensor o rampa, y se puede filtrar por ello. Son 166 de 242; el resto no aparece en la lista oficial.</p>
      <p>En <strong>Cercanías</strong>, 41 de 95 estaciones: las que marca accesibles el plano oficial de Renfe y también sus datos abiertos. Algunas lo son pero no todos sus trenes, y la ficha lo dice.</p>
      <p>En <strong>autobús no existe ese dato por parada</strong>: la EMT no lo publica y el CRTM marca casi todas sus paradas con un valor por defecto. Así que aquí no se afirma nada del bordillo ni de la acera.</p>
      <p>Lo que sí vale para <strong>todas</strong> las paradas de la EMT:</p>
      <ul>
        <li>Sus autobuses tienen <strong>piso bajo y rampa</strong>, en el 100% de la flota.</li>
        <li>Todas llevan <strong>código NaviLens</strong> desde mayo de 2023 —4.499 marquesinas y 1.041 postes—, validado por la ONCE y el CERMI. Se lee con la cámara del móvil hasta a 15 metros y en movimiento, y dice en voz las líneas y los tiempos de espera.</li>
      </ul>
      <p>Los <strong>autobuses interurbanos</strong> también son accesibles en el 100% de la flota, según la Comunidad de Madrid. Eso vale para el autobús, no para la parada: de la acera y el bordillo de cada una no hay dato.</p>`,

    // Planificador de Metro
    "ruta.origen": "Origen",
    "ruta.origenAuto": "· la más cercana a ti",
    "ruta.destino": "Destino",
    "ruta.origen.placeholder": "Estación de salida",
    "ruta.destino.placeholder": "Estación de llegada",
    "ruta.intercambiar": "Intercambiar origen y destino",
    "ruta.intercambiar.titulo": "Intercambiar",
    "ruta.criterio": "Qué ruta prefieres",
    "ruta.rapida": "Más rápida",
    "ruta.menosTransbordos": "Menos transbordos",
    "ruta.ajustes": "Cortes y ajustes",
    "ruta.ajustesActivos": ({ n }) => `Cortes y ajustes (${n} activos)`,
    "ruta.lineasCerradas": "Líneas cerradas (pulsa para cerrar)",
    "ruta.estacionesTachadas": "Estaciones tachadas",
    "ruta.tachar": "Tachar",
    "ruta.tachar.placeholder": "Estación",
    "ruta.tachar.aria": "Estación que tachar",
    "ruta.pasoSinParar":
      "Los trenes pasan por las tachadas sin parar (si no, la vía queda cortada)",
    "ruta.transbordoAndando": "Transbordo andando",
    "ruta.esperaAlSubir": "Espera al subir",
    "ruta.esperaMedia": "La media de cada línea",
    "ruta.sinEspera": "Sin espera (ya estoy en el andén)",
    "ruta.reabrirLinea": ({ numero }) => `Reabrir la línea ${numero}`,
    "ruta.cerrarLinea": ({ numero }) => `Cerrar la línea ${numero}`,
    "ruta.reabrirEstacion": "Reabrir esta estación",
    "ruta.eligeEstaciones": "Elige el origen y el destino entre las estaciones de Metro.",
    "ruta.mismaEstacion": "El origen y el destino son la misma estación.",
    "ruta.error":
      "No se ha podido calcular la ruta. Comprueba la conexión y vuelve a intentarlo.",
    "ruta.sinCaminoConCortes":
      "Con estos cortes no hay forma de llegar en Metro. Reabre alguna línea o estación.",
    "ruta.sinCamino": "No hay forma de llegar en Metro entre estas dos estaciones.",
    "ruta.sinTransbordos": "sin transbordos",
    "ruta.nTransbordos": ({ n }) => (n === 1 ? "1 transbordo" : `${n} transbordos`),
    "ruta.nParadas": ({ n }) => (n === 1 ? "1 parada" : `${n} paradas`),
    "ruta.transbordoEn": ({ estacion }) => `Transbordo en ${estacion}`,
    "ruta.direccion": ({ destino }) => `dirección ${destino}`,
    "ruta.circular": "línea circular",
    "ruta.estimado": "tiempo estimado",
    "ruta.nota": ({ n }) =>
      `Incluye ${n} min de espera al subir. Son tiempos medios de un día laborable: Metro publica frecuencias, no horarios.`,
    "ruta.notaL3":
      "La línea 3 no está en los datos oficiales del Consorcio: sus tiempos son una estimación a partir de la distancia entre estaciones.",
    "ruta.posibles": "Rutas posibles",
    "ruta.laMasRapida": "La más rápida",
    "ruta.igualDeRapida": "Igual de rápida",
    "ruta.andandoHasta": ({ estacion }) => `Andando hasta ${estacion}`,
    "ruta.porLaCalle": " por la calle",
    "ruta.aproximada": " · distancia aproximada",
    "ruta.minAndando": ({ tiempo }) => `${tiempo} andando`,

    // Pie y otros
    "pie.planos": "Planos y tarifas",
    "pie.privacidad": "Privacidad",
    "pie.privacidad.titulo": "Privacidad y condiciones de uso",
    "divisor": "Ajustar el ancho del panel",
    "divisor.titulo": "Arrastra para ajustar el panel (doble clic para restablecer)",
    "ubicacion": "Mi ubicación",
  },

  en: {
    "pagina.titulo": "Moom — Madrid public transport in real time",
    "idioma.elegir": "Language",

    "subtitulo.buscar": "Search for a stop or a line",
    "subtitulo.llegadas": "Next arrivals",
    "subtitulo.linea": "Line route",
    "subtitulo.avisos": "EMT service alerts",
    "subtitulo.planos": "Maps and fares",
    "subtitulo.ruta": "Get there by Metro",
    "buscador.etiqueta": "Search for a stop or a line",
    "buscador.placeholder": "Search stop or line...",
    "filtros.grupo": "Filter by network",
    "filtros.todos": "All",
    "filtros.todos.titulo": "All modes",
    "filtros.urbano": "City bus",
    "filtros.urbano.titulo": "City bus (EMT)",
    "filtros.interurbano": "Intercity",
    "filtros.interurbano.titulo": "Intercity bus (CRTM)",
    "filtros.metro": "Metro",
    "filtros.metro.titulo": "Metro and light rail",
    "filtros.cercanias": "Cercanías",
    "filtros.cercanias.titulo": "Cercanías commuter rail (Renfe)",
    "filtros.bicimad": "BiciMAD",
    "filtros.bicimad.titulo": "BiciMAD bike stations",
    "accesibles.etiqueta": "Step-free",
    "accesibles.aria": "Show only accessible Metro and Cercanías stations",
    "accesibles.titulo": "Only accessible Metro and Cercanías stations",
    "accesibles.nota":
      "Only the Metro and Cercanías publish whether each station is accessible. <strong>Every EMT and interurban bus is accessible</strong>, but there is no data on the kerb and pavement at each stop.",

    "grupo.favoritos": "Favourites",
    "grupo.cerca": "Near you",
    "grupo.recientes": "Recent",
    "grupo.sinResultados": "No results",
    "grupo.lineas": "Lines",
    "grupo.paradas": "Stops",
    "favoritos.pista": "Your favourite stops and lines will appear here. Save them with the star.",
    "favoritos.quitar": "Remove from favourites",
    "favoritos.guardar": "Save to favourites",
    "favoritos.sinLlegadas": "No arrivals",

    "red.EMT": "City bus",
    "red.CRTM": "Intercity bus",
    "red.METRO": "Metro",
    "red.METRO_LIGERO": "Light rail",
    "red.CERCANIAS": "Commuter rail",

    "ficha.linea": ({ numero, nombre, red }) => `Line ${numero}, ${nombre}, ${red}. See its route.`,
    "ficha.parada": ({ partes }) => `${partes}. See next arrivals.`,
    "ficha.codigo": ({ codigo }) => `Stop ${codigo}`,
    "ficha.codigoAria": ({ codigo }) => `stop ${codigo}`,
    "ficha.lineasAria": ({ lineas }) => `lines ${lineas}`,
    "ficha.distanciaAria": ({ distancia }) => `${distancia} away`,
    "ficha.comoLlegar": ({ nombre }) => `How to get to ${nombre} by Metro`,
    "distancia.alLado": "right here",
    "distancia.titulo": "Approximate walking time: straight line plus a margin",

    "error.sinServidor":
      "Couldn't reach the server, so the map is empty. Check your connection and reload the page.",
    "error.llegadas": "Couldn't update the arrivals. The times you see may be out of date.",
    "error.tiemposMetro": "Couldn't update the times. The ones you see may be out of date.",
    "error.trenes": "Couldn't update the position of the trains.",
    "error.cercanias": "Couldn't update the Cercanías trains.",
    "cercanias.horaPrevista": "Scheduled",
    "cercanias.retraso": ({ n }) => `${n} min late`,
    "cercanias.programado": "Scheduled · not confirmed live",
    "cercanias.cancelado": "Cancelled",
    "cercanias.noPara": "Doesn't stop here",
    "cercanias.sinHorario": "The Cercanías timetable isn't up to date right now. Try again later.",
    "error.recorrido": "Couldn't load the route of this line.",
    "error.sinGeolocalizacion": "Your browser doesn't support geolocation.",
    "error.ubicacion": "Couldn't get your location. Check the browser's permissions.",

    "llegadas.buscandoTrenes": "Looking for the next trains…",
    "llegadas.buscandoBuses": "Looking for the next arrivals…",
    "llegadas.sinBuses": "No buses on their way right now.",
    "llegadas.sinTrenes": "No trains on their way right now.",
    "llegadas.errorParada": "Couldn't get the arrivals for this stop.",
    "llegadas.errorEstacion": "Couldn't get the times for this station.",
    "llegadas.llegando": "Arriving",
    "llegadas.estaLlegando": "Arriving now",
    "llegadas.min": "min",
    "llegadas.luego": "Then",
    "llegadas.perderAutobus": "You might miss this bus",
    "llegadas.perderTren": "You might miss this train",
    "llegadas.ahoraMismo": "just now",
    "llegadas.haceSegundos": ({ n }) => `${n} s ago`,
    "llegadas.haceMinutos": ({ n }) => `${n} min ago`,
    "llegadas.actualizado": ({ hace }) => `Updated ${hace}`,
    "llegadas.tuTardas": ({ tiempo }) => `${tiempo} walk`,
    "llegadas.verRuta": "Show this bus's route on the map",
    "llegadas.quitarRuta": "Remove the route from the map",
    "llegadas.verRecorridoLinea": ({ numero }) => `See the route of line ${numero}`,
    "llegadas.linea": ({ numero }) => `Line ${numero}`,
    "globo.llegaEn": ({ tiempo }) => `Arrives in ${tiempo}`,
    "globo.llegaA": ({ hora }) => `Arrives at ${hora}`,
    "globo.linea": ({ linea, destino }) => `Line ${linea} → ${destino}`,
    "bicimad.disponibles": ({ bicis, anclajes }) =>
      `${bicis} ${bicis === 1 ? "bike" : "bikes"} · ${anclajes} ${anclajes === 1 ? "free dock" : "free docks"}`,
    "bicimad.fueraDeServicio": "Out of service",
    "bicimad.desconocida": "Availability unknown",
    "bicimad.noAlquila": "Bikes can't be taken",
    "bicimad.noDevuelve": "Returns not accepted",
    "tren.sentido": ({ destino }) => `Towards ${destino}`,
    "volver": "Back",
    "volver.corto": "Back",
    "volver.aBuscar": "Back to search",
    "comoLlegarDesdeAqui": "Get somewhere from here by Metro",

    "acc.universal": "Fully accessible",
    "acc.universal.detalle": "Lift or ramp, plus other accessibility measures",
    "acc.ascensor": "Lift or ramp",
    "acc.ascensor.detalle": "No other accessibility measures",
    "acc.medidas": "No lift or ramp",
    "acc.medidas.detalle": "Has other accessibility measures, but no lift or ramp",
    "acc.cercaniasTrenes": "Accessible station and trains",
    "acc.cercaniasTrenes.detalle": "According to the Renfe map",
    "acc.cercaniasEstacion": "Accessible station",
    "acc.cercaniasEstacion.detalle": "Not every train is: check with Renfe",

    "linea.paradas": ({ n }) => `${n} stops`,
    "linea.hacia": ({ destino }) => `To ${destino}`,
    "linea.sentido": ({ n }) => `Direction ${n}`,
    "linea.sinRecorrido": "Route not available",
    "linea.sinRecorrido.texto":
      "The open data for this line doesn't include its list of stops. Its stops are on the map and their arrival times work as usual.",
    "linea.paradaAria": ({ n, nombre }) => `Stop ${n}, ${nombre}. See next arrivals.`,
    "linea.paradaFueraDelMapa": "This stop isn't on the map",
    "horarios.titulo": "Timetable",
    "horarios.sinDatos": "The open data doesn't include a timetable for this line.",
    "horarios.sinTiposDeDia":
      "The open data for this line doesn't tell weekdays, Saturdays and Sundays apart, so these are all its departures together.",
    "horarios.hacia": ({ destino }) => `To ${destino}`,
    "horarios.otroExtremo": "the other end",
    "horarios.cada": ({ n }) => `every ${n} min`,
    "horarios.abrirHoja": "Open the full-size sheet ↗",
    "horarios.hojaAlt": ({ sentido }) =>
      `Official Consorcio timetable for the ${sentido} direction of this line.`,
    "horarios.hojaError": "Couldn't load the sheet for this direction. Try opening it in a new tab.",
    "horarios.buscando": "Loading timetable…",
    "horarios.error": "Couldn't load the timetable.",
    "afluencia.titulo": "How busy · beta",
    "afluencia.verEnParada": ({ linea }) => `How busy line ${linea} usually is (beta)`,
    "afluencia.titular": ({ hora, nivel }) => `At ${hora}:00 it's usually ${nivel}`,
    "afluencia.sinServicio": ({ hora }) => `There's usually no service at ${hora}:00`,
    "afluencia.nivel.tranquila": "quiet",
    "afluencia.nivel.normal": "normal",
    "afluencia.nivel.concurrida": "busy",
    "afluencia.dia": "Day",
    "afluencia.barrasEtiqueta": "How busy by hour; pick an hour",
    "afluencia.barra": ({ hora, nivel }) => `${hora}:00, ${nivel}`,
    "afluencia.sugerencia": ({ hora }) => `At ${hora}:00 it's usually quieter.`,
    "afluencia.hayAvisos": "EMT has service notices for this line today: it may be diverted.",
    "afluencia.verAviso": "See notice",
    "afluencia.cortes": ({ evento }) =>
      `${evento}: streets in the centre are usually closed and the line may be diverted or skip your stop. On that day the figures below are misleading.`,
    "afluencia.evento.nochebuena": "Christmas Eve",
    "afluencia.evento.nochevieja": "New Year's Eve",
    "afluencia.evento.vispera-reyes": "5 January, Three Kings parade",
    "afluencia.evento.semana-santa": "Holy Week",
    "afluencia.evento.lunes-de-pascua": "Easter Monday",
    "afluencia.evento.puente": "Long weekend",
    "afluencia.evento.orgullo": "Pride march day",
    "afluencia.evento.maraton": "Madrid Marathon",
    "afluencia.perfil.evento": ({ evento }) => `the same day in other years (${evento})`,
    "afluencia.perfil.LA": "weekdays in these same weeks",
    "afluencia.perfil.SA": "Saturdays in these same weeks",
    "afluencia.perfil.FE": "Sundays and holidays in these same weeks",
    "afluencia.nota": ({ perfil, desde, hasta }) =>
      `Estimate from EMT open data, ${desde} to ${hasta}, based on ${perfil}. It compares people boarding with buses running along the whole line: it isn't how full a given bus is.`,
    "afluencia.sinDatos": "EMT doesn't publish rider numbers for this line.",
    "afluencia.buscando": "Calculating…",
    "afluencia.error": "Couldn't load how busy the line is.",

    "avisos.enCurso": "Ongoing",
    "avisos.programada": "Scheduled",
    "avisos.terminada": "Finished",
    "avisos.sinFechas": "No dates",
    "avisos.nEnCurso": ({ n }) => (n === 1 ? "1 ongoing alert" : `${n} ongoing alerts`),
    "avisos.nProgramados": ({ n }) => `${n} scheduled`,
    "avisos.nAvisosProgramados": ({ n }) => (n === 1 ? "1 scheduled alert" : `${n} scheduled alerts`),
    "avisos.ninguno": "No active alerts right now",
    "avisos.verPdf": "See the official notice (PDF, in Spanish) ↗",
    "avisos.enTusLineas": ({ n }) => (n === 1 ? "1 alert on your lines" : `${n} alerts on your lines`),
    "avisos.deServicio": ({ n }) => (n === 1 ? "1 service alert" : `${n} service alerts`),
    "avisos.enEspanol": "EMT publishes its alerts in Spanish only.",

    "info.planos": "Maps",
    "info.tarifas": "Tickets and fares",
    "info.accesibilidad": "Accessibility",
    "info.pestanaNueva": " (opens in a new tab)",
    "info.vigencia": "Prices in force since 1 January 2026",
    "info.web": "Web",
    "info.accesibilidad.html": `
      <p>On the <strong>Metro</strong>, every station states whether it has a lift or ramp, and you can filter by it. That's 166 of 242; the rest aren't on the official list.</p>
      <p>On <strong>Cercanías</strong>, 41 of 95 stations: those marked accessible on the official Renfe map and in its open data too. Some are, but not all their trains, and the station card says so.</p>
      <p>For <strong>buses this data doesn't exist per stop</strong>: EMT doesn't publish it and CRTM gives almost all its stops a default value. So nothing is claimed here about the kerb or the pavement.</p>
      <p>What does hold for <strong>every</strong> EMT stop:</p>
      <ul>
        <li>Their buses have a <strong>low floor and a ramp</strong> across 100% of the fleet.</li>
        <li>All of them have a <strong>NaviLens code</strong> since May 2023 (4,499 shelters and 1,041 poles), validated by ONCE and CERMI. The phone camera reads it from up to 15 metres away, even while moving, and it reads out the lines and waiting times.</li>
      </ul>
      <p><strong>Interurban buses</strong> are also accessible across 100% of the fleet, according to the Comunidad de Madrid. That applies to the bus, not the stop: there is no data on the pavement or kerb at each one.</p>`,

    "ruta.origen": "From",
    "ruta.origenAuto": "· nearest to you",
    "ruta.destino": "To",
    "ruta.origen.placeholder": "Departure station",
    "ruta.destino.placeholder": "Arrival station",
    "ruta.intercambiar": "Swap origin and destination",
    "ruta.intercambiar.titulo": "Swap",
    "ruta.criterio": "Which route do you prefer",
    "ruta.rapida": "Fastest",
    "ruta.menosTransbordos": "Fewest changes",
    "ruta.ajustes": "Closures and settings",
    "ruta.ajustesActivos": ({ n }) => `Closures and settings (${n} active)`,
    "ruta.lineasCerradas": "Closed lines (tap to close)",
    "ruta.estacionesTachadas": "Closed stations",
    "ruta.tachar": "Close",
    "ruta.tachar.placeholder": "Station",
    "ruta.tachar.aria": "Station to close",
    "ruta.pasoSinParar":
      "Trains run through closed stations without stopping (otherwise the track is cut)",
    "ruta.transbordoAndando": "Walking between platforms",
    "ruta.esperaAlSubir": "Wait when boarding",
    "ruta.esperaMedia": "Each line's average",
    "ruta.sinEspera": "No wait (I'm on the platform)",
    "ruta.reabrirLinea": ({ numero }) => `Reopen line ${numero}`,
    "ruta.cerrarLinea": ({ numero }) => `Close line ${numero}`,
    "ruta.reabrirEstacion": "Reopen this station",
    "ruta.eligeEstaciones": "Choose the origin and destination from the Metro stations.",
    "ruta.mismaEstacion": "Origin and destination are the same station.",
    "ruta.error": "Couldn't calculate the route. Check your connection and try again.",
    "ruta.sinCaminoConCortes":
      "With these closures there's no way to get there by Metro. Reopen a line or station.",
    "ruta.sinCamino": "There's no way to get between these two stations by Metro.",
    "ruta.sinTransbordos": "no changes",
    "ruta.nTransbordos": ({ n }) => (n === 1 ? "1 change" : `${n} changes`),
    "ruta.nParadas": ({ n }) => (n === 1 ? "1 stop" : `${n} stops`),
    "ruta.transbordoEn": ({ estacion }) => `Change at ${estacion}`,
    "ruta.direccion": ({ destino }) => `towards ${destino}`,
    "ruta.circular": "circle line",
    "ruta.estimado": "estimated time",
    "ruta.nota": ({ n }) =>
      `Includes ${n} min of waiting to board. These are average weekday times: Metro publishes frequencies, not timetables.`,
    "ruta.notaL3":
      "Line 3 isn't in the Consorcio's official data: its times are estimated from the distance between stations.",
    "ruta.posibles": "Possible routes",
    "ruta.laMasRapida": "Fastest",
    "ruta.igualDeRapida": "Just as fast",
    "ruta.andandoHasta": ({ estacion }) => `Walk to ${estacion}`,
    "ruta.porLaCalle": " along the street",
    "ruta.aproximada": " · approximate distance",
    "ruta.minAndando": ({ tiempo }) => `${tiempo} walk`,

    "pie.planos": "Maps and fares",
    "pie.privacidad": "Privacy",
    "pie.privacidad.titulo": "Privacy and terms of use",
    "divisor": "Resize the panel",
    "divisor.titulo": "Drag to resize the panel (double-click to reset)",
    "ubicacion": "My location",
  },

  fr: {
    "pagina.titulo": "Moom — Transports de Madrid en temps réel",
    "idioma.elegir": "Langue",

    "subtitulo.buscar": "Cherchez un arrêt ou une ligne",
    "subtitulo.llegadas": "Prochains passages",
    "subtitulo.linea": "Parcours de la ligne",
    "subtitulo.avisos": "Infos trafic de l’EMT",
    "subtitulo.planos": "Plans et tarifs",
    "subtitulo.ruta": "Itinéraire en Metro",
    "buscador.etiqueta": "Cherchez un arrêt ou une ligne",
    "buscador.placeholder": "Arrêt ou ligne...",
    "filtros.grupo": "Filtrer par réseau",
    "filtros.todos": "Tous",
    "filtros.todos.titulo": "Tous les modes",
    "filtros.urbano": "Bus urbain",
    "filtros.urbano.titulo": "Bus urbain (EMT)",
    "filtros.interurbano": "Interurbain",
    "filtros.interurbano.titulo": "Bus interurbain (CRTM)",
    "filtros.metro": "Metro",
    "filtros.metro.titulo": "Métro et métro léger",
    "filtros.cercanias": "Cercanías",
    "filtros.cercanias.titulo": "Trains de banlieue Cercanías (Renfe)",
    "filtros.bicimad": "BiciMAD",
    "filtros.bicimad.titulo": "Stations BiciMAD",
    "accesibles.etiqueta": "Accessibles",
    "accesibles.aria": "N’afficher que les stations de Metro et de Cercanías accessibles",
    "accesibles.titulo": "Seulement les stations de Metro et de Cercanías accessibles",
    "accesibles.nota":
      "Seuls le Metro et les Cercanías indiquent si chaque station est accessible. <strong>Tous les bus de l’EMT et les bus interurbains sont accessibles</strong>, mais il n’existe pas de données sur la bordure et le trottoir de chaque arrêt.",

    "grupo.favoritos": "Favoris",
    "grupo.cerca": "Près de vous",
    "grupo.recientes": "Récents",
    "grupo.sinResultados": "Aucun résultat",
    "grupo.lineas": "Lignes",
    "grupo.paradas": "Arrêts",
    "favoritos.pista": "Vos arrêts et lignes favoris apparaîtront ici. Enregistrez-les avec l’étoile.",
    "favoritos.quitar": "Retirer des favoris",
    "favoritos.guardar": "Ajouter aux favoris",
    "favoritos.sinLlegadas": "Aucun passage",

    "red.EMT": "Bus urbain",
    "red.CRTM": "Bus interurbain",
    "red.METRO": "Metro",
    "red.METRO_LIGERO": "Métro léger",
    "red.CERCANIAS": "Train de banlieue",

    "ficha.linea": ({ numero, nombre, red }) => `Ligne ${numero}, ${nombre}, ${red}. Voir son parcours.`,
    "ficha.parada": ({ partes }) => `${partes}. Voir les prochains passages.`,
    "ficha.codigo": ({ codigo }) => `Arrêt ${codigo}`,
    "ficha.codigoAria": ({ codigo }) => `arrêt ${codigo}`,
    "ficha.lineasAria": ({ lineas }) => `lignes ${lineas}`,
    "ficha.distanciaAria": ({ distancia }) => `à ${distancia}`,
    "ficha.comoLlegar": ({ nombre }) => `Comment aller à ${nombre} en Metro`,
    "distancia.alLado": "tout près",
    "distancia.titulo": "Temps à pied approximatif : ligne droite plus une marge",

    "error.sinServidor":
      "Impossible de joindre le serveur, la carte est donc vide. Vérifiez votre connexion et rechargez la page.",
    "error.llegadas": "Impossible de mettre à jour les passages. Les temps affichés sont peut-être dépassés.",
    "error.tiemposMetro": "Impossible de mettre à jour les temps. Ceux affichés sont peut-être dépassés.",
    "error.trenes": "Impossible de mettre à jour la position des trains.",
    "error.cercanias": "Impossible de mettre à jour les trains Cercanías.",
    "cercanias.horaPrevista": "Heure prévue",
    "cercanias.retraso": ({ n }) => `Retard de ${n} min`,
    "cercanias.programado": "Prévu · non confirmé en direct",
    "cercanias.cancelado": "Supprimé",
    "cercanias.noPara": "Ne s'arrête pas ici",
    "cercanias.sinHorario": "Les horaires Cercanías ne sont pas à jour pour le moment. Réessayez plus tard.",
    "error.recorrido": "Impossible de charger le parcours de cette ligne.",
    "error.sinGeolocalizacion": "Votre navigateur ne prend pas en charge la géolocalisation.",
    "error.ubicacion": "Impossible d’obtenir votre position. Vérifiez les autorisations du navigateur.",

    "llegadas.buscandoTrenes": "Recherche des prochains trains…",
    "llegadas.buscandoBuses": "Recherche des prochains passages…",
    "llegadas.sinBuses": "Aucun bus en approche pour le moment.",
    "llegadas.sinTrenes": "Aucun train en approche pour le moment.",
    "llegadas.errorParada": "Impossible d’obtenir les passages de cet arrêt.",
    "llegadas.errorEstacion": "Impossible d’obtenir les temps de cette station.",
    "llegadas.llegando": "À l’approche",
    "llegadas.estaLlegando": "Arrive maintenant",
    "llegadas.min": "min",
    "llegadas.luego": "Puis",
    "llegadas.perderAutobus": "Vous pourriez rater ce bus",
    "llegadas.perderTren": "Vous pourriez rater ce train",
    "llegadas.ahoraMismo": "à l’instant",
    "llegadas.haceSegundos": ({ n }) => `il y a ${n} s`,
    "llegadas.haceMinutos": ({ n }) => `il y a ${n} min`,
    "llegadas.actualizado": ({ hace }) => `Mis à jour ${hace}`,
    "llegadas.tuTardas": ({ tiempo }) => `À ${tiempo} à pied`,
    "llegadas.verRuta": "Afficher le trajet de ce bus sur la carte",
    "llegadas.quitarRuta": "Retirer le trajet de la carte",
    "llegadas.verRecorridoLinea": ({ numero }) => `Voir le parcours de la ligne ${numero}`,
    "llegadas.linea": ({ numero }) => `Ligne ${numero}`,
    "globo.llegaEn": ({ tiempo }) => `Arrive dans ${tiempo}`,
    "globo.llegaA": ({ hora }) => `Arrive à ${hora}`,
    "globo.linea": ({ linea, destino }) => `Ligne ${linea} → ${destino}`,
    "bicimad.disponibles": ({ bicis, anclajes }) =>
      `${bicis} ${bicis === 1 ? "vélo" : "vélos"} · ${anclajes} ${anclajes === 1 ? "point d’attache libre" : "points d’attache libres"}`,
    "bicimad.fueraDeServicio": "Hors service",
    "bicimad.desconocida": "Disponibilité inconnue",
    "bicimad.noAlquila": "Impossible de prendre un vélo",
    "bicimad.noDevuelve": "Retours non acceptés",
    "tren.sentido": ({ destino }) => `Direction ${destino}`,
    "volver": "Retour",
    "volver.corto": "Retour",
    "volver.aBuscar": "Retour à la recherche",
    "comoLlegarDesdeAqui": "Aller quelque part en Metro depuis ici",

    "acc.universal": "Entièrement accessible",
    "acc.universal.detalle": "Ascenseur ou rampe, et d’autres mesures d’accessibilité",
    "acc.ascensor": "Ascenseur ou rampe",
    "acc.ascensor.detalle": "Pas d’autres mesures d’accessibilité",
    "acc.medidas": "Sans ascenseur ni rampe",
    "acc.medidas.detalle": "A d’autres mesures d’accessibilité, mais ni ascenseur ni rampe",
    "acc.cercaniasTrenes": "Station et trains accessibles",
    "acc.cercaniasTrenes.detalle": "Selon le plan de la Renfe",
    "acc.cercaniasEstacion": "Station accessible",
    "acc.cercaniasEstacion.detalle": "Tous les trains ne le sont pas : renseignez-vous auprès de la Renfe",

    "linea.paradas": ({ n }) => `${n} arrêts`,
    "linea.hacia": ({ destino }) => `Vers ${destino}`,
    "linea.sentido": ({ n }) => `Sens ${n}`,
    "linea.sinRecorrido": "Parcours non disponible",
    "linea.sinRecorrido.texto":
      "Les données ouvertes de cette ligne n’incluent pas sa liste d’arrêts. Ses arrêts sont sur la carte et leurs temps d’attente fonctionnent normalement.",
    "linea.paradaAria": ({ n, nombre }) => `Arrêt ${n}, ${nombre}. Voir les prochains passages.`,
    "linea.paradaFueraDelMapa": "Cet arrêt n’est pas sur la carte",
    "horarios.titulo": "Horaires",
    "horarios.sinDatos": "Les données ouvertes n’incluent pas d’horaires pour cette ligne.",
    "horarios.sinTiposDeDia":
      "Les données ouvertes de cette ligne ne distinguent pas semaine, samedi et dimanche : voici tous ses départs ensemble.",
    "horarios.hacia": ({ destino }) => `Vers ${destino}`,
    "horarios.otroExtremo": "l’autre terminus",
    "horarios.cada": ({ n }) => `toutes les ${n} min`,
    "horarios.abrirHoja": "Ouvrir la fiche en grand ↗",
    "horarios.hojaAlt": ({ sentido }) =>
      `Fiche horaire officielle du Consorcio pour le sens ${sentido} de cette ligne.`,
    "horarios.hojaError": "Impossible de charger la fiche de ce sens. Essayez de l’ouvrir dans un nouvel onglet.",
    "horarios.buscando": "Chargement des horaires…",
    "horarios.error": "Impossible de charger les horaires.",
    "afluencia.titulo": "Affluence · bêta",
    "afluencia.verEnParada": ({ linea }) => `Affluence de la ligne ${linea} (bêta)`,
    "afluencia.titular": ({ hora, nivel }) => `À ${hora} h, elle est d'habitude ${nivel}`,
    "afluencia.sinServicio": ({ hora }) => `À ${hora} h, il n'y a d'habitude pas de service`,
    "afluencia.nivel.tranquila": "calme",
    "afluencia.nivel.normal": "normale",
    "afluencia.nivel.concurrida": "chargée",
    "afluencia.dia": "Jour",
    "afluencia.barrasEtiqueta": "Affluence par heure ; choisissez une heure",
    "afluencia.barra": ({ hora, nivel }) => `${hora} h, ${nivel}`,
    "afluencia.sugerencia": ({ hora }) => `À ${hora} h, elle est d'habitude plus calme.`,
    "afluencia.hayAvisos": "L'EMT signale des perturbations sur cette ligne aujourd'hui : elle peut être déviée.",
    "afluencia.verAviso": "Voir l'avis",
    "afluencia.cortes": ({ evento }) =>
      `${evento} : des rues du centre sont d'habitude fermées et la ligne peut être déviée ou ne pas passer à votre arrêt. Ce jour-là, l'affluence ci-dessous est trompeuse.`,
    "afluencia.evento.nochebuena": "Réveillon de Noël",
    "afluencia.evento.nochevieja": "Réveillon du Nouvel An",
    "afluencia.evento.vispera-reyes": "5 janvier, défilé des Rois mages",
    "afluencia.evento.semana-santa": "Semaine sainte",
    "afluencia.evento.lunes-de-pascua": "Lundi de Pâques",
    "afluencia.evento.puente": "Pont",
    "afluencia.evento.orgullo": "Jour de la marche des Fiertés",
    "afluencia.evento.maraton": "Marathon de Madrid",
    "afluencia.perfil.evento": ({ evento }) => `ce même jour d'autres années (${evento})`,
    "afluencia.perfil.LA": "jours de semaine de ces mêmes semaines",
    "afluencia.perfil.SA": "samedis de ces mêmes semaines",
    "afluencia.perfil.FE": "dimanches et jours fériés de ces mêmes semaines",
    "afluencia.nota": ({ perfil, desde, hasta }) =>
      `Estimation d'après les données ouvertes de l'EMT de ${desde} à ${hasta} ; référence : ${perfil}. Elle compare les montées aux bus en service sur toute la ligne : ce n'est pas le remplissage d'un bus donné.`,
    "afluencia.sinDatos": "L'EMT ne publie pas de chiffres de voyageurs pour cette ligne.",
    "afluencia.buscando": "Calcul en cours…",
    "afluencia.error": "Impossible de charger l'affluence.",

    "avisos.enCurso": "En cours",
    "avisos.programada": "Programmée",
    "avisos.terminada": "Terminée",
    "avisos.sinFechas": "Sans dates",
    "avisos.nEnCurso": ({ n }) => (n === 1 ? "1 perturbation en cours" : `${n} perturbations en cours`),
    "avisos.nProgramados": ({ n }) => (n === 1 ? "1 programmée" : `${n} programmées`),
    "avisos.nAvisosProgramados": ({ n }) => (n === 1 ? "1 perturbation programmée" : `${n} perturbations programmées`),
    "avisos.ninguno": "Aucune perturbation pour le moment",
    "avisos.verPdf": "Voir l’avis officiel (PDF, en espagnol) ↗",
    "avisos.enTusLineas": ({ n }) => (n === 1 ? "1 perturbation sur vos lignes" : `${n} perturbations sur vos lignes`),
    "avisos.deServicio": ({ n }) => (n === 1 ? "1 info trafic" : `${n} infos trafic`),
    "avisos.enEspanol": "L’EMT publie ses infos trafic uniquement en espagnol.",

    "info.planos": "Plans",
    "info.tarifas": "Titres et tarifs",
    "info.accesibilidad": "Accessibilité",
    "info.pestanaNueva": " (s’ouvre dans un nouvel onglet)",
    "info.vigencia": "Prix en vigueur depuis le 1er janvier 2026",
    "info.web": "Site",
    "info.accesibilidad.html": `
      <p>Dans le <strong>Metro</strong>, chaque station indique si elle a un ascenseur ou une rampe, et vous pouvez filtrer selon ce critère. C’est le cas de 166 sur 242 ; les autres ne figurent pas sur la liste officielle.</p>
      <p>Pour les <strong>Cercanías</strong>, 41 stations sur 95 : celles que le plan officiel de la Renfe et ses données ouvertes indiquent toutes deux comme accessibles. Certaines le sont, mais pas tous leurs trains, et la fiche le précise.</p>
      <p>Pour les <strong>bus, cette donnée n’existe pas arrêt par arrêt</strong> : l’EMT ne la publie pas et le CRTM attribue une valeur par défaut à presque tous ses arrêts. Rien n’est donc affirmé ici sur la bordure ou le trottoir.</p>
      <p>Ce qui vaut pour <strong>tous</strong> les arrêts de l’EMT :</p>
      <ul>
        <li>Ses bus ont un <strong>plancher bas et une rampe</strong> sur 100 % de la flotte.</li>
        <li>Tous ont un <strong>code NaviLens</strong> depuis mai 2023 (4 499 abris et 1 041 poteaux), validé par l’ONCE et le CERMI. L’appareil photo du téléphone le lit jusqu’à 15 mètres, même en mouvement, et annonce les lignes et les temps d’attente.</li>
      </ul>
      <p>Les <strong>bus interurbains</strong> sont eux aussi accessibles sur 100 % de la flotte, selon la Comunidad de Madrid. Cela concerne le bus, pas l’arrêt : il n’existe aucune donnée sur le trottoir ou la bordure de chacun.</p>`,

    "ruta.origen": "Départ",
    "ruta.origenAuto": "· la plus proche de vous",
    "ruta.destino": "Arrivée",
    "ruta.origen.placeholder": "Station de départ",
    "ruta.destino.placeholder": "Station d’arrivée",
    "ruta.intercambiar": "Inverser départ et arrivée",
    "ruta.intercambiar.titulo": "Inverser",
    "ruta.criterio": "Quel itinéraire préférez-vous",
    "ruta.rapida": "Le plus rapide",
    "ruta.menosTransbordos": "Moins de correspondances",
    "ruta.ajustes": "Fermetures et réglages",
    "ruta.ajustesActivos": ({ n }) => `Fermetures et réglages (${n} actifs)`,
    "ruta.lineasCerradas": "Lignes fermées (touchez pour fermer)",
    "ruta.estacionesTachadas": "Stations fermées",
    "ruta.tachar": "Fermer",
    "ruta.tachar.placeholder": "Station",
    "ruta.tachar.aria": "Station à fermer",
    "ruta.pasoSinParar":
      "Les trains traversent les stations fermées sans s’arrêter (sinon la voie est coupée)",
    "ruta.transbordoAndando": "Marche entre les quais",
    "ruta.esperaAlSubir": "Attente à la montée",
    "ruta.esperaMedia": "La moyenne de chaque ligne",
    "ruta.sinEspera": "Sans attente (je suis sur le quai)",
    "ruta.reabrirLinea": ({ numero }) => `Rouvrir la ligne ${numero}`,
    "ruta.cerrarLinea": ({ numero }) => `Fermer la ligne ${numero}`,
    "ruta.reabrirEstacion": "Rouvrir cette station",
    "ruta.eligeEstaciones": "Choisissez le départ et l’arrivée parmi les stations de Metro.",
    "ruta.mismaEstacion": "Le départ et l’arrivée sont la même station.",
    "ruta.error": "Impossible de calculer l’itinéraire. Vérifiez votre connexion et réessayez.",
    "ruta.sinCaminoConCortes":
      "Avec ces fermetures, impossible d’y aller en Metro. Rouvrez une ligne ou une station.",
    "ruta.sinCamino": "Impossible d’aller d’une de ces stations à l’autre en Metro.",
    "ruta.sinTransbordos": "sans correspondance",
    "ruta.nTransbordos": ({ n }) => (n === 1 ? "1 correspondance" : `${n} correspondances`),
    "ruta.nParadas": ({ n }) => (n === 1 ? "1 arrêt" : `${n} arrêts`),
    "ruta.transbordoEn": ({ estacion }) => `Correspondance à ${estacion}`,
    "ruta.direccion": ({ destino }) => `direction ${destino}`,
    "ruta.circular": "ligne circulaire",
    "ruta.estimado": "temps estimé",
    "ruta.nota": ({ n }) =>
      `Inclut ${n} min d’attente à la montée. Ce sont des temps moyens en semaine : le Metro publie des fréquences, pas des horaires.`,
    "ruta.notaL3":
      "La ligne 3 ne figure pas dans les données officielles du Consorcio : ses temps sont estimés d’après la distance entre les stations.",
    "ruta.posibles": "Itinéraires possibles",
    "ruta.laMasRapida": "Le plus rapide",
    "ruta.igualDeRapida": "Tout aussi rapide",
    "ruta.andandoHasta": ({ estacion }) => `À pied jusqu’à ${estacion}`,
    "ruta.porLaCalle": " par la rue",
    "ruta.aproximada": " · distance approximative",
    "ruta.minAndando": ({ tiempo }) => `${tiempo} à pied`,

    "pie.planos": "Plans et tarifs",
    "pie.privacidad": "Confidentialité",
    "pie.privacidad.titulo": "Confidentialité et conditions d’utilisation",
    "divisor": "Redimensionner le panneau",
    "divisor.titulo": "Faites glisser pour redimensionner le panneau (double-clic pour réinitialiser)",
    "ubicacion": "Ma position",
  },
  it: {
    "pagina.titulo": "Moom — Trasporto pubblico di Madrid in tempo reale",
    "idioma.elegir": "Lingua",
    "subtitulo.buscar": "Cerca una fermata o una linea",
    "subtitulo.llegadas": "Prossimi arrivi",
    "subtitulo.linea": "Percorso della linea",
    "subtitulo.avisos": "Avvisi di servizio EMT",
    "subtitulo.planos": "Mappe e tariffe",
    "subtitulo.ruta": "Come arrivare in Metro",
    "buscador.etiqueta": "Cerca una fermata o una linea",
    "buscador.placeholder": "Cerca fermata o linea...",
    "filtros.grupo": "Filtra per rete",
    "filtros.todos": "Tutti",
    "filtros.todos.titulo": "Tutti i mezzi",
    "filtros.urbano": "Urbano",
    "filtros.urbano.titulo": "Bus urbano (EMT)",
    "filtros.interurbano": "Extraurbano",
    "filtros.interurbano.titulo": "Bus extraurbano (CRTM)",
    "filtros.metro": "Metro",
    "filtros.metro.titulo": "Metro e Metro Ligero",
    "filtros.cercanias": "Cercanías",
    "filtros.cercanias.titulo": "Cercanías Renfe",
    "accesibles.etiqueta": "Accessibile",
    "accesibles.aria": "Mostra solo le stazioni accessibili di Metro e Cercanías",
    "accesibles.titulo": "Solo stazioni accessibili di Metro e Cercanías",
    "accesibles.nota": "Solo Metro e Cercanías indicano se ogni stazione è accessibile. <strong>Tutti i bus EMT ed extraurbani sono accessibili</strong>, ma mancano dati sul marciapiede e sul cordolo di ogni fermata.",
    "grupo.favoritos": "Preferiti",
    "grupo.cerca": "Vicino a te",
    "grupo.recientes": "Recenti",
    "grupo.sinResultados": "Nessun risultato",
    "grupo.lineas": "Linee",
    "grupo.paradas": "Fermate",
    "favoritos.pista": "Qui troverai le tue fermate e linee preferite. Salvale con la stella.",
    "favoritos.quitar": "Rimuovi dai preferiti",
    "favoritos.guardar": "Salva nei preferiti",
    "favoritos.sinLlegadas": "Nessun arrivo",
    "red.EMT": "Bus urbano",
    "red.CRTM": "Bus extraurbano",
    "red.METRO": "Metro",
    "red.METRO_LIGERO": "Metro Ligero",
    "red.CERCANIAS": "Cercanías",
    "ficha.linea": ({ numero, nombre, red }) => `Linea ${numero}, ${nombre}, ${red}. Vedi il percorso.`,
    "ficha.parada": ({ partes }) => `${partes}. Vedi i prossimi arrivi.`,
    "ficha.codigo": ({ codigo }) => `Fermata ${codigo}`,
    "ficha.codigoAria": ({ codigo }) => `fermata ${codigo}`,
    "ficha.lineasAria": ({ lineas }) => `linee ${lineas}`,
    "ficha.distanciaAria": ({ distancia }) => `a ${distancia}`,
    "ficha.comoLlegar": ({ nombre }) => `Come arrivare a ${nombre} in Metro`,
    "distancia.alLado": "qui vicino",
    "distancia.titulo": "Tempo a piedi stimato in linea retta, con un margine",
    "error.sinServidor": "Impossibile connettersi al server. Controlla la connessione e ricarica la pagina per vedere la mappa.",
    "error.llegadas": "Impossibile aggiornare gli arrivi. I tempi visualizzati potrebbero essere obsoleti.",
    "error.tiemposMetro": "Impossibile aggiornare i tempi. Quelli visualizzati potrebbero essere obsoleti.",
    "error.trenes": "Impossibile aggiornare la posizione dei treni.",
    "error.cercanias": "Impossibile aggiornare i treni di Cercanías.",
    "cercanias.horaPrevista": "Orario previsto",
    "cercanias.retraso": ({ n }) => `Ritardo di ${n} min`,
    "cercanias.programado": "Previsto · da confermare",
    "cercanias.cancelado": "Cancellato",
    "cercanias.noPara": "Non ferma qui",
    "cercanias.sinHorario": "L’orario di Cercanías non è aggiornato. Riprova più tardi.",
    "error.recorrido": "Impossibile caricare il percorso di questa linea.",
    "error.sinGeolocalizacion": "Il tuo browser non supporta la geolocalizzazione.",
    "error.ubicacion": "Impossibile rilevare la tua posizione. Controlla i permessi del browser.",
    "llegadas.buscandoTrenes": "Ricerca dei prossimi treni…",
    "llegadas.buscandoBuses": "Ricerca dei prossimi arrivi…",
    "llegadas.sinBuses": "Al momento non ci sono bus in arrivo.",
    "llegadas.sinTrenes": "Al momento non ci sono treni in arrivo.",
    "llegadas.errorParada": "Impossibile caricare gli arrivi di questa fermata.",
    "llegadas.errorEstacion": "Impossibile caricare i tempi di questa stazione.",
    "llegadas.llegando": "In arrivo",
    "llegadas.estaLlegando": "Sta arrivando",
    "llegadas.min": "min",
    "llegadas.luego": "Poi",
    "llegadas.perderAutobus": "Potresti perdere questo bus",
    "llegadas.perderTren": "Potresti perdere questo treno",
    "llegadas.ahoraMismo": "proprio ora",
    "llegadas.haceSegundos": ({ n }) => `${n} s fa`,
    "llegadas.haceMinutos": ({ n }) => `${n} min fa`,
    "llegadas.actualizado": ({ hace }) => `Aggiornato ${hace}`,
    "llegadas.tuTardas": ({ tiempo }) => `A ${tiempo} a piedi`,
    "llegadas.verRuta": "Vedi sulla mappa il percorso di questo bus",
    "llegadas.quitarRuta": "Rimuovi il percorso dalla mappa",
    "llegadas.verRecorridoLinea": ({ numero }) => `Vedi il percorso della linea ${numero}`,
    "llegadas.linea": ({ numero }) => `Linea ${numero}`,
    "globo.llegaEn": ({ tiempo }) => `Arriva tra ${tiempo}`,
    "globo.llegaA": ({ hora }) => `Arriva alle ${hora}`,
    "globo.linea": ({ linea, destino }) => `Linea ${linea} → ${destino}`,
    "bicimad.disponibles": ({ bicis, anclajes }) => `${bicis} bici · ${anclajes} ${anclajes === 1 ? "posto libero" : "posti liberi"}`,
    "bicimad.fueraDeServicio": "Fuori servizio",
    "bicimad.desconocida": "Disponibilità sconosciuta",
    "bicimad.noAlquila": "Prelievo bici non disponibile",
    "bicimad.noDevuelve": "Restituzione bici non disponibile",
    "tren.sentido": ({ destino }) => `Direzione ${destino}`,
    "volver": "Indietro",
    "volver.corto": "Indietro",
    "volver.aBuscar": "Torna alla ricerca",
    "comoLlegarDesdeAqui": "Come arrivare da qui in Metro",
    "acc.universal": "Accessibilità universale",
    "acc.universal.detalle": "Ascensore o rampa, con misure aggiuntive",
    "acc.ascensor": "Con ascensore o rampa",
    "acc.ascensor.detalle": "Senza misure aggiuntive di accessibilità",
    "acc.medidas": "Senza ascensore né rampa",
    "acc.medidas.detalle": "Con misure aggiuntive, ma senza ascensore né rampa",
    "acc.cercaniasTrenes": "Stazione e treni accessibili",
    "acc.cercaniasTrenes.detalle": "Secondo la mappa di Renfe",
    "acc.cercaniasEstacion": "Stazione accessibile",
    "acc.cercaniasEstacion.detalle": "Alcuni treni non lo sono: consulta Renfe",
    "linea.paradas": ({ n }) => n === 1 ? "1 fermata" : `${n} fermate`,
    "linea.hacia": ({ destino }) => `Verso ${destino}`,
    "linea.sentido": ({ n }) => `Direzione ${n}`,
    "linea.sinRecorrido": "Percorso non disponibile",
    "linea.sinRecorrido.texto": "I dati aperti di questa linea non includono l’elenco delle fermate. Le fermate sono sulla mappa e i tempi di arrivo funzionano normalmente.",
    "linea.paradaAria": ({ n, nombre }) => `Fermata ${n}, ${nombre}. Vedi i prossimi arrivi.`,
    "linea.paradaFueraDelMapa": "Questa fermata non è sulla mappa",
    "horarios.titulo": "Orari di passaggio",
    "horarios.sinDatos": "I dati aperti non includono gli orari di questa linea.",
    "horarios.sinTiposDeDia": "I dati aperti di questa linea non distinguono tra giorni feriali, sabato e domenica. Qui trovi tutte le partenze insieme.",
    "horarios.hacia": ({ destino }) => `Verso ${destino}`,
    "horarios.otroExtremo": "l’altro capolinea",
    "horarios.cada": ({ n }) => `ogni ${n} min`,
    "horarios.abrirHoja": "Apri la scheda a grandezza intera ↗",
    "horarios.hojaAlt": ({ sentido }) => `Scheda orari ufficiale del Consorcio per la direzione ${sentido} di questa linea.`,
    "horarios.hojaError": "Impossibile caricare la scheda di questa direzione. Prova ad aprirla in una nuova scheda.",
    "horarios.buscando": "Caricamento degli orari…",
    "horarios.error": "Impossibile caricare gli orari.",
    "afluencia.titulo": "Affluenza · beta",
    "afluencia.verEnParada": ({ linea }) => `Affluenza sulla linea ${linea} (beta)`,
    "afluencia.titular": ({ hora, nivel }) => `Alle ${hora}:00 l’affluenza è di solito ${nivel}`,
    "afluencia.sinServicio": ({ hora }) => `Alle ${hora}:00 di solito non c’è servizio`,
    "afluencia.nivel.tranquila": "bassa",
    "afluencia.nivel.normal": "normale",
    "afluencia.nivel.concurrida": "alta",
    "afluencia.dia": "Giorno",
    "afluencia.barrasEtiqueta": "Affluenza per ora. Scegli un’ora",
    "afluencia.barra": ({ hora, nivel }) => `${hora}:00, ${nivel}`,
    "afluencia.sugerencia": ({ hora }) => `Alle ${hora}:00 l’affluenza di solito è minore.`,
    "afluencia.hayAvisos": "Oggi l’EMT ha pubblicato avvisi per questa linea: il percorso potrebbe cambiare.",
    "afluencia.verAviso": "Vedi avviso",
    "afluencia.cortes": ({ evento }) => `${evento}: spesso ci sono strade chiuse in centro e la linea potrebbe cambiare percorso o saltare la tua fermata. Per quel giorno la stima qui sotto non è attendibile.`,
    "afluencia.evento.nochebuena": "Vigilia di Natale",
    "afluencia.evento.nochevieja": "San Silvestro",
    "afluencia.evento.vispera-reyes": "5 gennaio, sfilata dei Re Magi",
    "afluencia.evento.semana-santa": "Settimana Santa",
    "afluencia.evento.lunes-de-pascua": "Lunedì di Pasqua",
    "afluencia.evento.puente": "Ponte",
    "afluencia.evento.orgullo": "Pride, giorno della manifestazione",
    "afluencia.evento.maraton": "Maratona di Madrid",
    "afluencia.perfil.evento": ({ evento }) => `lo stesso giorno negli anni precedenti (${evento})`,
    "afluencia.perfil.LA": "i giorni feriali di queste stesse settimane",
    "afluencia.perfil.SA": "i sabati di queste stesse settimane",
    "afluencia.perfil.FE": "le domeniche e i festivi di queste stesse settimane",
    "afluencia.nota": ({ perfil, desde, hasta }) => `Stima basata sui dati aperti dell’EMT da ${desde} a ${hasta}, considerando ${perfil}. Confronta il numero di passeggeri saliti e quello dei bus in servizio lungo tutta la linea. Non indica quanto è pieno un singolo bus.`,
    "afluencia.sinDatos": "L’EMT non pubblica dati sui passeggeri di questa linea.",
    "afluencia.buscando": "Calcolo in corso…",
    "afluencia.error": "Impossibile caricare l’affluenza.",
    "avisos.enCurso": "In corso",
    "avisos.programada": "Programmato",
    "avisos.terminada": "Concluso",
    "avisos.sinFechas": "Senza date",
    "avisos.nEnCurso": ({ n }) => n === 1 ? "1 avviso in corso" : `${n} avvisi in corso`,
    "avisos.nProgramados": ({ n }) => n === 1 ? "1 programmato" : `${n} programmati`,
    "avisos.nAvisosProgramados": ({ n }) => n === 1 ? "1 avviso programmato" : `${n} avvisi programmati`,
    "avisos.ninguno": "Nessun avviso attivo al momento",
    "avisos.verPdf": "Vedi l’avviso ufficiale (PDF, in spagnolo) ↗",
    "avisos.enTusLineas": ({ n }) => n === 1 ? "1 avviso sulle tue linee" : `${n} avvisi sulle tue linee`,
    "avisos.deServicio": ({ n }) => n === 1 ? "1 avviso di servizio" : `${n} avvisi di servizio`,
    "avisos.enEspanol": "L’EMT pubblica gli avvisi di servizio solo in spagnolo.",
    "info.planos": "Mappe",
    "info.tarifas": "Biglietti e tariffe",
    "info.accesibilidad": "Accessibilità",
    "info.pestanaNueva": " (si apre in una nuova scheda)",
    "info.vigencia": "Prezzi in vigore dal 1º gennaio 2026",
    "info.web": "Sito",
    "info.accesibilidad.html": `
      <p>Per ogni stazione del <strong>Metro</strong> è indicata la presenza di un ascensore o di una rampa. Puoi usare il filtro: ne hanno uno 166 stazioni su 242. Le altre non compaiono nell’elenco ufficiale.</p>
      <p>Per <strong>Cercanías</strong> sono accessibili 41 stazioni su 95, secondo la mappa ufficiale e i dati aperti di Renfe. In alcune stazioni accessibili non tutti i treni lo sono: la scheda lo indica.</p>
      <p>Per i <strong>bus non ci sono dati sulle singole fermate</strong>: l’EMT non li pubblica e il CRTM assegna un valore predefinito a quasi tutte le fermate. Qui non trovi quindi informazioni sui cordoli o sui marciapiedi.</p>
      <p>Quanto segue vale per <strong>tutte</strong> le fermate dell’EMT:</p>
      <ul>
        <li>Tutti i bus della flotta hanno <strong>pianale ribassato e rampa</strong>.</li>
        <li>Da maggio 2023 tutte le fermate hanno un <strong>codice NaviLens</strong> (4.499 pensiline e 1.041 paline), validato da ONCE e CERMI. La fotocamera del telefono lo legge fino a 15 metri, anche in movimento, e annuncia le linee e i tempi di attesa.</li>
      </ul>
      <p>Secondo la Comunidad de Madrid, anche tutti i <strong>bus extraurbani</strong> sono accessibili. Questo vale per il bus: per i marciapiedi e i cordoli delle singole fermate non ci sono dati.</p>`,
    "ruta.origen": "Partenza",
    "ruta.origenAuto": "· la più vicina a te",
    "ruta.destino": "Destinazione",
    "ruta.origen.placeholder": "Stazione di partenza",
    "ruta.destino.placeholder": "Stazione di arrivo",
    "ruta.intercambiar": "Scambia partenza e destinazione",
    "ruta.intercambiar.titulo": "Scambia",
    "ruta.criterio": "Quale percorso preferisci",
    "ruta.rapida": "Più rapido",
    "ruta.menosTransbordos": "Meno cambi",
    "ruta.ajustes": "Chiusure e impostazioni",
    "ruta.ajustesActivos": ({ n }) => `Chiusure e impostazioni (${n} attive)`,
    "ruta.lineasCerradas": "Linee chiuse (tocca per chiudere)",
    "ruta.estacionesTachadas": "Stazioni chiuse",
    "ruta.tachar": "Chiudi",
    "ruta.tachar.placeholder": "Stazione",
    "ruta.tachar.aria": "Stazione da chiudere",
    "ruta.pasoSinParar": "I treni attraversano le stazioni chiuse senza fermarsi (altrimenti la linea si interrompe)",
    "ruta.transbordoAndando": "Cambio a piedi",
    "ruta.esperaAlSubir": "Attesa per salire",
    "ruta.esperaMedia": "La media di ogni linea",
    "ruta.sinEspera": "Nessuna attesa (sono già in banchina)",
    "ruta.reabrirLinea": ({ numero }) => `Riapri la linea ${numero}`,
    "ruta.cerrarLinea": ({ numero }) => `Chiudi la linea ${numero}`,
    "ruta.reabrirEstacion": "Riapri questa stazione",
    "ruta.eligeEstaciones": "Scegli le stazioni Metro di partenza e di arrivo.",
    "ruta.mismaEstacion": "Partenza e destinazione sono la stessa stazione.",
    "ruta.error": "Impossibile calcolare il percorso. Controlla la connessione e riprova.",
    "ruta.sinCaminoConCortes": "Con queste chiusure non puoi arrivarci in Metro. Riapri una linea o una stazione.",
    "ruta.sinCamino": "Non puoi spostarti in Metro tra queste due stazioni.",
    "ruta.sinTransbordos": "senza cambi",
    "ruta.nTransbordos": ({ n }) => n === 1 ? "1 cambio" : `${n} cambi`,
    "ruta.nParadas": ({ n }) => n === 1 ? "1 fermata" : `${n} fermate`,
    "ruta.transbordoEn": ({ estacion }) => `Cambio a ${estacion}`,
    "ruta.direccion": ({ destino }) => `direzione ${destino}`,
    "ruta.circular": "linea circolare",
    "ruta.estimado": "tempo stimato",
    "ruta.nota": ({ n }) => `Include ${n} min di attesa per salire. Sono tempi medi di un giorno feriale: Metro pubblica le frequenze, non gli orari.`,
    "ruta.notaL3": "La linea 3 non compare nei dati ufficiali del Consorcio. I tempi sono stimati in base alla distanza tra le stazioni.",
    "ruta.posibles": "Percorsi possibili",
    "ruta.laMasRapida": "Il più rapido",
    "ruta.igualDeRapida": "Altrettanto rapido",
    "ruta.andandoHasta": ({ estacion }) => `A piedi fino a ${estacion}`,
    "ruta.porLaCalle": " per strada",
    "ruta.aproximada": " · distanza approssimativa",
    "ruta.minAndando": ({ tiempo }) => `${tiempo} a piedi`,
    "pie.planos": "Mappe e tariffe",
    "pie.privacidad": "Privacy",
    "pie.privacidad.titulo": "Privacy e condizioni d’uso",
    "divisor": "Regola la larghezza del pannello",
    "divisor.titulo": "Trascina per regolare il pannello (doppio clic per ripristinare)",
    "ubicacion": "La mia posizione",
  },
};

const IDIOMAS = ["es", "en", "fr", "it"];
const CLAVE_IDIOMA = "moom:idioma";

// Español para quien tenga el navegador en español o en otra lengua de
// España (un madrileño con el móvil en catalán lee español sin problema);
// francés e italiano con el navegador en esos idiomas e inglés para el resto.
// La elección manual se recuerda y manda sobre lo anterior.
function idiomaInicial() {
  try {
    const guardado = localStorage.getItem(CLAVE_IDIOMA);
    if (IDIOMAS.includes(guardado)) return guardado;
  } catch {
    // Sin localStorage (navegación privada estricta): se decide por el navegador.
  }
  const preferido = (navigator.languages?.[0] ?? navigator.language ?? "es").toLowerCase();
  if (/^(es|ca|eu|gl)\b/.test(preferido)) return "es";
  if (/^fr\b/.test(preferido)) return "fr";
  if (/^it\b/.test(preferido)) return "it";
  return "en";
}

let IDIOMA = idiomaInicial();

// El texto de una clave en el idioma activo. Las claves con datos son
// funciones: t("linea.paradas", { n: 3 }). Si falta en el idioma activo, sale en
// español antes que una clave vacía.
function t(clave, datos = {}) {
  const valor = TEXTOS[IDIOMA][clave] ?? TEXTOS.es[clave];
  if (valor === undefined) {
    console.warn("Texto sin traducir:", clave);
    return clave;
  }
  return typeof valor === "function" ? valor(datos) : valor;
}

// Las etiquetas de días de los horarios vienen ya escritas en español del
// precalculado (scripts/precalcular_horarios.py): las fijas por nombre y las
// raras por iniciales («V, S» = viernes y sábado).
const DIAS_EN_INGLES = {
  "Laborables": "Weekdays",
  "Lunes a jueves": "Monday to Thursday",
  "Viernes": "Friday",
  "Lunes a sábado": "Monday to Saturday",
  "Sábados": "Saturdays",
  "Fines de semana": "Weekends",
  "Domingos y festivos": "Sundays and holidays",
  "Todos los días": "Every day",
  "Sin servicio": "No service",
};
const INICIALES_EN_INGLES = { L: "Mon", M: "Tue", X: "Wed", J: "Thu", V: "Fri", S: "Sat", D: "Sun" };

const DIAS_EN_FRANCES = {
  "Laborables": "En semaine",
  "Lunes a jueves": "Du lundi au jeudi",
  "Viernes": "Vendredi",
  "Lunes a sábado": "Du lundi au samedi",
  "Sábados": "Samedis",
  "Fines de semana": "Week-ends",
  "Domingos y festivos": "Dimanches et jours fériés",
  "Todos los días": "Tous les jours",
  "Sin servicio": "Pas de service",
};
const INICIALES_EN_FRANCES = { L: "Lun", M: "Mar", X: "Mer", J: "Jeu", V: "Ven", S: "Sam", D: "Dim" };

const DIAS_EN_ITALIANO = {
  "Laborables": "Feriali",
  "Lunes a jueves": "Da lunedì a giovedì",
  "Viernes": "Venerdì",
  "Lunes a sábado": "Da lunedì a sabato",
  "Sábados": "Sabato",
  "Fines de semana": "Fine settimana",
  "Domingos y festivos": "Domenica e festivi",
  "Todos los días": "Tutti i giorni",
  "Sin servicio": "Nessun servizio",
};
const INICIALES_EN_ITALIANO = { L: "Lun", M: "Mar", X: "Mer", J: "Gio", V: "Ven", S: "Sab", D: "Dom" };

const DIAS_POR_IDIOMA = {
  en: [DIAS_EN_INGLES, INICIALES_EN_INGLES],
  fr: [DIAS_EN_FRANCES, INICIALES_EN_FRANCES],
  it: [DIAS_EN_ITALIANO, INICIALES_EN_ITALIANO],
};

function diasEnIdioma(dias) {
  const tablas = DIAS_POR_IDIOMA[IDIOMA];
  if (!tablas) return dias;
  const [nombres, iniciales] = tablas;
  if (nombres[dias]) return nombres[dias];
  return dias
    .split(", ")
    .map((inicial) => iniciales[inicial] ?? inicial)
    .join(", ");
}

// Para los textos de contenido que viven en las propias tablas de app.js
// (planos, tarifas): cada uno es { es: "...", en: "...", fr: "...", it: "..." }.
function enIdioma(texto) {
  return typeof texto === "object" && texto !== null ? texto[IDIOMA] ?? texto.es : texto;
}

// Los textos fijos del HTML llevan su clave en atributos data-t:
//   data-t           -> textContent
//   data-t-html      -> innerHTML (solo textos propios de este archivo)
//   data-t-placeholder, data-t-title, data-t-aria-label -> ese atributo
function aplicarTextosFijos() {
  document.documentElement.lang = IDIOMA;
  document.title = t("pagina.titulo");
  // El selector de la cabecera: la pastilla enseña el idioma activo.
  document.getElementById("idioma-actual").textContent = IDIOMA.toUpperCase();
  document.getElementById("boton-idioma").value = IDIOMA;
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  document.querySelectorAll("[data-t-html]").forEach((el) => (el.innerHTML = t(el.dataset.tHtml)));
  [
    ["data-t-placeholder", "placeholder"],
    ["data-t-title", "title"],
    ["data-t-aria-label", "aria-label"],
  ].forEach(([marca, atributo]) =>
    document
      .querySelectorAll(`[${marca}]`)
      .forEach((el) => el.setAttribute(atributo, t(el.getAttribute(marca))))
  );
}

// Cambiar de idioma recarga la página: lo que hay pintado (llegadas, ruta,
// avisos) se vuelve a pintar entero en el idioma nuevo sin tener que
// rehacerlo vista a vista. La dirección (#/parada/72) se conserva, así que
// se vuelve exactamente al mismo sitio. Es algo que se hace una vez.
function cambiarIdioma(nuevo) {
  try {
    localStorage.setItem(CLAVE_IDIOMA, nuevo);
  } catch {
    // Sin localStorage el cambio dura lo que la página.
  }
  location.reload();
}
