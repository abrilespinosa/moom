// --- TEXTOS E IDIOMAS ---
//
// Moom también la usan turistas, que en Madrid se mueven casi siempre en
// Metro y no leen español. Todo el texto de la interfaz sale de aquí, con
// t("clave"); app.js no lleva texto visible escrito a pelo.
//
// Lo que NO se traduce, a propósito: los nombres propios (paradas, destinos,
// líneas), que son los que el viajero ve escritos en la calle, y el texto de
// los avisos de la EMT, que llega en español de su API.
//
// Aquí solo está el español, que es también el respaldo. Los demás idiomas
// van en textos/<idioma>.js y se carga solo el activo (al final de este
// archivo): los 29 juntos eran 148 KB comprimidos que bajaba todo el mundo y
// que tenían esperando al resto de scripts. Uno suelto son unos 6.

const TEXTOS = {
  es: {
    "pagina.titulo": "Moom — Transporte de Madrid en tiempo real",
    "idioma.elegir": "Idioma",

    // Cabecera y buscador
    "subtitulo.buscar": "Busca una parada o una línea",
    "subtitulo.llegadas": "Próximas llegadas",
    "subtitulo.linea": "Recorrido de la línea",
    "subtitulo.avisos": "Avisos de servicio de la EMT",
    "subtitulo.ruta": "Cómo llegar",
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
    "ficha.comoLlegar": ({ nombre }) => `Cómo llegar a ${nombre}`,
    "distancia.alLado": "aquí al lado",
    "distancia.titulo": "Tiempo andando aproximado",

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
    "cercanias.programado": "Según horario",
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
    "bicimad.virtual": "Estación virtual, sin anclajes",
    "bicimad.llena": "Llena: puedes dejar la bici junto a la estación",
    "bicimad.sinDatoPropio": ({ n }) => `Sin dato de la estación desde hace ${n} h`,
    "bicimad.cargando": "Cargando estaciones…",
    "bicimad.sinDatos": "BiciMAD no responde ahora mismo",
    "bicimad.cercaDelMapa": "Cerca del centro del mapa",
    "bicimad.estacionAria": ({ partes }) => `${partes}. Ver en el mapa.`,
    "tren.sentido": ({ destino }) => `Sentido ${destino}`,
    "volver": "Volver",
    "volver.corto": "Volver",
    "volver.aBuscar": "Volver a buscar",
    "comoLlegarDesdeAqui": "Cómo llegar desde aquí",
    "compartir": "Compartir parada",
    "compartir.ruta": "Compartir ruta",
    "compartir.copiado": "Enlace copiado",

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
    "horarios.abrirHoja": "Abrir la hoja a tamaño completo ↗︎",
    "horarios.hojaAlt": ({ sentido }) =>
      `Hoja de horarios oficial del Consorcio para el sentido ${sentido} de esta línea.`,
    "horarios.hojaError":
      "No se ha podido cargar la hoja de este sentido. Prueba a abrirla en una pestaña nueva.",
    "horarios.buscando": "Buscando horarios…",
    "horarios.error": "No se han podido cargar los horarios.",
    "afluencia.titulo": "Afluencia",
    "afluencia.verEnParada": ({ linea }) => `Afluencia de la línea ${linea}`,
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
    "avisos.verPdf": "Ver el aviso oficial (PDF) ↗︎",
    "avisos.verWeb": "Ver el aviso oficial ↗︎",
    "avisos.enTusLineas": ({ n }) => (n === 1 ? "1 aviso en tus líneas" : `${n} avisos en tus líneas`),
    "avisos.deServicio": ({ n }) => (n === 1 ? "1 aviso de servicio" : `${n} avisos de servicio`),
    "avisos.enEspanol": "",

    // Planos y tarifas
    "info.planos": "Planos",
    "info.tarifas": "Billetes y tarifas",
    "info.accesibilidad": "Accesibilidad",
    "info.pestanaNueva": " (se abre en una pestaña nueva)",
    "info.vigencia": ({ ano }) => `Precios vigentes desde el 1 de enero de ${ano}`,
    "tarifa.edad": "Edad",
    "tarifa.segunZona": "según la zona",
    "tarifa.ilimitados": "Viajes ilimitados",
    "tarifa.turistico": "Billete turístico",
    "tarifa.dias": "Días",
    "tarifa.region": "Toda la región",
    "tarifa.ninos": "Menores de 11 años, a mitad de precio",
    "tarifa.entreMunicipios": "entre municipios",
    "tarifa.dentroMunicipio": "dentro de un municipio",
    "tarifa.suplemento": "Suplemento de aeropuerto",
    "tarifa.suplementoNota": "se suma al billete; no hace falta con abono ni billete turístico",
    "tarifa.expresNota": "no entra en el abono ni en el billete turístico",
    "tarifa.tarjetas": "Tarjetas",
    "tarifa.multiNota": "para billetes de Metro y de diez viajes",
    "tarifa.conTarjeta": "Viajes ilimitados, tarjeta incluida",
    "tarifa.azulNota": "solo vecinos de Madrid que cumplen los requisitos",
    "info.accesibilidad.html": `
      <p>En <strong>Metro</strong>, cada estación dice si tiene ascensor o rampa, y se puede filtrar por ello. Son 166 de 242; el resto no aparece en la lista oficial.</p>
      <p>En <strong>Cercanías</strong>, 41 de 95 estaciones: las que marca accesibles el plano oficial de Renfe y también sus datos abiertos. Algunas lo son pero no todos sus trenes, y la ficha lo dice.</p>
      <p>En <strong>autobús no existe ese dato por parada</strong>: la EMT no lo publica y el CRTM marca casi todas sus paradas con un valor por defecto. Así que aquí no se afirma nada del bordillo ni de la acera.</p>
      <p>Lo que sí vale para <strong>todas</strong> las paradas de la EMT:</p>
      <ul>
        <li>Sus autobuses tienen <strong>piso bajo y rampa</strong>, en el 100% de la flota.</li>
        <li>Todas llevan <strong>código NaviLens</strong> desde mayo de 2023 (4.499 marquesinas y 1.041 postes), validado por la ONCE y el CERMI. Se lee con la cámara del móvil hasta a 15 metros y en movimiento, y dice en voz las líneas y los tiempos de espera.</li>
      </ul>
      <p>Los <strong>autobuses interurbanos</strong> también son accesibles en el 100% de la flota, según la Comunidad de Madrid. Eso vale para el autobús, no para la parada: de la acera y el bordillo de cada una no hay dato.</p>`,

    // Planificador de Metro
    "ruta.origen": "Origen",
    "ruta.destino": "Destino",
    "ruta.origen.placeholder": "Estación, lugar o calle",
    "ruta.destino.placeholder": "Estación, lugar o calle",
    "ruta.intercambiar": "Intercambiar origen y destino",
    "ruta.intercambiar.titulo": "Intercambiar",
    "ruta.cuando": "Día y hora",
    "ruta.salirAhora": "Salir ahora",
    "ruta.salirALas": "Salir a las…",
    "ruta.llegarAntes": "Llegar antes de…",
    "ruta.sinCaminoEntonces": "A esa hora no hay forma de llegar.",
    "ruta.soloAccesibles": "Solo estaciones accesibles. No sabemos si sus ascensores funcionan hoy ni si hay escalones en la calle.",
    "ruta.sinCaminoAccesible": "No hay forma de llegar usando solo estaciones accesibles.",
    "ruta.eligeEstaciones": "Elige de dónde sales y adónde vas.",
    "ruta.mismaEstacion": "El origen y el destino son la misma estación.",
    "ruta.error":
      "No se ha podido calcular la ruta. Comprueba la conexión y vuelve a intentarlo.",
    "ruta.sinCamino": "Ahora no hay forma de llegar en tren entre estas dos estaciones.",
    "corte.evitado": "Tramo sin servicio, según el CRTM. Las rutas lo evitan.",
    "corte.ficha": "Tramo sin servicio, según el CRTM. Los trenes que aparecen aquí pueden no circular por él.",
    "corte.evitadoRenfe": "Tramo sin servicio, según Renfe. Las rutas lo evitan.",
    "corte.usado": "Tramo sin servicio, según el CRTM. Lo estás usando igualmente.",
    "corte.usadoRenfe": "Tramo sin servicio, según Renfe. Lo estás usando igualmente.",
    "corte.usar": "Usar el tramo igualmente",
    "corte.evitar": "Volver a evitarlo",
    "ruta.nParadas": ({ n }) => (n === 1 ? "1 parada" : `${n} paradas`),
    "ruta.estimado": "tiempo estimado",
    "ruta.andandoHasta": ({ estacion }) => `Andando hasta ${estacion}`,
    "ruta.aproximada": " · distancia aproximada",
    "ruta.ajustes": "Cortes y ajustes",
    "ruta.ajustesActivos": ({ n }) => `Cortes y ajustes (${n} activos)`,
    "ruta.lineasCerradas": "Líneas cerradas",
    "ruta.estacionesTachadas": "Estaciones tachadas",
    "ruta.tachar": "Tachar",
    "ruta.tachar.placeholder": "Estación",
    "ruta.tachar.aria": "Estación que tachar",
    "ruta.pasoSinParar":
      "Los trenes pasan por las tachadas sin parar (si no, la vía queda cortada)",
    "ruta.reabrirLinea": ({ numero }) => `Reabrir la línea ${numero}`,
    "ruta.cerrarLinea": ({ numero }) => `Cerrar la línea ${numero}`,
    "ruta.cerrarEmt": "Sin autobuses de la EMT",
    "ruta.reabrirEmt": "Volver a usar los autobuses de la EMT",
    "ruta.reabrirEstacion": "Reabrir esta estación",
    "ruta.sinCaminoConCortes": "Con estos cortes no hay forma de llegar ahora en tren. Reabre alguna línea o estación.",
    "ruta.duracion": ({ tiempo, n }) => `${tiempo} · ${n <= 1 ? "directo" : n === 2 ? "1 transbordo" : `${n - 1} transbordos`}`,
    "ruta.saleDe": ({ estacion, hora }) => `Sale de ${estacion} a las ${hora}`,
    "ruta.hacia": ({ destino }) => `Hacia ${destino}`,
    "ruta.enVivo": "en vivo",
    "ruta.horaAproximada": "hora aproximada",
    "ruta.segunHorario": "según horario",
    "ruta.cambiaDeAnden": "cambia de andén",
    "ruta.salALaCalle": ({ tiempo, estacion }) => `Sal a la calle · ${tiempo} hasta ${estacion}`,
    "ruta.porDentro": ({ tiempo, estacion }) => `Por dentro hasta ${estacion} · ${tiempo}`,
    "ruta.andandoA": ({ tiempo, estacion }) => `Andando hasta ${estacion} · ${tiempo}`,
    "ruta.tuUbicacion": "Tu ubicación",
    "sitio.casa": "Casa",
    "sitio.trabajo": "Trabajo",
    "sitio.anadirCasa": "Añadir casa",
    "sitio.anadirTrabajo": "Añadir trabajo",
    "sitio.borrarCasa": "Borrar casa",
    "sitio.borrarTrabajo": "Borrar trabajo",
    "ruta.grupo.estaciones": "Estaciones",
    "ruta.grupo.lugares": "Lugares",
    "ruta.grupo.calles": "Calles",
    "ruta.grupo.direcciones": "Direcciones",
    "ruta.sinUbicacion": "No se pudo saber dónde estás. Activa la ubicación o elige una estación.",
    "ruta.afinando": "Afinando con trenes en vivo…",
    "ruta.afinandoDetalle": "Si una ruta llega antes, sube a la primera.",
    "ruta.sinCercanias": "Sin Cercanías: su horario no está disponible ahora mismo.",

    // Pie y otros
    "pie.privacidad.titulo": "Privacidad y condiciones de uso",
    "ajustes.titulo": "Ajustes",
    "ajustes.idioma": "Idioma",
    "ajustes.tema": "Aspecto",
    "tema.auto": "Automático",
    "tema.claro": "Claro",
    "tema.oscuro": "Oscuro",
    "ajustes.datos": "Datos",
    "ruta.verPasos": "Ver pasos",
    "ruta.otrasRutas": "Otras rutas",
    "divisor": "Ajustar el ancho del panel",
    "divisor.titulo": "Arrastra para ajustar el panel (doble clic para restablecer)",
    "ubicacion": "Mi ubicación",
    "comoLlegar": "Cómo llegar",
  },
};

