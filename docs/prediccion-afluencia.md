# Predicción de afluencia en EMT y Metro de Madrid

## EMT Madrid

EMT publica el total de viajeros por fecha, línea y franja horaria. Para una primera versión de la pantalla de predicción, se puede usar el histórico de la línea 27 y calcular la mediana de viajeros de cada hora para el mismo día de la semana. Cada barra mostraría la afluencia estimada de toda la línea durante esa hora. El gráfico puede destacar la franja con el valor más alto del intervalo mostrado. [Datos abiertos de EMT y diccionario de campos](https://datos.emtmadrid.es/es/dataset/demanda-diaria-viajeros-autobus/resource/07622d4b-6c64-43ea-a398-69134d6128bc)

La pantalla puede mostrar **«Afluencia estimada según el histórico de la línea»** junto al gráfico y **«Próximo bus en 6 min»** cuando la consulta de llegadas para la parada seleccionada devuelva ese valor. La franja **18:00–19:00** del diseño es un ejemplo. El aviso **«+6 min de espera»** requeriría una predicción de espera adicional con su propia referencia de comparación. Los viajeros totales de la línea tampoco permiten calcular cuánta gente hay a bordo de un autobús concreto.

### Viajeros por autobús: cruzar con la oferta

EMT publica también los **autobuses en servicio** por fecha, línea y hora (`Linea;FechaSer;TipoDiaMo;CodFranja;NumCCReal`), con el tipo de día (`LA`, `SA`, `FE`). [Oferta de autobuses diaria](https://datos.emtmadrid.es/dataset/oferta-de-autobuses-diaria)

Dividir viajeros entre autobuses da un índice de **lo cargada que va la línea**, que el total no enseña. Línea 27, mediana de laborables de enero a junio de 2026:

| Hora | Viajeros | Autobuses | Viajeros por autobús |
| --- | --- | --- | --- |
| 08h | 2.921 | 24 | 124 |
| 10h | 1.356 | 18 | 78 |
| 13h | 1.810 | 16 | 111 |
| 18h | 1.834 | 16 | 111 |
| 22h | 401 | 9 | 45 |

A las 10h va más holgada que a las 13h aunque haya menos viajeros, porque se retiran autobuses.

Comprobado sobre los CSV el 2026-12-05:

- El CSV de demanda **sí** trae franja horaria (`Fecha;Linea;Franja;TotalViajeros`), con datos hasta el 2026-09-30. La oferta llega hasta el 2026-08-31.
- Las franjas `M00`–`M05` de la demanda y las `CodFranja` 24 a 30 de la oferta son la madrugada que pertenece al día de servicio anterior (búhos).
- La oferta empieza con una línea en blanco antes de la cabecera.
- Los códigos de línea coinciden con los del GTFS: las 236 líneas de `lineas.json` están en el CSV (`027` es `EMT-027`).
- El verano pesa mucho. A las 8h de un laborable, la 27 va de 1.257 a 3.401 viajeros entre los percentiles 10 y 90. Por eso se descartan julio y agosto.
- `TotalViajeros` son validaciones al subir: no distingue sentido ni tramo, y no es gente a bordo.

### La beta en moom

**Qué se mide.** Viajeros por autobús: las subidas de la línea en una hora entre los autobuses que circularon. Las dos cifras son reales, y cuadran en el 95 % de las horas de 2023–2025 (el resto es octubre de 2025, que la EMT no publicó). Son subidas por autobús y hora, no gente a bordo.

**Cómo se predice.** Lo decidió un backtest: predecir cada hora de 2025 con 2023–2024, en las 30 líneas con más viajeros.

| Método | Error mediano | Nochebuena y Nochevieja |
| --- | --- | --- |
| Mes | 13 % | 93 % |
| Semana ±1 | 13 % (12 % en laborables y diciembre) | 55 % |
| Mismo día de la semana, hace 52 y 104 semanas | 15 % | 26 % |
| Misma fecha | 25 % | 19 % |

- **Día normal:** su semana ISO y las vecinas (una a cada lado en laborables, dos en sábados y domingos, que tienen un solo día por semana), mismo tipo de día, datos de 2023–2025.
- **Día especial:** el mismo evento en otros años, no la misma fecha. Son los festivos oficiales del [calendario laboral del Ayuntamiento](https://datos.madrid.es/dataset/300082-0-calendario_laboral) (los traslados cuentan como la fiesta original), Nochebuena, Nochevieja, el 5 de enero, de lunes a miércoles santo, el lunes de Pascua, los puentes, el Orgullo y el Maratón.
- **Orgullo y Maratón:** sus fechas van a mano en `backend/data/ajustes_afluencia/eventos.csv`. La agenda abierta de esMadrid (datos.madrid.es 300028) devuelve la web en vez del XML.
- **Niveles:** tranquila, normal y concurrida, por terciles de las horas normales de la propia línea.

**Los cortes vacían los autobuses.** En las líneas del centro, la tarde del Orgullo baja un 33–37 %, la mañana del Maratón un 60–71 % y la tarde de la cabalgata un 46–53 %. Las calles se cortan y las líneas se desvían. Por eso el panel enseña primero un aviso de la EMT en curso que mencione la línea, luego la nota del evento y después el nivel.

**Descartado:** Black Friday (+36 %, −5 %, +33 %: no se repite) y las rarezas de junio y julio de 2025 (+25–33 %, causa sin comprobar).

**Piezas:**

- `python -m scripts.precalcular_afluencia [--cache carpeta]` baja todo de los portales y escribe `backend/data/precalculado/afluencia/` (un JSON por línea y `_calendario.json`, 5,9 MB en total). Usa unos 2 GB de memoria durante 30 s.
- La oferta de autobuses viene en cuatro formatos según el mes: `;` con fecha ISO, `;` con `dd/mm/aaaa`, ancho fijo con pie de SQL Server, y con BOM o sin él.
- `GET /linea/{id}/afluencia?fecha=AAAA-MM-DD` devuelve las 31 horas de servicio del día, la madrugada del anterior (búhos), los umbrales, el perfil usado y el evento.
- El bloque «Afluencia · beta» de la vista de una línea de la EMT tiene, por este orden: aviso, titular, selector de día, barras que se pueden tocar, leyenda, sugerencia de una hora más tranquila y nota.

## Metro de Madrid

| Dato | Disponibilidad documentada |
| --- | --- |
| Demanda de toda la red | El CRTM publica datos provisionales mensuales desde 2020 y diarios desde 2023. [Ficha oficial](https://datos.comunidad.madrid/dataset/spacm_evolucion_demanda_transporte) |
| Entradas por fecha, hora y estación | Metro registra la estación y la hora de las validaciones. No se localizó un CSV o API pública con el histórico horario de toda la red. [Metodología oficial de validaciones](https://www.bocm.es/boletin/CM_Orden_BOCM/2020/11/17/BOCM-20201117-52.PDF#page=18) |
| Perfiles horarios de estaciones concretas | Hay estudios puntuales. En Conde de Casal, el pico de un laborable típico fue de 8:00 a 9:00, con aproximadamente el 13,5 % de las entradas y salidas del día. El perfil se elaboró con datos de 2012. [Estudio oficial, pág. 23](https://www.comunidad.madrid/transparencia/sites/default/files/regulation/documents/estudio_de_movilidad_accesibilidad_y_trafico.pdf#page=23) |
| Ocupación de estaciones y trenes | En 2021 Metro documentó niveles de ocupación de estaciones en tiempo real con un histórico de 45 minutos, y estimaciones de ocupación de trenes por franja, estación, sentido y tramo basadas en días anteriores. [Comunicado de 2021](https://www.comunidad.madrid/noticias/2021/02/02/incluimos-app-metro-informacion-grado-ocupacion-trenes) |
| Ocupación por vagón medida con sensores | Metro lanzó esta función en la línea 5 en 2023 con actualizaciones cada 15 segundos. La cobertura actual queda por verificar. No se localizó una API pública documentada para integrar estos datos. [Comunicado de 2023](https://www.comunidad.madrid/noticias/2023/09/24/comunidad-madrid-estrena-herramienta-digital-anticipa-temperatura-ocupacion-trenes-viajeros-metro) |

Para extender la gráfica a Metro, se puede solicitar un **CSV con validaciones de entrada agregadas por fecha, hora y estación** a Metro de Madrid o al CRTM. Ese fichero serviría para estimar la afluencia de entrada. Una predicción de ocupación a bordo requiere datos de tren o vagón con tramo, sentido y hora. [Solicitud de acceso a información pública](https://sede.comunidad.madrid/comunicaciones-declaraciones/acceso-informacion-publica)

### Búsqueda del 2026-12-05

No hay datos públicos por línea, estación y hora, ni de Metro ni del interurbano:

- El portal del CRTM y el de la Comunidad solo publican la demanda **por modo** (Metro, EMT, carretera, Cercanías), diaria y mensual y provisional. El [Observatorio de la Demanda](https://data-crtm.opendata.arcgis.com/) es un cuadro de mando sobre esos mismos datos. Buscar «validaciones» o «afluencia» en los dos portales no devuelve nada.
- La ocupación de la app de Metro sigue sin API pública, y solo consta en la línea 5 desde 2023.
- Para el interurbano tampoco hay validaciones por línea. Habría que pedirlas al CRTM igual que las de Metro.
