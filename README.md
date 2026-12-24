# moom

[![Moom: el transporte público de Madrid en un solo mapa, en tiempo real](frontend/assets/vista-previa.png)](https://moom-abril-espinosa.vercel.app)

Mapa del transporte público de Madrid para consultar **cuánto falta para tu bus
o tu tren**. Reúne autobuses urbanos de la EMT, autobuses interurbanos del
CRTM, urbanos de otros 35 municipios, Metro de Madrid, Metro Ligero, Cercanías
y BiciMAD en un solo mapa, y calcula rutas que combinan todas esas redes.

**[Abrir Moom](https://moom-abril-espinosa.vercel.app)** · Funciona en móvil y
escritorio, en 29 idiomas, sin cuenta y con opción de instalarlo desde el
navegador.

## Qué puedes hacer

**Consultar**

- Buscar una parada o línea de cualquier red, o de varias a la vez, y ver sus
  próximas llegadas agrupadas por línea y destino.
- Ver los autobuses de la EMT y los trenes de Metro y Cercanías en el mapa, y
  consultar recorridos y horarios por sentido.
- Ver los retrasos y las cancelaciones de Cercanías que publica Renfe, y cuántas
  bicis y anclajes libres tiene cada estación de BiciMAD.
- Leer los avisos de servicio de la EMT, Metro, los interurbanos y Cercanías.
- Consultar planos oficiales, tarifas, estaciones con ascensor o rampa y la
  afluencia prevista de las líneas de la EMT.

**Planificar**

- Ir de una estación, un lugar, una calle o un número de portal a otro,
  saliendo ahora, a otra hora o para llegar antes de una hora, hoy o mañana.
- Cerrar a mano líneas o estaciones y recalcular.
- Evitar los tramos de Metro que el CRTM anuncia sin servicio. Moom avisa del
  corte y deja usar el tramo igualmente, por si el aviso está equivocado.
- Usar solo estaciones de Metro y Cercanías que constan como accesibles.

**A tu manera**

- Encontrar paradas cercanas, guardar favoritas, compartir una parada y tener
  Casa y Trabajo a un toque en el planificador.
- Buscar paradas y líneas sin cobertura. Las llegadas necesitan conexión.
- Elegir modo claro, oscuro o automático.

## Qué datos verás

| Red | Próximas llegadas | Vehículos en el mapa | Horario programado |
| --- | --- | --- | --- |
| EMT Madrid | Estimaciones de la EMT | Sí | Franjas de frecuencia |
| Interurbanos del CRTM | Tiempos publicados por el CRTM | — | Horas de paso |
| Urbanos de otros municipios | Tiempos publicados por el CRTM | — | Horas de paso |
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

Las distancias y los tiempos a pie son estimaciones. BiciMAD sale en el mapa
con zoom cercano y en el planificador como alternativa, nunca como primera
opción. Solo se ofrece al salir ahora, porque sus bicis libres no se saben de
antemano.

Los avisos de Metro e interurbanos se leen de la web del CRTM, porque su API no
los daba. Los cortes que evita el planificador son solo de Metro.

La aplicación está diseñada para usarse con teclado, tiene foco visible y
respeta la preferencia de movimiento reducido. Las rutas accesibles no saben si
un ascensor está averiado ni si hay escalones en la calle. [Accesibilidad de Metro de Madrid](https://www.metromadrid.es/es/accesibilidad)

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
  guarda la interfaz, las paradas y las líneas, nunca las llegadas. Los textos
  están en `textos.js` (español) y `textos/` (un archivo por idioma, y solo se
  carga el activo), y los colores del modo oscuro en `tema.css`.
- `backend/` — FastAPI, con un archivo por tema en `endpoints/`, los clientes de
  EMT, CRTM, Renfe, BiciMAD y CartoCiudad, y el planificador, que usa RAPTOR.
  [Cómo funciona el planificador](docs/planificador.md)
- `backend/data/precalculado/` — Datos versionados para arrancar desde un
  clon, sin descargar los archivos GTFS pesados.
- `scripts/` — Generación de recorridos, horarios y otros datos derivados.
- `api/index.py` y `vercel.json` — En Vercel, el frontend es estático y la
  API se sirve bajo `/api` en el mismo dominio. Los cambios en `main`
  despliegan a producción y las ramas generan vistas previas.
- `.github/workflows/` — Las pruebas, el horario diario de Cercanías y una
  comprobación de producción cada media hora, que falla si cae una fuente de datos.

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

Los favoritos, las preferencias y, si los añades, Casa y Trabajo se guardan en
el navegador. Si activas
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
Commons no comercial). Las calles y los lugares son de **OpenStreetMap** (ODbL),
y los números de portal, de **CartoCiudad** (IGN).

El código se distribuye bajo la [licencia MIT](LICENSE). Los archivos GTFS
y las respuestas de las APIs se rigen por las condiciones de sus
proveedores.