// El polaco distingue «2 przystanki» de «5 przystanków» y «12 przystanków».
const PLURALES_POLACOS = new Intl.PluralRules("pl");

function cantidadEnPolaco(cantidad, singular, pocos, muchos) {
  const categoria = PLURALES_POLACOS.select(cantidad);
  const nombre = categoria === "one" ? singular : categoria === "few" ? pocos : muchos;
  return `${cantidad} ${nombre}`;
}

// «19 stații», «20 de stații», «100 de stații», pero «101 stații».
function cantidadEnRumano(cantidad, singular, plural) {
  const ultimasCifras = cantidad % 100;
  const llevaDe = ultimasCifras >= 20 || (cantidad >= 100 && ultimasCifras === 0);
  const nombre = cantidad === 1 ? singular : plural;
  return `${cantidad}${llevaDe ? " de " : " "}${nombre}`;
}

const PLURALES_ARABES = new Intl.PluralRules("ar");

function cantidadEnArabe(cantidad, singular, dual, plural) {
  switch (PLURALES_ARABES.select(cantidad)) {
    case "one": return singular;
    case "two": return dual;
    case "few": return `${cantidad} ${plural}`;
    default: return `${cantidad} ${singular}`;
  }
}

// El ucraniano distingue «1 зупинка», «2 зупинки» y «5 зупинок».
const PLURALES_UCRANIANOS = new Intl.PluralRules("uk");

