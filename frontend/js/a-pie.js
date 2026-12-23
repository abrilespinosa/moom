// --- A PIE HASTA LAS ESTACIONES DE ALREDEDOR ---
//
// Desde tu ubicación o hasta un lugar no hay una estación obvia: se mandan a
// /ruta las de alrededor, cada una con su paseo por las calles, y RAPTOR
// escoge. 1,5 km en línea recta son ~25 minutos andando con el rodeo; más
// lejos ya no se va a pie. Si no hay ninguna tan cerca (las afueras), las
// tres más próximas, para que salga algo y se vea cuánto hay que andar.
const RADIO_ESTACIONES_CERCA = 1500;
const MAXIMO_ESTACIONES_CERCA = 8;
const PARADAS_BUS_CERCA = 4;
// El tope que acepta /ruta (_estaciones_con_paseo): un paseo más largo
// tumba la petición entera.
const PASEO_MAXIMO = 3 * 3600;

// --- ACCESOS DE METRO ---
//
// El paseo va hasta la boca de Metro abierta más cercana, no al centro de la
// estación: en las grandes, las bocas están a 100 o 200 m unas de otras, y
// algunas cierran antes que Metro (Moncloa, Princesa pares, a las 21:40).
// frontend/datos/accesos_metro.json, de scripts/precalcular_accesos.py:
// {estación: [[lat, lon, nombre, abre, cierra]]}, con abre y cierra en
// segundos desde la medianoche de Madrid, o null si abre lo que abre Metro.
// Solo Metro: Metro Ligero y Cercanías no traen accesos en sus datos.
let accesosCargados = null;

function cargarAccesos() {
  accesosCargados ??= fetch("datos/accesos_metro.json")
    .then((respuesta) => (respuesta.ok ? respuesta.json() : Promise.reject(respuesta.status)))
    .catch((error) => {
      // Sin accesos se anda al centro de la estación, como antes.
      console.error("No se pudieron cargar los accesos de Metro:", error);
      accesosCargados = null;
      return {};
    });
  return accesosCargados;
}

// Abierto a `segundos` desde la medianoche de Madrid. Un cierre pasada la
// medianoche se escribe como más de 24 h (0:30 -> 88200), así que la 0:10 se
// mira también como 24:10.
function accesoAbierto([, , , abre, cierra], segundos) {
  if (abre === null) return true;
  return [segundos, segundos + 24 * 3600].some((s) => abre <= s && s < cierra);
}

// La boca abierta más cercana a `punto` en línea recta, o la estación misma
// si no hay datos de sus accesos o están todos cerrados (entonces la estación
// está cerrada, y eso ya lo sabe el planificador).
// ponytail: el GTFS no trae todas las bocas (Méndez Álvaro, una de tres); si
// falta la buena, el paseo sale algo más largo de lo que es.
function entradaMasCercana(punto, parada, accesos, segundos) {
  const abiertos = (accesos[parada.id] ?? []).filter((acceso) => accesoAbierto(acceso, segundos));
  if (abiertos.length === 0) return parada;
  const [lat, lon, nombre] = abiertos
    .map((acceso) => [acceso, distanciaEnMetros(punto, { lat: acceso[0], lon: acceso[1] })])
    .sort((a, b) => a[1] - b[1])[0][0];
  return { lat, lon, nombre };
}

