// --- ANCHO DEL PANEL ---
//
// El panel y el mapa son dos columnas de un grid cuya primera medida es la
// variable CSS --ancho-panel. Arrastrar el divisor solo cambia esa
// variable: el navegador recoloca las dos columnas y no hay que tocar
// tamaños a mano en ningún sitio.
const divisor = document.getElementById("divisor");
const panel = document.getElementById("panel");

const ANCHO_PANEL_POR_DEFECTO = 380;
const ANCHO_PANEL_MINIMO = 300; // por debajo, los filtros no caben en una fila
const ANCHO_MAPA_MINIMO = 320; // que el mapa nunca quede reducido a nada
const CLAVE_ANCHO_PANEL = "moom:ancho-panel";

let anchoPanel = ANCHO_PANEL_POR_DEFECTO;

function aplicarAnchoPanel(ancho) {
  // El máximo depende del tamaño de la ventana, así que se recalcula cada
  // vez en vez de guardarse: al reducir la ventana, un panel que antes
  // cabía puede dejar de caber.
  const maximo = Math.max(
    ANCHO_PANEL_MINIMO,
    window.innerWidth - ANCHO_MAPA_MINIMO
  );

  anchoPanel = Math.min(Math.max(Math.round(ancho), ANCHO_PANEL_MINIMO), maximo);
  document.body.style.setProperty("--ancho-panel", `${anchoPanel}px`);

  // Leaflet mide el contenedor una sola vez y guarda ese tamaño. Si el mapa
  // cambia de ancho sin que cambie la ventana —justo lo que pasa aquí— no
  // se entera y deja franjas grises sin tiles hasta el siguiente zoom.
  mapa.invalidateSize();
}

function guardarAnchoPanel() {
  try {
    localStorage.setItem(CLAVE_ANCHO_PANEL, String(anchoPanel));
  } catch (error) {
    console.error("No se pudo guardar el ancho del panel:", error);
  }
}

try {
  const guardado = Number(localStorage.getItem(CLAVE_ANCHO_PANEL));
  aplicarAnchoPanel(guardado > 0 ? guardado : ANCHO_PANEL_POR_DEFECTO);
} catch (error) {
  console.error("No se pudo leer el ancho del panel:", error);
}

// setPointerCapture hace que el divisor siga recibiendo los eventos aunque
// el puntero se salga de él, que es lo normal al arrastrar rápido. Sin eso
// habría que escuchar en document y acordarse de dejar de hacerlo.
divisor.addEventListener("pointerdown", (evento) => {
  evento.preventDefault(); // no seleccionar texto del panel al arrastrar
  divisor.setPointerCapture(evento.pointerId);
  divisor.classList.add("arrastrando");
});

divisor.addEventListener("pointermove", (evento) => {
  if (!divisor.hasPointerCapture(evento.pointerId)) {
    return;
  }
  // El borde exterior cambia en árabe; el margen del body cuenta en ambos casos.
  const limites = panel.getBoundingClientRect();
  const rtl = document.documentElement.dir === "rtl";
  aplicarAnchoPanel(rtl ? limites.right - evento.clientX : evento.clientX - limites.left);
});

divisor.addEventListener("pointerup", (evento) => {
  divisor.releasePointerCapture(evento.pointerId);
  divisor.classList.remove("arrastrando");
  guardarAnchoPanel();
});

// Con el divisor enfocado, las flechas lo mueven de 16 en 16 píxeles.
divisor.addEventListener("keydown", (evento) => {
  const paso = { ArrowLeft: -16, ArrowRight: 16 }[evento.key];
  if (paso === undefined) {
    return;
  }
  evento.preventDefault();
  aplicarAnchoPanel(anchoPanel + (document.documentElement.dir === "rtl" ? -paso : paso));
  guardarAnchoPanel();
});

divisor.addEventListener("dblclick", () => {
  aplicarAnchoPanel(ANCHO_PANEL_POR_DEFECTO);
  guardarAnchoPanel();
});

