/*
 * Service worker: solo la concha de la aplicación.
 *
 * Lo que resuelve: hoy, sin conexión, la página no abre siquiera. Con esto la
 * interfaz aparece al instante —incluso en el metro, sin cobertura— y en la
 * segunda visita no se vuelven a descargar 130 KB de tipografía ni el CSS.
 *
 * También guarda el callejero (DATOS_ESTATICOS): paradas, líneas y colores.
 * Sin él la interfaz abría bajo tierra con el buscador vacío. No envejece como
 * una llegada: cambia con cada volcado GTFS, no cada segundo.
 *
 * LO QUE NO HACE, Y ES DELIBERADO: no guarda ni una llegada en vivo.
 * Enseñar unas llegadas cacheadas sin decir de cuándo son sería exactamente lo
 * contrario del principio del proyecto —un dato viejo informa, pero solo si se
 * dice que es viejo—. Para eso hace falta antes un indicador de frescura en el
 * panel; mientras no exista, la API va siempre a la red y sin caché.
 *
 * ESTRATEGIA, y el porqué: red primero para HTML, CSS y JS.
 *
 * La tentación es caché primero, que es más rápido. Pero este proyecto no
 * tiene compilación y por tanto sus archivos no llevan hash en el nombre:
 * app.js se llama app.js para siempre. Con caché primero, quien haya abierto
 * la página una vez se queda clavado en esa versión hasta que expire algo, y
 * un fallo desplegado no llega nunca a quien ya la visitó. Es la forma clásica
 * de convertir un service worker en un problema peor que el que resuelve.
 *
 * Las fuentes y los iconos sí van caché primero: su contenido no cambia sin
 * cambiar de nombre, y son lo más pesado de la primera visita.
 */

// Al subir este número se descarta la caché anterior entera. Hay que subirlo
// cuando cambie la lista de abajo o algún recurso servido desde caché primero.
// v5: logo en blanco, favicon e iconos con el isotipo del kit y teselas de
// red. Logo y favicon cambian de contenido sin cambiar de nombre, y van caché
// primero: sin subir esto, quien ya los tuviera los vería viejos para siempre.
// v6: la versión en inglés añade textos.js (sin él app.js no arranca) y
// privacy.html a la concha.
// v7: la versión en francés añade confidentialite.html.
// v8: la versión en italiano añade privacy-it.html.
// v9: la versión en portugués añade privacy-pt.html.
// v10: la versión en alemán añade privacy-de.html.
// v11: la versión en chino simplificado añade privacy-zh.html.
// v12: la versión en polaco añade privacy-pl.html.
// v13: la versión en japonés añade privacy-ja.html.
// v14: los subconjuntos de Noto chino y japonés ganan glifos (lugares del
//      planificador) sin cambiar de nombre, y las .woff2 van con caché primero.
// v15: la versión en neerlandés añade privacy-nl.html.
// v16: la versión en coreano añade privacy-ko.html.
// v17: la versión en rumano añade privacy-ro.html.
// v18: la versión en árabe añade privacy-ar.html.
// v19: app.js se parte en archivos por tema dentro de js/.
// v20: se añade privacy-ca.html.
// v21: se añade privacy-eu.html.
// v22: se añade privacy-gl.html.
// v23: se añade privacy-ca-valencia.html.
// v24: Ajustes sustituye al pie y a la pastilla del idioma.
// v26: se añaden las páginas de privacidad en griego, sueco y ucraniano.
// v27: se añaden las páginas de privacidad en búlgaro y filipino.
// v28: se añaden las páginas de privacidad en turco, ruso, húngaro, checo,
//      danés, noruego y finés.
// v29: modo oscuro (tema.css y tema.js).
// v30: teselas de red redibujadas; se llaman igual y los SVG van caché primero.
// v31: los idiomas salen de textos.js a textos/<idioma>.js.
// v32: a-pie.js se parte y salen ruta-calculo, ruta-tarjetas y ruta-vista.
const VERSION = "moom-v33";

// Lo mínimo para que la aplicación se dibuje sin red.
const CONCHA = [
  "/",
  "/index.html",
  "/style.css",
  "/tipografia.css",
  "/tema.css",
  "/tema.js",
  "/textos.js",
  "/app.js",
  "/js/bicimad.js",
  "/js/buscador.js",
  "/js/linea.js",
  "/js/llegadas.js",
  "/js/cercanias.js",
  "/js/panel.js",
  "/js/reloj.js",
  "/js/horarios.js",
  "/js/afluencia.js",
  "/js/avisos.js",
  "/js/planos-y-tarifas.js",
  "/js/planificador.js",
  "/js/a-pie.js",
  "/js/ruta-calculo.js",
  "/js/ruta-tarjetas.js",
  "/js/ruta-vista.js",
  "/js/direcciones.js",
  "/js/provincias.js",
  "/js/arranque.js",
  "/privacidad.html",
  "/volver.js",
  "/privacy.html",
  "/confidentialite.html",
  "/privacy-it.html",
  "/privacy-pt.html",
  "/privacy-de.html",
  "/privacy-zh.html",
  "/privacy-pl.html",
  "/privacy-ja.html",
  "/privacy-nl.html",
  "/privacy-ko.html",
  "/privacy-ro.html",
  "/privacy-ar.html",
  "/privacy-ca.html",
  "/privacy-eu.html",
  "/privacy-gl.html",
  "/privacy-ca-valencia.html",
  "/privacy-el.html",
  "/privacy-sv.html",
  "/privacy-uk.html",
  "/privacy-bg.html",
  "/privacy-fil.html",
  "/privacy-tr.html",
  "/privacy-ru.html",
  "/privacy-hu.html",
  "/privacy-cs.html",
  "/privacy-da.html",
  "/privacy-nb.html",
  "/privacy-fi.html",
  "/assets/logo.svg",
  "/assets/favicon.svg",
  "/assets/fuentes/inter-latin.woff2",
  "/assets/leaflet/leaflet.js",
  "/assets/leaflet/leaflet.css",
];

