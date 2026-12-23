// Claro u oscuro. Automático (lo que diga el sistema) salvo que se elija otra
// cosa en Ajustes; decisión de Abril, 2026-12-23.
//
// Va en el <head> y sin defer a propósito: tiene que decidir antes de que se
// pinte nada, o de noche la página daría un fogonazo blanco al abrirse.
// Lo comparten la aplicación y las páginas de privacidad. Los colores, en
// tema.css.
const CLAVE_TEMA = "moom:tema";
const SISTEMA_EN_OSCURO = matchMedia("(prefers-color-scheme: dark)");

// "claro", "oscuro" o "auto".
function temaElegido() {
  try {
    const guardado = localStorage.getItem(CLAVE_TEMA);
    return guardado === "claro" || guardado === "oscuro" ? guardado : "auto";
  } catch (error) {
    return "auto";
  }
}

function enOscuro() {
  return document.documentElement.dataset.tema === "oscuro";
}

function aplicarTema(elegido = temaElegido()) {
  const oscuro = elegido === "oscuro" || (elegido === "auto" && SISTEMA_EN_OSCURO.matches);
  document.documentElement.dataset.tema = oscuro ? "oscuro" : "claro";
  // El mapa no son colores de CSS sino imágenes: app.js las cambia con esto.
  document.dispatchEvent(new Event("cambiodetema"));
}

function elegirTema(elegido) {
  try {
    if (elegido === "auto") localStorage.removeItem(CLAVE_TEMA);
    else localStorage.setItem(CLAVE_TEMA, elegido);
  } catch (error) {
    console.error("No se pudo guardar el tema:", error);
  }
  aplicarTema(elegido);
}

SISTEMA_EN_OSCURO.addEventListener("change", () => aplicarTema());
aplicarTema();