// Al cambiar el tamaño de la ventana hay que volver a acotar: el panel
// guardado puede ser más ancho de lo que cabe ahora.
window.addEventListener("resize", () => aplicarAnchoPanel(anchoPanel));

// --- BOTÓN "MI UBICACIÓN" ---
const botonUbicacion = document.getElementById("boton-ubicacion");

// Guardamos el marcador de ubicación para poder moverlo en vez de
// crear uno nuevo cada vez que el usuario pulse el botón otra vez.
let marcadorUbicacion = null;

const iconoUbicacion = L.divIcon({
  className: "icono-ubicacion",
  html: '<div class="halo-ubicacion"><div class="punto-ubicacion"></div></div>',
  iconSize: [36, 36],
  iconAnchor: [18, 18], // centrado, a diferencia de los buses (que anclan por la base)
});

// El fallo sale en un globo junto al botón, como la nota de accesibilidad, y
// no en un alert(): ese diálogo para la página entera hasta que se cierra.
const notaUbicacion = document.getElementById("nota-ubicacion");
let temporizadorNotaUbicacion = null;

function ocultarNotaUbicacion() {
  clearTimeout(temporizadorNotaUbicacion);
  notaUbicacion.hidden = true;
}

function mostrarNotaUbicacion(texto) {
  ocultarNotaUbicacion();
  // Los dos globos ocupan el mismo sitio.
  notaAccesibles.hidden = true;
  notaUbicacion.hidden = false;
  notaUbicacion.textContent = texto;
  temporizadorNotaUbicacion = setTimeout(ocultarNotaUbicacion, SEGUNDOS_NOTA_ACCESIBLES * 1000);
}

notaUbicacion.addEventListener("click", ocultarNotaUbicacion);
botonAccesibles.addEventListener("click", ocultarNotaUbicacion);

botonUbicacion.addEventListener("click", () => {
  ocultarNotaUbicacion();

  // geolocation puede no existir en navegadores muy antiguos o en
  // contextos no seguros (http:// que no sea localhost).
  if (!navigator.geolocation) {
    mostrarNotaUbicacion(t("error.sinGeolocalizacion"));
    return;
  }

  navigator.geolocation.getCurrentPosition(
    (posicion) => usarUbicacion(posicion),
    // Error: permiso denegado, GPS no disponible, timeout, etc.
    (error) => {
      console.error("Error de geolocalización:", error);
      mostrarNotaUbicacion(t("error.ubicacion"));
    }
  );
});

// Lo que se hace con una posición, venga del botón o de la comprobación
// silenciosa al abrir. Está extraído para que las dos entradas hagan
// exactamente lo mismo.
function usarUbicacion(posicion) {
  const lat = posicion.coords.latitude;
  const lon = posicion.coords.longitude;

  // Se guarda para poder calcular distancias a pie. A partir de aquí, las
  // fichas de parada llevan cuánto se tarda en llegar.
  ubicacionUsuario = { lat, lon };

  // Si el callejero completo todavía viene de camino, se piden las de
  // alrededor para poder empezar ya. Ver dibujarParadasCercanas().
  if (!callejeroCompleto) {
    dibujarParadasCercanas(lat, lon);
  }

  // Lo que hubiera en pantalla se pintó sin distancias, así que se rehace.
  // Es también lo que hace aparecer el grupo "Cerca de ti".
  actualizarResultadosBusqueda();

  if (marcadorUbicacion) {
    marcadorUbicacion.setLatLng([lat, lon]);
  } else {
    marcadorUbicacion = L.marker([lat, lon], {
      icon: iconoUbicacion,
      zIndexOffset: 1000, // por encima de las paradas, para que no quede tapado
      // Por encima, pero sin coger toques: si no, una parada debajo de tu
      // posición no se podía pulsar (reportado el 2026-12-09), y el punto no
      // hace nada al tocarlo.
      interactive: false,
    }).addTo(mapa);
  }

  mapa.setView([lat, lon], 16);
}