// ponytail: un caminoAndando por estación rehace el grafo de las celdas cada
// vez (8 veces las mismas); si se nota, un Dijkstra desde el punto a todas.
async function estacionesConPaseo(extremo) {
  if (extremo.tipo === "estacion") {
    return [{ parada: extremo.parada, segundos: 0, paseo: null }];
  }
  const punto = extremo.tipo === "aqui" ? ubicacionUsuario : extremo;
  // Con el filtro de accesibles, las ocho más cercanas de las que valen: si
  // no, podían ser las ocho inaccesibles y no salía ruta.
  const cercanas = estacionesPlanificables()
    .filter((parada) => !soloAccesibles || esAccesible(parada))
    .map((parada) => [parada, distanciaEnMetros(punto, parada)])
    .sort((a, b) => a[1] - b[1]);
  let elegidas = cercanas.filter(([, metros]) => metros <= RADIO_ESTACIONES_CERCA).slice(0, MAXIMO_ESTACIONES_CERCA);
  // Y las paradas de autobús más cercanas, siempre (decisión de Abril,
  // 2026-12-09, opción B): a un pueblo sin tren no se llegaba andando a su
  // parada. Cuatro bastan: desde cada una RAPTOR alcanza las de alrededor
  // por los pasillos de 300 m. Son mucho más densas que las estaciones, así
  // que el servidor sabe mejor dónde estás; privacidad.html lo dice.
  const paradasBus = TODAS_LAS_PARADAS.filter((parada) => parada.fuente === "EMT" || parada.fuente === "CRTM")
    .map((parada) => [parada, distanciaEnMetros(punto, parada)])
    .sort((a, b) => a[1] - b[1])
    .slice(0, PARADAS_BUS_CERCA)
    .filter(([, metros]) => metros <= RADIO_ESTACIONES_CERCA);
  // Sin nada a mano (las afueras), las tres estaciones más próximas, para
  // que salga algo y se vea cuánto hay que andar. Solo si tampoco hay
  // autobús: en Majadahonda eran paseos de 3 h que el backend rechaza
  // (máximo 3 h), y con ellos se perdía la petición entera, autobuses
  // incluidos (reportado el 2026-12-09).
  if (elegidas.length === 0 && paradasBus.length === 0) elegidas = cercanas.slice(0, 3);
  elegidas = [...elegidas, ...paradasBus];
  const accesos = await cargarAccesos();
  const ahora = segundosDeSalida();
  return Promise.all(
    elegidas.map(async ([parada, metros]) => {
      // Abierto cuando llegas andando, no ahora. Hacia el destino se mira
      // también con la hora de ahora: la de llegada no se sabe hasta tener la
      // ruta (ponytail: un acceso que cierra mientras viajas no se ve).
      const llegas = ahora + (metros * RODEO_CALLEJERO / VELOCIDAD_ANDANDO) * 3600;
      // Qué boca tiene el ascensor no viene en los datos, así que con el
      // filtro se va al centro de la estación en vez de elegir una al azar.
      const entrada = soloAccesibles ? parada : entradaMasCercana(punto, parada, accesos, llegas);
      const paseo = await caminoAndando(punto, entrada);
      // Al minuto y hacia arriba: varios paseos exactos juntos dirían dónde
      // estás con unos metros de error, y la posición no sale del móvil
      // (privacidad.html). Hacia arriba porque es mejor llegar con margen.
      const segundos = Math.ceil((paseo.metros / VELOCIDAD_ANDANDO) * 60) * 60;
      return { parada, segundos, paseo };
    })
  ).then((paseos) => paseos.filter(({ segundos }) => segundos <= PASEO_MAXIMO));
}

// --- A PIE, POR LAS CALLES ---
//
// El camino andando se calcula EN EL NAVEGADOR, sobre las calles peatonales
// de OpenStreetMap troceadas en celdas de 0,01° (unos 1,1 × 0,85 km), que
// genera scripts/precalcular_peatonal.py en frontend/datos/peatonal/.
//
// Por eso y no con un servicio de rutas: la página de privacidad promete que
// la posición exacta nunca sale del dispositivo. Lo único que sale es qué
// celdas se piden, que es la misma precisión de ~1 km que ya manda
// /paradas/cerca. Solo hay celdas a menos de 1,6 km de alguna estación.
const celdasPeatonales = new Map(); // "4042_-370" -> Promise<{v: [...]}>

// Pasado este número de celdas (unos 3 × 4 km) no se busca camino: quien
// está tan lejos no va a ir andando, y el cálculo se haría notar.
const MAXIMO_CELDAS_PASEO = 30;

function cargarCeldaPeatonal(clave) {
  if (!celdasPeatonales.has(clave)) {
    celdasPeatonales.set(
      clave,
      fetch(`datos/peatonal/${clave}.json`)
        .then((respuesta) => (respuesta.ok ? respuesta.json() : { v: [] }))
        .catch(() => ({ v: [] }))
    );
  }
  return celdasPeatonales.get(clave);
}

// Las coordenadas van en enteros de 1e-5 grados y, dentro de cada vía, como
// diferencias con el punto anterior: así cada celda pesa una fracción.
function decodificarVia(via) {
  const puntos = [];
  let lat = 0;
  let lon = 0;
  for (let i = 0; i < via.length; i += 2) {
    lat += via[i];
    lon += via[i + 1];
    puntos.push([lat, lon]);
  }
  return puntos;
}

// Metros entre dos puntos en enteros de 1e-5 grados. Aproximación plana: en
// tramos de calle el error es de milímetros.
function metrosEntre(a, b) {
  const dy = (a[0] - b[0]) * 1.1132;
  const dx = (a[1] - b[1]) * 1.1132 * Math.cos((a[0] / 1e5) * (Math.PI / 180));
  return Math.hypot(dx, dy);
}