function cantidadEnUcraniano(cantidad, singular, pocos, muchos) {
  const categoria = PLURALES_UCRANIANOS.select(cantidad);
  const nombre = categoria === "one" ? singular : categoria === "few" ? pocos : muchos;
  return `${cantidad} ${nombre}`;
}

// El ruso reparte los plurales igual: «1 остановка», «2 остановки», «5 остановок».
const cantidadEnRuso = cantidadEnUcraniano;

// En checo solo cuentan 1 y de 2 a 4: «22 zastávek», no «22 zastávky».
function cantidadEnCheco(cantidad, singular, pocos, muchos) {
  const nombre = cantidad === 1 ? singular : cantidad >= 2 && cantidad <= 4 ? pocos : muchos;
  return `${cantidad} ${nombre}`;
}

const IDIOMAS = ["es", "en", "fr", "it", "pt", "de", "zh-Hans", "pl", "ja", "nl", "ko", "ro", "ar", "ca", "eu", "gl", "ca-valencia", "el", "sv", "uk", "bg", "fil", "tr", "ru", "hu", "cs", "da", "nb", "fi"];
const CLAVE_IDIOMA = "moom:idioma";

// El español se conserva para navegadores en español.
// Los idiomas disponibles se eligen según el navegador, con inglés de respaldo.
// La elección manual se recuerda y manda sobre lo anterior.
function idiomaInicial() {
  try {
    const guardado = localStorage.getItem(CLAVE_IDIOMA);
    if (IDIOMAS.includes(guardado)) return guardado;
  } catch {
    // Sin localStorage (navegación privada estricta): se decide por el navegador.
  }
  const preferido = (navigator.languages?.[0] ?? navigator.language ?? "es").toLowerCase();
  if (/^(es)\b/.test(preferido)) return "es";
  if (/^fr\b/.test(preferido)) return "fr";
  if (/^it\b/.test(preferido)) return "it";
  if (/^pt\b/.test(preferido)) return "pt";
  if (/^de\b/.test(preferido)) return "de";
  if (/^zh(?:-hans\b|(?:-(?:cn|sg))?$)/.test(preferido)) return "zh-Hans";
  if (/^pl\b/.test(preferido)) return "pl";
  if (/^ja\b/.test(preferido)) return "ja";
  if (/^nl\b/.test(preferido)) return "nl";
  if (/^ko\b/.test(preferido)) return "ko";
  if (/^ro\b/.test(preferido)) return "ro";
  if (/^ar\b/.test(preferido)) return "ar";
  if (/^ca(?:-latn)?(?:-es)?-valencia(?:-|$)/.test(preferido)) return "ca-valencia";
  if (/^ca\b/.test(preferido)) return "ca";
  if (/^eu\b/.test(preferido)) return "eu";
  if (/^gl\b/.test(preferido)) return "gl";
  if (/^el\b/.test(preferido)) return "el";
  if (/^sv\b/.test(preferido)) return "sv";
  if (/^uk\b/.test(preferido)) return "uk";
  if (/^bg\b/.test(preferido)) return "bg";
  // Chrome y Android anuncian el filipino como «fil»; «tl» es el código antiguo del tagalo.
  if (/^(fil|tl)\b/.test(preferido)) return "fil";
  if (/^tr\b/.test(preferido)) return "tr";
  if (/^ru\b/.test(preferido)) return "ru";
  if (/^hu\b/.test(preferido)) return "hu";
  if (/^cs\b/.test(preferido)) return "cs";
  if (/^da\b/.test(preferido)) return "da";
  if (/^fi\b/.test(preferido)) return "fi";
  // «no» es el código genérico del noruego; quien lee nynorsk también lee bokmål.
  if (/^(nb|no|nn)\b/.test(preferido)) return "nb";
  return "en";
}