// --- UBICACIÓN YA CONCEDIDA ---
//
// Seguimos sin PEDIR el permiso al cargar: hacerlo de entrada es intrusivo y
// los navegadores lo bloquean sin un gesto. Pero si la persona YA lo concedió
// en una visita anterior, preguntarle otra vez con un botón es hacerle repetir
// una decisión que ya tomó.
//
// permissions.query no muestra ningún diálogo: solo dice en qué estado está.
// Si es "granted" —y solo entonces— se localiza sola y la aplicación abre
// directamente en "Cerca de ti", que es la pantalla correcta para quien está
// de pie en una parada. Con "prompt" o "denied" no se hace nada.
async function usarUbicacionSiYaEstabaConcedida() {
  if (!navigator.geolocation || !navigator.permissions) {
    return;
  }

  try {
    const permiso = await navigator.permissions.query({ name: "geolocation" });

    if (permiso.state !== "granted") {
      return;
    }

    navigator.geolocation.getCurrentPosition(usarUbicacion, (error) => {
      // Sin alert: esto no lo ha pedido nadie, así que un aviso modal por
      // algo que ocurre solo sería una interrupción injustificada.
      console.error("No se pudo releer la ubicación ya concedida:", error);
    });
  } catch (error) {
    // Safari no admitió durante años el nombre "geolocation" en
    // permissions.query. Si falla, se sigue sin ubicación y queda el botón.
    console.error("permissions.query no disponible:", error);
  }
}
// --- HOJA INFERIOR (SOLO MÓVIL) ---
//
// En pantalla estrecha el panel deja de ser una columna y pasa a ser una
// hoja que sube desde abajo. La geometría (cuánto mide y cuánto asoma
// recogida) vive en el CSS, en --hoja-alto y --hoja-recogida; aquí solo se
// lee, para no tener los mismos números escritos en dos sitios.
//
// Tres posiciones de reposo, de abajo arriba: mínima (solo la banda, para
// ver el mapa entero mientras se sigue un autobús o una ruta), recogida y
// desplegada. La mínima la pidió la autora el 2026-12-07: antes eran dos y
// arrastrar hacia abajo desde la recogida no hacía nada. Puntos intermedios
// libres siguen sin existir: obligan a recordar dónde se dejó la hoja.
// La misma condición que abre el bloque de la hoja en style.css, palabra por
// palabra. Está duplicada porque CSS y JS no pueden compartir una consulta de
// medios: si cambia una hay que cambiar la otra, o el diseño pasará a modo
// hoja en tamaños donde el arrastre ya no responde (o al revés).
//
// Incluye las tabletas en vertical hasta 1024px: con el grid de tres
// columnas, a 820px el mapa se quedaba en 406px.
const CONSULTA_HOJA =
  "(max-width: 768px), (max-width: 1024px) and (orientation: portrait)";

const consultaMovil = window.matchMedia(CONSULTA_HOJA);
const cabeceraPanel = document.getElementById("panel-header");
// Los botones del mapa (accesibilidad y ubicación) se mueven juntos.
const controlesMapa = document.getElementById("controles-mapa");

// "minima" | "recogida" | "desplegada", en este orden de abajo arriba.
const POSICIONES_HOJA = ["minima", "recogida", "desplegada"];
let posicionHoja = "recogida";
let arrastreHoja = null;

function alturaRecogidaEnPixeles() {
  const valor = getComputedStyle(document.body)
    .getPropertyValue("--hoja-recogida")
    .trim();

  const numero = parseFloat(valor);

  // La declaración está en vh para que se adapte a cada teléfono, así que
  // hay que convertirla; se acepta px por si algún día se cambia.
  return valor.endsWith("vh") ? (numero / 100) * window.innerHeight : numero;
}