// Lo de la API que no depende de la hora ni de quién pregunta. Direcciones
// exactas y no un prefijo: /api/paradas/cerca dice por dónde anda la persona
// y no debe quedarse guardada.
const DATOS_ESTATICOS = new Set([
  "/api/paradas",
  "/api/lineas",
  "/api/paradas/lineas",
  "/api/metro/lineas/colores",
]);

// Bajo tierra la red muchas veces no falla: se queda colgada. Pasado este
// plazo, y solo si hay copia, se sirve la guardada. Un juicio, no una medida.
const PLAZO_DATOS_MS = 4000;

// Lo que se guarda para siempre porque su contenido no cambia sin cambiar de
// nombre: tipografías e imágenes.
const INMUTABLE = /\.(woff2|png|svg)$/;

// Solo se guarda la concha y lo inmutable; el resto (páginas legales, datos
// del planificador, celdas peatonales…) va a la red sin quedarse en el
// teléfono. Las celdas peatonales sobre todo: cuáles se pidieron dice por
// dónde anda la persona, y antes se acumulaban aquí sin límite.
const RUTAS_CONCHA = new Set(CONCHA);

// Los idiomas no van en la CONCHA: serían 28 archivos para usar uno. Se guarda
// el que la página dice que usa (mensaje de reloj.js), porque el service
// worker no puede leer localStorage y en la primera visita el archivo se pidió
// antes de que él existiera.
const TEXTOS_DE_IDIOMA = /^\/textos\/[a-zA-Z-]+\.js$/;

// Al cambiar de versión se borra la caché anterior: sin esto, quien abriera
// sin red justo después vería la aplicación en español.
async function idiomasYaGuardados() {
  const rutas = new Set();
  for (const nombre of await caches.keys()) {
    if (!nombre.startsWith("moom-")) continue;
    for (const peticion of await (await caches.open(nombre)).keys()) {
      const ruta = new URL(peticion.url).pathname;
      if (TEXTOS_DE_IDIOMA.test(ruta)) rutas.add(ruta);
    }
  }
  return [...rutas];
}

self.addEventListener("message", (evento) => {
  const rutas = evento.data?.guardarIdioma;
  if (!Array.isArray(rutas)) return;
  const validas = rutas.filter((ruta) => TEXTOS_DE_IDIOMA.test(ruta));
  evento.waitUntil(
    caches.open(VERSION).then((cache) => Promise.allSettled(validas.map((ruta) => cache.add(ruta))))
  );
});

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    Promise.all([caches.open(VERSION), idiomasYaGuardados()])
      // addAll falla entero si UN archivo falla, y eso dejaría la instalación
      // a medias por, digamos, un icono renombrado. Uno a uno y tolerante.
      .then(([cache, idiomas]) => Promise.allSettled([...CONCHA, ...DATOS_ESTATICOS, ...idiomas].map((ruta) => cache.add(ruta))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((nombres) =>
        Promise.all(
          // Solo las nuestras: el origen podría tener otras cachés.
          nombres
            .filter((n) => n.startsWith("moom-") && n !== VERSION)
            .map((n) => caches.delete(n))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  const url = new URL(peticion.url);

  // Fuera de aquí: cualquier cosa que no sea un GET a nuestro propio dominio.
  // Eso deja pasar de largo los tiles de CARTO, que es lo único que sigue
  // viniendo de fuera.
  if (peticion.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (DATOS_ESTATICOS.has(url.pathname) && !url.search) {
    evento.respondWith(redConPlazo(peticion));
    return;
  }

  // El resto de la API nunca se cachea. Ver la nota de arriba.
  if (url.pathname.startsWith("/api/")) {
    return;
  }

  if (INMUTABLE.test(url.pathname)) {
    evento.respondWith(cachePrimero(peticion));
  } else if ((RUTAS_CONCHA.has(url.pathname) || TEXTOS_DE_IDIOMA.test(url.pathname)) && !url.search) {
    evento.respondWith(redPrimero(peticion));
  }
  // Lo demás: sin respondWith, el navegador lo pide como si no hubiera
  // service worker.
});

async function cachePrimero(peticion) {
  const guardado = await caches.match(peticion);

  if (guardado) {
    return guardado;
  }

  const respuesta = await fetch(peticion);

  if (respuesta.ok && !/no-store/.test(respuesta.headers.get("cache-control") ?? "")) {
    const cache = await caches.open(VERSION);
    cache.put(peticion, respuesta.clone());
  }

  return respuesta;
}

async function redConPlazo(peticion) {
  const deLaRed = redPrimero(peticion);
  const guardado = await caches.match(peticion);

  if (!guardado) {
    return deLaRed;
  }

  // Si la red contesta después, redPrimero deja la copia al día igualmente.
  return Promise.race([
    deLaRed,
    new Promise((resolver) => setTimeout(() => resolver(guardado), PLAZO_DATOS_MS)),
  ]);
}

async function redPrimero(peticion) {
  try {
    const respuesta = await fetch(peticion);

    // Solo se guarda lo que salió bien. Cachear un 404 o un 500 lo serviría
    // después aunque el servidor ya estuviera arreglado.
    if (respuesta.ok && !/no-store/.test(respuesta.headers.get("cache-control") ?? "")) {
      const cache = await caches.open(VERSION);
      cache.put(peticion, respuesta.clone());
    }

    return respuesta;
  } catch (error) {
    const guardado = await caches.match(peticion);

    if (guardado) {
      return guardado;
    }

    throw error;
  }
}