let IDIOMA = idiomaInicial();

// El texto de una clave en el idioma activo. Las claves con datos son
// funciones: t("linea.paradas", { n: 3 }). Si falta en el idioma activo, sale en
// español antes que una clave vacía.
function t(clave, datos = {}) {
  // El «?.»: si el archivo del idioma no llega, la página sale en español.
  const valor = TEXTOS[IDIOMA]?.[clave] ?? TEXTOS.es[clave];
  if (valor === undefined) {
    console.warn("Texto sin traducir:", clave);
    return clave;
  }
  if (typeof valor !== "function") return valor;
  if (IDIOMA !== "ar") return valor(datos);
  // Aísla nombres, horas e identificadores dentro de frases en árabe. Los
  // números siguen siendo números para las reglas de plural y los contadores.
  const datosAislados = Object.fromEntries(
    Object.entries(datos).map(([nombre, dato]) => [
      nombre, typeof dato === "string" && dato ? `\u2068${dato}\u2069` : dato,
    ])
  );
  return valor(datosAislados);
}

// Las etiquetas de días de los horarios vienen ya escritas en español del
// precalculado (scripts/precalcular_horarios.py): las fijas por nombre y las
// raras por iniciales («V, S» = viernes y sábado). Cada textos/<idioma>.js
// añade las suyas: [nombres, iniciales].
const DIAS_POR_IDIOMA = {};

