# Cercanías Madrid

Investigación del 5 de diciembre de 2026 e implementación del 7 de diciembre (rama `feat/cercanias`). Cercanías es la cuarta red de Moom: estaciones y líneas en el mapa y el buscador, próximos trenes con su retraso y la posición de los trenes que se acercan.

## Fuentes

El backend usa recursos públicos de Renfe que no piden clave. Renfe los publica con licencia CC BY 4.0, y las tres páginas legales la citan.

| Fuente | Datos | Uso en Moom |
| --- | --- | --- |
| [GTFS de horarios](https://data.renfe.com/dataset/horarios-cercanias) | Estaciones, líneas, recorridos y horarios de 30 días, de toda España | Estaciones y líneas (versionadas) y horario diario |
| [Actualizaciones de viajes](https://gtfsrt.renfe.com/trip_updates.json) | Retrasos, cancelaciones y paradas suprimidas | Panel de llegadas |
| [Posiciones](https://gtfsrt.renfe.com/vehicle_positions.json) | Coordenadas GPS de los trenes | Mapa |
| [Avisos](https://gtfsrt.renfe.com/alerts.json) | Incidencias y obras | En `/cercanias/avisos` y en la ficha de cada estación (2026-12-09) |

El núcleo de Madrid son las rutas `10T*`: 12 líneas y 95 estaciones.

## Qué se midió

### El directo

Se tomaron 80 muestras de los dos feeds, una cada 30 s, el sábado 5 de diciembre de 17:09 a 17:49. Esa tarde había una avería en la C4b y un corte de la C5.

- **Cobertura:** de 53 trenes que debían circular en Madrid, 51 traían dato en vivo. El feed también publica los trenes puntuales con `delay: 0`, así que la falta de dato no equivale a ir en hora.
- **Un retraso por viaje:** cada tren trae un solo `delay`, que se aplica a las estaciones que le quedan.
- **Precisión:** se comparó el retraso anunciado con la hora en que el tren aparece parado en la estación según su posición.

  | Momento de la consulta | Acierto a ±2 min | Error mediano |
  | --- | --- | --- |
  | Solo con el horario | 28 % | 5,1 min |
  | Directo, 0–5 min antes | 74 % | 1,3 min |
  | Directo, 5–15 min antes | 57 % | 1,7 min |
  | Directo, 15–30 min antes | 42 % | 2,4 min |

  Esa tarde, el 40 % de los trenes iba más de 5 minutos tarde. En un 17 % de los casos el tren pasó más de 2 minutos antes de lo anunciado. Parte de esa diferencia puede deberse al método, porque frente al horario el 12 % de los trenes aparecía «adelantado». Solo una observación en el andén permitiría separar ambas causas.

- **Posiciones:** los trenes parados aparecen a 61 m o menos de su estación. Entre muestras se desplazan unos 1,1 km. Cuando se descarga, el feed tiene una antigüedad típica de 10 s y máxima de 20 s.

La muestra cubre 40 minutos de un sábado con incidencias. Falta medir un laborable en hora punta.

### El horario cambia con poca antelación

Se comparó el volcado archivado del 17 de noviembre (Wayback Machine) con el del 5 de diciembre:

- **Corte de la C5 del 5 de diciembre:** el volcado del 17 de noviembre no lo recogía. Mantenía 210 trenes que pasaban por las tres estaciones cerradas.
- **Laborables del 9 al 16 de diciembre:** había cambios en unos 450 de los 1.210 viajes, por horarios nuevos de la C1, la C2, la C7 y la C8.

Por eso el horario se regenera cada madrugada. No se versiona con el resto de los datos precalculados.

### Qué ofrecen otras apps

Desde julio de 2026, la app oficial de Cercanías muestra la estación más cercana, los próximos trenes y su posición en directo. Moom aporta Cercanías en el mismo mapa y el mismo buscador que Metro y bus, además del aviso «No te da tiempo». El planificador combinado Metro–Cercanías queda para otra fase.

## Cómo funciona

1. **Estaciones y líneas:** `python -m scripts.precalcular_cercanias [--zip RUTA]` genera `backend/data/precalculado/cercanias.json`, que se versiona. Se regenera a mano cuando cambia la red.
2. **Horario diario:** `.github/workflows/horario-cercanias.yml` se intenta varias veces cada noche, porque GitHub retrasa las tareas programadas. Genera el horario de hoy y de los dos días siguientes, en horas absolutas, y lo publica como único commit de la rama `datos`. Vercel no despliega esa rama.
3. **Backend:** `backend/renfe_client.py` lee el horario de `raw.githubusercontent.com` con una caché de 1 h y el directo con una caché de 15 s. `GET /cercanias/estacion/{id}` devuelve los próximos trenes con estado, hora programada, hora estimada, retraso y posición.
4. **Frontend:** muestra la hora prevista tachada en rojo, la hora nueva y debajo «Retraso de N min». Los trenes sin dato llevan «Programado · sin confirmar». Los cancelados y las paradas suprimidas aparecen tachados con «Cancelado» o «No para aquí». La lista se refresca cada 20 s.

## Decisiones de la autora (7 de diciembre de 2026)

- Tesela roja con el icono `i-tren` del kit. Renfe no publica un color de red, así que se usa el «Rojo Consorcio» `#D10002` del manual del CRTM, con un contraste de 5,66:1 sobre blanco.
- Quinto filtro, «Cercanías». Para que quepa en 375 px, el interruptor «Accesible» pasa a su propia fila.
- Las estaciones de la capital se muestran sin «Madrid-»: «Atocha Cercanías», «Chamartín-Clara Campoamor».
- La rama `datos` se publicó a mano una vez para que el preview tenga horario hasta el 9 de diciembre. Después del merge, la tarea diaria la mantiene.

## Datos de Renfe que se corrigen

- Renfe pone texto blanco en todas sus líneas, también en la C5 amarilla (1,6:1), la C10 lima y la C1 celeste. El precálculo elige el blanco o la tinta según cuál dé más contraste. El color de la línea no cambia.
- Las líneas tienen hasta seis `route_id`, con variantes y ramales. Se conservan la ida y la vuelta principales, y además los ramales que añaden estaciones: en la C8a, el de Santa María de la Alameda y la lanzadera de Las Rozas.
- Se descartan los viajes de una sola estación, como los 62 de la C8b en Cercedilla.

## Avisos de Renfe (2026-12-09)

El 9-12-2026 el feed traía 68 avisos de toda España, 15 de Madrid: 3 de línea (una avería en la C5 y dos de obras en la C9, de hace 257 y 362 días) y 12 de estación, casi todos ascensores fuera de servicio. Vienen ligados a su línea (`routeId`) o a su estación (`stopId`), sin fecha de fin y solo en español.

- Decisión de Abril (opción C): los de línea van a la vista de Avisos, junto a los de la EMT, y a la ficha de cada estación de esa línea. Los de estación solo salen en la ficha de su estación.
- La línea se saca del final del `routeId` (`10T0047C5` → C5), porque hay ramales que el horario no tiene.
- Se quita la etiqueta de Twitter del principio («#MadC5»).
- Si `alerts.json` falla, la estación sigue dando trenes, sin avisos.

## Pendiente

- Medir un laborable en hora punta y comprobar en el andén si el 17 % de trenes adelantados se debe al método.
- Planificador combinado Metro–Cercanías.
- GitHub desactiva las tareas programadas tras 60 días sin actividad en el repositorio. Si ocurre, el panel indica que el horario no está al día y hay que reactivar la tarea en la pestaña Actions.
