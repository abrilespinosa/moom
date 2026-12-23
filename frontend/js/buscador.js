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
  if (!redActiva(elemento.fuente)) {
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
        linea.nombre.toLowerCase().includes(texto) ||
        // «Getafe» encuentra sus urbanos, aunque su nombre no lo diga.
        linea.municipio?.toLowerCase().includes(texto))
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

// Las urbanas de otros municipios (Aranjuez, Getafe...) van con el chip del
// interurbano porque comparten sus paradas, pero no son interurbanas: se dice
// de dónde son. «Bus urbano» a secas sigue siendo la EMT, la de Madrid.
function nombreDeRed(cosa) {
  if (cosa.municipio) return `${t("red.EMT")} · ${cosa.municipio}`;
  return NOMBRE_DE_FUENTE[redDe(cosa)] ?? cosa.fuente;
}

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

  const fuente = nombreDeRed(linea);

  const boton = crearBotonDeResultado(
    () => seleccionarLinea(linea),
    t("ficha.linea", { numero: linea.numero, nombre: linea.nombre, red: fuente })
  );
  boton.innerHTML = `
    <span class="tarjeta-linea"${estilo}>${escaparHTML(linea.numero)}</span>
    <span class="texto">
      <span class="titulo">${escaparHTML(linea.nombre)}</span>
      <span class="subtitulo">${escaparHTML(fuente)}</span>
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

  // Con solo el chip de BiciMAD ninguna parada ni línea pasa el filtro: lo
  // que se enseña son estaciones de bicis. Con BiciMAD y otras redes, las
  // estaciones se mezclan con las paradas (decisión de Abril, 2026-12-10).
  if (soloBicimad()) {
    pintarEstacionesBicimad(texto);
    return;
  }
  const conBicis = redesActivas.has("BICIMAD");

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
      let fichas = cercanas.map((parada) => ({ parada, metros: distanciaEnMetros(ubicacionUsuario, parada) }));

      // Con BiciMAD marcada junto a otras redes, sus estaciones entran por
      // distancia entre las paradas. Ocho y no cinco, como en la lista de
      // solo bicis: si no, las bicis echaban de aquí a las paradas.
      if (conBicis) {
        const estaciones = (estacionesBicimadPorCercania(ubicacionUsuario, "") ?? []).slice(0, MAXIMO_ESTACIONES_BICIMAD);
        fichas = [...fichas, ...estaciones.map((estacion) => ({ estacion, metros: distanciaEnMetros(ubicacionUsuario, estacion) }))]
          .sort((a, b) => a.metros - b.metros)
          .slice(0, MAXIMO_ESTACIONES_BICIMAD);
      }

      if (fichas.length > 0) {
        const frescura = fichas.some((f) => f.estacion) ? frescuraBicimad() : "";
        listaResultados.appendChild(encabezadoDeGrupo(frescura ? `${t("grupo.cerca")} · ${frescura}` : t("grupo.cerca")));
        fichas.forEach((f) =>
          listaResultados.appendChild(f.parada ? crearResultadoDeParada(f.parada) : crearResultadoBicimad(f.estacion))
        );
        yaListadas = [...yaListadas, ...fichas.filter((f) => f.parada).map((f) => f.parada)];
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

    // Sin ubicación no hay «Cerca de ti» en el que mezclarlas: las bicis van
    // en su grupo de siempre, por cercanía al centro del mapa.
    if (conBicis && !ubicacionUsuario) {
      pintarEstacionesBicimad("");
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
  const centroMapa = mapa.getCenter();
  const estaciones = conBicis
    ? (estacionesBicimadPorCercania(ubicacionUsuario ?? { lat: centroMapa.lat, lon: centroMapa.lng }, texto) ?? [])
        .slice(0, MAXIMO_ESTACIONES_BICIMAD)
    : [];

  if (lineas.length === 0 && paradas.length === 0 && estaciones.length === 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.sinResultados")));
    return;
  }

  if (lineas.length > 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.lineas")));
    lineas.forEach((l) => listaResultados.appendChild(crearResultadoDeLinea(l)));
  }

  // Las estaciones de bici, en el mismo grupo y detrás: las paradas vienen
  // ordenadas por lo bien que casan con lo escrito, y ellas, por cercanía.
  if (paradas.length > 0 || estaciones.length > 0) {
    listaResultados.appendChild(encabezadoDeGrupo(t("grupo.paradas")));
    paradas.forEach((p) => listaResultados.appendChild(crearResultadoDeParada(p)));
    estaciones.forEach((e) => listaResultados.appendChild(crearResultadoBicimad(e)));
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
  // En ajustes, tarifas y planos también: llevan su propio título.
  subtituloHeader.hidden = ["busqueda", "llegadas", "ajustes", "informacion"].includes(nombre);
  vistaLinea.style.display = nombre === "linea" ? "flex" : "none";
  vistaLlegadas.style.display = nombre === "llegadas" ? "flex" : "none";
  vistaIncidencias.style.display = nombre === "incidencias" ? "flex" : "none";
  vistaInformacion.style.display = nombre === "informacion" ? "flex" : "none";
  vistaRutaMetro.style.display = nombre === "rutaMetro" ? "flex" : "none";
  vistaAjustes.style.display = nombre === "ajustes" ? "flex" : "none";
  // La ruta sobre el mapa es un modo del planificador: al salir de él, se va.
  if (nombre !== "rutaMetro") {
    quitarRutaDelMapa();
  }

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
    ajustes: "titulo-ajustes",
    informacion: "titulo-informacion",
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
    // Una respuesta de /ruta que llegue después de salir pintaría la ruta
    // sobre otra vista: el número nuevo la descarta.
    ultimoCalculoRuta++;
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