function diasEnIdioma(dias) {
  const tablas = DIAS_POR_IDIOMA[IDIOMA === "ca-valencia" ? "ca" : IDIOMA];
  if (!tablas) return dias;
  const [nombres, iniciales] = tablas;
  if (nombres[dias]) return nombres[dias];
  return dias
    .split(", ")
    .map((inicial) => iniciales[inicial] ?? inicial)
    .join(IDIOMA === "ar" ? "، " : IDIOMA === "zh-Hans" || IDIOMA === "ja" ? "、" : ", ");
}

// «452 min» no se lee de un vistazo: pasada la hora va en horas y minutos.
// Las abreviaturas latinas se conservan; en chino se usan las unidades locales.
function duracionLegible(minutos) {
  if (IDIOMA === "ja") {
    const horas = Math.floor(minutos / 60);
    const resto = minutos % 60;
    if (horas === 0) return `${resto}分`;
    return resto === 0 ? `${horas}時間` : `${horas}時間${resto}分`;
  }
  if (IDIOMA === "ko") {
    const horas = Math.floor(minutos / 60);
    const resto = minutos % 60;
    if (horas === 0) return `${resto}분`;
    return resto === 0 ? `${horas}시간` : `${horas}시간 ${resto}분`;
  }
  if (IDIOMA === "ar") {
    const horas = Math.floor(minutos / 60);
    const resto = minutos % 60;
    const textoMinutos = cantidadEnArabe(resto, "دقيقة", "دقيقتان", "دقائق");
    if (horas === 0) return textoMinutos;
    const textoHoras = cantidadEnArabe(horas, "ساعة", "ساعتان", "ساعات");
    return resto === 0 ? textoHoras : `${textoHoras} و${textoMinutos}`;
  }
  const unidadMinutos = t("llegadas.min");
  if (minutos < 60) return `${minutos} ${unidadMinutos}`;
  const horas = Math.floor(minutos / 60);
  const resto = minutos % 60;
  const unidadHoras = { "zh-Hans": "小时", el: "ώ.", sv: "tim", uk: "год", bg: "ч", fil: "oras", tr: "sa", ru: "ч", hu: "ó", da: "t", nb: "t" }[IDIOMA] ?? "h";
  const duracionHoras = `${horas} ${unidadHoras}`;
  return resto === 0 ? duracionHoras : `${duracionHoras} ${resto} ${unidadMinutos}`;
}