// Cuánto hay que bajar la hoja para dejarla recogida: su alto total menos
// lo que debe seguir asomando.
function topeRecogido() {
  return Math.max(0, panel.offsetHeight - alturaRecogidaEnPixeles());
}

// En la mínima asoma solo la banda, más el hueco de la barra de gestos del
// iPhone (el padding-bottom del panel): sin él la banda quedaría debajo.
function alturaMinimaEnPixeles() {
  return cabeceraPanel.offsetHeight + parseFloat(getComputedStyle(panel).paddingBottom || 0);
}

function desplazamientoDe(posicion) {
  if (posicion === "desplegada") return 0;
  if (posicion === "recogida") return topeRecogido();
  return Math.max(0, panel.offsetHeight - alturaMinimaEnPixeles());
}

function colocarHoja(desplazamiento) {
  // Se escribe el transform DIRECTAMENTE en el panel, y no una variable CSS
  // en <body>.
  //
  // Antes era `document.body.style.setProperty("--hoja-y", ...)`, y eso
  // obliga al navegador a reevaluar si CADA descendiente de body usa esa
  // variable. Debajo de body cuelga el contenedor del mapa con sus
  // marcadores, así que era un recálculo de estilos del árbol entero... en
  // cada pointermove del arrastre, que es justo el gesto donde el dedo está
  // encima y cualquier fotograma perdido se nota.
  //
  // La variable --hoja-y sigue en el CSS: da la posición de reposo inicial
  // antes de que este código llegue a ejecutarse. A partir de ahí manda el
  // estilo en línea, que es más específico.
  panel.style.transform = `translateY(${desplazamiento}px)`;
}

// La banda se reduce a la raya al desplegar (#panel.desplegada en el CSS).
// Si la clase se pone al empezar a subir, la cabecera pierde ~18px de golpe y
// el contenido da un brinco mientras la hoja aún se desliza: se pone al
// LLEGAR. Al bajar se quita en el acto, porque la banda tiene que crecer
// antes de que se vea entera. El temporizador es el respaldo de transitionend,
// que no llega si la transición se corta o no llega a empezar.
let esperaBanda = null;

function reducirBandaAlLlegar(desplegada) {
  clearTimeout(esperaBanda);
  panel.removeEventListener("transitionend", alLlegarLaHoja);
  if (!desplegada) {
    panel.classList.remove("desplegada");
    return;
  }
  // getAnimations fuerza el cálculo de estilos, ya con el transform nuevo
  // escrito: si no hay transición en marcha (ya estaba ahí, o transition:
  // none), no hay a qué esperar.
  if (panel.getAnimations().length === 0) {
    panel.classList.add("desplegada");
    return;
  }
  panel.addEventListener("transitionend", alLlegarLaHoja);
  esperaBanda = setTimeout(alLlegarLaHoja, 400);
}

function alLlegarLaHoja(evento) {
  if (evento && (evento.target !== panel || evento.propertyName !== "transform")) {
    return; // transiciones de los hijos (fichas, botones) que suben hasta aquí
  }
  clearTimeout(esperaBanda);
  panel.removeEventListener("transitionend", alLlegarLaHoja);
  panel.classList.toggle("desplegada", posicionHoja === "desplegada");
}

function fijarEstadoHoja(posicion) {
  posicionHoja = posicion;
  // Desplegada, el borde de la hoja sube hasta el zoom y los botones del
  // mapa y se montaban encima (reportado el 2026-12-10). Ahí del mapa queda
  // una franja, así que se ocultan (CSS) y vuelven al bajarla.
  document.body.classList.toggle("hoja-desplegada", posicion === "desplegada");
  // Las medidas se leen ANTES de escribir el transform: leer estilos después
  // obliga al navegador a resolverlos en el acto, y si en ese momento la hoja
  // aún llevara .arrastrando (transition: none) el cambio se aplicaría de
  // golpe, sin animación.
  const desplazamiento = desplazamientoDe(posicion);
  const bajadaControles =
    posicion === "minima" ? alturaRecogidaEnPixeles() - alturaMinimaEnPixeles() : 0;
  colocarHoja(desplazamiento);
  // Los botones del mapa van pegados encima de la hoja recogida (CSS). En la
  // mínima se quedarían flotando a media pantalla, así que bajan con ella, con
  // un transform y la misma curva que la hoja (CSS). Antes era `bottom`, sin
  // transición: saltaban de golpe mientras la hoja tardaba 280ms en bajar. La
  // variable se pone en el propio contenedor, no en <body>, para que el
  // recálculo de estilos se quede en sus dos botones.
  controlesMapa.style.setProperty("--bajada-controles", `${bajadaControles}px`);
  reducirBandaAlLlegar(posicion === "desplegada");
}

