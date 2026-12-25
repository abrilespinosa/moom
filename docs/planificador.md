# El planificador multimodal

Cómo funciona el planificador de rutas que combina **Metro, Metro Ligero y
Cercanías**, por qué se hizo así y en qué punto está. Se actualiza con cada
paso. Rama: `feat/multimodal-route-planner` (desde el 2026-12-08).

Si solo quieres recordar una cosa: **el planificador busca por rondas; en
cada ronda se permite un tren más, y solo enseña una ruta con más trenes si
llega antes que las que usan menos.**

---

## 1. En qué punto está

| Parte | Qué | Estado |
|---|---|---|
| 1 | Horario de Metro Ligero precalculado | Hecho |
| 2 | Pasillos entre redes | Hecho |
| 3 | El algoritmo (RAPTOR) | Hecho, probado con una red de juguete |
| 4 | Meter los datos reales de las tres redes | Hecho, probado con rutas reales |
| 5 | Endpoint `/ruta` y **fase 2** (tiempos en vivo) | Hecho |
| 6 | La interfaz | Hecha y publicada (#49) |
| 7 | Autobuses de la EMT | Hecho (rama `feat/bus-route-planner`); falta B2, «cruza a la de enfrente» |
| 8 | Interurbanos | Hecho, con horario real (volcado del 29-07-2026) y la hora del CRTM. Los urbanos de otros pueblos, también (rama `feat/other-towns-urban-buses`, 2026-12-17) |
| 9 | BiciMAD | Hecho (rama `feat/bicimad-route-option`): combinada con el transporte, entre las demás rutas pero nunca la primera |

La interfaz nueva **sustituye** a la del planificador antiguo de Metro en la
misma vista (`#vista-ruta-metro`, dirección `#/como-llegar/...`). El backend
antiguo (`/metro/ruta`, `backend/planificador_metro.py`) se borró el
2026-12-09; su cargador del grafo de Metro pasó a `planificador.py`. **Cerrar líneas y tachar estaciones volvieron** el
2026-12-08 sobre `/ruta` (Abril: «es esencial»); «menos transbordos» y el
tiempo de transbordo a mano no, porque las tarjetas ya enseñan la ruta con
menos trenes cuando existe.

---

## 2. Palabras que salen todo el rato

- **GTFS**: el formato en que los operadores publican sus horarios. Son
  varios `.txt` con columnas: `stops.txt` (paradas), `trips.txt` (viajes),
  `stop_times.txt` (a qué hora pasa cada viaje por cada parada),
  `frequencies.txt` (cada cuánto pasa, si no hay horas fijas),
  `calendar.txt` (qué días circula cada servicio).
- **Viaje**: un tren concreto, por ejemplo «el Cercanías C3 que sale de Sol
  a las 18:38».
- **Patrón**: una línea con una secuencia fija de estaciones, con todos los
  viajes que paran exactamente en esas estaciones y en ese orden. Ejemplo:
  «ML1 de Pinar de Chamartín a Las Tablas». Un semidirecto que se salta
  paradas es otro patrón. RAPTOR trabaja con patrones.
- **Patrón con horario**: se sabe la hora de cada tren (Metro Ligero,
  Cercanías).
- **Patrón con frecuencia**: solo se sabe cada cuánto pasa (Metro: «cada 4
  min»).
- **Pasillo**: andar de una estación a otra de **otra red**, por ejemplo de
  Sol de Metro a Sol de Cercanías.
- **Ronda**: una vuelta del algoritmo. En la ronda *k* se permite usar como
  mucho *k* trenes.
- **Frente de Pareto**: quedarse solo con las opciones que no son peores en
  todo que otra. Aquí: una ruta con más trenes solo se guarda si llega
  antes.
- **Epoch**: segundos desde el 1-1-1970. Es como se guardan las horas dentro
  del planificador para que las tres redes compartan reloj.
- **Día de servicio**: en GTFS un día de trenes no acaba a medianoche. El
  último tranvía de la noche del lunes se escribe «25:42» del lunes, no
  «01:42» del martes.
- **Dijkstra**: el algoritmo clásico de camino más corto. Lo usa el
  planificador de Metro antiguo.
- **Yen**: un añadido a Dijkstra para sacar la segunda, la tercera… mejor
  ruta, bloqueando tramos de la primera. Con RAPTOR ya no hace falta: las
  rondas dan las alternativas solas.

---

## 3. Cómo piensa RAPTOR

RAPTOR (Delling, Pajor y Werneck, Microsoft Research, 2012). Está en
`backend/planificador.py`, función `raptor()`.

Hay una explicación interactiva con dibujo, paso a paso:
<https://claude.ai/artifact/QgGsFGMNmahbQMugESF62S> (privada, de Abril).

### El ejemplo

```
        L1 (horario)            L2 (horario)
    A ──────────────── B ─────────────────── D
    │   sale 9:02, 9:18   sale 9:10, 9:12    │
    │                                        │
    │                  C ── pasillo 5 min ── E
    │                                        │
    └──────────── M (frecuencia) ────────────┘
         cada 10 min, tarda 25 min de A a D
```

Estás en A a las 9:00 y quieres ir a D. Cambiar de andén cuesta 4 min.

1. **Ronda 0.** Solo sabes que estás en A a las 9:00. A queda «marcada»: es
   desde donde se mirarán trenes en la ronda siguiente.
2. **Ronda 1 (un tren).** Todo lo que sale de A:
   - L1 de las 9:02: B a las 9:07 y C a las 9:12. Andando desde C, E a las
     9:17.
   - M no tiene horario: se supone que **se acaba de ir**. Esperas 10 min y
     llegas a D a las 9:35.

   Mejor llegada a D: **1 tren, 9:35**. Quedan marcadas B, C, E y D.
3. **Ronda 2 (dos trenes).** Solo desde lo que mejoró en la ronda 1. En B
   llegaste a las 9:07 y con el cambio de andén estás listo a las 9:11. El
   L2 de las 9:10 se ha ido, coges el de las 9:12 y llegas a D a las 9:18.
   9:18 es antes que 9:35: se guarda **2 trenes, 9:18**.
4. **Ronda 3.** Nada mejora. No queda nada marcado y la búsqueda termina.

Resultado: «directo en M, 9:35» y «L1 + L2, 9:18». Tú eliges si 17 min
valen un transbordo.

### Por qué es rápido

En cada ronda solo se recorren los patrones que pasan por alguna estación
que **mejoró** en la ronda anterior, y cada patrón de una sola pasada, de
principio a fin. Con las tres redes de Madrid (126 patrones) una búsqueda
tarda **1–3 ms**.

### Las reglas que vigilan los tests

`tests/test_raptor.py`, con la red del ejemplo (en segundos en vez de
minutos):

- Más trenes solo si se llega antes (Pareto).
- El cambio de andén (`CAMBIO_DE_ANDEN`, 240 s) hace perder el tren justo.
- En frecuencia se espera **el intervalo entero**, no la mitad.
- Los pasillos funcionan.
- Con varios destinos posibles cuenta el paseo final de cada uno.

Cada regla se rompió a propósito para comprobar que su test falla.

---

## 4. De dónde sale cada red

Todas las horas se convierten a **epoch**. El backend no sabe qué día es en
Madrid (en Vercel no hay base de datos de zonas horarias), así que el
navegador le mandará la fecha de Madrid y los segundos desde su medianoche.

### Metro: frecuencia (`patrones_metro`)

- **No hay horas de trenes.** Comprobado el 2026-12-08: el GTFS de Metro solo
  trae 120 viajes «plantilla» y `frequencies.txt`, con `exact_times` vacío en
  sus 790 filas. Eso quiere decir que Metro **declara** que no sigue un
  horario fijo. El GTFS oficial más nuevo sigue siendo el `20250527`.
- Se usa el grafo que ya existía (`grafo_metro.json`): tiempos entre
  estaciones (mediana de los laborables) e intervalo de cada línea (media de
  8:00 a 20:00).
- **Espera completa**: se supone que el tren se acaba de ir. Tira alto a
  propósito, igual que la distancia andando de «Cerca de ti»: así un
  transbordo a un tren con hora exacta no se pierde por optimismo. Las
  llegadas que dependen de Metro son **aproximadas** y la ruta lo dirá.
- **Horario de apertura**: de 6:00 a 1:30. Fuera de eso se espera a que abra.
- Todas las líneas son rectas salvo la **6 y la 12, circulares**. En ellas el
  patrón da dos vueltas, para poder subir en cualquier estación y viajar
  hasta una vuelta entera.
- La 7, la 9 y la 10 son dos servicios cada una (hay que cambiar de tren).
- La Línea 3 no tiene viajes en el GTFS: sus tiempos son estimados (ver
  `CLAUDE.md`, planificador de Metro).

### Metro Ligero: horario (`patrones_ligero`)

- Sale de `metro_ligero_horario.json`, que genera
  `python -m scripts.precalcular_metro_ligero`. 3.001 tranvías en 8 patrones
  (ida y vuelta de ML1, ML2, ML3 y ML4).
- **Las horas del GTFS van una hora por detrás.** En los 3.001 viajes, la
  hora escrita en el nombre del viaje es exactamente 60 min más tarde que la
  de `stop_times.txt`. La buena es la del nombre: el primer tranvía de la
  ML1 sale de Pinar de Chamartín hacia las **6:05** (confirmado por Abril) y
  `stop_times` decía 5:05. El script suma 1 h.
  **En verano no cambia** (comprobado el 2026-12-09): los cuatro servicios
  cubren de noviembre de 2026 a noviembre de 2027 con los mismos viajes, así
  que la diferencia es 1 h todo el año. El script ya no la da por hecha: la
  mide en cada volcado contra el trip_id y se para si no es la misma en
  todos los viajes, por si un volcado exportado en verano llegara con 2 h.
- Cuatro tipos de día (lunes a jueves, viernes, sábado, domingo) y los
  festivos cambiados en `calendar_dates.txt`: el 8-12-2026 va con horario de
  domingo.
- Se cargan los tranvías de **ayer y de hoy**, porque los de pasada la
  medianoche son del día anterior.

### Cercanías: horario (`patrones_cercanias`)

- Sale del `horario.json` que la tarea diaria publica cada madrugada en la
  rama `datos` (hoy y los dos días siguientes, ya en epoch). El backend lo
  baja con una hora de caché.
- Horas **redondeadas al minuto** (es lo que publica Renfe).
- El GTFS de Renfe es de toda España; el script se queda con Madrid
  (`route_id` que empieza por `10T`): 95 estaciones.
- Un patrón por línea y secuencia exacta de estaciones.

### EMT: frecuencia, como Metro (`patrones_emt`)

- Sale de `planificador_emt.json` (233 KB), que genera
  `python -m scripts.precalcular_bus_emt` desde el GTFS crudo de
  `backend/data/emt/` (vigente hasta el 31-12-2027).
- **La EMT sí publica la hora teórica de cada autobús.** Lo creí al revés y
  se lo dije así a Abril; mirando los datos (2026-12-09), cada viaje de
  `trips.txt` es un autobús real: la 27 sale de cabecera a las 5:25, 5:31,
  5:37… `frequencies.txt` solo repite el intervalo de cada hora en cada viaje
  de esa hora. Contar sus franjas multiplicaba los autobuses: salía la 27
  cada 4 segundos.
- **Aun así va como Metro** (decisión de Abril, 2026-12-09): esperar el
  intervalo entero y llegada «≈». Un autobús va con el tráfico y su hora
  teórica promete más de lo que cumple. Si algún día se quiere usar el
  horario, ya está en los datos.
- Un patrón por línea y sentido: el volcado trae **una sola secuencia de
  paradas por sentido** en las 238 líneas (476 patrones). Los tiempos entre
  paradas son la mediana de todos los viajes del día, **escalada por hora**
  (2026-12-15): el horario ya trae el tráfico típico (la 27 en laborable, 40
  min a las 6:00, 49 a las 8:00, 34 a las 23:00) y con una sola mediana de
  noche sobraban hasta 13 min. Un factor por servicio y hora de salida de
  cabecera, la mediana alta de esa hora redondeada hacia arriba (tirar alto,
  decisión de Abril); una hora sin salidas toma el factor más alto. Reparte
  el retraso por igual a lo largo del recorrido: un atasco concentrado en un
  tramo no se ve. `planificador_emt.json` pasa de 233 a 418 KB.
- **Intervalo por tipo de día**: laborable (LA), sábado (SA), festivo (FE),
  y los de los búhos (LJ lunes a jueves, VV viernes). La 27: cada 5,4 min
  en laborable, 11 en sábado, 12,5 en festivo. Los festivos ya vienen bien
  en `calendar_dates.txt` (el 25-12 quita LA y pone FE).
- Se cargan los de **ayer y hoy**, por los búhos de pasada la medianoche.
- **Pasillos entre paradas de la propia EMT**: en tren dos estaciones de la
  misma red no se unen (el cambio es dentro de la estación), pero en
  autobús cambiar de línea es cruzar a la parada de enfrente. Con eso los
  pasillos pasan de 32 a **22.366**.

### Pasillos (`pasillos`)

- Cada red tiene sus ids: Sol es `est_90_58` en Metro y `cer_18101` en
  Cercanías. Sin pasillos, el planificador nunca propondría cambiar de red.
- Se crean solos entre estaciones de **redes distintas a menos de 300 m**.
  Tiempo: **240 s de cambio de red + el paseo** (distancia × 1,25 por el
  rodeo, a 4,5 km/h). Salen 32.
- Correcciones a mano en `backend/data/ajustes_metro/pasillos.csv`. Hoy:
  **Gran Vía ↔ Sol Cercanías** (pasillo subterráneo directo, a 361 m).
- **Recoletos ↔ Colón** se queda aunque no tengan correspondencia por
  dentro: el pasillo significa «se puede ir andando».
- **¿Por dentro o por la calle?** Columna `por` del mismo CSV: `dentro`,
  `calle` o vacía. `/ruta` lo devuelve en cada paso de pasillo como
  `porLaCalle` (`true`, `false` o `null`). La interfaz dice «Sal a la calle»
  **solo** con `true`, es decir, solo si no se puede hacer el transbordo por
  la estación (decisión de Abril). Con `null` no afirma nada: decir «por
  dentro» donde no hay pasillo deja a alguien buscándolo. Hoy marcados: Gran
  Vía ↔ Sol (`dentro`) y Colón ↔ Recoletos (`calle`); los otros 31, sin saber.
- **Intercambiadores de autobús** (Moncloa, Plaza de Castilla, Avenida de
  América, Príncipe Pío, Plaza Elíptica…): muchos tienen paradas
  **subterráneas y también de superficie** (Abril, 2026-12-09). Por eso
  «por dentro» se apunta **por pareja de paradas** en `pasillos.csv`, nunca
  por intercambiador entero: la misma estación de Metro puede ir por dentro
  a una dársena del intercambiador y por la calle a la parada de fuera.
- **Cómo se sabe cuál es cuál** (2026-12-09): la API de la EMT da la
  dirección de cada parada (campo `Direction`), y en las del intercambiador
  dice la dársena: «Intercambiador Av. América (Dársena 11)». Regla:
  - nombra una dársena → `dentro`;
  - nombra el intercambiador sin dársena → sin fila (no se sabe);
  - es una calle → `calle`.

  Se aplicó a todas las paradas de la EMT a menos de 300 m de Plaza de
  Castilla, Avenida de América, Moncloa, Plaza Elíptica y Príncipe Pío: 89
  filas, 19 por dentro. Se contrastó con los libros de intercambiadores del
  CRTM que pasó Abril (los PDF de crtm.es/media, uno por intercambiador):
  - **Plaza de Castilla**: la EMT entera está en superficie, pero las
    dársenas 41–53 son una isla cubierta con el acceso 1 de Metro dentro:
    no se cruza calle, así que van «por dentro».
  - **Avenida de América**: 114, 115, 122 y 200 en el nivel -2 (dársenas
    11–14); el resto, en la calle. El 200 tiene además salidas de calle
    antes de las 6:00.
  - **Moncloa**: dársenas 30 y 32 (Isla 3). El libro es de 2020 y pone en
    ellas otras líneas que la EMT de hoy: manda la EMT. La 160, la 161 y la
    162 que tenemos paran en la calle («frente a Ejército del Aire»).
  - **Plaza Elíptica**: dársena 3 (155 y SE).
  - **Príncipe Pío**: dársenas 8–9 (parada 3907, que la EMT abrevia
    «InterPpe.»).
- Los intercambiadores abren **de 6:00 a 24:00**, y algunos accesos de Metro
  cierran a las 21:40. Fuera de esa hora el pasillo «por dentro» puede estar
  cerrado; el planificador no lo comprueba.

### Accesos de Metro y sus horarios

- El paseo hasta una estación de Metro va a **la boca abierta más cercana**,
  no al centro de la estación (2026-12-09, a petición de Abril). En las
  grandes hay bocas a 100 o 200 m unas de otras.
- Las bocas salen del GTFS de Metro (`acc_…` en `stops.txt`, 520 en 224
  estaciones), y `python -m scripts.precalcular_accesos` las deja en
  `frontend/datos/accesos_metro.json` (8 KB comprimido). El navegador lo pide
  al planificar, como `lugares.json`.
- **Horarios**: Metro abre de 6:00 a 1:30 «salvo accesos con horario
  especial», y no dice cuáles en ningún dato (ni GTFS, ni la API del CRTM,
  ni su servidor de mapas; comprobado el 2026-12-09). Solo salen en los
  libros de intercambiadores del CRTM, así que van a mano en
  `backend/data/ajustes_metro/accesos_horario.csv`. Hoy: Moncloa (Princesa
  pares), Avenida de América (Pedro de Valdivia) y Plaza de Castilla (Bravo
  Murillo, probable), las tres de 6:00 a 21:40.
- **Sin poner** porque el GTFS no tiene esa boca o no se distingue: Méndez
  Álvaro «Renfe - Intercambiador» (6:00–21:40) y Príncipe Pío «Estación de
  Cercanías» (6:00–0:30).
- **El GTFS no trae todas las bocas**: Moncloa tiene 6, pero Méndez Álvaro
  solo 1 de 3. El servidor de mapas de Metro tiene 744 (más, pero no las
  mismas: Moncloa solo 2), y sus condiciones de uso están sin comprobar. Si
  falta la boca buena, el paseo sale algo más largo de lo que es.
- Abierto **cuando llegas andando**. Hacia el destino se mira con la hora de
  ahora, porque la de llegada no se sabe hasta tener la ruta: una boca que
  cierra mientras viajas no se ve.

---

## 5. Las dos fases y el endpoint `/ruta`

1. **Fase 1, buscar.** RAPTOR con los datos guardados: horarios y
   frecuencias. Milisegundos.
2. **Fase 2, afinar** (`afinar()` en `planificador.py`). Cada ruta que salió
   se vuelve a recorrer paso a paso con lo que se sabe ahora:
   - **Metro**: se pregunta al CRTM qué trenes pasan **solo en las
     estaciones donde subes** (2 o 3 consultas a la vez, no cientos). Se
     coge el primero de esa línea y ese sentido. Si no aparece, se queda la
     espera supuesta y el paso sale como **aproximado**.
   - **Cercanías**: se suma el retraso en vivo de cada tren, y los
     cancelados se saltan (`renfe_client.obtener_actualizaciones()`).
   - Al cambiar las horas, una ruta puede dejar de compensar o dejar de ser
     posible (se fue el último tren), así que al final se vuelve a filtrar
     el frente de Pareto.

Por qué no todo en vivo desde el principio: RAPTOR explora cientos de
estaciones que no usas, y cada consulta al CRTM tarda de 0,1 a 4,5 s.

### Los autobuses de la EMT en vivo (`_salidas_emt_en_vivo`)

- En la parada donde subes se pregunta a la EMT (la misma llamada que el
  panel de llegadas, con su caché de 30 s y su cuota). Cada llegada trae la
  línea (`"27"`, `"N1"`, `"C03"`, que es el número del GTFS) y
  `estimateArrive`, los segundos que faltan.
- **El sentido no hace falta**: en una parada de la EMT cada línea pasa en
  un solo sentido. Medido el 2026-12-09: 0 de 11.517 parejas línea-parada
  tienen los dos. Basta con la línea.
- Los segundos cuentan desde que **se consultó**, y la respuesta puede
  venir de la caché: se suman a la hora de la consulta, no a la de ahora.
- **999999** quiere decir que la EMT no sabe cuándo llega (o que falta más
  de 20 min). No es una hora: se descarta y el paso sigue aproximado.
- Probado en real el 2026-12-09 a las 15:53: Avenida Valdemarín → Nuevos
  Ministerios sale con la 161 **en vivo** (15:58), y Alsacia → Plaza de
  Castilla con la 70 en vivo (16:11).

### Cómo se sabe el sentido de un tren en vivo

El CRTM da la línea y el destino de cada tren («2 → LAS ROSAS»). El tren
sirve si su destino aparece **más adelante** en el patrón por el que vas.
Para casar el destino con una estación nuestra se prueba primero el código
del andén y luego el nombre. Medido el 2026-12-08 en 8 estaciones: 66 de 75
trenes casan por el andén, 9 por el nombre y **ninguno se queda sin casar**.

### El plazo de 1,5 s

El CRTM tardó 0,4 s, 0,4 s y **3,5 s** en tres consultas seguidas a Sol.
Esperar siempre al más lento hacía que cada ruta tardase ~2,2 s. Ahora la
fase 2 espera **como mucho 1,5 s** (`PLAZO_EN_VIVO` en `backend/endpoints/ruta.py`): las
estaciones que no han contestado se quedan con la espera supuesta. Con eso
las respuestas tardan **0,5–1,2 s**.

### Primero rápido, luego completo (decisión de Abril, 2026-12-08)

Abril no quiere que se espere más, sino ver antes unas rutas rápidas y
correctas, con un «cargando» abajo, y que las que tardan aparezcan después:

1. El navegador pide `/ruta` normal. Responde en ≤ 1,5 s con lo que haya
   llegado y dice `"pendientes": true` si alguna estación no contestó.
2. Solo en ese caso pide `/ruta?...&completa=true`, que espera a todas.
   Suele tardar menos de lo que parece: lo que llegó tarde a la primera
   llamada ya está en la caché del CRTM (20 s), si cae en la misma
   instancia del servidor.
3. Las rutas siempre llegan **ordenadas por hora de llegada**. Si una que
   tardó resulta mejor, pasa la primera.

### El endpoint

```
GET /ruta?origen=est_90_58&destino=cer_98305&fecha=2026-12-08&segundos=66900
```

- `origen`, `destino`: estaciones de Metro, Metro Ligero o Cercanías.
  Desde el 2026-12-09 también paradas de la EMT. Una parada interurbana
  (`par_8_…`) da 404. **Desde el
  2026-12-09** también varias, con los segundos andando hasta cada una:
  `origen=est_4_323:240,est_4_324:540` (como mucho 20). Es lo que permite
  salir de donde estás y llegar a un sitio: el navegador calcula el paseo a
  las estaciones cercanas y RAPTOR escoge. Cada ruta trae `paseoInicial` y
  `paseoFinal`, y su `llegada` ya cuenta el paseo final.
- `fecha`: el día en Madrid. `segundos`: los que han pasado desde su
  medianoche. Así el backend sabe cuándo empieza el día sin saber de zonas
  horarias.
- `completa`: `true` para esperar a todos los datos en vivo (ver arriba).
- `andando`: segundos hasta llegar a pie al origen; los trenes salen de ahí.
- `cerradas`: ids de línea separados por comas (`METRO-4__2___`). Se quitan
  sus patrones antes de RAPTOR.
- `tachadas`: ids de estación separados por comas, y `modo_tachadas`:
  `corte` (por defecto; la vía queda cortada y cada patrón se parte en los
  trozos de antes y de después) o `paso` (los trenes pasan sin parar; se
  quita la parada y se conservan los tiempos). Sus pasillos se cierran en los
  dos modos. Lo hace `aplicar_cortes()` / `pasillos_sin()`, puras, con tests
  en `tests/test_raptor.py`. Como mucho 100 de cada; una estación desconocida
  da 404.
- Si el horario de Cercanías no se puede bajar o está caducado, se
  planifica sin Cercanías y la respuesta lo dice (`"cercanias": false`).
- La respuesta trae `pendientes` y las rutas ordenadas por llegada. Cada
  ruta trae `llegada`, `trenes`, `aproximada` y sus `pasos`. Un paso de
  tren lleva la línea (número y color), «hacia» (lo que pone en el andén),
  desde, hasta, cuántas paradas, salida, llegada, `enVivo` y `aproximado`.
  Un pasillo lleva desde, hasta y los segundos.

**Lo que da la API en vivo del CRTM** (medido el 2026-12-08, **festivo**,
17:51, 6 estaciones, una consulta cada una; repetir en laborable):

- De 1 a 4 trenes por sentido. Cubre unos 5–15 min en líneas frecuentes y
  hasta 35–40 min en las poco frecuentes (L9 a Arganda, ML2).
- Resolución de 1 minuto.
- A veces falta un sentido (Nuevos Ministerios sin la 10 hacia Puerta del
  Sur), y en las cabeceras solo salían trenes llegando. **Hay que prever
  siempre que falte el dato.**

---

## 6. Decisiones tomadas

| Fecha | Decisión | Por qué |
|---|---|---|
| 2026-12-08 | Planificador multimodal y fiabilidad por línea, antes que el modo «Waze» | Es lo que diferencia a moom de las apps genéricas |
| 2026-12-08 | Primero el planificador | |
| 2026-12-08 | Pasillos automáticos por distancia + CSV de correcciones | Menos mantenimiento que una lista a mano |
| 2026-12-08 | Horario real (RAPTOR) en vez de media espera | Cercanías pasa cada 15–30 min y la media engaña |
| 2026-12-08 | Metro por frecuencia con espera completa, llegada «aproximada» | No hay horas de Metro; inventarlas daría precisión falsa |
| 2026-12-08 | Dos fases: buscar con datos guardados, afinar en vivo | Velocidad + el dato que más se nota (tu primer tren) real |
| 2026-12-08 | Recoletos ↔ Colón se queda como paseo por la calle | A veces compensa; la interfaz dirá que hay que salir |
| 2026-12-08 | Vuelven cerrar líneas y tachar estaciones (corte o paso sin parar) | Abril: esencial para obras y huelgas |
| 2026-12-08 | Primero rutas rápidas (≤ 1,5 s), luego las completas; la mejor siempre arriba | No hacer esperar: el CRTM a veces tarda 3,5 s |
| 2026-12-08 | Se entra por un botón «Cómo llegar» junto al buscador (opción 1A) | Es la función principal; prima sobre el principio 6 de no entrar desde arriba |
| 2026-12-08 | Rutas en tarjetas bajo el mapa; al pulsar una se despliega la ruta abierta (la espina) sin perder el mapa | Mezcla de las opciones 3A y 3B |
| 2026-12-08 | Sin «Llegar a las…» | El backend no sabe buscar hacia atrás y no se enseña lo que no se puede cumplir |
| 2026-12-08 | Estados: punto verde = en vivo, «≈» = aproximado, aviso discontinuo = cargando | Los de la maqueta 4 |
| 2026-12-09 | BiciMAD combinada con el transporte, no solo bici de punta a punta | Abril |
| 2026-12-09 | El tiempo en bici por la red ciclista de OSM y, si no, por la calzada | Abril: «busca red ciclista y si no por carretera» |
| 2026-12-09 | Rutas en bici mezcladas con las demás por hora, tramo en azul BiciMAD, nunca la primera (opción B) | Abril |
| 2026-12-08 | «Sal a la calle» solo si no se puede hacer el transbordo por la estación | Columna `por` de `pasillos.csv` |

---

## 7. Límites conocidos

- **Metro**: un solo intervalo por línea (el de laborable de día). De noche
  y en festivo la espera real es mayor.
- **EMT**: un intervalo por tipo de día (de 8:00 a 20:00). En hora punta
  pasan más y de noche menos. Sin tiempos en vivo todavía: todos sus pasos
  salen aproximados.
- Con la EMT, una búsqueda tarda **7–22 ms** (antes 1–3 ms): 976 patrones y
  22.366 pasillos.
- **Las ventanas de apertura cuentan desde la cabecera** (corregido el
  2026-12-09, también para Metro): a una parada a 30 min de la cabecera el
  primer autobús llega 30 min después de salir. Antes se suponía que pasaba
  por todas a la vez, y de madrugada daba llegadas 25 min demasiado
  optimistas.
- **Metro Ligero**: el desfase de +1 h puede ser +2 h en verano (sin
  comprobar).
- **La fase 2 solo rehace las rutas que encontró la fase 1.** Como la fase 1
  supone lo peor en Metro, puede que una ruta que con el dato en vivo fuera
  la mejor no llegue a encontrarse.
- **Metro Ligero no usa tiempos en vivo**: su horario ya es exacto, y no
  está comprobado si lo que da la API en vivo es más que ese horario.
- Dentro de un patrón se supone que **ningún tren adelanta a otro**. Es lo
  normal en una vía. En los autobuses con horario sí pasa: esos patrones van
  marcados «adelantan» y se miran todos sus viajes (2026-12-24). Se coge el
  primero que pasa, aunque otro que salga después llegue antes.
- Origen y destino son estaciones; «desde donde estoy» vendrá con la
  interfaz (RAPTOR ya admite varios orígenes con su paseo sumado).
- Los pasillos ya usan una **rejilla** (2026-12-09): cada estación solo se
  compara con las de su celda de 300 m y las 8 de alrededor. Medido con las
  13.729 paradas de todas las redes, autobuses incluidos: 23 ms. Un test
  comprueba que encuentra exactamente las mismas parejas que comparar todas
  con todas.

---

## 7b. La interfaz (`frontend/app.js`, sección PLANIFICADOR)

Lo que hace, en el orden en que pasa:

1. Se entra por **«Cómo llegar»** junto al buscador (sale desde «Tu
   ubicación» si sabemos dónde estás), por **«Cómo llegar desde aquí»** en la
   ficha de una estación (Metro, Metro Ligero o Cercanías) o por el **icono de
   ruta** de un resultado del buscador.
2. Origen y destino son **extremos**: una estación, «Tu ubicación» o un
   lugar o calle de `frontend/datos/lugares.json` (`estadoRuta.origen` y
   `.destino`). Al escribir sale una lista propia (no `<datalist>`, que no
   agrupa ni enseña el barrio) con «Tu ubicación» (solo en el origen) y los
   grupos **Estaciones, Lugares y Calles**, cada uno con su red o su barrio.
   `lugares.json` se pide la primera vez que se escribe, no al cargar. Se
   busca en el navegador: todas las palabras tienen que estar, y el orden
   (`mejoresLugares()`) es un coste que suma la distancia en escala
   logarítmica (a tu ubicación o, sin ella, a Sol), lo bien que casa (exacto
   0, empieza igual 3, solo contiene 8; el tipo de vía no cuenta, así que
   «alcala» empieza igual que «Calle de Alcalá») y el tipo
   (`AJUSTE_POR_TIPO`: transporte −4, hotel +3), y resta 3 si el sitio tiene
   Wikipedia o Wikidata en OpenStreetMap (la sexta columna de
   `lugares.json`). Los repetidos con el mismo nombre y barrio salen una vez.
   Probado con «plaza mayor», «prado», «barajas», «bernabeu», «alcala» y
   «la paz»: el sitio que se busca sale primero. Escribir el nombre exacto de
   una estación vale sin pulsarla.
   **Con un número** («alcalá 120») sale primero el grupo **Direcciones**:
   tras 400 ms sin teclear, el texto va a `GET /direcciones`, que pregunta a
   CartoCiudad (IGN) tres variantes a la vez (tal cual, con «, madrid» y con
   «calle … , madrid», porque «gran via 28, madrid» no da portales y «calle
   gran via 28, madrid» sí) y se queda con los portales de la provincia de
   Madrid con ese número, el exacto antes que «28 B». CartoCiudad escribe sin
   tildes; `nombreDePortal()` usa el nombre de OpenStreetMap de la misma
   calle a menos de 2 km («Paseo Prado 8» → «Paseo del Prado 8»). Es lo
   único que escribes que sale del navegador, y las páginas de privacidad lo
   dicen. Límites de uso de CartoCiudad: sin comprobar.
3. Para un lugar o tu ubicación, `estacionesConPaseo()` coge las estaciones
   a menos de 1,5 km en línea recta (como mucho 8; si no hay ninguna, las 3
   más próximas) y calcula **el paseo** a cada una por las calles, en el
   navegador. Se mandan a `/ruta` como `id:segundos` y RAPTOR escoge. Los
   segundos se **redondean al minuto hacia arriba**: varios paseos exactos
   juntos dirían dónde estás con unos metros de error (está dicho en las
   páginas de privacidad). La espina empieza con «Andando hasta…» desde el
   sitio y, hacia un lugar, acaba con el último paso andando punteado y la
   hora de llegada **al sitio** (decisión de Abril: «Paso en la espina»).
   La dirección guarda `aqui` para tu ubicación (nunca coordenadas) y
   `l:<lat>,<lon>` para un lugar, que se reconoce al recargar.
4. Llegan las **rápidas** y se pintan como tarjetas: hora de llegada grande,
   duración desde ahora y número de trenes, las líneas con su color, y de
   dónde y a qué hora sale el primer tren. La primera va desplegada.
5. Si la respuesta trae `pendientes`, debajo sale **«Afinando con trenes en
   vivo…»** y se piden las completas. Al llegar se reordena y la mejor pasa
   arriba, desplegada, **salvo que hayas desplegado tú otra**: entonces se
   respeta la tuya.
6. La ruta desplegada es **la espina**: hora a la izquierda, nodo y trazo del
   color de la línea, y la estación. Punto verde = en vivo; «≈» =
   aproximada; «según horario» = Cercanías sin noticias de Renfe. Un cambio
   de tren en la misma estación dice «cambia de andén»; un pasillo entre
   redes dice «Sal a la calle» (solo con `porLaCalle: true`), «Por dentro»
   (`false`) o solo «Andando hasta…» (sin dato).
7. El mapa dibuja la ruta desplegada: cada tren por sus estaciones
   (`recorrido`, que `/ruta` devuelve para eso), los pasillos y el paseo en
   punteado. En móvil se encuadra por encima de la hoja.
8. **«Cortes y ajustes»**, plegado bajo los campos: chips de todas las líneas
   de Metro, Metro Ligero y Cercanías (pulsar cierra/reabre), un campo para
   tachar estaciones y la casilla «pasan sin parar». Plegado, el resumen dice
   cuántos cortes hay activos, para que una ruta rara no parezca un fallo. Sin
   camino, el mensaje lo atribuye a los cortes. Los cortes viven en
   `estadoRuta` y no van en la dirección: duran mientras la página esté
   abierta.
9. **En el móvil, a pantalla completa** (decisión de Abril, 2026-12-09, rama
   `feat/full-screen-planner-and-settings`): comparar rutas pide la pantalla
   entera y el mapa no ayuda a elegir. Con la vista abierta la hoja ocupa todo
   y no se arrastra (`hojaAPantallaCompleta()` en `panel.js`). **Tocar una
   ruta la lleva al mapa**: la clase `ruta-en-mapa` del body baja la hoja a
   la recogida y el CSS deja solo el resumen de esa ruta con **«Ver pasos»**
   (vuelve a pantalla completa con la espina a la vista) y **«Otras rutas»**
   (vuelve a la lista). Tocar el resumen hace lo mismo que «Ver pasos». En
   escritorio no cambia nada: el panel lateral ya tiene sitio y tocar una
   tarjeta la despliega como siempre. La clase se quita al salir de la vista
   (`mostrarVista`) y al volver a entrar (`abrirRutaMetro`).
   **Volver y el gesto de atrás van paso a paso** (reportado por Abril,
   2026-12-11; antes sacaban del planificador y la ruta se perdía): elegir
   una ruta escribe `#/como-llegar/<origen>/<destino>/mapa`, una entrada
   propia del historial. Volver, «Otras rutas» y «Ver pasos» la deshacen con
   `history.back()` (`volverALaListaDeRutas()`), y el router, si la ruta en
   pantalla es la misma, solo cambia de modo sin recalcular. Sobre el mapa la
   hoja recogida mide lo que el resumen (`ajustarHojaAlResumen()`, en px y
   como mucho el 60 %): con el 46 % fijo quedaba media pantalla en blanco.
10. **«Cómo llegar» reabre la última ruta** de la visita, si había origen y
   destino, en vez de empezar de cero.
11. **Rutas recientes** (decisión de Abril, 2026-12-11): las tres últimas
   calculadas, en `localStorage` (`moom:rutas-recientes`), bajo los campos
   mientras falta origen o destino. Se guarda la estación por id, «Tu
   ubicación» sin coordenadas y un lugar o calle por nombre y coordenadas
   (públicos); **los portales no**, por lo mismo que no van en la URL. Está
   en las 20 páginas de privacidad.

Tests: `tests/frontend/test_como_llegar.py` y
`tests/frontend/test_paseo_a_la_estacion.py`. Las rápidas se miran con un
`MutationObserver` porque en Chrome headless el tiempo es virtual y las
completas llegan antes de la siguiente comprobación de `esperarA`.

---

## 8. Archivos

| Archivo | Qué hay |
|---|---|
| `backend/planificador.py` | Pasillos, RAPTOR, los adaptadores de cada red y la fase 2 |
| `backend/endpoints/ruta.py` | El endpoint `/ruta`: pide los datos en vivo y presenta el resultado |
| `backend/data/precalculado/metro_ligero_horario.json` | Horario de Metro Ligero |
| `backend/data/precalculado/grafo_metro.json` | Tiempos e intervalos de Metro (del planificador antiguo) |
| `backend/data/ajustes_metro/pasillos.csv` | Correcciones de pasillos |
| `scripts/precalcular_metro_ligero.py` | Genera el horario de Metro Ligero (`--zip` para usar uno ya bajado) |
| `tests/test_pasillos.py` | Pasillos |
| `tests/test_raptor.py` | El algoritmo, con la red de juguete |
| `tests/test_red_planificador.py` | Los adaptadores, con datos reales |
| `tests/test_ruta.py` | El endpoint, con las APIs sustituidas por datos de mentira |
| `scripts/precalcular_lugares.py` | Genera `frontend/datos/lugares.json` (lugares y calles de OpenStreetMap) desde el extracto de Geofabrik |
| `backend/cartociudad_client.py`, `backend/endpoints/direcciones.py` | `/direcciones`: números de portal de CartoCiudad |
| `tests/test_lugares.py`, `tests/test_direcciones.py` | La lista de lugares y `/direcciones` (sin red) |
| `frontend/app.js` (sección PLANIFICADOR) | La interfaz |
| `tests/frontend/test_como_llegar.py` | La interfaz en el navegador |

---

## 9. Historial

- **Parte 1** (`df77414`): horario de Metro Ligero, con la corrección de +1 h.
- **Parte 2** (`a656f71`, `d1f4f38`): pasillos entre redes, y Gran Vía ↔ Sol
  a mano.
- **Parte 3** (`13163fd`): RAPTOR con la red de juguete.
- **Parte 4** (`73c440b`): los datos reales. Rutas probadas el 2026-12-08 a las 18:35
  (festivo):
  - Sol → Pinar de Chamartín: «L1 directo, 19:09» o «C3 hasta Chamartín +
    L1, 19:04».
  - Puerta del Sol → Aeropuerto T4: C4b hasta Chamartín + C1, 19:20.
  - Alsacia → Estación de Aravaca: L2 + L6 + C10, 19:37.
- **Parte 5**: endpoint `/ruta` y fase 2. Probado el 2026-12-08 a las 18:42
  (festivo):
  - Puerta del Sol → Pinar de Chamartín: L1 directo, 18:43 → 19:07, **en
    vivo**.
  - Alsacia → Estación de Aravaca: L2 en vivo hasta Ópera, R (aproximado)
    hasta Príncipe Pío, C10 en vivo hasta Aravaca y andando; 19:37.
  - Puerta del Sol → Aeropuerto T4: C4a en vivo hasta Nuevos Ministerios y
    L8 (aproximado); 19:38.
- **Parte 5b**: `pendientes`, `completa=true` y rutas ordenadas por llegada,
  para enseñar primero lo rápido y luego lo completo.
- **Parte 6, diseño**: maquetas en
  <https://claude.ai/artifact/Ed7LVpXx1bE9rLLU326tic>; Abril eligió el
  2026-12-08 (tabla de decisiones). En el backend, la columna `por` y el
  campo `porLaCalle`.
- **Parte 6, interfaz**: la vista nueva sobre `/ruta`, con `andando` y
  `recorrido` añadidos al endpoint. De paso se arreglaron dos cosas de los
  tests de navegador: el servidor de mentira atendía de uno en uno con una
  cola de 5 y Chrome perdía `textos.js`/`app.js` en ~1 de cada 5 cargas; y
  `escribirRuta()` soltaba su cerrojo con `setTimeout(0)`, que a veces llegaba
  antes que el `hashchange`, y la vista se reabría sola.
- **Cortes**: `cerradas`, `tachadas` y `modo_tachadas` en `/ruta`, y el
  desplegable «Cortes y ajustes» recuperado del planificador antiguo, ahora
  con Metro Ligero y Cercanías. Comprobado en real: con la 10 cerrada,
  Alsacia → Aravaca pasa a ir por la 2, la R y la C7.
- **Salir de donde estás, llegar a un sitio** (2026-12-09, rama
  `feat/route-from-anywhere`): `/ruta` acepta varias estaciones con su
  paseo, y `frontend/datos/lugares.json` (de
  `scripts/precalcular_lugares.py`, sobre el extracto de Geofabrik) trae
  13.907 lugares y 46.021 tramos de calle con su barrio o pueblo, 0,87 MB
  comprimidos. Decisiones de Abril: lista propia buscada en el navegador
  (lo escrito no sale del móvil) y CartoCiudad solo para números de portal.
  Huecos de OpenStreetMap vistos: el edificio principal de La Paz no
  aparece (solo su capilla). Interfaz hecha el mismo día (ver 7b): dos
  campos con lista agrupada y el paseo final como paso de la espina.
  Comprobado en real: Alsacia → Museo del Prado sale por la 2 hasta Banco de
  España y 13 min andando. Los subconjuntos de Noto chino y japonés se
  regeneraron (faltaban 容推输 y 初力単周域辺) y el service worker pasó a
  `moom-v14`. El mismo día, a petición de Abril: números de portal con
  CartoCiudad (`/direcciones`), el orden de resultados por cercanía,
  encaje, tipo y Wikidata, y el nodo final de la espina redondo.
- **Autobuses, paso 1** (2026-12-09, rama `feat/bus-route-planner`): la
  rejilla de los pasillos. Antes se comparaban todas las estaciones con
  todas (~80.000 parejas con 400 estaciones); con las 13.000 paradas de
  autobús habrían sido 85 millones. Ahora se reparten en celdas de 300 m y
  cada una solo mira sus vecinas. Aún no cambia ninguna ruta: los autobuses
  todavía no entran en el planificador.
- **Autobuses, paso 2** (2026-12-09): la EMT entra en el planificador
  (fase 1). `scripts/precalcular_bus_emt.py`, `patrones_emt()`, pasillos
  entre paradas de la EMT y ventanas de apertura corridas por parada. A
  la fase 2 solo se le pregunta por Metro: las paradas de la EMT no tienen
  `codAnden`. Rutas probadas con los datos reales, jueves 9:00:
  - Avenida Valdemarín → Nuevos Ministerios: 161 hasta Moncloa + 6, 10:03.
  - Alsacia → Plaza de Castilla (parada de la EMT): la 70 directa (10:01) o
    2 + 9 (9:44).
  - Cibeles → Sol: andando a Banco de España y la 2 (9:14). El autobús no
    sale porque, esperando el intervalo entero, llega más tarde.

- **Autobuses, paso 3** (2026-12-09): tiempos en vivo de la EMT en la fase
  2 (ver sección 5). Tres tests nuevos, cada uno comprobado rompiendo lo
  que vigila: la llegada en vivo cuenta, la de otra línea no, el 999999 no,
  y los segundos se suman a la hora de la consulta. Los tests sustituyen la
  EMT para no salir a la red.

  Falta: la interfaz (pasos de autobús en la espina y paradas de la EMT
  como origen o destino) e interurbanos.
- **Autobuses, paso 4** (2026-12-09): los intercambiadores «por dentro» o
  «por la calle», parada a parada, con la dirección que da la EMT y los
  libros de intercambiadores del CRTM (ver sección 4, Pasillos). Tests:
  ocho casos conocidos, y que toda fila con `por` sea un pasillo de verdad.
- **Accesos de Metro** (2026-12-09): el paseo va a la boca abierta más
  cercana, con horarios especiales a mano desde los libros del CRTM (ver
  sección 4). Abril pasó los de Méndez Álvaro, Aluche y Príncipe Pío; Aluche
  y Plaza Elíptica no marcan ningún acceso con horario. Tests: el JSON al
  día con el CSV, Princesa pares a las 21:40, y en el navegador la boca que
  se elige a las 21:00 y a las 22:00 y un cierre pasada la medianoche; cada
  uno comprobado rompiendo lo que vigila.
- **Intercambiadores cerrados de madrugada** (2026-12-09): columna `horario`
  en `pasillos.csv` (`6:00-24:00` en las 20 dársenas «por dentro») y
  parámetro `cerrado` en `raptor()`, que mira la hora a la que se EMPIEZA a
  andar el pasillo. De 0:00 a 6:00 no se llega a una dársena; los búhos salen
  de la calle y esos pasillos no cierran. Las bocas de Metro con horario
  especial no cierran la estación: el paseo va a otra boca. Tests: un
  pasillo cerrado en la red de juguete, el horario pasada la medianoche y
  las dársenas de Moncloa; comprobados rompiendo lo que vigilan.
- **Chip «EMT» en «Cortes y ajustes»** (2026-12-09, decisión de Abril): el
  primero de la fila, con el azul de la EMT; quita todos los autobuses de la
  ruta. Manda `cerradas=EMT` y `aplicar_cortes()` lo entiende como la red
  entera (238 líneas no caben en chips). Textos en los 13 idiomas, con los
  caracteres CJK que ya tenían las fuentes.
- **Interfaz de los autobuses** (2026-12-09). Decisiones de Abril:
  - **A2, hecho**: el paso de autobús lleva el número de la marquesina
    («Parada 72 · Cibeles»), y sin «cambia de andén». Un pasillo hasta una
    parada de autobús, también («Andando hasta Parada 5442 · Cibeles»).
  - **B2, sin hacer**: «Cruza a la parada de enfrente» con mismo nombre y
    menos de 60 m. Medido: 1.868 parejas de la EMT cumplen la regla, y no son
    lo que dice. En Cibeles, la 74 y la 5442 están a 6 m, en la misma acera;
    las dársenas de Plaza de Castilla, a 15–60 m dentro del intercambiador.
    El GTFS de la EMT no trae direcciones para saber la acera. Mientras, el
    número de parada de A2. Abril (2026-12-09): se queda así; investigarlo más
    adelante (apuntado en `docs/pendientes.md`).
  - **C1**: las paradas de autobús no salen en la lista de origen y destino.
    Nada que cambiar.
  - **D1, hecho**: el autobús se dibuja por sus calles (`/linea/{id}/forma`),
    recortado entre la subida y la bajada, en el sentido que pasa por las dos
    en ese orden. Primero sale de parada a parada y se cambia al llegar la
    forma. Si ningún sentido pasa a menos de 100 m de las dos paradas, se
    queda de parada a parada. Test con una circular; comprobado rompiendo
    el orden y el número de parada.
- **Interurbanos** (2026-12-09). Con su **horario real**, como Metro Ligero y
  Cercanías, no por frecuencia (decisión de Abril): muchos pasan cada 30 o
  60 min, y suponer que se acaba de ir inventaba esperas de una hora.
  - `python -m scripts.precalcular_bus_crtm` lee `backend/data/crtm/` y
    escribe `precalculado/planificador_crtm.json`: 1.629 patrones de 340
    líneas, 49.398 viajes, 2,5 MB (520 KB comprimido). Cada viaje es
    `[salida, perfil, servicio]`; 4.326 perfiles de tiempos compartidos.
  - Volcado del **29-07-2026** (vigente hasta agosto de 2027): el del 17-11
    trae 11 líneas sin viajes. Los horarios pueden haber cambiado desde
    julio; sin comprobar cuántos.
  - `patrones_crtm()` monta los de ayer y hoy: 57.778 viajes en 0,07 s, una
    vez al día (`_patrones_fijos`). Pasillos entre paradas interurbanas
    también (42.672 en total). Moncloa → Majadahonda: 0,13 s.
  - **Fase 2** (hecha): si el CRTM da una llegada de la misma línea y
    sentido (su `destinationStop` está más adelante en el patrón) en la
    parada de subida, se sale a esa hora; lo que se tarda hasta la bajada,
    del viaje del horario más parecido. **No se marca «en vivo»**: no se sabe
    si lo es (ver `metro_client.py`). Medido el 2026-12-09 a las 17:05 en 7
    paradas: solo 3 de 24 llegadas coincidían al segundo con el volcado de
    julio, de −30 min a +6 min; la 152C iba 13 min por delante en tres
    viajes seguidos, que parece un horario cambiado y no tráfico. Por eso se
    prefiere la del CRTM. Moncloa → Majadahonda con el CRTM real: 6,4 s en
    la respuesta completa (su latencia de siempre).
  - **Tiempos optimistas: se tira alto** (decisión de Abril, 2026-12-15:
    «mejor llegar pronto que tarde»). El GTFS alterna perfiles que se
    contradicen con las mismas paradas: el 193 exprés tarda 40 min de Plaza
    de Castilla a San Agustín a las 7:10 y 27 a las 7:15; según Abril, unos
    35 sin tráfico. `_sin_optimistas()` sube cada viaje a la mediana alta de
    los que salen a ±1 h con el mismo patrón y servicio, y nunca baja ninguno:
    2.045 viajes de 94 líneas suben. La mediana y no el más lento porque la
    512 y la 513 mezclan viajes de 13–17 min con otros de 37–40 en la misma
    hora, y no se sabe cuál es el real.
    - **La API del CRTM no sirve de referencia**: siguiendo un viaje por su
      `codIssue` (sí coincide entre paradas), el 193 exprés de las 14:30 daba
      los mismos 33 min del perfil rápido, y paradas fuera de orden (Pol. Ind.
      Norte antes que Sur). Medido el 2026-12-15 a las 14:47.
    - **Límite**: donde todos los viajes de la franja son rápidos, no hay
      con quién comparar. Al 193 exprés le quedan 4 salidas de noche a 27 min.
    - Sin mirar todavía: 4.761 tramos a más de 100 km/h en línea recta, 3.618
      de ellos de la 224.
  - **Los urbanos de otros pueblos** (Aranjuez, Getafe, Alcobendas…; 117
    líneas de 35 municipios): el CRTM las publica en otro GTFS («autobús
    urbano», `357e63c2…`). Desde el 2026-12-17 los genera
    `python -m scripts.precalcular_urbanos` en `planificador_urbanos.json`,
    con el mismo código y los mismos arreglos que el interurbano
    (`precalcular_bus_crtm.precalcular(carpeta)`), y `/ruta` los carga con
    `cargar_urbanos()`. Sus líneas son `CRTM-9__…`, así que la hora de la API
    del CRTM las afina igual: la API ya daba sus llegadas en las mismas
    paradas `par_8_`. Volcado del 05-12-2026: 1.166 viajes sin horas buenas
    van estimados a 232 s/km (más lento que el interurbano, 108). **No está
    Fuenlabrada**: la lleva una empresa municipal, la EMTF.
  - **Los de Fuenlabrada** (2026-12-25, `backend/fuenlabrada.py`): su GTFS solo
    cubre unas dos semanas, así que no se precalcula: se baja al planificar
    (0,4 s, guardado una hora) y a la vez que el horario de Cercanías. Si falla,
    se planifica sin ellos y no se vuelve a probar en un minuto. Su directo trae
    el retraso **en cada parada**, no uno por viaje como Renfe: `retrasos` lleva
    una lista y el patrón, `columnas`, para que un corte no la desplace. Aquí sí
    se dice «en vivo».
  - **Dársenas interurbanas** en `pasillos.csv` (hecho): el GTFS del CRTM
    tiene una parada por isla, no por dársena, y se clasifica por las líneas
    que paran en cada una frente a los libros del CRTM. Dentro (6:00–24:00):
    Moncloa (2), Plaza de Castilla (3), Avenida de América (1) y Plaza
    Elíptica (2). Sin fila, porque ni «por dentro» ni «sal a la calle» es
    claramente cierto: la Estación Sur de Méndez Álvaro y la terminal de
    Aluche (al aire libre, con boca de Metro a la dársena) y la 4070 de
    Príncipe Pío. El resto, en la calle.
  - **Príncipe Pío desviado en el volcado de julio**: la 511, la 522 y otras
    salen de Cuatro Vientos y la 541-548 de Plaza Elíptica, no del
    intercambiador. Parece un desvío por obras; sin comprobar si sigue.
  - **Andar hasta una parada de autobús** (hecho, opción B de Abril): desde
    «aquí» o desde un lugar, a `/ruta` van también las 4 paradas de autobús
    (EMT o interurbano) más cercanas, a menos de 1,5 km, además de las
    estaciones. Cuatro bastan: desde cada una RAPTOR alcanza las de
    alrededor por los pasillos de 300 m. **Privacidad**: las paradas están
    mucho más juntas que las estaciones, así que el servidor sabe mejor
    dónde estás; las 13 páginas de privacidad lo dicen («con un margen de
    unos cientos de metros»; en chino, japonés y coreano, «hasta las calles
    de alrededor», con los caracteres que ya tenían sus fuentes).
  - D1 también para ellos: `formas.json` trae 331 líneas interurbanas.
  - Tests: Moncloa → Majadahonda sale en interurbano a una hora exacta del
    horario (con el reloj fijado a un jueves; comprobado sumando 10 min a los
    viajes), y todas sus paradas y líneas existen en `/paradas` y `/lineas`.

## BiciMAD (rama `feat/bicimad-route-option`, 2026-12-09)

Decisiones de Abril: **nunca como primera opción**; **combinada** con el
transporte (la bici es un tramo más); tiempo **por la red ciclista y, si no,
por la calzada**.

- **Datos**: `python -m scripts.precalcular_bici --cache <carpeta>` baja de
  Overpass las vías de 35 bloques de 0,05° (52 min la primera vez, con un
  bloque que no respondió y hubo que relanzar) y escribe
  `precalculado/bicimad_trayectos.json`: 678 estaciones y ~103.000 trayectos
  de hasta 25 min (1,4 MB, 330 KB comprimido). La lista de estaciones sale del
  catálogo GBFS del día en que se ejecuta: **regenerarlo si BiciMAD abre
  estaciones**.
- **Velocidades: juicio, sin calibrar** (no hay viajes de BiciMAD con los que
  medir): 15 km/h por carril bici, 13 por calle, 11 por avenida sin carril, 10
  por zona peatonal permitida, 4,5 empujando (a contramano, peatonal sin
  permiso). Sin escaleras, autovías ni autopistas; respeta sentidos únicos.
  Sin cuestas. Resultado: mediana 9,5 km/h en línea recta.
- **Dos arreglos del grafo, medidos**: (1) cada estación se engancha a la red
  principal (lo alcanzable desde Sol en los dos sentidos), no al nodo más
  cercano; (2) se puede empujar la bici. Sin ellos, Espalter → Atocha (583 m)
  salía a 20 min por un rodeo de 2 km; los trayectos a menos de 4 km/h en
  línea recta bajaron de 214 a 31 (quedan casos con cuesta o parque, como
  Príncipe Pío → Teleférico).
- **RAPTOR**: la bici no son patrones sino el parámetro `bici` de `raptor()`,
  saltos directos entre estaciones que cuentan como un vehículo, sin espera.
  Como patrones (76.000) RAPTOR tardaba 1,2 s más; así, +0,03–0,07 s. El paso
  lleva patrón `BICIMAD~bici_a>bici_b` y `/ruta` lo crea con `patron_bici()`
  solo para los que se usan.
- **`/ruta`**: segunda pasada con la bici y solo salen, en `rutasBici`, las
  que usan la bici y que ninguna sin bici iguala en hora con igual o menos
  vehículos. Una estación cuenta si tiene **≥ 2 bicis** (para salir) o **≥ 2
  anclajes** (para llegar), del estado GBFS con 30 s de caché (juicio: la
  última bici se la puede llevar otro). Si BiciMAD no responde, `rutasBici`
  sale vacía y lo demás no cambia. Andar hasta una estación de BiciMAD cuesta
  como cualquier cambio de red (240 s más el paseo), que hace de tiempo para
  sacar la bici.
- Ejemplos (2026-12-09, ~20:50): Lavapiés → Tribunal, Metro 20:52 con
  transbordo o bici 20:58 sin transbordos; Plaza de España → Retiro, bici 21:02
  frente a Metro 20:56.
- **Interfaz** (opción B): `rutasConBici()` en `js/ruta-calculo.js` mezcla
  `rutasBici` con `rutas` por hora de llegada y, si la primera es en bici,
  sube la primera sin bici. El tramo se dibuja recto entre las dos
  estaciones (`/ruta` manda su `lat`/`lon`: no están en `/paradas`) y en la
  espina dice los minutos pedaleando en vez de «N paradas». Sin textos nuevos:
  el chip dice «BiciMAD» en todos los idiomas.
- **Pendiente**: la tarjeta dice «1 tren» también para la bici (y para el
  autobús, de antes); no se sabe si el GBFS refleja bicis averiadas
  como disponibles; las cuestas; `CERRAR` BiciMAD como un chip.

## Hora, accesibilidad, Casa y Trabajo (2026-12-23)

Tres ramas encadenadas: `feat/choose-departure-time`, `feat/step-free-routes` y
`feat/home-and-work`. Decisiones de Abril del mismo día.

- **Otra hora**: `/ruta` admite `para` («AAAA-MM-DDTHH:MM», hora de Madrid, hoy
  o mañana) y `llegar`. No usa datos en vivo ni BiciMAD: solo valen para ahora.
  «Llegar antes de» no busca hacia atrás: prueba salidas dentro de las 4 h
  anteriores y se queda, por bisección al minuto, con la última que llega.
  Interfaz: una línea «Salir ahora» bajo los campos, con selectores nativos.
- **Solo estaciones accesibles**: `accesible=true` quita subir, bajar y
  transbordar en las estaciones de Metro y Cercanías que no lo son, y la bici.
  Lo enciende el botón de accesibles del mapa, y la ruta lo dice. Límites: no
  hay datos de las paradas de autobús ni del estado de los ascensores. En el
  móvil el planificador tapa ese botón, así que lleva el suyo junto a la hora
  (`fix/accessible-toggle-in-planner`, 2026-12-24).
- **Casa y Trabajo** (`moom:sitios`): lo primero en las sugerencias de los dos
  campos. Aquí sí se guarda el portal, porque lo pide la persona; las rutas
  recientes siguen sin guardarlo. Se borran en Ajustes.

### Tramos sin servicio (`feat/avoid-suspended-stretches`, 2026-12-23)

Petición de Abril: una línea cortada no debe salir en la ruta, hay que avisar
del corte y dejar usar el tramo a mano, por si el aviso está mal.

- **De dónde sale**: los avisos de Metro del CRTM. `corte_de_metro()` saca el
  tramo solo si se entiende del todo: habla de suspender, de una sola línea y
  de justo dos de sus estaciones. En la duda se enseña el aviso y no se corta
  nada. La fecha de fin sale del texto del aviso; pasada, deja de cortar.
- **Cómo se quita**: el navegador manda `tramos` a `/ruta`, y `cortar_vias()`
  parte la línea por ahí. Los trenes siguen llegando a los dos extremos.
  Reabrirlo es no mandarlo. Dura lo que la visita.
- **Cuándo se avisa**: `/ruta` repite la búsqueda sin el corte y solo dice
  `tramosEvitados` si alguna ruta habría pasado por él.
- **Cercanías** (`feat/avoid-renfe-cuts`, 2026-12-23): `cortes_de_renfe()` saca
  los tramos de los avisos de Renfe, uno por línea. No corta si el aviso habla
  de demoras, de un sentido, de unas horas o de servicio restablecido. Como hay
  semidirectos, `vias_del_tramo()` corta también los saltos que pasan por el
  tramo sin parar en él. Probado con el único corte de Madrid de ese día, la C9
  (Cercedilla – Los Cotos): Renfe lo daba por suspendido y su horario seguía
  trayendo 10 viajes al día. El resto de redacciones de los tests son supuestas.
- **EMT** (`feat/avoid-closed-emt-stops`, 2026-12-24): sus avisos no dan tramos
  cortados. De los 34 de ese día, 2 suprimen una parada, 1 la traslada, 1 la
  recupera, 1 cambia horarios y los demás son «retenciones y modificaciones» en
  unas calles, sin decir qué paradas pierden. Así que solo se quita la parada
  suprimida, para sus líneas y en sus horas (`sin_parada`, `saltar_paradas()`).
  Lo demás se dice: el paso en autobús enlaza los avisos que tiene su línea a
  esa hora. Los interurbanos solo publican un título y no dan para nada.
  Desde el 2026-12-25, `/incidencias` junta dos canales de la EMT: el que viene
  con las llegadas y su GTFS-RT (`backend/emt_avisos.py`). Ese día el segundo
  añadía 7 avisos en curso, casi todos traslados de parada.
- **Límites**: ni los desvíos de autobuses, ni los autobuses sustitutivos (la S10 de Metro, el
  de la C9), que no están en los datos. En los de Renfe se enseña el texto del
  aviso, que es donde se explican. Sin fecha de fin, un corte vale también para
  mañana mientras Renfe lo publique.
- **Estaciones cerradas** (`fix/closed-bernabeu-station`): una estación cerrada
  sin corte de vía no se deduce del aviso, así que va a mano, con su último
  día, en `ESTACIONES_CERRADAS` (`backend/endpoints/ruta.py`). Los trenes pasan
  sin parar y a su puerta se llega en autobús o andando. Hoy solo Santiago
  Bernabéu, hasta el 31-3-2027: es la previsión del CRTM, hay que revisarla.
- **El CRTM se contradice** (2026-12-23, 10:19): su aviso da el tramo por
  cortado y su API en vivo sigue dando trenes de la L10 en Cuzco hacia Puerta
  del Sur y hasta en Santiago Bernabéu. Sin comprobar cuál acierta; se cree al
  aviso, y por eso importa poder reabrir el tramo. El 2026-12-24 (11:28) seguía
  igual. Desde `fix/l10-cut-station-notice`, las fichas de las estaciones del
  tramo lo dicen encima de los tiempos, sin borrarlos.
