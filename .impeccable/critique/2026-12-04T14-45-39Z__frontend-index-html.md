---
target: frontend (marca nueva)
total_score: 27
max_score: 40
na_heuristics: 
p0_count: 1
p1_count: 3
timestamp: 2026-12-04T14-45-39Z
slug: frontend-index-html
---
Method: dual-agent (A: design review · B: detector + browser)

## Design Health Score: 27/40 (Acceptable, upper band). Antes 22/40 (2026-09-02).
| # | Heurística | Nota | Problema |
|---|---|---|---|
| 1 | Estado del sistema | 3 | Frescura existe; «Llegando» con píldora «1 min» debajo parece contradictorio |
| 2 | Mundo real | 3 | Sentido de línea sin «hacia»; «Casa De América» |
| 3 | Control | 3 | Planificador roba el foco al abrir |
| 4 | Consistencia | 2 | «Volver»/«Volver a buscar»; dos estilos de control segmentado; flecha nativa del datalist |
| 5 | Prevención de errores | 3 | «No te da tiempo» |
| 6 | Reconocer > recordar | 3 | Favoritos, recientes, chips |
| 7 | Flexibilidad | 3 | Enlaces por vista, teclado |
| 8 | Minimalismo | 2 | Móvil: banda + Volver + ficha antes del dato |
| 9 | Recuperación | 3 | Aviso de conexión conserva datos |
| 10 | Ayuda | 2 | ♿ sin etiqueta visible |

## Prioridades
- [P0] Principio 6 roto en móvil: primera llegada al ~83% de la pantalla (parada y estación).
- [P1] El planificador enfoca el destino aunque ya esté calculado: abre teclado y datalist encima del resultado (app.js ~4559).
- [P1] «Llegando» pesa menos que «1 min» (.es-texto 18px vs 26px) y la píldora sin etiqueta lo contradice.
- [P1] Datos de APIs (destino, nombres de línea y parada, mensaje) entran en innerHTML sin escapar (app.js 868, 1517/1520, 1598, 1715, 1943/1950).
- [P2] Vista de línea no dibuja la línea en el mapa.
- [P2] Accesibilidad pendiente: estrella vacía 2,1:1; mostrarVista no mueve foco ni anuncia; títulos de vista no son encabezados; chips de línea pulsables de 24px.

## Detector
15 hallazgos (5 avisos, 10 orientativos). Reales: jerarquía tipográfica plana (14 tamaños en style.css, pasos de 1px); tarjeta anidada .horarios-aviso dentro de #horarios-linea. Falsos positivos: broken-image (#icono-parada-actual lo rellena app.js), nested-cards #panel. Inter marcada como fuente común: elección deliberada (autoalojada por privacidad). En el navegador solo se pudo escanear la concha vacía (CORS en el puerto de prueba).
