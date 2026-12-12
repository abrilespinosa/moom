# Incorporación de BiciMAD a Moom

Investigación del 7 de diciembre de 2026. **Es viable incorporar estaciones, bicicletas y anclajes disponibles** mediante el feed público de EMT. La primera versión propuesta incluye una capa de mapa, búsqueda por nombre, dirección o número, «Cerca de ti» y una ficha de disponibilidad. Permitiría decidir si hay una bici cerca y consultar una base de destino mientras se espera al bus, al metro o a Cercanías.

## Datos comprobados

EMT publica GBFS 2.3. El índice y los ficheros de catálogo y disponibilidad respondieron sin credenciales. Ambos devuelven toda la red, por lo que una actualización cubre todas las estaciones visibles. [Catálogo de EMT](https://datos.emtmadrid.es/en/dataset/gbfs-general-bikeshare-feed-specification-de-bicimad) · [Índice GBFS](https://madrid.publicbikesystem.net/customer/gbfs/v2/gbfs.json)

| Comprobación | Resultado en la muestra |
| --- | --- |
| Catálogo y disponibilidad | 679 estaciones en cada fichero, con coincidencia completa por `station_id`. |
| Operación | 666 permitían retirar y devolver. 13 figuraban fuera de servicio. |
| Cobertura | Incluía estaciones de Pozuelo y una marcada como virtual (Parking Recoletos). El fichero de regiones venía vacío. |
| Tamaño sin comprimir | 562 KB de catálogo y 291 KB de disponibilidad. Parte del tamaño del catálogo corresponde a geometrías de estación. |
| Alquiler | El campo `rental_uris` venía vacío en las 679 estaciones. |

[Catálogo de estaciones](https://madrid.publicbikesystem.net/customer/gbfs/v2/es/station_information) · [Disponibilidad](https://madrid.publicbikesystem.net/customer/gbfs/v2/es/station_status) · [BiciMAD en Pozuelo](https://www.bicimad.com/en/node/65)

En dos lecturas separadas por unos 20 segundos avanzó la fecha global `last_updated` y cambiaron los recuentos de seis estaciones. El `last_reported` de todas las estaciones se mantuvo fijo y llevaba varias horas de antigüedad. Para la ficha, mostrar la fecha global como «Feed actualizado hace…» y conservar ambas marcas para diagnóstico. Queda por medir el desfase entre los recuentos publicados y la app oficial en distintas franjas. [Disponibilidad](https://madrid.publicbikesystem.net/customer/gbfs/v2/es/station_status) · [Frescura en GBFS](https://gbfs.org/documentation/data-quality/)

La ficha debe distinguir «0 bicis», «0 anclajes libres», «No admite devoluciones» y «Disponibilidad desconocida». Usar `is_installed`, `is_renting` e `is_returning` para interpretar el estado operativo. BiciMAD contempla devoluciones fuera del anclaje en determinadas condiciones cuando una base está llena, por lo que el recuento de anclajes libres solo describe los anclajes físicos disponibles. [Guía de BiciMAD](https://www.bicimad.com/index.php/bicimad) · [Especificación GBFS](https://old.gbfs.org/specification/)

## Propuesta de integración

1. **FastAPI.** Servir un catálogo reducido y el estado en rutas del propio dominio, por ejemplo `/api/bicimad/estaciones` y `/api/bicimad/disponibilidad`. Unir por `station_id`, usar un prefijo `bicimad:` en los identificadores de Moom y conservar el número comercial para mostrar y buscar. Cachear el catálogo durante más tiempo que el estado. El estado observado declaraba `ttl: 1` y una cabecera HTTP de 15 segundos. Evaluar un refresco en pantalla de 15–30 segundos y una caché corta compartida en Vercel. [Backend actual](../backend/main.py) · [Caché de Vercel](https://vercel.com/docs/caching/cache-control-headers)
2. **Mapa, buscador y cercanía.** Activar la capa y sus peticiones desde el filtro BiciMAD. Reutilizar la lógica de visibilidad de Leaflet y calcular la cercanía exacta en el navegador. Las peticiones al proveedor pueden ser idénticas para todas las visitas, sin coordenadas del usuario. [Frontend actual](../frontend/app.js) · [Principios de producto](../PRODUCT.md)
3. **Ficha de estación.** Mostrar primero las bicis y los anclajes libres, con las restricciones de retirada y devolución cuando correspondan. Si falla el refresco, conservar el último dato de la sesión con su antigüedad. Cubrir los estados en español, inglés y francés y verificar el uso con teclado y en móvil. [Textos del frontend](../frontend/textos.js)

La estimación preliminar es de **3–5 días** para esta primera versión, incluidas las comprobaciones en móvil, con teclado y en una vista previa de Vercel. Favoritos y sugerencias de estaciones próximas a intercambiadores pueden añadirse después. Las rutas combinadas requieren un motor de rutas ciclistas además del planificador de Metro. El alta, pago y desbloqueo se gestionan en el servicio oficial mediante la app y MPass. [Planificador de Metro](../backend/planificador_metro.py) · [BiciMAD](https://www.bicimad.com/)

## Comprobaciones antes de publicar

- [ ] Comparar recuentos y estados con la app oficial en varias estaciones y franjas horarias. Incluir una estación virtual, una llena y una fuera de servicio.
- [ ] Comprobar en una vista previa de Vercel la conectividad al feed, el comportamiento de la caché y el arranque de Moom cuando BiciMAD falla.
- [ ] Verificar que la ficha distingue datos antiguos, datos ausentes, cero bicis, cero anclajes y restricciones operativas.
- [ ] Confirmar las condiciones de reutilización y documentar la atribución. EMT etiqueta el GBFS como **Creative Commons Non-Commercial**. El portal municipal enlaza además al acuerdo general de EMT, cuyo texto quedó pendiente de consultar. Mantener la licencia de los datos diferenciada del MIT del código y revisar los permisos antes de cualquier uso comercial. [Licencia del recurso](https://datos.emtmadrid.es/dataset/gbfs-general-bikeshare-feed-specification-de-bicimad/resource/7cd28a02-3c91-4f06-81f8-edaa13cdd789) · [Ficha municipal](https://datos.madrid.es/dataset/900021-0-bicimad-gbfs)