// Un paso arriba (+1) o abajo (-1), sin salirse de los extremos.
function posicionVecina(posicion, paso) {
  const i = POSICIONES_HOJA.indexOf(posicion) + paso;
  return POSICIONES_HOJA[Math.min(Math.max(i, 0), POSICIONES_HOJA.length - 1)];
}

// El botón de ajustes vive dentro de la banda, que es el tirador. Sin
// excluirlo, tocarlo capturaba el puntero y su click plegaba o desplegaba la
// hoja. (Antes era el selector de idioma, y el menú del sistema salía anclado
// donde el control ESTABA, desplazado a un lado y encima de la lista.)
function esDelBotonDeAjustes(evento) {
  return evento.target.closest("#boton-ajustes") !== null;
}

// El planificador del móvil va a pantalla completa (ver verRutaEnMapa en
// ruta-vista.js): ahí la hoja no se arrastra ni se pliega, porque no hay mapa
// detrás que enseñar. Se sale eligiendo una ruta o con Volver.
function hojaAPantallaCompleta() {
  return document.body.dataset.vista === "rutaMetro" && !document.body.classList.contains("ruta-en-mapa");
}

// Tras un arrastre el navegador puede mandar también un click a la cabecera,
// y ese click volvía a alternar la hoja: arrastrar arriba la desplegaba y el
// click la recogía al momento. Se recuerda si el último gesto fue arrastre.
let ultimoGestoFueArrastre = false;

function terminarArrastreHoja() {
  panel.classList.remove("arrastrando");
  arrastreHoja = null;
}

// Las tres fases del arrastre, compartidas por la banda (eventos de puntero)
// y por el contenido de la hoja (eventos táctiles, ver más abajo).
function empezarArrastreHoja(y) {
  arrastreHoja = {
    yInicial: y,
    posicionInicial: posicionHoja,
    // Desde donde se VE la hoja, no desde su posición de reposo: si se agarra
    // a mitad de la transición, el transform en línea ya dice el destino y la
    // hoja saltaba hasta él antes de seguir al dedo. El calculado da el valor
    // de este fotograma. Se lee antes de .arrastrando, que corta la transición.
    desplazamientoInicial: new DOMMatrixReadOnly(getComputedStyle(panel).transform).m42,
    muestras: [{ y, t: performance.now() }],
  };
  panel.classList.add("arrastrando");
}

// Pasado un tope, la hoja sigue al dedo cada vez menos y nunca más de
// ESTIRON_MAXIMO px: un tope seco se siente como una pared invisible.
const ESTIRON_MAXIMO = 40;

function estiron(exceso) {
  return ESTIRON_MAXIMO * (1 - Math.exp(-exceso / 120));
}

function moverArrastreHoja(y) {
  const recorrido = y - arrastreHoja.yInicial;
  const crudo = arrastreHoja.desplazamientoInicial + recorrido;
  const tope = desplazamientoDe("minima");

  let desplazamiento = crudo;
  if (crudo < 0) desplazamiento = -estiron(-crudo);
  else if (crudo > tope) desplazamiento = tope + estiron(crudo - tope);

  // Solo las muestras de los últimos 100ms: la velocidad al soltar es la del
  // final del gesto, no la media de todo el arrastre.
  const ahora = performance.now();
  arrastreHoja.muestras.push({ y, t: ahora });
  arrastreHoja.muestras = arrastreHoja.muestras.filter((m) => ahora - m.t <= 100);

  colocarHoja(desplazamiento);
}

