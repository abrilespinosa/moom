// Botón Volver de las páginas de privacidad (las 17 traducciones).
// En archivo aparte y no en un <script> en línea: la CSP de vercel.json
// no admite código en línea.
//
// Si se llegó desde la aplicación, volver ATRÁS en vez de abrirla de
// nuevo: así se recupera la vista en la que se estaba (una parada, una
// línea) en lugar de caer siempre en el buscador. Sin historial propio
// (enlace compartido, pestaña nueva) el enlace normal lleva al inicio.
document.getElementById("volver").addEventListener("click", (evento) => {
  if (document.referrer.startsWith(location.origin) && history.length > 1) {
    evento.preventDefault();
    history.back();
  }
});
