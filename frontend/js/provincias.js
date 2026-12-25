// --- LAS PROVINCIAS QUE AÚN NO ESTÁN ---
//
// De lejos, lo que Moom cubre se ve con su mapa y el resto de España en gris.
// Para abrir una provincia basta con añadirla aquí, con el nombre que tiene en
// datos/provincias.json (sus paradas y líneas son cosa del backend).
const PROVINCIAS_ABIERTAS = ["Madrid"];

// De cerca el gris se quita: 265 paradas de interurbanos y Cercanías están
// fuera de la Comunidad (Guadalajara, Toledo, Cuenca, Ávila, Segovia) y sin
// calles debajo no se encuentran.
//
// ZOOM_PROVINCIAS está en app.js, porque las teselas también cambian ahí: de
// lejos van sin letras. El gris cortaba por la mitad los nombres del borde
// («adrid», «Torrela»), así que los que se ven los escribimos nosotros, encima
// del gris.
//
// Con España entera en pantalla la Comunidad mide unos 60 px: ahí el mapa no
// se distingue y va en naranja liso.
const ZOOM_PROVINCIA_LISA = 7;

// Los nombres que se leen, y desde qué zoom hay sitio para cada uno. El de la
// provincia abierta, de lejos, va aparte: en una etiqueta sobre su punta norte.
const NOMBRES_DEL_MAPA = [
  { nombre: "Madrid", lat: 40.417, lon: -3.704, zoom: 8, capital: true },
  { nombre: "Aranjuez", lat: 40.033, lon: -3.603, zoom: 8 },
  { nombre: "Buitrago del Lozoya", lat: 40.995, lon: -3.637, zoom: 8 },
  { nombre: "Collado Villalba", lat: 40.634, lon: -4.005, zoom: 8 },
  { nombre: "Alcalá de Henares", lat: 40.482, lon: -3.364, zoom: 9 },
  { nombre: "Móstoles", lat: 40.323, lon: -3.865, zoom: 9 },
  { nombre: "Tres Cantos", lat: 40.601, lon: -3.708, zoom: 9 },
  { nombre: "Arganda del Rey", lat: 40.301, lon: -3.438, zoom: 9 },
  { nombre: "San Martín de Valdeiglesias", lat: 40.364, lon: -4.399, zoom: 9 },
];

let capaProvincias = null;
let provinciasPedidas = null;
const nombresDelMapa = [];

function crearNombreDelMapa(texto, lat, lon, clase) {
  const elemento = document.createElement("span");
  elemento.textContent = texto;
  return L.marker([lat, lon], {
    icon: L.divIcon({ className: `nombre-mapa ${clase}`, html: elemento, iconSize: [0, 0] }),
    pane: "nombres-provincias",
    interactive: false,
    keyboard: false,
  });
}

function crearCapaProvincias(provincias) {
  // Entre las teselas (200) y las líneas y rutas (400).
  mapa.createPane("provincias").style.zIndex = 250;
  mapa.createPane("nombres-provincias").style.zIndex = 260;

  // padding: Leaflet solo dibuja lo que cabe en pantalla más este margen; con
  // el de fábrica, al arrastrar asomaba el mapa sin tapar.
  const opciones = {
    pane: "provincias",
    renderer: L.svg({ pane: "provincias", padding: 1 }),
    interactive: false,
    // Con el nombre entero ocupaba dos líneas en el móvil y tapaba el «+».
    // Entero está en Ajustes.
    attribution: "&copy; IGN",
  };
  const abiertas = PROVINCIAS_ABIERTAS.filter((nombre) => provincias[nombre]);
  const huecos = abiertas.flatMap((nombre) => provincias[nombre].map(([contorno]) => contorno));
  const mundo = [[-85, -400], [85, -400], [85, 400], [-85, 400]];

  const capas = [L.polygon([mundo, ...huecos], { ...opciones, className: "provincia-fuera" })];
  Object.entries(provincias).forEach(([nombre, poligonos]) => {
    if (abiertas.includes(nombre)) return;
    capas.push(L.polygon(poligonos, { ...opciones, className: "provincia-cerrada", weight: 1 }));
  });
  // Las abiertas, las últimas: su borde va por encima del de las vecinas.
  abiertas.forEach((nombre) => {
    const abierta = L.polygon(provincias[nombre], { ...opciones, className: "provincia-abierta", weight: 2.5 });
    const norte = provincias[nombre].flat(2).reduce((a, b) => (b[0] > a[0] ? b : a));
    capas.push(abierta);
    nombresDelMapa.push({ desde: 0, hasta: ZOOM_PROVINCIA_LISA, marcador: crearNombreDelMapa(nombre, ...norte, "etiqueta") });
  });
  NOMBRES_DEL_MAPA.forEach(({ nombre, lat, lon, zoom, capital }) => {
    nombresDelMapa.push({
      desde: zoom,
      hasta: ZOOM_PROVINCIAS,
      marcador: crearNombreDelMapa(nombre, lat, lon, capital ? "capital" : ""),
    });
  });
  return L.layerGroup(capas);
}

async function actualizarProvincias() {
  // Un par de zooms antes, para que al llegar ya esté y no se vea el mapa
  // entero un instante. Si falla se queda sin gris y se vuelve a pedir al
  // siguiente cambio de zoom. Con el gris ya creado se sigue siempre: elegir
  // una parada salta de España entera a la calle, y hay que quitarlo.
  if (!capaProvincias && mapa.getZoom() > ZOOM_PROVINCIAS + 2) return;
  provinciasPedidas ??= pedirJson("datos/provincias.json").catch(() => (provinciasPedidas = null));
  const provincias = await provinciasPedidas;
  if (!provincias) return;

  capaProvincias ??= crearCapaProvincias(provincias);
  // Se mira después de esperar: mientras llegaba pudo cambiar.
  const zoom = mapa.getZoom();
  if (zoom <= ZOOM_PROVINCIAS) capaProvincias.addTo(mapa);
  else mapa.removeLayer(capaProvincias);

  nombresDelMapa.forEach(({ desde, hasta, marcador }) => {
    if (desde <= zoom && zoom <= hasta) marcador.addTo(mapa);
    else mapa.removeLayer(marcador);
  });
  document.getElementById("mapa").classList.toggle("provincias-lisas", zoom <= ZOOM_PROVINCIA_LISA);
}

mapa.on("zoomend", actualizarProvincias);