// px/ms al soltar. 0 si no hay tiempo entre muestras (no se puede saber).
function velocidadAlSoltar(y) {
  const primera = arrastreHoja.muestras[0];
  const tiempo = performance.now() - primera.t;
  return tiempo > 0 ? (y - primera.y) / tiempo : 0;
}

// Por encima de esto (px/ms) un golpe cuenta como un paso aunque recorra poco:
// en una hoja de iOS basta un toque rápido, no hace falta arrastrar 60px.
const VELOCIDAD_DE_GOLPE = 0.11;

// Devuelve el recorrido, para que la banda sepa si fue toque o arrastre.
function soltarArrastreHoja(y) {
  const recorrido = y - arrastreHoja.yInicial;

  // Se queda en la posición más cercana a donde se soltó, así que un
  // arrastre largo puede saltarse la del medio. Pero un empujón corto cuenta
  // como un paso en su sentido aunque no haya llegado a la mitad, que es como
  // se comporta cualquier hoja de este tipo. El umbral de 60px evita que un
  // toque con temblor cuente como arrastre.
  const soltada = arrastreHoja.desplazamientoInicial + recorrido;
  let destino = POSICIONES_HOJA.reduce((mejor, p) =>
    Math.abs(desplazamientoDe(p) - soltada) < Math.abs(desplazamientoDe(mejor) - soltada) ? p : mejor
  );
  const velocidad = velocidadAlSoltar(y);
  // Un golpe rápido en el mismo sentido que el recorrido (más de 8px, que es
  // el temblor de un toque) da el paso igual que un arrastre de 60px.
  const golpe = Math.abs(velocidad) > VELOCIDAD_DE_GOLPE && Math.abs(recorrido) > 8 &&
    Math.sign(velocidad) === Math.sign(recorrido);
  if ((Math.abs(recorrido) > 60 || golpe) && destino === arrastreHoja.posicionInicial) {
    destino = posicionVecina(destino, recorrido < 0 ? 1 : -1);
  } else if (Math.abs(recorrido) <= 60 && !golpe) {
    destino = arrastreHoja.posicionInicial;
  }
  // Primero se quita .arrastrando y luego se coloca: al revés, la hoja iba a
  // su sitio con la transición todavía apagada si algo leía estilos entre medias.
  terminarArrastreHoja();
  fijarEstadoHoja(destino);
  return recorrido;
}

cabeceraPanel.addEventListener("pointerdown", (evento) => {
  // En táctil un arrastre a veces NO trae click: sin esto, el aviso se
  // quedaba puesto y se tragaba el siguiente toque.
  ultimoGestoFueArrastre = false;
  // Un segundo dedo sobre la banda reiniciaba yInicial y la hoja pegaba un salto.
  if (arrastreHoja) {
    return;
  }
  if (!consultaMovil.matches || esDelBotonDeAjustes(evento) || hojaAPantallaCompleta()) {
    return; // en escritorio la cabecera no es un tirador
  }

  empezarArrastreHoja(evento.clientY);
  cabeceraPanel.setPointerCapture(evento.pointerId);
});

cabeceraPanel.addEventListener("pointermove", (evento) => {
  if (arrastreHoja) {
    moverArrastreHoja(evento.clientY);
  }
});

cabeceraPanel.addEventListener("pointerup", (evento) => {
  if (!arrastreHoja) {
    return;
  }

  const recorrido = soltarArrastreHoja(evento.clientY);

  // 8px: por debajo es el temblor de un toque, que sí debe alternar.
  ultimoGestoFueArrastre = Math.abs(recorrido) > 8;
  cabeceraPanel.releasePointerCapture(evento.pointerId);
});

