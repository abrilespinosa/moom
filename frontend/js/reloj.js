// --- EL RELOJ ---
//
// Un único temporizador mueve los tres refrescos, en vez de tres setInterval
// independientes. Cada fuente conserva su ritmo —EMT cada 10s, Metro cada
// 20s, acompasados al ritmo real al que cambia cada API— pero quien decide
// cuándo toca es este reloj y no el navegador.
//
// El motivo no es la elegancia. Es que un setInterval suelto no se puede
// parar: seguía pidiendo llegadas cada 10 segundos con el teléfono en el
// bolsillo y la pantalla apagada. Para quien está en la calle eso es batería
// en el peor momento, y para el proyecto es cuota diaria de EMT gastada en
// respuestas que nadie llega a ver.
const PASO_DEL_RELOJ = 10000;

let ciclos = 0;
let relojDeRefrescos = null;

function unCicloDeRefresco() {
  ciclos += 1;

  // Que el «hace N s» avance aunque la respuesta tarde o falle.
  pintarFrescura();

  // Los tiempos de los favoritos, si están a la vista. Cada uno respeta sus
  // 30 s, así que la mayoría de pasos no piden nada.
  if (!document.hidden) {
    document.querySelectorAll(".tiempo-favorito").forEach(rellenarTiempoFavorito);
  }

  // El de bus va a cada paso; los de Metro, uno de cada dos.
  actualizarAutobuses();

  if (ciclos % (INTERVALO_REFRESCO_METRO / PASO_DEL_RELOJ) === 0) {
    actualizarTiemposMetro();
    actualizarTrenesMetro();
    // Al ritmo de Metro: el backend guarda el directo de Renfe 15 s y el
    // feed ya llega con ~10 s de antigüedad.
    actualizarCercanias();
  }
}

function arrancarReloj() {
  if (relojDeRefrescos === null) {
    relojDeRefrescos = setInterval(unCicloDeRefresco, PASO_DEL_RELOJ);
  }
}

function pararReloj() {
  clearInterval(relojDeRefrescos);
  relojDeRefrescos = null;
}

// Con la pestaña oculta o el teléfono bloqueado no hay nada que refrescar:
// nadie lo está mirando. Al volver se refresca INMEDIATAMENTE y sin esperar
// al siguiente paso, porque lo que había en pantalla es justo de antes de
// guardarse el móvil y es lo primero que la persona va a leer.
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    pararReloj();
  } else {
    unCicloDeRefresco();
    arrancarReloj();
  }
});

// --- CONCHA SIN CONEXIÓN ---
//
// Registra el service worker que guarda la interfaz para que abra al instante
// y funcione sin cobertura. Los detalles y, sobre todo, los motivos de su
// estrategia están en sw.js.
//
// Va al final y sin bloquear nada: si falla, la aplicación funciona igual que
// antes. Y se registra después de "load" para no competir por ancho de banda
// con las paradas y los tiempos, que es lo que la persona está esperando.
if ("serviceWorker" in navigator) {
  // El idioma activo se guarda aparte de la concha (ver sw.js). También al
  // cambiar de service worker: el nuevo empieza con su caché.
  const guardarIdioma = () =>
    navigator.serviceWorker.ready.then(({ active }) =>
      active.postMessage({ guardarIdioma: archivosDeIdioma().map((ruta) => `/${ruta}`) })
    );
  navigator.serviceWorker.addEventListener("controllerchange", guardarIdioma);

  window.addEventListener("load", () => {
    guardarIdioma();
    navigator.serviceWorker.register("sw.js").catch((error) => {
      // Falla en contextos no seguros (http:// que no sea localhost) y en
      // navegación privada de algunos navegadores. No es motivo de aviso.
      console.error("No se pudo registrar el service worker:", error);
    });
  });
}
