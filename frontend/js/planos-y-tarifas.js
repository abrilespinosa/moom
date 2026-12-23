// --- PLANOS Y TARIFAS ---
//
// Información de referencia: lo que no cambia cada diez segundos pero hace
// falta justo cuando no te sabes la red o no sabes qué billete comprar.
//
// TODO SON ENLACES, no copias. Los planos son PDF de entre 1,6 y 6,2 MB y
// pertenecen a Metro y al CRTM: rehospedarlos sería un problema de derechos y
// además obligaría a rehacerlo con cada versión nueva. Se enlaza a los
// canales oficiales, que ya están declarados en la página de privacidad.
//
// EL PESO SE DICE SIEMPRE. Seis megas en la calle, con datos móviles, no es
// un detalle: es la diferencia entre abrirlo y arrepentirse. Medido con curl,
// no estimado.
//
// OJO con los nombres de archivo: "planometrocartografico_mar2026.pdf" lleva
// la fecha dentro, así que ese enlace caducará cuando publiquen el siguiente.
// Los otros dos tienen nombre estable. Si uno deja de responder, el arreglo
// es ir a la página de planos de Metro y coger la URL nueva.
const PLANOS = [
  {
    titulo: { es: "Plano de Metro y Metro Ligero", en: "Metro and Light Rail map", fr: "Plan du Metro et du Metro Ligero", it: "Mappa di Metro e Metro Ligero", pt: "Mapa do Metro e do Metro Ligero", de: "Netzplan für Metro und Metro Ligero", "zh-Hans": "Metro 和 Metro Ligero 线路图", pl: "Mapa Metro i Metro Ligero", ja: "Metro・Metro Ligero路線図", nl: "Kaart van Metro en Metro Ligero", ko: "Metro 및 Metro Ligero 노선도", ro: "Harta Metro și Metro Ligero", ar: "خريطة Metro وMetro Ligero", ca: "Plànol de Metro i Metro Ligero", eu: "Metro eta Metro Ligero sareen mapa", gl: "Mapa de Metro e Metro Ligero", el: "Χάρτης Metro και Metro Ligero", sv: "Karta över Metro och Metro Ligero", uk: "Карта Metro та Metro Ligero", bg: "Карта на метрото и лекия метротрамвай", fil: "Mapa ng Metro at Metro Ligero", tr: "Metro ve Metro Ligero haritası", ru: "Схема метро и Metro Ligero", hu: "A Metro és a Metro Ligero térképe", cs: "Mapa Metro a Metro Ligero", da: "Kort over Metro og Metro Ligero", nb: "Kart over Metro og Metro Ligero", fi: "Metron ja Metro Ligeron kartta" },
    detalle: { es: "El esquemático de toda la red, con las zonas tarifarias", en: "Diagram of the whole network, with the fare zones", fr: "Le schéma de tout le réseau, avec les zones tarifaires", it: "Schema di tutta la rete, con le zone tariffarie", pt: "Esquema de toda a rede, com as zonas tarifárias", de: "Das gesamte Netz mit den Tarifzonen", "zh-Hans": "全网示意图，标有票价分区", pl: "Schemat całej sieci ze strefami taryfowymi", ja: "運賃ゾーン付きの全体路線図", nl: "Schema van het hele netwerk, met de tariefzones", ko: "요금 구역이 표시된 전체 노선도", ro: "Schema întregii rețele, cu zonele tarifare", ar: "مخطط الشبكة بالكامل مع مناطق التعرفة", ca: "Esquema de tota la xarxa amb les zones tarifàries", eu: "Sare osoaren eskema, tarifa-eremuekin", gl: "Esquema de toda a rede coas zonas tarifarias", el: "Το σχηματικό ολόκληρου του δικτύου, με τις τιμολογιακές ζώνες", sv: "Schemat för hela nätverket, med tariffzonerna", uk: "Схема всієї мережі з тарифними зонами", bg: "Схема на цялата мрежа с тарифните зони", fil: "Diagram ng buong network, kasama ang mga zone ng pamasahe", tr: "Tüm ağın şeması, ücret bölgeleriyle birlikte", ru: "Схема всей сети с тарифными зонами", hu: "A teljes hálózat sematikus térképe, díjzónákkal", cs: "Schéma celé sítě s tarifními zónami", da: "Diagram over hele nettet med takstzoner", nb: "Skjematisk kart over hele nettet med takstsoner", fi: "Kaavio koko verkosta ja maksuvyöhykkeistä" },
    peso: "PDF · 6,2 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/planoesquematico_0.pdf",
  },
  {
    titulo: { es: "Plano de Metro sobre callejero", en: "Metro map on the street map", fr: "Plan du Metro sur le plan des rues", it: "Mappa del Metro su stradario", pt: "Mapa do Metro sobre a rede de ruas", de: "Metroplan mit Stadtkarte", "zh-Hans": "Metro 街道线路图", pl: "Metro na planie miasta", ja: "市街地図付きMetro路線図", nl: "Metrokaart op de plattegrond", ko: "시가지 지도 위의 Metro 노선도", ro: "Harta Metro pe planul străzilor", ar: "خريطة Metro فوق خريطة الشوارع", ca: "Plànol de Metro sobre el mapa de carrers", eu: "Metroaren mapa kale-planoan", gl: "Mapa de Metro sobre o rueiro", el: "Χάρτης Metro με οδικό δίκτυο", sv: "Metro på gatukartan", uk: "Схема Metro на карті вулиць", bg: "Карта на метрото върху уличната карта", fil: "Mapa ng Metro sa mapa ng mga kalye", tr: "Sokak haritası üzerinde Metro", ru: "Метро на карте улиц", hu: "Metro az utcatérképen", cs: "Metro na mapě ulic", da: "Metro på gadekortet", nb: "Metro på gatekartet", fi: "Metro katukartalla" },
    detalle: { es: "Las mismas líneas, pero situadas sobre el mapa de la ciudad", en: "The same lines, placed on the city map", fr: "Les mêmes lignes, placées sur le plan de la ville", it: "Le stesse linee sulla mappa della città", pt: "As mesmas linhas sobre o mapa da cidade", de: "Dieselben Linien auf dem Stadtplan", "zh-Hans": "在城市地图上标出相同线路", pl: "Te same linie na mapie ulic", ja: "同じ路線を市街地図上に表示", nl: "Dezelfde lijnen op de stadsplattegrond", ko: "같은 노선을 시가지 지도에 표시", ro: "Aceleași linii pe harta orașului", ar: "الخطوط نفسها على خريطة المدينة", ca: "Les mateixes línies situades al mapa de la ciutat", eu: "Linea berak, hiriko mapan kokatuta", gl: "As mesmas liñas sobre o mapa da cidade", el: "Οι ίδιες γραμμές, αλλά βρίσκονται στον χάρτη της πόλης", sv: "Samma linjer, men ligger på stadskartan", uk: "Ті самі лінії, але розташовані на карті міста", bg: "Същите линии, разположени върху картата на града", fil: "Ang parehong mga linya, nakalagay sa mapa ng lungsod", tr: "Aynı hatlar, şehir haritası üzerinde", ru: "Те же линии, но на карте города", hu: "Ugyanazok a vonalak, a város térképén", cs: "Stejné linky, ale na mapě města", da: "De samme linjer, men på bykortet", nb: "De samme linjene, men på bykartet", fi: "Samat linjat kaupungin kartalla" },
    peso: "PDF · 3,6 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/planometrocartografico_mar2026.pdf",
  },
  {
    titulo: { es: "Plano turístico", en: "Tourist map", fr: "Plan touristique", it: "Mappa turistica", pt: "Mapa turístico", de: "Touristenplan", "zh-Hans": "旅游地图", pl: "Mapa turystyczna", ja: "観光マップ", nl: "Toeristenkaart", ko: "관광 지도", ro: "Hartă turistică", ar: "خريطة سياحية", ca: "Plànol turístic", eu: "Mapa turistikoa", gl: "Mapa turístico", el: "Τουριστικός χάρτης", sv: "Turistkarta", uk: "Туристична карта", bg: "Туристическа карта", fil: "Mapa para sa turista", tr: "Turist haritası", ru: "Туристическая карта", hu: "Turistatérkép", cs: "Turistická mapa", da: "Turistkort", nb: "Turistkart", fi: "Turistikartta" },
    detalle: { es: "Con los museos y las zonas de interés señalados", en: "With museums and places of interest marked", fr: "Avec les musées et les lieux d’intérêt indiqués", it: "Con musei e luoghi di interesse segnalati", pt: "Com museus e locais de interesse assinalados", de: "Mit Museen und Sehenswürdigkeiten", "zh-Hans": "标有博物馆和景点", pl: "Z zaznaczonymi muzeami i atrakcjami", ja: "美術館や観光スポットを掲載", nl: "Met musea en bezienswaardigheden", ko: "박물관과 명소 표시", ro: "Cu muzee și obiective turistice marcate", ar: "توضح المتاحف والأماكن السياحية", ca: "Amb els museus i els punts d’interès assenyalats", eu: "Museoak eta interesguneak markatuta", gl: "Cos museos e lugares de interese sinalados", el: "Με ενδεικνυόμενα μουσεία και περιοχές ενδιαφέροντος", sv: "Med museer och intresseområden angivna", uk: "Із зазначенням музеїв та цікавих місць", bg: "С отбелязани музеи и забележителности", fil: "May marka ng mga museo at pasyalan", tr: "Müzeler ve ilgi çekici yerler işaretli", ru: "С отмеченными музеями и достопримечательностями", hu: "A múzeumok és látnivalók jelölésével", cs: "S vyznačenými muzei a zajímavými místy", da: "Med museer og seværdigheder markeret", nb: "Med museer og severdigheter markert", fi: "Museot ja nähtävyydet merkittyinä" },
    peso: "PDF · 1,6 MB",
    url: "https://www.metromadrid.es/sites/default/files/web/planos/Planoturistico.pdf",
  },
  {
    titulo: { es: "Planos de autobuses urbanos (EMT)", en: "City bus maps (EMT)", fr: "Plans des bus urbains (EMT)", it: "Mappe dei bus urbani (EMT)", pt: "Mapas dos autocarros urbanos (EMT)", de: "Stadtbuspläne (EMT)", "zh-Hans": "市区公交线路图（EMT）", pl: "Mapy autobusów miejskich (EMT)", ja: "市内バス路線図（EMT）", nl: "Kaarten van de stadsbussen (EMT)", ko: "시내버스 노선도 (EMT)", ro: "Hărți ale autobuzelor urbane (EMT)", ar: "خرائط حافلات المدينة (EMT)", ca: "Plànols d’autobusos urbans (EMT)", eu: "Hiriko autobusen mapak (EMT)", gl: "Mapas de autobuses urbanos (EMT)", el: "Χάρτες αστικών λεωφορείων (EMT)", sv: "Kartor över stadsbussar (EMT)", uk: "Схеми міських автобусів (EMT)", bg: "Карти на градските автобуси (EMT)", fil: "Mga mapa ng bus sa lungsod (EMT)", tr: "Şehir içi otobüs haritaları (EMT)", ru: "Схемы городских автобусов (EMT)", hu: "Városi buszok térképei (EMT)", cs: "Mapy městských autobusů (EMT)", da: "Kort over bybusser (EMT)", nb: "Kart over bybusser (EMT)", fi: "Kaupunkibussien kartat (EMT)" },
    detalle: { es: "La red de la EMT, en la web del Consorcio", en: "The EMT network, on the Consorcio's website", fr: "Le réseau de l’EMT, sur le site du Consorcio", it: "La rete EMT sul sito del Consorcio", pt: "A rede da EMT, no site do Consorcio", de: "Das EMT-Netz auf der Website des Consorcio", "zh-Hans": "马德里交通联盟网站上的 EMT 公交网络", pl: "Sieć EMT na stronie Consorcio", ja: "ConsorcioのサイトにあるEMT路線網", nl: "Het EMT-netwerk op de website van Consorcio", ko: "Consorcio 웹사이트의 EMT 노선망", ro: "Rețeaua EMT, pe site-ul Consorcio", ar: "شبكة EMT على موقع Consorcio", ca: "La xarxa de l’EMT al web del Consorcio", eu: "EMTren sarea Consorcio erakundearen webgunean", gl: "A rede da EMT na web do Consorcio", el: "Το δίκτυο EMT, στον ιστότοπο της Κοινοπραξίας", sv: "EMT-nätverket, på konsortiets webbplats", uk: "Мережа ЕМТ на сайті Консорціуму", bg: "Мрежата на EMT на сайта на Consorcio", fil: "Ang network ng EMT, sa website ng Consorcio", tr: "EMT ağı, Consorcio’nun web sitesinde", ru: "Сеть EMT на сайте Consorcio", hu: "Az EMT hálózata a Consorcio weboldalán", cs: "Síť EMT na webu Consorcia", da: "EMT’s net på Consorcios websted", nb: "Nettet til EMT på Consorcios nettsted", fi: "EMT:n verkko Consorcion sivustolla" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/autobuses-emt/planos/",
  },
  {
    titulo: { es: "Planos de autobuses interurbanos", en: "Intercity bus maps", fr: "Plans des bus interurbains", it: "Mappe dei bus extraurbani", pt: "Mapas dos autocarros interurbanos", de: "Regionalbuspläne", "zh-Hans": "城际公交线路图", pl: "Mapy autobusów podmiejskich", ja: "郊外バス路線図", nl: "Kaarten van de streekbussen", ko: "광역버스 노선도", ro: "Hărți ale autobuzelor interurbane", ar: "خرائط حافلات الضواحي", ca: "Plànols d’autobusos interurbans", eu: "Hiriarteko autobusen mapak", gl: "Mapas de autobuses interurbanos", el: "Χάρτες υπεραστικών λεωφορείων", sv: "Kartor över regionbussar", uk: "Схеми міжміських автобусів", bg: "Карти на междуградските автобуси", fil: "Mga mapa ng bus na interurbano", tr: "Bölgesel otobüs haritaları", ru: "Схемы пригородных автобусов", hu: "Helyközi buszok térképei", cs: "Mapy příměstských autobusů", da: "Kort over regionalbusser", nb: "Kart over regionbusser", fi: "Seutubussien kartat" },
    detalle: { es: "Los verdes, los que salen de Madrid", en: "The green buses that leave Madrid", fr: "Les bus verts qui sortent de Madrid", it: "I bus verdi che escono da Madrid", pt: "Os verdes, que saem de Madrid", de: "Die grünen Busse, die aus Madrid hinausfahren", "zh-Hans": "驶出马德里市区的绿色公交车", pl: "Zielone autobusy kursujące poza Madryt", ja: "マドリード市外へ向かう緑色のバス", nl: "De groene bussen die Madrid uit rijden", ko: "마드리드 시외로 가는 초록색 버스", ro: "Autobuzele verzi care ies din Madrid", ar: "الحافلات الخضراء التي تتجه خارج مدريد", ca: "Els autobusos verds que surten de Madrid", eu: "Madrildik irteten diren autobus berdeak", gl: "Os autobuses verdes que saen de Madrid", el: "Οι πράσινοι, αυτοί που φεύγουν από τη Μαδρίτη", sv: "De gröna, de som lämnar Madrid", uk: "Зелені, ті, хто покидає Мадрид", bg: "Зелените автобуси, които излизат от Мадрид", fil: "Ang mga berdeng bus na lumalabas ng Madrid", tr: "Yeşil olanlar, Madrid dışına çıkanlar", ru: "Зелёные, которые выезжают из Мадрида", hu: "A zöldek, amelyek elhagyják Madridot", cs: "Zelené, které vyjíždějí z Madridu", da: "De grønne, der kører ud af Madrid", nb: "De grønne, som kjører ut av Madrid", fi: "Vihreät bussit, jotka lähtevät Madridista" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/autobuses-interurbanos/planos/",
  },
  {
    titulo: { es: "Plano de Cercanías", en: "Cercanías commuter rail map", fr: "Plan des trains de banlieue Cercanías", it: "Mappa di Cercanías", pt: "Mapa de Cercanías", de: "Cercanías-Netzplan", "zh-Hans": "Cercanías 线路图", pl: "Mapa Cercanías", ja: "Cercanías路線図", nl: "Kaart van Cercanías", ko: "Cercanías 노선도", ro: "Harta Cercanías", ar: "خريطة Cercanías", ca: "Plànol de Cercanías", eu: "Cercanías sarearen mapa", gl: "Mapa de Cercanías", el: "Χάρτης Cercanías", sv: "Karta över Cercanías", uk: "Карта Cercanías", bg: "Карта на крайградските влакове Cercanías", fil: "Mapa ng tren na Cercanías", tr: "Cercanías haritası", ru: "Схема Cercanías", hu: "A Cercanías térképe", cs: "Mapa Cercanías", da: "Kort over Cercanías", nb: "Kart over Cercanías", fi: "Cercanías-kartta" },
    detalle: { es: "La red de trenes de cercanías de Renfe", en: "Renfe's commuter rail network", fr: "Le réseau de trains de banlieue de la Renfe", it: "La rete ferroviaria suburbana di Renfe", pt: "A rede de comboios suburbanos da Renfe", de: "Das Nahverkehrsnetz von Renfe", "zh-Hans": "Renfe 市郊铁路网络", pl: "Sieć kolei podmiejskiej Renfe", ja: "Renfeの近郊鉄道網", nl: "Het voorstadsspoornet van Renfe", ko: "Renfe의 통근 철도 노선망", ro: "Rețeaua feroviară suburbană Renfe", ar: "شبكة قطارات الضواحي التابعة لـ Renfe", ca: "La xarxa ferroviària de rodalia de Renfe", eu: "Renferen aldiriko tren-sarea", gl: "A rede de trens de proximidade de Renfe", el: "Το δίκτυο προαστιακών τρένων Renfe", sv: "Renfes pendeltågsnät", uk: "Мережа приміських поїздів Renfe", bg: "Мрежата на крайградските влакове на Renfe", fil: "Ang network ng commuter na tren ng Renfe", tr: "Renfe’nin banliyö treni ağı", ru: "Сеть пригородных поездов Renfe", hu: "A Renfe elővárosi vasúthálózata", cs: "Síť příměstských vlaků Renfe", da: "Renfes net af nærbanetog", nb: "Lokaltognettet til Renfe", fi: "Renfen lähijunaverkko" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/cercanias-renfe/planos/",
  },
  {
    titulo: { es: "Planos por municipio", en: "Maps by town", fr: "Plans par commune", it: "Mappe per comune", pt: "Mapas por município", de: "Pläne nach Gemeinde", "zh-Hans": "各市镇交通图", pl: "Mapy według gmin", ja: "自治体別の路線図", nl: "Kaarten per gemeente", ko: "지자체별 노선도", ro: "Hărți pe localități", ar: "خرائط حسب البلدية", ca: "Plànols per municipi", eu: "Mapak udalerrika", gl: "Mapas por concello", el: "Χάρτες ανά δήμο", sv: "Kartor per kommun", uk: "Карти за муніципалітетами", bg: "Карти по общини", fil: "Mga mapa ayon sa bayan", tr: "Belediyelere göre haritalar", ru: "Карты по муниципалитетам", hu: "Térképek településenként", cs: "Mapy podle obcí", da: "Kort efter kommune", nb: "Kart etter kommune", fi: "Kartat kunnittain" },
    detalle: { es: "El transporte de un municipio concreto, en un solo plano", en: "Transport in one town, on a single map", fr: "Les transports d’une commune, sur un seul plan", it: "I trasporti di un comune su un’unica mappa", pt: "Os transportes de cada município num só mapa", de: "Der Nahverkehr einer Gemeinde auf einem einzigen Plan", "zh-Hans": "一张图查看某个市镇的公共交通", pl: "Transport w danej gminie na jednej mapie", ja: "自治体ごとの公共交通を1枚の地図に掲載", nl: "Het openbaar vervoer in een gemeente op één kaart", ko: "한 장의 지도에서 지자체별 대중교통 보기", ro: "Transportul din fiecare localitate pe o singură hartă", ar: "النقل العام في البلدية على خريطة واحدة", ca: "El transport de cada municipi en un sol plànol", eu: "Udalerri bakoitzeko garraioa mapa bakarrean", gl: "O transporte de cada concello nun só mapa", el: "Οι συγκοινωνίες κάθε δήμου σε έναν χάρτη", sv: "Kommunens kollektivtrafik på en karta", uk: "Увесь транспорт муніципалітету на одній карті", bg: "Транспортът на една община на една карта", fil: "Ang transportasyon ng isang bayan, sa iisang mapa", tr: "Tek bir belediyenin tüm ulaşımı, tek haritada", ru: "Весь транспорт одного муниципалитета на одной карте", hu: "Egy adott település közlekedése egyetlen térképen", cs: "Doprava v jedné obci na jediné mapě", da: "Transporten i en bestemt kommune på ét kort", nb: "Transporten i én kommune på ett kart", fi: "Yhden kunnan liikenne yhdellä kartalla" },
    peso: "Web",
    url: "https://www.crtm.es/tu-transporte-publico/info-por-municipio/planos",
  },
];

// Los precios de 2026 salen del BOCM del 31-12-2025. Los de 2027, de la nota
// de la Comunidad de Madrid del 9-12-2026: el sencillo de Metro en zona A pasa
// a costar siempre 1,50 € y lo demás se mantiene. El BOCM de 2027 no estaba
// publicado el 2026-12-23: cuando salga, cotejarlo y poner su enlace abajo.
// Los del turístico no están en ese BOCM: son los de la web del CRTM ese día.
//
// LLEVAN FECHA A LA VISTA A PROPÓSITO. Cambian al menos una vez al año —en
// 2025 cambiaron dos veces— y aquí no hay forma de enterarse solo. Un precio
// viejo sin fecha es una mentira; con la fecha delante, sigue informando.
//
// Condiciones cotejadas el 2026-12-23 con las fichas de la web del CRTM: los
// abonos gratuitos llegan hasta la C2 (el Joven, hasta la E2), el suplemento
// del aeropuerto no lo pagan ni el abono con zona A ni el turístico, y el
// Exprés Aeropuerto no entra en ninguno de los dos. El interurbano no va por
// zonas en el billete sencillo: 3 € entre municipios y 1,50 € dentro de uno.
//
// `clave` y `titulo` son claves de textos.js; `nota` y `que`, tablas de aquí.
//
// `hasta` y `desde` son años: la fila solo sale en los suyos, y así el cambio
// de enero no depende de desplegar esa noche.
function anoDeTarifas() {
  return ahoraEnMadrid().fecha >= "2027" ? 2027 : 2026;
}

const deEsteAno = ({ desde = 0, hasta = Infinity }) => desde <= anoDeTarifas() && anoDeTarifas() <= hasta;

const TARIFAS = [
  {
    grupo: { es: "Un viaje suelto", en: "Single ticket", fr: "Un trajet simple", it: "Biglietto singolo", pt: "Bilhete simples", de: "Einzelfahrt", "zh-Hans": "单程票", pl: "Bilet jednorazowy", ja: "片道きっぷ", nl: "Enkele rit", ko: "1회권", ro: "O călătorie", ar: "تذكرة رحلة واحدة", ca: "Un bitllet senzill", eu: "Bidaia bakarreko txartela", gl: "Unha viaxe", el: "Μονή διαδρομή", sv: "Enkelbiljett", uk: "Разовий квиток", bg: "Еднократен билет", fil: "Isahang tiket", tr: "Tek yolculuk", ru: "Разовая поездка", hu: "Egyszeri utazás", cs: "Jednotlivá jízda", da: "Enkeltrejse", nb: "Enkeltreise", fi: "Kertamatka" },
    filas: [
      { redes: ["METRO"], que: { es: "Metro, zona A", en: "Metro, zone A", fr: "Metro, zone A", it: "Metro, zona A", pt: "Metro, zona A", de: "Metro, Zone A", "zh-Hans": "Metro A 区", pl: "Metro, strefa A", ja: "Metro、ゾーンA", nl: "Metro, zone A", ko: "Metro A 구역", ro: "Metro, zona A", ar: "Metro، المنطقة A", ca: "Metro, zona A", eu: "Metro, A eremua", gl: "Metro, zona A", el: "Metro, ζώνη A", sv: "Metro, zon A", uk: "Metro, зона A", bg: "Метро, зона A", fil: "Metro, zone A", tr: "Metro, A bölgesi", ru: "Метро, зона A", hu: "Metro, A zóna", cs: "Metro, zóna A", da: "Metro, zone A", nb: "Metro, sone A", fi: "Metro, vyöhyke A" }, precio: "1,50 € a 2,00 €", nota: { es: "según cuántas estaciones", en: "depending on the number of stations", fr: "selon le nombre de stations", it: "in base al numero di stazioni", pt: "consoante o número de estações", de: "je nach Anzahl der Stationen", "zh-Hans": "视乘坐站数而定", pl: "zależnie od liczby stacji", ja: "利用駅数によって異なります", nl: "afhankelijk van het aantal stations", ko: "이용하는 역 수에 따라 다름", ro: "în funcție de numărul de stații", ar: "حسب عدد المحطات", ca: "segons el nombre d’estacions", eu: "geltoki kopuruaren arabera", gl: "segundo o número de estacións", el: "ανάλογα με το πόσοι σταθμοί", sv: "beroende på hur många stationer", uk: "в залежності від кількості станцій", bg: "според броя на станциите", fil: "depende sa dami ng istasyon", tr: "istasyon sayısına göre", ru: "в зависимости от числа станций", hu: "az állomások számától függően", cs: "podle počtu stanic", da: "afhængigt af antal stationer", nb: "avhengig av antall stasjoner", fi: "asemien määrän mukaan" }, hasta: 2026 },
      { redes: ["METRO"], que: { es: "Metro, zona A", en: "Metro, zone A", fr: "Metro, zone A", it: "Metro, zona A", pt: "Metro, zona A", de: "Metro, Zone A", "zh-Hans": "Metro A 区", pl: "Metro, strefa A", ja: "Metro、ゾーンA", nl: "Metro, zone A", ko: "Metro A 구역", ro: "Metro, zona A", ar: "Metro، المنطقة A", ca: "Metro, zona A", eu: "Metro, A eremua", gl: "Metro, zona A", el: "Metro, ζώνη A", sv: "Metro, zon A", uk: "Metro, зона A", bg: "Метро, зона A", fil: "Metro, zone A", tr: "Metro, A bölgesi", ru: "Метро, зона A", hu: "Metro, A zóna", cs: "Metro, zóna A", da: "Metro, zone A", nb: "Metro, sone A", fi: "Metro, vyöhyke A" }, precio: "1,50 €", desde: 2027 },
      { redes: ["EMT"], que: { es: "Autobús de la EMT", en: "EMT city bus", fr: "Bus urbain de l’EMT", it: "Bus urbano EMT", pt: "Autocarro da EMT", de: "Stadtbus der EMT", "zh-Hans": "EMT 公交", pl: "Autobus EMT", ja: "EMTのバス", nl: "EMT-bus", ko: "EMT 버스", ro: "Autobuz EMT", ar: "حافلة EMT", ca: "Autobús de l’EMT", eu: "EMTko autobusa", gl: "Autobús da EMT", el: "Λεωφορείο EMT", sv: "EMT-buss", uk: "Автобус EMT", bg: "Градски автобус на EMT", fil: "Bus sa lungsod ng EMT", tr: "EMT otobüsü", ru: "Автобус EMT", hu: "EMT-busz", cs: "Autobus EMT", da: "EMT-bus", nb: "EMT-buss", fi: "EMT:n bussi" }, precio: "1,50 €" },
      { redes: ["CRTM"], que: { es: "Autobús interurbano", en: "Intercity bus", fr: "Bus interurbain", it: "Bus extraurbano", pt: "Autocarro interurbano", de: "Regionalbus", "zh-Hans": "城际公交", pl: "Autobus podmiejski", ja: "郊外バス", nl: "Streekbus", ko: "광역버스", ro: "Autobuz interurban", ar: "حافلة الضواحي", ca: "Autobús interurbà", eu: "Hiriarteko autobusa", gl: "Autobús interurbano", el: "Υπεραστικό λεωφορείο", sv: "Intercity buss", uk: "Міжміський автобус", bg: "Междуградски автобус", fil: "Bus na interurbano", tr: "Bölgesel otobüs", ru: "Пригородный автобус", hu: "Helyközi busz", cs: "Příměstský autobus", da: "Regionalbus", nb: "Regionbuss", fi: "Seutubussi" }, precio: "3,00 €", clave: "tarifa.entreMunicipios" },
      { redes: ["CRTM"], que: { es: "Autobús interurbano", en: "Intercity bus", fr: "Bus interurbain", it: "Bus extraurbano", pt: "Autocarro interurbano", de: "Regionalbus", "zh-Hans": "城际公交", pl: "Autobus podmiejski", ja: "郊外バス", nl: "Streekbus", ko: "광역버스", ro: "Autobuz interurban", ar: "حافلة الضواحي", ca: "Autobús interurbà", eu: "Hiriarteko autobusa", gl: "Autobús interurbano", el: "Υπεραστικό λεωφορείο", sv: "Intercity buss", uk: "Міжміський автобус", bg: "Междуградски автобус", fil: "Bus na interurbano", tr: "Bölgesel otobüs", ru: "Пригородный автобус", hu: "Helyközi busz", cs: "Příměstský autobus", da: "Regionalbus", nb: "Regionbuss", fi: "Seutubussi" }, precio: "1,50 €", clave: "tarifa.dentroMunicipio" },
      { redes: ["METRO","METRO_LIGERO"], que: { es: "Metro + Metro Ligero (combinado)", en: "Metro + Light Rail (combined)", fr: "Metro + Metro Ligero (combiné)", it: "Metro + Metro Ligero (combinato)", pt: "Metro + Metro Ligero (combinado)", de: "Metro + Metro Ligero (Kombiticket)", "zh-Hans": "Metro + Metro Ligero（联票）", pl: "Metro + Metro Ligero (bilet łączony)", ja: "Metro + Metro Ligero（共通きっぷ）", nl: "Metro + Metro Ligero (combinatiekaartje)", ko: "Metro + Metro Ligero (통합권)", ro: "Metro + Metro Ligero (bilet combinat)", ar: "Metro وMetro Ligero (تذكرة مشتركة)", ca: "Metro + Metro Ligero (combinat)", eu: "Metro + Metro Ligero (txartel konbinatua)", gl: "Metro + Metro Ligero (combinado)", el: "Μετρό + Metro Ligero (συνδυασμένο)", sv: "Metro + Metro Ligero (kombinerat)", uk: "Метро + Metro Ligero (об'єднані)", bg: "Метро + лек метротрамвай (комбиниран)", fil: "Metro + Metro Ligero (pinagsama)", tr: "Metro + Metro Ligero (birleşik)", ru: "Метро + Metro Ligero (комбинированный)", hu: "Metro + Metro Ligero (kombinált)", cs: "Metro + Metro Ligero (kombinovaná)", da: "Metro + Metro Ligero (kombineret)", nb: "Metro + Metro Ligero (kombinert)", fi: "Metro + Metro Ligero (yhdistelmä)" }, precio: "3,00 €" },
      { redes: ["METRO"], titulo: "tarifa.suplemento", precio: "3,00 €", clave: "tarifa.suplementoNota" },
      { redes: ["EMT"], que: { es: "Exprés Aeropuerto (EMT)", en: "Airport Express (EMT)", fr: "Exprés Aeropuerto (EMT)", it: "Exprés Aeropuerto (EMT)", pt: "Exprés Aeropuerto (EMT)", de: "Exprés Aeropuerto (EMT)", "zh-Hans": "Exprés Aeropuerto（EMT）", pl: "Exprés Aeropuerto (EMT)", ja: "Exprés Aeropuerto（EMT）", nl: "Exprés Aeropuerto (EMT)", ko: "Exprés Aeropuerto (EMT)", ro: "Exprés Aeropuerto (EMT)", ar: "Exprés Aeropuerto (EMT)", ca: "Exprés Aeropuerto (EMT)", eu: "Exprés Aeropuerto (EMT)", gl: "Exprés Aeropuerto (EMT)", el: "Airport Express (EMT)", sv: "Airport Express (EMT)", uk: "Експрес до аеропорту (EMT)", bg: "Exprés Aeropuerto (EMT)", fil: "Exprés Aeropuerto (EMT)", tr: "Havalimanı Ekspresi (EMT)", ru: "Экспресс в аэропорт (EMT)", hu: "Repülőtéri expressz (EMT)", cs: "Letištní expres (EMT)", da: "Lufthavnsekspres (EMT)", nb: "Flyplassekspress (EMT)", fi: "Lentokenttäbussi (EMT)" }, precio: "5,00 €", clave: "tarifa.expresNota" },
    ],
  },
  {
    grupo: { es: "Diez viajes", en: "Ten trips", fr: "Dix trajets", it: "Dieci viaggi", pt: "Dez viagens", de: "Zehn Fahrten", "zh-Hans": "十次票", pl: "Dziesięć przejazdów", ja: "10回券", nl: "Tien ritten", ko: "10회권", ro: "Zece călătorii", ar: "عشر رحلات", ca: "Deu viatges", eu: "Hamar bidaia", gl: "Dez viaxes", el: "Δέκα διαδρομές", sv: "Tio resor", uk: "Десять поїздок", bg: "Десет пътувания", fil: "Sampung biyahe", tr: "On yolculuk", ru: "Десять поездок", hu: "Tíz utazás", cs: "Deset jízd", da: "Ti rejser", nb: "Ti reiser", fi: "Kymmenen matkaa" },
    filas: [
      { redes: ["METRO","EMT"], que: { es: "Metro zona A, EMT y ML1", en: "Metro zone A, EMT and ML1", fr: "Metro zone A, EMT et ML1", it: "Metro zona A, EMT e ML1", pt: "Metro zona A, EMT e ML1", de: "Metro Zone A, EMT und ML1", "zh-Hans": "Metro A 区、EMT 和 ML1", pl: "Metro w strefie A, EMT i ML1", ja: "MetroのゾーンA、EMT、ML1", nl: "Metro zone A, EMT en ML1", ko: "Metro A 구역, EMT 및 ML1", ro: "Metro zona A, EMT și ML1", ar: "Metro في المنطقة A وEMT وML1", ca: "Metro zona A, EMT i ML1", eu: "Metro A eremua, EMT eta ML1", gl: "Metro zona A, EMT e ML1", el: "Metro ζώνης A, EMT και ML1", sv: "Metro zon A, EMT och ML1", uk: "Metro зони A, EMT та ML1", bg: "Метро зона A, EMT и ML1", fil: "Metro zone A, EMT at ML1", tr: "Metro A bölgesi, EMT ve ML1", ru: "Метро зоны A, EMT и ML1", hu: "Metro A zóna, EMT és ML1", cs: "Metro zóna A, EMT a ML1", da: "Metro zone A, EMT og ML1", nb: "Metro sone A, EMT og ML1", fi: "Metron vyöhyke A, EMT ja ML1" }, precio: "7,30 €", nota: { es: "el antiguo Metrobús", en: "the former Metrobús", fr: "l’ancien Metrobús", it: "l’ex Metrobús", pt: "o antigo Metrobús", de: "früher Metrobús", "zh-Hans": "原 Metrobús", pl: "dawny Metrobús", ja: "旧Metrobús", nl: "voorheen Metrobús", ko: "이전 명칭 Metrobús", ro: "fostul Metrobús", ar: "المعروفة سابقًا باسم Metrobús", ca: "l’antic Metrobús", eu: "lehengo Metrobús", gl: "o antigo Metrobús", el: "πρώην Metrobús", sv: "tidigare Metrobús", uk: "колишній Metrobús", bg: "бившият Metrobús", fil: "ang dating Metrobús", tr: "eski Metrobús", ru: "бывший Metrobús", hu: "a korábbi Metrobús", cs: "dřívější Metrobús", da: "den tidligere Metrobús", nb: "tidligere Metrobús", fi: "entinen Metrobús" } },
      { redes: ["METRO"], que: { es: "MetroEste, MetroNorte y MetroSur", en: "MetroEste, MetroNorte and MetroSur", fr: "MetroEste, MetroNorte et MetroSur", it: "MetroEste, MetroNorte e MetroSur", pt: "MetroEste, MetroNorte e MetroSur", de: "MetroEste, MetroNorte und MetroSur", "zh-Hans": "MetroEste、MetroNorte 和 MetroSur", pl: "MetroEste, MetroNorte i MetroSur", ja: "MetroEste、MetroNorte、MetroSur", nl: "MetroEste, MetroNorte en MetroSur", ko: "MetroEste, MetroNorte 및 MetroSur", ro: "MetroEste, MetroNorte și MetroSur", ar: "MetroEste وMetroNorte وMetroSur", ca: "MetroEste, MetroNorte i MetroSur", eu: "MetroEste, MetroNorte eta MetroSur", gl: "MetroEste, MetroNorte e MetroSur", el: "MetroEste, MetroNorte και MetroSur", sv: "MetroEste, MetroNorte och MetroSur", uk: "MetroEste, MetroNorte і MetroSur", bg: "MetroEste, MetroNorte и MetroSur", fil: "MetroEste, MetroNorte at MetroSur", tr: "MetroEste, MetroNorte ve MetroSur", ru: "MetroEste, MetroNorte и MetroSur", hu: "MetroEste, MetroNorte és MetroSur", cs: "MetroEste, MetroNorte a MetroSur", da: "MetroEste, MetroNorte og MetroSur", nb: "MetroEste, MetroNorte og MetroSur", fi: "MetroEste, MetroNorte ja MetroSur" }, precio: "6,70 €" },
      { redes: ["METRO","METRO_LIGERO"], que: { es: "Combinado Metro", en: "Metro combined", fr: "Combiné Metro", it: "Biglietto combinato Metro", pt: "Combinado Metro", de: "Metro-Kombiticket", "zh-Hans": "Metro 联票", pl: "Bilet łączony Metro", ja: "Metro共通きっぷ", nl: "Metro-combinatiekaartje", ko: "Metro 통합권", ro: "Bilet combinat Metro", ar: "تذكرة Metro المشتركة", ca: "Combinat Metro", eu: "Metroko txartel konbinatua", gl: "Combinado Metro", el: "Συνδυαστικό εισιτήριο Metro", sv: "Kombinerad Metro-biljett", uk: "Комбінований квиток Metro", bg: "Комбиниран за метро", fil: "Metro na pinagsama", tr: "Birleşik Metro bileti", ru: "Комбинированный билет на метро", hu: "Kombinált Metro-jegy", cs: "Kombinovaná jízdenka Metro", da: "Kombineret Metro-billet", nb: "Kombinert Metro-billett", fi: "Metron yhdistelmälippu" }, precio: "10,90 €" },
    ],
  },
];

// El abono de 30 días: la edad decide si es gratis, fijo o por zonas.
const ABONO = {
  grupo: { es: "Abono de 30 días", en: "30-day pass", fr: "Abonnement 30 jours", it: "Abbonamento di 30 giorni", pt: "Passe de 30 dias", de: "30-Tage-Abo", "zh-Hans": "30 天通票", pl: "Bilet 30-dniowy", ja: "30日間定期券", nl: "30-dagenabonnement", ko: "30일 정기권", ro: "Abonament pentru 30 de zile", ar: "اشتراك لمدة 30 يومًا", ca: "Abonament de 30 dies", eu: "30 eguneko abonua", gl: "Abono de 30 días", el: "Κάρτα 30 ημερών", sv: "30-dagarskort", uk: "Проїзний на 30 днів", bg: "Карта за 30 дни", fil: "Pass na 30 araw", tr: "30 günlük abonman", ru: "Проездной на 30 дней", hu: "30 napos bérlet", cs: "Jízdenka na 30 dní", da: "30-dageskort", nb: "30-dagerskort", fi: "30 päivän lippu" },
  gratis: { es: "Gratis", en: "Free", fr: "Gratuit", it: "Gratis", pt: "Grátis", de: "Kostenlos", "zh-Hans": "免费", pl: "Bezpłatnie", ja: "無料", nl: "Gratis", ko: "무료", ro: "Gratuit", ar: "مجاني", ca: "De franc", eu: "Doan", gl: "De balde", el: "Δωρεάν", sv: "Gratis", uk: "Безкоштовно", bg: "Безплатно", fil: "Libre", tr: "Ücretsiz", ru: "Бесплатно", hu: "Ingyenes", cs: "Zdarma", da: "Gratis", nb: "Gratis", fi: "Ilmainen" },
  joven: "10 €",
  cualquierZona: { es: "cualquier zona", en: "any zone", fr: "toutes zones", it: "tutte le zone", pt: "qualquer zona", de: "alle Zonen", "zh-Hans": "所有分区", pl: "dowolna strefa", ja: "全ゾーン", nl: "alle zones", ko: "모든 구역", ro: "orice zonă", ar: "جميع المناطق", ca: "qualsevol zona", eu: "edozein eremu", gl: "calquera zona", el: "όλες οι ζώνες", sv: "alla zoner", uk: "усі зони", bg: "всяка зона", fil: "kahit anong zone", tr: "tüm bölgeler", ru: "любая зона", hu: "bármelyik zóna", cs: "všechny zóny", da: "alle zoner", nb: "alle soner", fi: "kaikki vyöhykkeet" },
  zonas: [["A", "32,70 €"], ["B1", "38,20 €"], ["B2", "43,20 €"], ["B3", "49,20 €"], ["C1", "49,20 €"], ["C2", "49,20 €"], ["E1", "66,30 €"], ["E2", "79,00 €"]],
  tarjetaAzul: { redes: ["METRO", "EMT"], clave: "tarifa.azulNota", que: { es: "Tarjeta Azul", en: "Tarjeta Azul (Blue Card)", fr: "Tarjeta Azul (carte bleue)", it: "Tarjeta Azul", pt: "Tarjeta Azul", de: "Tarjeta Azul", "zh-Hans": "Tarjeta Azul", pl: "Tarjeta Azul", ja: "Tarjeta Azul", nl: "Tarjeta Azul", ko: "Tarjeta Azul", ro: "Tarjeta Azul", ar: "Tarjeta Azul", ca: "Tarjeta Azul", eu: "Tarjeta Azul", gl: "Tarjeta Azul", el: "Tarjeta Azul", sv: "Tarjeta Azul", uk: "Tarjeta Azul", bg: "Tarjeta Azul (Синя карта)", fil: "Tarjeta Azul (Asul na Card)", tr: "Tarjeta Azul", ru: "Tarjeta Azul", hu: "Tarjeta Azul", cs: "Tarjeta Azul", da: "Tarjeta Azul", nb: "Tarjeta Azul", fi: "Tarjeta Azul" }, precio: "3,70 €" },
};

// El plástico se paga aparte la primera vez, salvo con el turístico, que lo trae.
const TARJETAS = [
  { redes: [], nombre: "Tarjeta Multi", precio: "2,50 €", clave: "tarifa.multiNota" },
  { redes: [], nombre: "Tarjeta Personal", precio: "4,00 €", nota: ABONO.grupo },
];

// Días, zona A y zona T (toda la región, con E1 y E2).
const TURISTICO = {
  filas: [
    [1, "10,30 €", "15,40 €"],
    [2, "17,50 €", "26,20 €"],
    [3, "23,10 €", "35,00 €"],
    [4, "27,80 €", "43,20 €"],
    [5, "33,40 €", "50,40 €"],
    [7, "43,20 €", "62,80 €"],
  ],
};

const ENLACES_DE_TARIFAS = [
  {
    titulo: { es: "Todos los precios, en el CRTM", en: "All prices, on the CRTM website", fr: "Tous les prix, sur le site du CRTM", it: "Tutti i prezzi sul sito del CRTM", pt: "Todos os preços, no site do CRTM", de: "Alle Preise beim CRTM", "zh-Hans": "CRTM 完整票价", pl: "Wszystkie ceny na stronie CRTM", ja: "CRTMの全運賃", nl: "Alle tarieven bij CRTM", ko: "CRTM 전체 요금", ro: "Toate tarifele, pe site-ul CRTM", ar: "الأسعار الكاملة لدى CRTM", ca: "Tots els preus al web del CRTM", eu: "Prezio guztiak CRTMren webgunean", gl: "Todos os prezos, na web do CRTM", el: "Όλες οι τιμές στον ιστότοπο του CRTM", sv: "Alla priser på CRTM:s webbplats", uk: "Усі ціни на сайті CRTM", bg: "Всички цени на сайта на CRTM", fil: "Lahat ng presyo, sa website ng CRTM", tr: "Tüm fiyatlar, CRTM’nin sitesinde", ru: "Все цены на сайте CRTM", hu: "Minden ár a CRTM oldalán", cs: "Všechny ceny na webu CRTM", da: "Alle priser på CRTM’s websted", nb: "Alle priser på nettstedet til CRTM", fi: "Kaikki hinnat CRTM:n sivustolla" },
    detalle: { es: "Incluye familias numerosas, discapacidad y el resto de zonas", en: "Includes large families, disability and the other zones", fr: "Avec familles nombreuses, handicap et les autres zones", it: "Include famiglie numerose, disabilità e le altre zone", pt: "Inclui famílias numerosas, pessoas com deficiência e as restantes zonas", de: "Auch für kinderreiche Familien, Menschen mit Behinderung und weitere Tarifzonen", "zh-Hans": "含多子女家庭、残障人士及其他分区的票价", pl: "Także dla rodzin wielodzietnych, osób z niepełnosprawnościami i pozostałych stref", ja: "多子世帯、障害のある方、その他のゾーンの運賃も掲載", nl: "Ook voor grote gezinnen, mensen met een beperking en de overige zones", ko: "다자녀 가구, 장애인 및 기타 구역 요금 포함", ro: "Include și tarifele pentru familii numeroase, persoane cu dizabilități și alte zone", ar: "يشمل الأسر الكبيرة والأشخاص ذوي الإعاقة وبقية المناطق", ca: "Inclou les famílies nombroses, les persones amb discapacitat i la resta de zones", eu: "Familia ugarientzako, desgaitasuna dutenentzako eta gainerako eremuetarako tarifak ere jasotzen ditu", gl: "Inclúe familias numerosas, persoas con discapacidade e as demais zonas", el: "Περιλαμβάνει τιμές για πολύτεκνες οικογένειες, άτομα με αναπηρία και τις υπόλοιπες ζώνες", sv: "Omfattar storfamiljer, personer med funktionsnedsättning och övriga zoner", uk: "Тарифи для багатодітних родин, людей з інвалідністю та для інших зон", bg: "Включва многодетни семейства, хора с увреждания и останалите зони", fil: "Kasama ang malalaking pamilya, may kapansanan at ang iba pang zone", tr: "Kalabalık aileler, engelliler ve diğer bölgeler dâhil", ru: "Включая многодетные семьи, людей с инвалидностью и остальные зоны", hu: "A nagycsaládosok, a fogyatékossággal élők és a többi zóna áraival", cs: "Včetně početných rodin, osob se zdravotním postižením a ostatních zón", da: "Inkluderer store familier, handicap og de øvrige zoner", nb: "Inkluderer store familier, funksjonshemmede og de andre sonene", fi: "Mukana suurperheet, vammaiset ja muut vyöhykkeet" },
    url: "https://www.crtm.es/billetes-y-tarifas/",
  },
  {
    titulo: { es: "La tarifa oficial (BOCM)", en: "The official fares (BOCM)", fr: "Les tarifs officiels (BOCM)", it: "Le tariffe ufficiali (BOCM)", pt: "As tarifas oficiais (BOCM)", de: "Offizieller Tarif (BOCM)", "zh-Hans": "官方票价（BOCM）", pl: "Oficjalna taryfa (BOCM)", ja: "公式運賃（BOCM）", nl: "Het officiële tarief (BOCM)", ko: "공식 요금 (BOCM)", ro: "Tariful oficial (BOCM)", ar: "التعرفة الرسمية (BOCM)", ca: "La tarifa oficial (BOCM)", eu: "Tarifa ofiziala (BOCM)", gl: "A tarifa oficial (BOCM)", el: "Επίσημοι ναύλοι (BOCM)", sv: "Officiella biljettpriser (BOCM)", uk: "Офіційні тарифи (BOCM)", bg: "Официалните тарифи (BOCM)", fil: "Ang opisyal na pamasahe (BOCM)", tr: "Resmî ücret tarifesi (BOCM)", ru: "Официальные тарифы (BOCM)", hu: "A hivatalos díjszabás (BOCM)", cs: "Oficiální ceník (BOCM)", da: "De officielle takster (BOCM)", nb: "De offisielle takstene (BOCM)", fi: "Viralliset hinnat (BOCM)" },
    detalle: { es: "El boletín del que salen estas cifras", en: "The official bulletin these prices come from (in Spanish)", fr: "Le bulletin officiel d’où viennent ces prix (en espagnol)", it: "Il bollettino ufficiale da cui provengono questi prezzi", pt: "O boletim oficial em que estes preços foram publicados", de: "Das Amtsblatt, in dem diese Preise veröffentlicht wurden", "zh-Hans": "公布这些票价的官方公报", pl: "Dziennik urzędowy, w którym ogłoszono ceny", ja: "この運賃を掲載した官報", nl: "Het publicatieblad waarin deze tarieven staan", ko: "요금이 게재된 관보", ro: "Buletinul oficial în care sunt publicate tarifele", ar: "الجريدة الرسمية التي نُشرت فيها الأسعار", ca: "El butlletí oficial on es publiquen aquestes tarifes", eu: "Tarifak argitaratu dituen aldizkari ofiziala", gl: "O boletín no que se publicaron estes prezos", el: "Το δελτίο από το οποίο προέρχονται αυτά τα στοιχεία", sv: "Bulletinen från vilken dessa siffror kommer", uk: "Бюлетень, з якого походять ці цифри", bg: "Официалният бюлетин, от който са тези цени (на испански)", fil: "Ang opisyal na bulletin na pinagmulan ng mga presyong ito (sa Espanyol)", tr: "Bu rakamların alındığı resmî gazete", ru: "Официальный бюллетень, откуда взяты эти цифры", hu: "A közlöny, amelyből ezek az adatok származnak", cs: "Úřední věstník, z něhož tyto údaje pocházejí", da: "Den officielle tidende, som tallene kommer fra", nb: "Den offisielle kunngjøringen tallene kommer fra", fi: "Virallinen lehti, josta luvut ovat peräisin" },
    peso: "PDF · 0,15 MB",
    url: "https://www.crtm.es/media/s1qi0nmo/bocm-20251231-precios_transporte.pdf",
    // El boletín de 2026: en 2027 «de donde salen estas cifras» sería mentira.
    hasta: 2026,
  },
];

// Precios y pesos se escriben una vez, en formato español («1,50 €»,
// «6,2 MB»), y se adaptan al leerlos. En inglés cambian el separador decimal
// y la posición del euro. Francés, italiano, alemán y polaco conservan la coma y el euro al
// final; el separador del intervalo se adapta al idioma.
function cifraEnIdioma(texto) {
  if (IDIOMA === "fr" && texto) return texto.replace(/ a (\d)/g, " à $1").replace(" MB", " Mo");
  if (["it", "pl", "ro", "eu", "el", "sv", "uk", "bg", "tr", "ru", "hu", "cs", "da", "nb", "fi"].includes(IDIOMA) && texto) {
    return texto.replace(/€ a (\d)/g, "€ – $1");
  }
  if (IDIOMA === "nl" && texto) return texto.replace(/€ a (\d)/g, "€ tot $1").replace(/([\d,]+) €/g, "€ $1");
  if (IDIOMA === "de" && texto) return texto.replace(/€ a (\d)/g, "€ bis $1");
  if (IDIOMA === "zh-Hans" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€ 至 $1");
  }
  if (IDIOMA === "ja" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€〜$1");
  }
  if (IDIOMA === "ko" && texto) {
    return texto.replace(/(\d),(\d)/g, "$1.$2").replace(/€ a (\d)/g, "€ ~ $1");
  }
  if (IDIOMA === "ar" && texto) {
    return texto
      .replace(/€ a (\d)/g, "€ إلى $1")
      .replace(/\d+(?:,\d+)? €/g, "\u2066$&\u2069");
  }
  // El filipino escribe las cifras como el inglés (punto decimal, euro delante).
  if ((IDIOMA !== "en" && IDIOMA !== "fil") || !texto) return texto;
  return texto
    .replace(/(\d+),(\d+) €/g, "€$1.$2")
    .replace(/(\d+) €/g, "€$1")
    .replace(/(\d),(\d)/g, "$1.$2")
    .replace(/ a €/g, IDIOMA === "fil" ? " hanggang €" : " to €");
}

// Las fuentes de lo que se afirma sobre accesibilidad. Van enlazadas porque
// son afirmaciones sobre accesibilidad y quien dependa de ellas tiene derecho
// a comprobarlas, no a creerme.
const ENLACES_DE_ACCESIBILIDAD = [
  {
    titulo: { es: "Accesibilidad en el transporte público", en: "Public transport accessibility", fr: "Accessibilité des transports publics", it: "Accessibilità del trasporto pubblico", pt: "Acessibilidade nos transportes públicos", de: "Barrierefreiheit im Nahverkehr", "zh-Hans": "公共交通无障碍信息", pl: "Dostępność transportu publicznego", ja: "公共交通のバリアフリー情報", nl: "Toegankelijkheid van het openbaar vervoer", ko: "대중교통의 교통약자 편의", ro: "Accesibilitatea transportului public", ar: "إتاحة الوصول في النقل العام", ca: "Accessibilitat en el transport públic", eu: "Garraio publikoaren irisgarritasuna", gl: "Accesibilidade no transporte público", el: "Προσβασιμότητα στα μέσα μαζικής μεταφοράς", sv: "Tillgänglighet på kollektivtrafik", uk: "Доступність на громадському транспорті", bg: "Достъпност на обществения транспорт", fil: "Accessibility ng pampublikong sasakyan", tr: "Toplu taşımada erişilebilirlik", ru: "Доступность общественного транспорта", hu: "A tömegközlekedés akadálymentessége", cs: "Přístupnost veřejné dopravy", da: "Tilgængelighed i den kollektive trafik", nb: "Tilgjengelighet i kollektivtrafikken", fi: "Joukkoliikenteen esteettömyys" },
    detalle: { es: "Comunidad de Madrid: flota de autobuses interurbanos 100% accesible", en: "Comunidad de Madrid: 100% accessible interurban bus fleet", fr: "Comunidad de Madrid : flotte de bus interurbains 100 % accessible", it: "Comunidad de Madrid: flotta di bus extraurbani interamente accessibile", pt: "Comunidad de Madrid: frota de autocarros interurbanos 100% acessível", de: "Comunidad de Madrid: Alle Regionalbusse sind barrierefrei", "zh-Hans": "据马德里自治区政府，所有城际公交车均提供无障碍设施", pl: "Według władz Wspólnoty Madrytu wszystkie autobusy podmiejskie są dostępne", ja: "マドリード州によると、郊外バスは全車両がバリアフリー対応", nl: "Regio Madrid: alle streekbussen zijn toegankelijk", ko: "마드리드 지방정부에 따르면 모든 광역버스 차량 이용 가능", ro: "Comunitatea Madrid: toate autobuzele interurbane sunt accesibile", ar: "بحسب إقليم مدريد، جميع حافلات الضواحي مهيأة", ca: "Comunitat de Madrid: tota la flota d’autobusos interurbans és accessible", eu: "Madrilgo Erkidegoa: hiriarteko autobus guztiak irisgarriak dira", gl: "Comunidade de Madrid: todos os autobuses interurbanos son accesibles", el: "Κοινότητα Μαδρίτης: 100% προσβάσιμος στόλος υπεραστικών λεωφορείων", sv: "Madrid: 100 % tillgänglig intercitybussflotta", uk: "Спільнота Мадрида: 100% доступний парк міжміських автобусів", bg: "Comunidad de Madrid: 100% достъпен парк от междуградски автобуси", fil: "Comunidad de Madrid: 100% accessible ang mga bus na interurbano", tr: "Comunidad de Madrid: bölgesel otobüslerin %100’ü erişilebilir", ru: "Comunidad de Madrid: 100% пригородных автобусов доступны", hu: "Comunidad de Madrid: a helyközi buszok 100%-a akadálymentes", cs: "Comunidad de Madrid: 100 % příměstských autobusů je bezbariérových", da: "Comunidad de Madrid: 100 % af regionalbusserne er tilgængelige", nb: "Comunidad de Madrid: 100 % av regionbussene er tilgjengelige", fi: "Comunidad de Madrid: 100 % seutubusseista on esteettömiä" },
    url: "https://www.comunidad.madrid/transporte/accesibilidad-transporte-publico",
  },
  {
    titulo: { es: "Accesibilidad de Metro de Madrid", en: "Madrid Metro accessibility", fr: "Accessibilité du Metro de Madrid", it: "Accessibilità di Metro de Madrid", pt: "Acessibilidade do Metro de Madrid", de: "Barrierefreiheit bei Metro de Madrid", "zh-Hans": "Metro de Madrid 无障碍信息", pl: "Dostępność Metro de Madrid", ja: "Metro de Madridのバリアフリー", nl: "Toegankelijkheid van Metro de Madrid", ko: "Metro de Madrid의 교통약자 편의", ro: "Accesibilitate la Metro de Madrid", ar: "إتاحة الوصول في Metro de Madrid", ca: "Accessibilitat de Metro de Madrid", eu: "Metro de Madriden irisgarritasuna", gl: "Accesibilidade de Metro de Madrid", el: "Προσβασιμότητα του Metro de Madrid", sv: "Tillgänglighet för Metro de Madrid", uk: "Доступність Metro de Madrid", bg: "Достъпност на метрото в Мадрид", fil: "Accessibility ng Metro de Madrid", tr: "Metro de Madrid’de erişilebilirlik", ru: "Доступность Metro de Madrid", hu: "A Metro de Madrid akadálymentessége", cs: "Přístupnost Metro de Madrid", da: "Tilgængelighed i Metro de Madrid", nb: "Tilgjengelighet i Metro de Madrid", fi: "Metro de Madridin esteettömyys" },
    detalle: { es: "La lista oficial de estaciones, de donde salen los distintivos", en: "The official list of stations the badges come from", fr: "La liste officielle des stations, source des pictogrammes", it: "L’elenco ufficiale delle stazioni da cui provengono le indicazioni di accessibilità", pt: "Lista oficial de estações usada para as indicações de acessibilidade", de: "Die offizielle Stationsliste, auf der die Kennzeichnungen beruhen", "zh-Hans": "无障碍标识所依据的官方车站名单", pl: "Oficjalna lista stacji, na której oparto oznaczenia", ja: "バリアフリー表示の根拠となる公式駅リスト", nl: "De officiële lijst van stations waarop de aanduidingen zijn gebaseerd", ko: "편의시설 표시에 사용한 공식 역 목록", ro: "Lista oficială a stațiilor folosită pentru marcajele de accesibilitate", ar: "القائمة الرسمية للمحطات التي تستند إليها رموز الإتاحة", ca: "La llista oficial d’estacions de la qual provenen els distintius", eu: "Bereizgarrietarako erabilitako geltokien zerrenda ofiziala", gl: "A lista oficial de estacións na que se basean os distintivos", el: "Η επίσημη λίστα των σταθμών, από όπου προέρχονται τα σήματα", sv: "Den officiella listan över stationer, varifrån märkena kommer", uk: "Офіційний список станцій, звідки походять значки", bg: "Официалният списък със станции, от който идват значките", fil: "Ang opisyal na listahan ng mga istasyon na pinagmulan ng mga badge", tr: "İşaretlerin dayandığı resmî istasyon listesi", ru: "Официальный список станций, на котором основаны значки", hu: "Az állomások hivatalos listája, amelyen a jelölések alapulnak", cs: "Oficiální seznam stanic, z něhož vycházejí označení", da: "Den officielle liste over stationer, som mærkerne bygger på", nb: "Den offisielle listen over stasjoner som merkene bygger på", fi: "Virallinen asemaluettelo, johon merkinnät perustuvat" },
    url: "https://www.metromadrid.es/es/accesibilidad",
  },
  {
    titulo: { es: "Plano de Cercanías Madrid (Renfe)", en: "Cercanías Madrid map (Renfe)", fr: "Plan des Cercanías de Madrid (Renfe)", it: "Mappa di Cercanías Madrid (Renfe)", pt: "Mapa de Cercanías Madrid (Renfe)", de: "Netzplan für Cercanías Madrid (Renfe)", "zh-Hans": "Cercanías Madrid 线路图（Renfe）", pl: "Mapa Cercanías Madrid (Renfe)", ja: "Cercanías Madrid路線図（Renfe）", nl: "Kaart van Cercanías Madrid (Renfe)", ko: "Cercanías Madrid 노선도 (Renfe)", ro: "Harta Cercanías Madrid (Renfe)", ar: "خريطة Cercanías Madrid (Renfe)", ca: "Plànol de Cercanías Madrid (Renfe)", eu: "Cercanías Madrid sarearen mapa (Renfe)", gl: "Mapa de Cercanías Madrid (Renfe)", el: "Χάρτης Cercanías Madrid (Renfe)", sv: "Karta över Cercanías Madrid (Renfe)", uk: "Карта Cercanías Madrid (Renfe)", bg: "Карта на Cercanías Madrid (Renfe)", fil: "Mapa ng Cercanías Madrid (Renfe)", tr: "Cercanías Madrid haritası (Renfe)", ru: "Схема Cercanías Madrid (Renfe)", hu: "A Cercanías Madrid térképe (Renfe)", cs: "Mapa Cercanías Madrid (Renfe)", da: "Kort over Cercanías Madrid (Renfe)", nb: "Kart over Cercanías Madrid (Renfe)", fi: "Cercanías Madridin kartta (Renfe)" },
    detalle: { es: "Enero de 2025, con las estaciones accesibles marcadas", en: "January 2025, with accessible stations marked", fr: "Janvier 2025, avec les stations accessibles indiquées", it: "Gennaio 2025, con le stazioni accessibili segnalate", pt: "Janeiro de 2025, com as estações acessíveis assinaladas", de: "Januar 2025, mit Kennzeichnung barrierefreier Stationen", "zh-Hans": "2025 年 1 月版，标出无障碍车站", pl: "Wydanie ze stycznia 2025 r. z oznaczonymi dostępnymi stacjami", ja: "2025年1月版。バリアフリー対応駅を掲載", nl: "Januari 2025, met aanduiding van toegankelijke stations", ko: "2025년 1월판, 교통약자 이용 가능 역 표시", ro: "Ediția din ianuarie 2025, cu stațiile accesibile marcate", ar: "طبعة يناير 2025، توضح المحطات المهيأة", ca: "Gener de 2025, amb les estacions accessibles marcades", eu: "2025eko urtarrilekoa, geltoki irisgarriak markatuta", gl: "Xaneiro de 2025, coas estacións accesibles sinaladas", el: "Ιανουάριος 2025, με επισημασμένους προσβάσιμους σταθμούς", sv: "Januari 2025, med tillgängliga stationer markerade", uk: "січень 2025 року з позначеними доступними станціями", bg: "Януари 2025 г., с отбелязани достъпни станции", fil: "Enero 2025, may marka ang mga accessible na istasyon", tr: "Ocak 2025, erişilebilir istasyonlar işaretli", ru: "Январь 2025 года, с отмеченными доступными станциями", hu: "2025. január, az akadálymentes állomások jelölésével", cs: "Leden 2025, s vyznačenými bezbariérovými stanicemi", da: "Januar 2025, med tilgængelige stationer markeret", nb: "Januar 2025, med tilgjengelige stasjoner markert", fi: "Tammikuu 2025, esteettömät asemat merkittyinä" },
    peso: "PDF · 1,8 MB",
    url: "https://www.renfe.com/content/dam/renfe/es/Viajeros/Secciones/Cercanias/Mapas/2025/Mapa_Madrid_Cercanias.pdf",
  },
  {
    titulo: { es: "Accesibilidad de la EMT", en: "EMT accessibility", fr: "Accessibilité de l’EMT", it: "Accessibilità dell’EMT", pt: "Acessibilidade da EMT", de: "Barrierefreiheit bei der EMT", "zh-Hans": "EMT 无障碍信息", pl: "Dostępność EMT", ja: "EMTのバリアフリー", nl: "Toegankelijkheid van EMT", ko: "EMT의 교통약자 편의", ro: "Accesibilitatea EMT", ar: "إتاحة الوصول في EMT", ca: "Accessibilitat de l’EMT", eu: "EMTren irisgarritasuna", gl: "Accesibilidade da EMT", el: "Προσβασιμότητα EMT", sv: "EMT tillgänglighet", uk: "Доступність EMT", bg: "Достъпност на EMT", fil: "Accessibility ng EMT", tr: "EMT’de erişilebilirlik", ru: "Доступность EMT", hu: "Az EMT akadálymentessége", cs: "Přístupnost EMT", da: "Tilgængelighed hos EMT", nb: "Tilgjengelighet hos EMT", fi: "EMT:n esteettömyys" },
    detalle: { es: "Flota, rampas y medidas para personas con movilidad reducida", en: "Fleet, ramps and measures for people with reduced mobility", fr: "Flotte, rampes et mesures pour les personnes à mobilité réduite", it: "Flotta, rampe e misure per le persone a mobilità ridotta", pt: "Frota, rampas e medidas para pessoas com mobilidade reduzida", de: "Fahrzeuge, Rampen und Hilfen für Menschen mit eingeschränkter Mobilität", "zh-Hans": "车辆、坡道及行动不便人士的辅助措施", pl: "Pojazdy, pochylnie i udogodnienia dla osób o ograniczonej mobilności", ja: "車両、スロープ、移動に不自由のある方への対応", nl: "Bussen, oprijplaten en voorzieningen voor mensen met beperkte mobiliteit", ko: "차량, 경사판 및 이동이 불편한 승객을 위한 지원", ro: "Vehicule, rampe și facilități pentru persoane cu mobilitate redusă", ar: "المركبات والمنحدرات وتجهيزات الركاب محدودي الحركة", ca: "Flota, rampes i mesures per a persones amb mobilitat reduïda", eu: "Ibilgailuak, arrapalak eta mugikortasun urriko pertsonentzako neurriak", gl: "Vehículos, ramplas e medidas para persoas con mobilidade reducida", el: "Στόλος, ράμπες και μέτρα για άτομα με μειωμένη κινητικότητα", sv: "Flotta, ramper och åtgärder för rörelsehindrade", uk: "Автопарк, пандуси та заходи для людей з обмеженою мобільністю", bg: "Автобусен парк, рампи и мерки за хора с намалена подвижност", fil: "Mga bus, rampa at pasilidad para sa may limitadong paggalaw", tr: "Araçlar, rampalar ve hareket kısıtlılığı olanlar için önlemler", ru: "Автобусы, пандусы и меры для людей с ограниченной подвижностью", hu: "Járművek, rámpák és intézkedések a mozgáskorlátozottak számára", cs: "Vozidla, rampy a opatření pro osoby s omezenou pohyblivostí", da: "Busser, ramper og tiltag for personer med nedsat mobilitet", nb: "Busser, ramper og tiltak for personer med nedsatt bevegelighet", fi: "Kalusto, luiskat ja järjestelyt liikuntarajoitteisille" },
    url: "https://www.emtmadrid.es/Empresa/RSC/Accesibilidad",
  },
  {
    titulo: { es: "NaviLens en las paradas de la EMT", en: "NaviLens at EMT stops", fr: "NaviLens aux arrêts de l’EMT", it: "NaviLens alle fermate EMT", pt: "NaviLens nas paragens da EMT", de: "NaviLens an den EMT-Haltestellen", "zh-Hans": "EMT 站点的 NaviLens", pl: "NaviLens na przystankach EMT", ja: "EMT停留所のNaviLens", nl: "NaviLens bij EMT-haltes", ko: "EMT 정류장의 NaviLens", ro: "NaviLens în stațiile EMT", ar: "NaviLens في محطات EMT", ca: "NaviLens a les parades de l’EMT", eu: "NaviLens EMTko geralekuetan", gl: "NaviLens nas paradas da EMT", el: "NaviLens στις στάσεις EMT", sv: "NaviLens vid EMT:s hållplatser", uk: "NaviLens на зупинках EMT", bg: "NaviLens на спирките на EMT", fil: "NaviLens sa mga hintuan ng EMT", tr: "EMT duraklarında NaviLens", ru: "NaviLens на остановках EMT", hu: "NaviLens az EMT megállóiban", cs: "NaviLens na zastávkách EMT", da: "NaviLens ved EMT’s stoppesteder", nb: "NaviLens på holdeplassene til EMT", fi: "NaviLens EMT:n pysäkeillä" },
    detalle: { es: "La nota que anunció el despliegue, de marzo de 2023", en: "The March 2023 announcement of the rollout", fr: "L’annonce du déploiement, de mars 2023", it: "Il comunicato di lancio, di marzo 2023", pt: "O comunicado de lançamento, de março de 2023", de: "Mitteilung zur Einführung vom März 2023", "zh-Hans": "2023 年 3 月发布的启用公告", pl: "Komunikat z marca 2023 r. o wdrożeniu", ja: "2023年3月の導入発表", nl: "De aankondiging van de invoering uit maart 2023", ko: "2023년 3월 도입 발표", ro: "Anunțul lansării din martie 2023", ar: "إعلان الإطلاق في مارس 2023", ca: "L’anunci de la posada en marxa, del març de 2023", eu: "2023ko martxoko ezarpen-iragarpena", gl: "Anuncio da posta en marcha, de marzo de 2023", el: "Το σημείωμα που ανακοίνωσε την ανάπτυξη, από τον Μάρτιο του 2023", sv: "Anteckningen som tillkännagav implementeringen, från mars 2023", uk: "Записка, у якій оголошено про розгортання, від березня 2023 року", bg: "Съобщението за въвеждането, от март 2023 г.", fil: "Ang anunsyo ng paglulunsad noong Marso 2023", tr: "Uygulamayı duyuran Mart 2023 tarihli açıklama", ru: "Сообщение о внедрении, март 2023 года", hu: "A bevezetést bejelentő 2023. márciusi közlemény", cs: "Zpráva z března 2023, která zavedení oznámila", da: "Meddelelsen fra marts 2023 om udrulningen", nb: "Meldingen fra mars 2023 som kunngjorde innføringen", fi: "Käyttöönotosta kertonut tiedote maaliskuulta 2023" },
    url: "https://www.emtmadrid.es/Noticias/EMT-instala-codigos-NaviLens-en-sus-paradas-para-m.aspx",
  },
];

const botonInformacion = document.getElementById("boton-informacion");
const contenidoInformacion = document.getElementById("contenido-informacion");
const botonVolverInformacion = document.getElementById("boton-volver-informacion");

let vistaAntesDeInformacion = "busqueda";

// Se pinta una sola vez y se reutiliza: son datos fijos, no hay nada que
// refrescar y volver a construir el DOM en cada visita no aporta nada.
let informacionPintada = false;

function crearEnlaceExterno({ titulo, detalle, peso, url }) {
  const item = document.createElement("li");
  item.className = "ficha-enlace";

  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.target = "_blank";
  // noopener siempre que se abre en pestaña nueva: sin él, la página de
  // destino recibe una referencia a la nuestra por window.opener.
  enlace.rel = "noopener";

  const texto = document.createElement("span");
  texto.className = "ficha-texto";

  const nombre = document.createElement("span");
  nombre.className = "ficha-titulo";
  nombre.textContent = enIdioma(titulo);
  texto.appendChild(nombre);

  if (detalle) {
    const sub = document.createElement("span");
    sub.className = "ficha-detalle";
    sub.textContent = enIdioma(detalle);
    texto.appendChild(sub);
  }

  enlace.appendChild(texto);

  if (peso) {
    const etiqueta = document.createElement("span");
    etiqueta.className = "ficha-peso";
    etiqueta.textContent = cifraEnIdioma(peso);
    enlace.appendChild(etiqueta);
  }

  // El icono de "se abre fuera" es decorativo; lo que cuenta para un lector
  // de pantalla es esta parte del nombre accesible.
  const aviso = document.createElement("span");
  aviso.className = "solo-lector";
  aviso.textContent = t("info.pestanaNueva");
  enlace.appendChild(aviso);

  item.appendChild(enlace);
  return item;
}

// Con espacio duro: un intervalo se parte entre las dos cifras, no antes del €.
const precioDeTarifa = (precio, etiqueta = "span") =>
  elemento(etiqueta, "tarifa-precio", cifraEnIdioma(precio).replace(/(\d) €/g, "$1\u00a0€").replace(/€ (?=\d)/g, "€\u00a0"));

function chipDeZona(zona) {
  const chip = elemento("span", "zona-tarifaria", zona);
  chip.dataset.corona = zona[0];
  return chip;
}

// Un billete por fila: las redes en las que vale, qué es y cuánto cuesta.
function listaDeTarifas(filas) {
  const lista = elemento("ul", "lista-tarifas");
  filas.forEach(({ redes, que, titulo, nombre, nota, clave, precio }) => {
    const item = elemento("li", "tarifa");
    if (redes.length) {
      const iconos = elemento("span", "tarifa-redes");
      redes.forEach((red) => {
        const icono = document.createElement("img");
        icono.src = `assets/${ICONO_CABECERA_POR_FUENTE[red]}`;
        icono.alt = ""; // el texto de al lado ya dice la red
        iconos.appendChild(icono);
      });
      item.appendChild(iconos);
    }
    const texto = elemento("span", "tarifa-que", nombre ?? (titulo ? t(titulo) : enIdioma(que)));
    if (nota || clave) texto.appendChild(elemento("span", "tarifa-nota", clave ? t(clave) : enIdioma(nota)));
    item.append(texto, precioDeTarifa(precio));
    lista.appendChild(item);
  });
  return lista;
}

// Una fila por edad, como en el cartel; la de 26 a 64 lleva debajo sus zonas.
function pintarAbono() {
  const lista = elemento("ul", "lista-tarifas");
  lista.setAttribute("aria-label", t("tarifa.edad"));
  const fila = (anos, ambito, precio) => {
    const item = elemento("li", "tarifa");
    // «65+» suelto lo desordena el árabe.
    const rango = elemento("span", "tarifa-rango", anos);
    rango.dir = "ltr";
    const donde = elemento("span", "tarifa-que");
    donde.append(...ambito);
    item.append(rango, donde);
    if (precio) item.appendChild(precio);
    lista.appendChild(item);
    return item;
  };
  const gratis = () => elemento("span", "tarifa-precio gratis", enIdioma(ABONO.gratis));
  const hastaC2 = () => [chipDeZona("A"), " – ", chipDeZona("C2")];

  fila("0–14", hastaC2(), gratis());
  fila("15–25", [enIdioma(ABONO.cualquierZona)], precioDeTarifa(ABONO.joven));
  const zonas = elemento("ul", "tarifa-zonas");
  ABONO.zonas.forEach(([zona, precio]) => {
    const item = document.createElement("li");
    item.append(chipDeZona(zona), precioDeTarifa(precio));
    zonas.appendChild(item);
  });
  fila("26–64", [t("tarifa.segunZona")]).appendChild(zonas);
  fila("65+", hastaC2(), gratis());

  return [
    elemento("h3", "tarifa-grupo", enIdioma(ABONO.grupo)),
    elemento("p", "tarifa-nota", t("tarifa.ilimitados")),
    lista,
    listaDeTarifas([ABONO.tarjetaAzul]),
  ];
}

function pintarTuristico() {
  const caja = elemento("div", "tarifa-caja");
  const tabla = elemento("table", "tarifa-turistico");
  const fila = (...celdas) => {
    const tr = document.createElement("tr");
    tr.append(...celdas);
    tabla.appendChild(tr);
  };
  const cabeza = (ambito, ...contenido) => {
    const th = document.createElement("th");
    th.scope = ambito;
    th.append(...contenido);
    return th;
  };
  fila(
    cabeza("col", t("tarifa.dias")),
    // La zona A es, casi exacta, el municipio de Madrid.
    cabeza("col", chipDeZona("A"), " Madrid"),
    cabeza("col", chipDeZona("T"), ` ${t("tarifa.region")}`)
  );
  TURISTICO.filas.forEach(([dias, zonaA, zonaT]) =>
    fila(cabeza("row", String(dias)), precioDeTarifa(zonaA, "td"), precioDeTarifa(zonaT, "td"))
  );
  caja.append(tabla, elemento("p", "tarifa-nota", t("tarifa.ninos")));
  return [
    elemento("h3", "tarifa-grupo", t("tarifa.turistico")),
    elemento("p", "tarifa-nota", t("tarifa.conTarjeta")),
    caja,
  ];
}

function pintarInformacion() {
  if (informacionPintada) {
    return;
  }

  contenidoInformacion.innerHTML = "";

  const titulo = document.createElement("h2");
  titulo.id = "titulo-informacion";
  titulo.tabIndex = -1;
  titulo.className = "informacion-titulo";
  titulo.textContent = t("info.planos");
  contenidoInformacion.appendChild(titulo);

  const listaPlanos = document.createElement("ul");
  listaPlanos.className = "lista-fichas";
  PLANOS.forEach((p) => listaPlanos.appendChild(crearEnlaceExterno(p)));
  contenidoInformacion.appendChild(listaPlanos);

  const tituloTarifas = document.createElement("h2");
  tituloTarifas.className = "informacion-titulo";
  tituloTarifas.textContent = t("info.tarifas");
  contenidoInformacion.appendChild(tituloTarifas);

  const vigencia = document.createElement("p");
  vigencia.className = "informacion-vigencia";
  vigencia.textContent = t("info.vigencia", { ano: anoDeTarifas() });
  contenidoInformacion.appendChild(vigencia);

  TARIFAS.forEach((bloque) => {
    contenidoInformacion.append(
      elemento("h3", "tarifa-grupo", enIdioma(bloque.grupo)),
      listaDeTarifas(bloque.filas.filter(deEsteAno))
    );
  });
  contenidoInformacion.append(...pintarAbono(),
    ...pintarTuristico(),
    elemento("h3", "tarifa-grupo", t("tarifa.tarjetas")),
    listaDeTarifas(TARJETAS)
  );

  const listaEnlaces = document.createElement("ul");
  listaEnlaces.className = "lista-fichas";
  ENLACES_DE_TARIFAS.filter(deEsteAno).forEach((e) => listaEnlaces.appendChild(crearEnlaceExterno(e)));
  contenidoInformacion.appendChild(listaEnlaces);

  const tituloAcceso = document.createElement("h2");
  tituloAcceso.className = "informacion-titulo";
  tituloAcceso.textContent = t("info.accesibilidad");
  contenidoInformacion.appendChild(tituloAcceso);

  const explicacion = document.createElement("div");
  explicacion.className = "bloque-accesibilidad";
  explicacion.innerHTML = t("info.accesibilidad.html");
  contenidoInformacion.appendChild(explicacion);

  const listaAcceso = document.createElement("ul");
  listaAcceso.className = "lista-fichas";
  ENLACES_DE_ACCESIBILIDAD.forEach((e) => listaAcceso.appendChild(crearEnlaceExterno(e)));
  contenidoInformacion.appendChild(listaAcceso);

  informacionPintada = true;
}

botonInformacion.addEventListener("click", () => {
  const actual = vistaVisibleAhora();

  // Nunca apuntar el "Volver" a la vista de la que no se ha salido. El botón
  // vive en el pie, así que se puede pulsar estando ya en planos; sin esta
  // guarda, vistaAntesDeInformacion pasaba a valer "informacion" y Volver
  // dejaba de hacer nada. Sin historial de navegador, la única salida era
  // recargar.
  if (actual !== "informacion") {
    vistaAntesDeInformacion = actual;
  }
  pintarInformacion();
  mostrarVista("informacion");
  subtituloHeader.textContent = t("subtitulo.planos");
  escribirRuta(RUTAS.planos());
});

botonVolverInformacion.addEventListener("click", () => {
  escribirRuta(rutaDeVista(vistaAntesDeInformacion));
  mostrarVista(vistaAntesDeInformacion);
  subtituloHeader.textContent =
    vistaAntesDeInformacion === "busqueda"
      ? t("subtitulo.buscar")
      : subtituloHeader.textContent;
});

// --- AJUSTES ---
//
// Idioma, planos y tarifas, privacidad y la atribución de los datos. Se entra
// por el engranaje de la banda naranja. Vive aquí porque Planos y tarifas, que
// cuelga de él, también.
const botonAjustes = document.getElementById("boton-ajustes");
const botonVolverAjustes = document.getElementById("boton-volver-ajustes");
let vistaAntesDeAjustes = "busqueda";

botonAjustes.addEventListener("click", () => {
  const actual = vistaVisibleAhora();
  // Misma guarda que en planos: si no, Volver apuntaría a la propia vista.
  if (actual !== "ajustes") {
    vistaAntesDeAjustes = actual;
  }
  pintarBorrarSitios();
  mostrarVista("ajustes");
  escribirRuta(RUTAS.ajustes());
});

botonVolverAjustes.addEventListener("click", () => {
  escribirRuta(rutaDeVista(vistaAntesDeAjustes));
  mostrarVista(vistaAntesDeAjustes);
});

const selectorTema = document.getElementById("elegir-tema");
selectorTema.value = temaElegido();
selectorTema.addEventListener("change", () => elegirTema(selectorTema.value));