// Arrastrar desde la LISTA, no solo desde la banda (iPhone, 2026-12-07: la
// autora deslizaba sobre las fichas y la hoja no se movía). Es la regla de
// las hojas de iOS: hacia arriba, la hoja sube hasta desplegarse antes de
// que la lista haga scroll; hacia abajo, la lista hace scroll hasta arriba
// del todo y a partir de ahí baja la hoja.
//
// Eventos táctiles y no de puntero a propósito: el contenido necesita
// touch-action normal para poder hacer scroll, y con él Safari manda
// pointercancel en cuanto decide que el gesto es scroll. touchmove, en
// cambio, se puede cancelar con preventDefault (de ahí passive: false), y
// eso es lo que le quita el gesto al scroll cuando lo coge la hoja.
let toqueLista = null;

// Hacia abajo, la hoja solo coge el gesto si no queda scroll que deshacer.
// Se mira toda la cadena y no solo el panel: Información y Rutas en Metro
// hacen scroll en su propia vista.
function todoArribaDelTodo(elemento) {
  for (let nodo = elemento; nodo && nodo !== document.body; nodo = nodo.parentElement) {
    if (nodo.scrollTop > 0) {
      return false;
    }
  }
  return true;
}

panel.addEventListener("touchstart", (evento) => {
  toqueLista = null;
  if (!consultaMovil.matches || evento.touches.length !== 1 || cabeceraPanel.contains(evento.target) || hojaAPantallaCompleta()) {
    return; // la banda va por sus eventos de puntero
  }
  const dedo = evento.touches[0];
  toqueLista = { x: dedo.clientX, y: dedo.clientY, decidido: false };
}, { passive: true });

panel.addEventListener("touchmove", (evento) => {
  if (!toqueLista) {
    return;
  }
  const dedo = evento.touches[0];

  if (!toqueLista.decidido) {
    const dx = dedo.clientX - toqueLista.x;
    const dy = dedo.clientY - toqueLista.y;
    // 6px antes de decidir, para no confundir un toque con un arrastre.
    if (Math.abs(dy) < 6 && Math.abs(dx) < 6) {
      return;
    }
    const laCogeLaHoja =
      Math.abs(dy) > Math.abs(dx) && // las filas de chips se deslizan en horizontal
      (dy < 0 ? posicionHoja !== "desplegada" : todoArribaDelTodo(evento.target));
    if (!laCogeLaHoja) {
      toqueLista = null; // el gesto es del scroll hasta que se suelte
      return;
    }
    toqueLista.decidido = true;
    empezarArrastreHoja(toqueLista.y); // desde donde se apoyó el dedo, no desde el umbral
  }

  evento.preventDefault();
  moverArrastreHoja(dedo.clientY);
}, { passive: false });

function soltarToqueLista(evento) {
  if (toqueLista?.decidido && arrastreHoja) {
    soltarArrastreHoja(evento.changedTouches[0].clientY);
  }
  toqueLista = null;
}

panel.addEventListener("touchend", soltarToqueLista);
panel.addEventListener("touchcancel", () => {
  if (toqueLista?.decidido && arrastreHoja) {
    const posicion = arrastreHoja.posicionInicial;
    terminarArrastreHoja();
    fijarEstadoHoja(posicion);
  }
  toqueLista = null;
});

// Si el sistema se queda el gesto (una llamada, el centro de control), llega
// pointercancel y no pointerup. Sin esto la hoja se quedaba a medio camino,
// sin transición, y arrastreHoja seguía puesto: el click de abajo dejaba de
// responder hasta el siguiente toque.
cabeceraPanel.addEventListener("pointercancel", () => {
  if (arrastreHoja) {
    const posicion = arrastreHoja.posicionInicial;
    terminarArrastreHoja();
    fijarEstadoHoja(posicion);
  }
});