// Para los textos de contenido que viven en las propias tablas de app.js
// (planos, tarifas), con una clave por idioma.
function enIdioma(texto) {
  if (typeof texto !== "object" || texto === null) return texto;
  const idiomaBase = IDIOMA === "ca-valencia" ? "ca" : IDIOMA;
  return texto[IDIOMA] ?? texto[idiomaBase] ?? texto.es;
}

// Los textos fijos del HTML llevan su clave en atributos data-t:
//   data-t           -> textContent
//   data-t-html      -> innerHTML (solo textos propios de este archivo)
//   data-t-placeholder, data-t-title, data-t-aria-label -> ese atributo
function aplicarTextosFijos() {
  document.documentElement.lang = IDIOMA;
  document.documentElement.dir = IDIOMA === "ar" ? "rtl" : "ltr";
  document.title = t("pagina.titulo");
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

// Los archivos que necesita el idioma activo. El valenciano se escribe sobre
// el catalán, así que lleva los dos y en ese orden.
function archivosDeIdioma() {
  if (IDIOMA === "es") return [];
  const idiomas = IDIOMA === "ca-valencia" ? ["ca", IDIOMA] : [IDIOMA];
  return idiomas.map((idioma) => `textos/${idioma}.js`);
}

// document.write a propósito: es lo único que mete un script en este punto
// exacto, antes de app.js, que ya usa t() al cargar. Uno creado con
// createElement llegaría cuando quisiera. IDIOMA solo puede ser uno de IDIOMAS,
// así que aquí no entra texto ajeno.
archivosDeIdioma().forEach((ruta) => document.write(`<script src="${ruta}"><\/script>`));
