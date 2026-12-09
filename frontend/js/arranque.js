// --- ARRANQUE ---
//
// Todo lo que pone la aplicación en marcha, en el orden de siempre y en el
// último archivo que se carga. No es estética: desde que app.js se partió en
// varios archivos, cada uno solo ve las funciones de los que se cargaron
// antes. Peor aún, entre un archivo y el siguiente el navegador puede atender
// otras tareas, así que una respuesta del backend pedida desde el primero
// podía llegar y llamar a funciones de un archivo que aún no existía. Pasaba
// en los tests de navegador (el backend de mentira contesta al instante) y
// habría pasado con una red lenta. Lanzando aquí todas las peticiones, cuando
// la primera responde ya está todo cargado.
//
// Regla para lo nuevo: los demás archivos solo DECLARAN (funciones, estado,
// referencias al DOM, escuchas de eventos); lo que se ejecuta al cargar va
// aquí.

dibujarParadas();
cargarColoresLineasMetro();
cargarLineas();
cargarFavoritos();
usarUbicacionSiYaEstabaConcedida();
arrancarReloj();
cargarIncidencias();

// El estado inicial se declara aquí, no se deja implícito en el CSS.
//
// Hasta ahora la vista de arranque la decidía style.css (las otras cuatro
// nacen con display:none) y mostrarVista() no llegaba a ejecutarse nunca,
// así que todo lo que esa función ajusta —el subtítulo, y antes los
// filtros— se quedaba como estuviera en el HTML. Es la misma raíz que el
// "Volver" que se quedaba muerto la primera vez: preguntarle al DOM por un
// estado que nadie había escrito todavía.
mostrarVista("busqueda");

// Y al abrir: si el enlace trae una parada, se abre en ella.
irADondeDigaLaRuta();