// Un toque limpio en la cabecera, sin arrastre: desde la recogida despliega,
// y desde las otras dos vuelve a la recogida, que es la de uso normal.
cabeceraPanel.addEventListener("click", (evento) => {
  if (ultimoGestoFueArrastre) {
    ultimoGestoFueArrastre = false;
    return;
  }
  if (consultaMovil.matches && !arrastreHoja && !esDelBotonDeAjustes(evento) && !hojaAPantallaCompleta()) {
    fijarEstadoHoja(posicionHoja === "recogida" ? "desplegada" : "recogida");
  }
});

// Al cruzar el punto de ruptura cambian tanto el tamaño del mapa como su
// posicionamiento, y Leaflet mide su contenedor una sola vez: sin esto
// quedan franjas grises sin tiles, igual que al arrastrar el divisor.
consultaMovil.addEventListener("change", (evento) => {
  if (evento.matches) {
    fijarEstadoHoja("recogida");
  } else {
    controlesMapa.style.removeProperty("--bajada-controles");
    // En escritorio el panel no se desplaza, así que se quita el transform en
    // línea: si no, al volver a móvil quedaría fijado un desplazamiento
    // medido con la ventana de otro tamaño.
    panel.style.removeProperty("transform");
    reducirBandaAlLlegar(false);
  }

  mapa.invalidateSize();
});

// --- EL BUSCADOR FLOTANTE (móvil) ---
//
// En móvil el buscador sale de la hoja y flota arriba, sobre el mapa, como en
// la maqueta del kit. Dentro de la hoja recogida se comía 56px de los ~390
// que asoman; fuera, la hoja enseña una ficha más y el campo queda siempre a
// mano. Se MUEVE el mismo nodo (no se clona) para que sus escuchadores, su
// etiqueta y su valor sigan siendo uno solo.
//
// Solo con la vista de búsqueda abierta: en llegadas o en un recorrido, un
// campo flotando encima diría que se puede buscar desde ahí, y escribir
// tendría que cambiar de vista por debajo sin que se vea.
//
// La llama mostrarVista, así que también corre al arrancar (el primer
// mostrarVista("busqueda") está después de consultaMovil).
const filaBuscador = document.querySelector(".fila-buscador");
const buscadorFlotante = document.getElementById("buscador-flotante");

function colocarBuscador(vista = vistaVisibleAhora()) {
  const enMovil = consultaMovil.matches;

  if (enMovil) {
    if (filaBuscador.parentElement !== buscadorFlotante) {
      buscadorFlotante.appendChild(filaBuscador);
    }
  } else if (filaBuscador.parentElement !== vistaBusqueda) {
    vistaBusqueda.prepend(filaBuscador);
  }

  buscadorFlotante.hidden = !(enMovil && vista === "busqueda");

  // En la búsqueda del móvil, los botones del mapa van DENTRO del buscador:
  // pegados encima de la hoja recogida, la desplegada los tapaba (reportado
  // el 2026-12-08), y el buscador flotante no los tapa nunca. En las otras
  // vistas no hay buscador y vuelven a flotar sobre el mapa. getElementById y
  // no la constante: esto corre al arrancar, antes de que exista.
  const boton = document.getElementById("controles-mapa");
  if (enMovil && vista === "busqueda") {
    if (boton.parentElement !== buscadorFlotante) buscadorFlotante.appendChild(boton);
  } else if (boton.parentElement === buscadorFlotante) {
    buscadorFlotante.after(boton);
  }
}

// Al escribir en el buscador flotante, la hoja sube para enseñar los
// resultados: recogida, quedarían tapados por el teclado.
inputBuscar.addEventListener("focus", () => {
  if (consultaMovil.matches) {
    fijarEstadoHoja("desplegada");
  }
});

consultaMovil.addEventListener("change", () => colocarBuscador());

// Al girar el teléfono cambia innerHeight y con él los dos topes.
window.addEventListener("resize", () => {
  if (consultaMovil.matches) {
    fijarEstadoHoja(posicionHoja);
  }
});