// Dijkstra con un montículo binario. Devuelve los índices del camino o null.
function caminoMasCorto(vecinos, inicio, fin) {
  const distancia = new Float64Array(vecinos.length).fill(Infinity);
  const previo = new Int32Array(vecinos.length).fill(-1);
  const monticulo = [[0, inicio]];
  distancia[inicio] = 0;

  const subir = (i) => {
    while (i > 0) {
      const padre = (i - 1) >> 1;
      if (monticulo[padre][0] <= monticulo[i][0]) break;
      [monticulo[padre], monticulo[i]] = [monticulo[i], monticulo[padre]];
      i = padre;
    }
  };
  const bajar = (i) => {
    for (;;) {
      const izq = 2 * i + 1;
      const der = izq + 1;
      let menor = i;
      if (izq < monticulo.length && monticulo[izq][0] < monticulo[menor][0]) menor = izq;
      if (der < monticulo.length && monticulo[der][0] < monticulo[menor][0]) menor = der;
      if (menor === i) break;
      [monticulo[menor], monticulo[i]] = [monticulo[i], monticulo[menor]];
      i = menor;
    }
  };

  while (monticulo.length > 0) {
    const [d, nodo] = monticulo[0];
    const ultimo = monticulo.pop();
    if (monticulo.length > 0) {
      monticulo[0] = ultimo;
      bajar(0);
    }
    if (d > distancia[nodo]) continue;
    if (nodo === fin) break;
    for (const [vecino, metros] of vecinos[nodo]) {
      const nueva = d + metros;
      if (nueva < distancia[vecino]) {
        distancia[vecino] = nueva;
        previo[vecino] = nodo;
        monticulo.push([nueva, vecino]);
        subir(monticulo.length - 1);
      }
    }
  }

  if (distancia[fin] === Infinity) {
    return null;
  }
  const camino = [];
  for (let nodo = fin; nodo !== -1; nodo = previo[nodo]) camino.push(nodo);
  return camino.reverse();
}

// El paseo de `desde` a `hasta` ({lat, lon}): { metros, puntos, aproximado }.
// Si no hay celdas o no se encuentra camino, la estimación de siempre (línea
// recta con el rodeo de RODEO_CALLEJERO), marcada como aproximada.
async function caminoAndando(desde, hasta) {
  const aproximado = {
    metros: distanciaEnMetros(desde, hasta) * RODEO_CALLEJERO,
    puntos: [[desde.lat, desde.lon], [hasta.lat, hasta.lon]],
    aproximado: true,
  };

  const celda = (grados) => Math.floor(grados * 100);
  const filas = [Math.min(celda(desde.lat), celda(hasta.lat)) - 1, Math.max(celda(desde.lat), celda(hasta.lat)) + 1];
  const columnas = [Math.min(celda(desde.lon), celda(hasta.lon)) - 1, Math.max(celda(desde.lon), celda(hasta.lon)) + 1];
  const claves = [];
  for (let f = filas[0]; f <= filas[1]; f++) {
    for (let c = columnas[0]; c <= columnas[1]; c++) claves.push(`${f}_${c}`);
  }
  if (claves.length > MAXIMO_CELDAS_PASEO) {
    return aproximado;
  }

  const celdas = await Promise.all(claves.map(cargarCeldaPeatonal));

  // Los cruces se reconocen porque dos vías comparten el mismo punto exacto,
  // también entre celdas distintas: el script parte las vías por los bordes
  // conservando el punto del corte en las dos.
  const indice = new Map();
  const nodos = [];
  const vecinos = [];
  const nodo = (punto) => {
    const clave = `${punto[0]},${punto[1]}`;
    let i = indice.get(clave);
    if (i === undefined) {
      i = nodos.length;
      indice.set(clave, i);
      nodos.push(punto);
      vecinos.push([]);
    }
    return i;
  };
  celdas.forEach(({ v }) =>
    v.forEach((via) => {
      const puntos = decodificarVia(via);
      for (let i = 1; i < puntos.length; i++) {
        const a = nodo(puntos[i - 1]);
        const b = nodo(puntos[i]);
        const metros = metrosEntre(puntos[i - 1], puntos[i]);
        vecinos[a].push([b, metros]);
        vecinos[b].push([a, metros]);
      }
    })
  );
  if (nodos.length === 0) {
    return aproximado;
  }

  const enEnteros = (p) => [Math.round(p.lat * 1e5), Math.round(p.lon * 1e5)];
  const masCercano = (punto) => {
    let mejor = 0;
    let menor = Infinity;
    nodos.forEach((n, i) => {
      const m = metrosEntre(n, punto);
      if (m < menor) {
        menor = m;
        mejor = i;
      }
    });
    return [mejor, menor];
  };

  const origen = enEnteros(desde);
  const destino = enEnteros(hasta);
  const [inicio, hastaInicio] = masCercano(origen);
  const [fin, desdeFin] = masCercano(destino);
  const camino = caminoMasCorto(vecinos, inicio, fin);
  if (!camino) {
    return aproximado;
  }

  let metros = hastaInicio + desdeFin;
  for (let i = 1; i < camino.length; i++) metros += metrosEntre(nodos[camino[i - 1]], nodos[camino[i]]);

  const puntos = [origen, ...camino.map((i) => nodos[i]), destino].map(([la, lo]) => [la / 1e5, lo / 1e5]);
  return { metros, puntos, aproximado: false };
}
