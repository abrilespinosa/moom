# Moom

Mapa del transporte público de Madrid para consultar **cuánto falta para tu bus
o tu tren**. Reúne autobuses urbanos de la EMT, autobuses interurbanos del
CRTM, Metro de Madrid, Metro Ligero y Cercanías en un solo mapa, con las estaciones de
BiciMAD como capa aparte.

**[Abrir Moom](https://moom-abril-espinosa.vercel.app)** · Funciona en móvil y
escritorio, sin cuenta y con opción de instalarlo desde el navegador.

## Qué puedes hacer

- Buscar una parada o línea de cualquiera de las cinco redes y consultar sus
  próximas llegadas, agrupadas por línea y destino.
- Ver los autobuses de la EMT y los trenes de Metro y Cercanías en el mapa, y
  consultar recorridos y horarios por sentido.
- Ver los retrasos y las cancelaciones de Cercanías que publica Renfe.
- Ver en el mapa cuántas bicis y anclajes libres tiene cada estación de
  BiciMAD.
- Planificar un viaje en Metro por tiempo o por número de transbordos y
  recalcular la ruta si cierran líneas o estaciones.
- Encontrar paradas cercanas, guardar favoritas y compartir el enlace de una
  parada. La distancia y el tiempo a pie se muestran como estimaciones.
- Consultar avisos de la EMT, planos oficiales, tarifas y estaciones de Metro
  con ascensor o rampa.

## Qué datos verás

| Red | Próximas llegadas | Vehículos en el mapa | Horario programado |
| --- | --- | --- | --- |
| EMT Madrid | Estimaciones de la EMT | Sí | Franjas de frecuencia |
| Interurbanos del CRTM | Tiempos publicados por el CRTM | — | Horas de paso |
| Metro de Madrid | Tiempos publicados por el CRTM | Sí | Franjas de frecuencia |
| Metro Ligero | Tiempos publicados por el CRTM | A ratos, sin medir | — |
| Cercanías Madrid | Horario de Renfe con su retraso en vivo | Sí | Horas de paso |

El CRTM puede mezclar predicciones en vivo y horarios teóricos en sus tiempos
de espera. Moom omite las posiciones de los interurbanos porque las coordenadas
publicadas se quedan fijas. La cobertura de recorridos y calendarios depende
de los datos GTFS de cada red. El horario de Cercanías se regenera cada
madrugada desde GitHub Actions en la rama `datos`, porque Renfe cambia trenes con
pocos días de aviso.

En el planificador, los interurbanos van con las horas de paso del GTFS del
CRTM, que trae algunos viajes con errores: horas repetidas en todas las
paradas, paradas sueltas con la hora de otra vuelta, o varias vueltas del
mismo autobús en un solo viaje. Al precalcular se corrigen. Cuando una línea
no tiene ningún viaje con tiempos válidos, lo que tarda el autobús se estima
por distancia y la ruta lo marca como aproximado («≈»).

BiciMAD solo aparece como capa del mapa, con zoom cercano: bicis disponibles,
anclajes libres y antigüedad del dato. Sale junto a las paradas con el filtro
«Todos», o sola con su propio filtro.

La aplicación está diseñada para usarse con teclado, tiene foco visible y
respeta la preferencia de movimiento reducido. La información de ascensores y
rampas procede del listado oficial de Metro. [Accesibilidad de Metro de Madrid](https://www.metromadrid.es/es/accesibilidad)

## Desarrollo local

Usa Python 3.14, la versión declarada en `.python-version`. Para consultar
datos de la EMT, rellena `EMT_EMAIL` y `EMT_PASSWORD` con una cuenta de
[EMT Madrid MobilityLabs](https://mobilitylabs.emtmadrid.es). Las consultas
a Metro, interurbanos, Cercanías y BiciMAD no requieren credenciales.

```bash
git clone https://github.com/abrilespinosa/moom.git
cd moom
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload
```

En otra terminal, desde la raíz del repositorio:

```bash
python -m scripts.servir_frontend
```

Es `http.server` con una cola de conexiones más larga: con la de serie se
pierden algunos de los scripts que la página pide a la vez. Abre
[Moom en local](http://127.0.0.1:5500). La API se ejecuta en el puerto
8000 y expone su documentación en [Swagger UI](http://localhost:8000/docs).

## Arquitectura

- `frontend/` — HTML, CSS y JavaScript con Leaflet. El *service worker*
  permite volver a abrir la interfaz sin conexión. Las llegadas requieren red.
- `backend/` — FastAPI, clientes de EMT, CRTM, Renfe y BiciMAD, búsqueda GTFS
  y planificador de rutas.
- `backend/data/precalculado/` — Datos versionados para arrancar desde un
  clon, sin descargar los archivos GTFS pesados.
- `scripts/` — Generación de recorridos, horarios y otros datos derivados.
- `api/index.py` y `vercel.json` — En Vercel, el frontend es estático y la
  API se sirve bajo `/api` en el mismo dominio. Los cambios en `main`
  despliegan a producción y las ramas generan vistas previas.

## Datos precalculados

Al actualizar un volcado GTFS, regenera los datos derivados que use ese
volcado. Puedes consultar los generadores en [scripts/](scripts/). Para las
paradas, líneas y recorridos representativos, ejecuta desde la raíz:

```bash
python -m scripts.precalcular_datos
```

Para los horarios de los interurbanos que usa el planificador:

```bash
python -m scripts.precalcular_bus_crtm
```

Los archivos GTFS pesados se excluyen del despliegue mediante
`.vercelignore` y `excludeFiles` en `vercel.json`. Hay pruebas que detectan
si cambian los identificadores de las estaciones usados por los datos
de accesibilidad y nombres.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
pytest -m navegador
```

Las pruebas usan datos locales y servicios simulados. Las de navegador
requieren Chrome. Si está en una ruta no estándar, indícala con
`CHROME_PARA_TESTS`. GitHub Actions ejecuta ambas suites por separado.

## Privacidad

Los favoritos y las preferencias se guardan en el navegador. Si activas
«Cerca de ti», la ubicación exacta se usa en el dispositivo. Mientras se carga
el listado completo de paradas, el navegador puede enviar coordenadas
redondeadas a dos decimales para consultar paradas cercanas. CARTO sirve las
teselas del mapa. [Política de privacidad](frontend/privacidad.html)

## Fuentes y licencia

Los datos de autobuses urbanos proceden de **EMT Madrid MobilityLabs**.
Los de Metro, Metro Ligero e interurbanos proceden del **Consorcio Regional de Transportes
de Madrid (CRTM)**. Moom utiliza la API pública de los widgets del CRTM, que
carece de documentación pública. Los de Cercanías son datos abiertos de
**Renfe** (CC BY 4.0), y los de BiciMAD, el feed GBFS de la **EMT** (Creative
Commons no comercial).

El código se distribuye bajo la [licencia MIT](LICENSE). Los archivos GTFS
y las respuestas de las APIs se rigen por las condiciones de sus
proveedores.
