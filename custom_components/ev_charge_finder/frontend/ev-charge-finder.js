/**
 * EV Charge Finder: the "Nearby" and "Trip" cards and the ready-made dashboard.
 *
 *   type: custom:ev-charge-finder-nearby-card
 *   type: custom:ev-charge-finder-trip-card
 *     car: <config entry id>   # optional, otherwise the card lets the user choose
 *     radius: 10               # optional, km (from the car, or from the road)
 *     min_power: 50            # optional, kW
 *
 *   strategy:                  # whole dashboard
 *     type: custom:ev-charge-finder
 *
 * All the calculations are made by the integration: the cards only show them. The map
 * is the one of Home Assistant, that also provides the background.
 */

const DOMAIN = "ev_charge_finder";
const PAGE = 30; // rows shown at first
const MOST = 200; // stations asked, and drawn on the map
const FRAMED = 40; // nearest stations the map is framed on
const FOLLOW_ZOOM = 16;
const PICKED = "picked"; // in place of the id of a station
const CAR_KEY = "ev-charge-finder-car";
const VIEW_KEY = "ev-charge-finder-view"; // how this browser shows the map
const STEP = 0.015; // km between two places that tell where the car is heading
const HOME = "https://github.com/giannisigalotti/ha-ev-charge-finder";

const TEXT = {
  en: {
    nearby: "Nearby",
    trip: "Trip",
    dashboard: "Charging stations",
    car: "Car",
    radius: "Radius (km)",
    minPower: "Minimum power (kW)",
    radiusLabel: "Distance",
    powerLabel: "Minimum power",
    networkLabel: "Network",
    sortLabel: "Order",
    within: "Within {n} km",
    fromRoute: "Within {n} km of the route",
    anyPower: "Any power",
    fromPower: "From {n} kW",
    anyNetwork: "All networks",
    distance: "Nearest first",
    order: "In road order",
    farthest: "Farthest first",
    price: "Cheapest first",
    power: "Fastest first",
    reachable: "Reachable only",
    one: "1 station",
    many: "{n} stations",
    capped: "{n} stations, the first {m} are shown",
    none: "No station matches these filters.",
    more: "Show more",
    unknownNetwork: "Unknown network",
    noAddress: "Address not available",
    near: "Near {a}",
    seeking: "Looking for the address…",
    unknownPower: "Unknown power",
    unknownPrice: "unknown price",
    about: "about {p}",
    arrive: "arrive at {n}%",
    outOfReach: "out of reach",
    nearest: "The nearest",
    next: "The next one",
    away: "{n} km",
    after: "After {n} km",
    onRoute: "on the route",
    detour: "{n} km detour",
    sockets: "Sockets",
    noSockets: "Sockets unknown",
    free: "Free points: unknown",
    priceFrom: "Price list of the network, {d}: an estimate.",
    priceEnel: "Price with the Enel app, {d}: an estimate.",
    listDated: "dated {d}",
    listRead: "undated, read on {d}",
    customers: "Reserved for customers",
    checked: "last check {d}",
    source: "Source",
    endOk: "Charging to {t}% here, you arrive at about {n}%",
    endNo: "Another stop is needed after this one",
    openMaps: "Open in maps",
    followCar: "Follow the car",
    headUp: "Turn the map the way the car goes",
    northUp: "North up",
    narrowList: "Narrow the list",
    hideList: "Hide the list",
    showList: "Show the list",
    background: "Map background",
    hudBattery: "Battery",
    hudRange: "Range",
    hudDistance: "Destination",
    hudStop: "1 stop or more",
    hudStops: "{n} stops or more",
    hudArrival: "On arrival",
    hudTime: "Arrival time",
    declared: "declared {n} km",
    carSays: "the car says {n}%",
    notEnough: "not enough",
    noTraffic: "without traffic",
    usesMore: "Worked out from your last kilometres: the car uses {n}% more than it declares.",
    usesLess: "Worked out from your last kilometres: the car uses {n}% less than it declares.",
    send: "Send to the car",
    sendStop: "Add as next stop",
    sendReplace: "Set as destination",
    sending: "Sending…",
    sent: "Command sent. Check the screen of the car: it may ignore it without telling.",
    sendError: "Not sent: {e}",
    destination: "Destination",
    picked: "Chosen destination",
    forget: "Remove",
    noDestination: "The car has no destination set. Search for one, or tap the map.",
    search: "Search for a destination",
    zone: "Zone of Home Assistant",
    searching: "Searching…",
    nothing: "Nothing found.",
    searchFailed: "The search does not answer. Try again, or tap the map.",
    searchOff: "To search for any place, turn on the online search in the options of the car.",
    noPosition: "The position of the car is not known yet: it may be asleep.",
    silent: "The car is not answering, it may be asleep. Its position or battery date from {d}.",
    noCars: "No car yet: add the EV Charge Finder integration in the settings.",
    unknownCar: "This car is no longer in EV Charge Finder.",
    notLoaded: "The car is not ready: check EV Charge Finder in the settings.",
    failed: "The stations could not be read.",
    noMap: "The map needs Home Assistant 2026.10 or later. The list works anyway.",
    loading: "Loading…",
    tripOk: "The battery is enough",
    tripLimit: "The battery is just enough",
    tripNo: "The battery is not enough",
    tripUnknown: "Battery or range unknown",
    tripKm: "{n} km",
    tripAbout: "About {n} km",
    tripArrive: "you arrive at about {n}%",
    tripEmpty: "empty after about {n} km",
    stop: "At least 1 stop is needed.",
    stops: "At least {n} stops are needed.",
    straight: "Measured as the crow flies: the real road may go elsewhere.",
    note: "Distances, battery on arrival and prices are estimates.",
    built: "Data of {d}.",
    nearbyInfo: "Charging stations around the car, on a map and in a list.",
    tripInfo: "Charging stations along the way to the destination of the car.",
    dashboardInfo: "Stations nearby and along the trip, ready without any setup.",
  },
  it: {
    nearby: "Qui vicino",
    trip: "In viaggio",
    dashboard: "Colonnine",
    car: "Auto",
    radius: "Raggio (km)",
    minPower: "Potenza minima (kW)",
    radiusLabel: "Distanza",
    powerLabel: "Potenza minima",
    networkLabel: "Rete",
    sortLabel: "Ordine",
    within: "Entro {n} km",
    fromRoute: "A {n} km dal percorso",
    anyPower: "Ogni potenza",
    fromPower: "Da {n} kW",
    anyNetwork: "Tutte le reti",
    distance: "Prima le più vicine",
    order: "In ordine di strada",
    farthest: "Prima le più avanti",
    price: "Prima le meno care",
    power: "Prima le più potenti",
    reachable: "Solo raggiungibili",
    one: "1 colonnina",
    many: "{n} colonnine",
    capped: "{n} colonnine, si vedono le prime {m}",
    none: "Nessuna colonnina con questi filtri.",
    more: "Mostra altre",
    unknownNetwork: "Rete sconosciuta",
    noAddress: "Indirizzo non disponibile",
    near: "Vicino a {a}",
    seeking: "Cerco l'indirizzo…",
    unknownPower: "Potenza sconosciuta",
    unknownPrice: "prezzo ignoto",
    about: "circa {p}",
    arrive: "arrivi al {n}%",
    outOfReach: "fuori portata",
    nearest: "La più vicina",
    next: "La prossima",
    away: "{n} km",
    after: "Dopo {n} km",
    onRoute: "sul percorso",
    detour: "deviazione {n} km",
    sockets: "Prese",
    noSockets: "Prese sconosciute",
    free: "Posti liberi: sconosciuti",
    priceFrom: "Listino della rete, {d}: è una stima.",
    priceEnel: "Prezzo con l'app Enel, {d}: è una stima.",
    listDated: "del {d}",
    listRead: "senza data, letto il {d}",
    customers: "Riservata ai clienti",
    checked: "ultima verifica {d}",
    source: "Fonte",
    endOk: "Caricando qui fino all'{t}%, arrivi con circa il {n}%",
    endNo: "Dopo questa serve un'altra sosta",
    openMaps: "Apri nelle mappe",
    followCar: "Segui l'auto",
    headUp: "Gira la mappa nella direzione dell'auto",
    northUp: "Nord in alto",
    narrowList: "Stringi l'elenco",
    hideList: "Nascondi l'elenco",
    showList: "Mostra l'elenco",
    background: "Sfondo della mappa",
    hudBattery: "Carica",
    hudRange: "Autonomia",
    hudDistance: "Destinazione",
    hudStop: "almeno 1 sosta",
    hudStops: "almeno {n} soste",
    hudArrival: "All'arrivo",
    hudTime: "Ora di arrivo",
    declared: "dichiarati {n} km",
    carSays: "l'auto dice {n}%",
    notEnough: "non basta",
    noTraffic: "senza traffico",
    usesMore: "Stima sui tuoi ultimi chilometri: l'auto consuma il {n}% in più di quanto dichiara.",
    usesLess: "Stima sui tuoi ultimi chilometri: l'auto consuma il {n}% in meno di quanto dichiara.",
    send: "Invia all'auto",
    sendStop: "Aggiungi come tappa",
    sendReplace: "Imposta come destinazione",
    sending: "Invio…",
    sent: "Comando inviato. Controlla lo schermo dell'auto: può ignorarlo senza dirlo.",
    sendError: "Non inviata: {e}",
    destination: "Destinazione",
    picked: "Destinazione scelta",
    forget: "Togli",
    noDestination: "L'auto non ha una destinazione impostata. Cercala, o tocca la mappa.",
    search: "Cerca una destinazione",
    zone: "Zona di Home Assistant",
    searching: "Cerco…",
    nothing: "Nessun risultato.",
    searchFailed: "La ricerca non risponde. Riprova, o tocca la mappa.",
    searchOff: "Per cercare qualsiasi luogo, attiva la ricerca online nelle opzioni dell'auto.",
    noPosition: "La posizione dell'auto non è ancora nota: forse dorme.",
    silent: "L'auto non risponde, forse dorme. Posizione o carica risalgono a: {d}.",
    noCars: "Nessuna auto: aggiungi l'integrazione EV Charge Finder dalle impostazioni.",
    unknownCar: "Quest'auto non è più in EV Charge Finder.",
    notLoaded: "L'auto non è pronta: controlla EV Charge Finder nelle impostazioni.",
    failed: "Non è stato possibile leggere le colonnine.",
    noMap: "La mappa richiede Home Assistant 2026.10 o successivo. L'elenco funziona lo stesso.",
    loading: "Caricamento…",
    tripOk: "La carica basta",
    tripLimit: "La carica basta a malapena",
    tripNo: "La carica non basta",
    tripUnknown: "Carica o autonomia sconosciute",
    tripKm: "{n} km",
    tripAbout: "Circa {n} km",
    tripArrive: "arrivi con circa il {n}%",
    tripEmpty: "finisce dopo circa {n} km",
    stop: "Serve almeno 1 sosta.",
    stops: "Servono almeno {n} soste.",
    straight: "Misurata in linea d'aria: la strada vera può passare altrove.",
    note: "Distanze, carica all'arrivo e prezzi sono stime.",
    built: "Dati del {d}.",
    nearbyInfo: "Le colonnine intorno all'auto, su mappa e in elenco.",
    tripInfo: "Le colonnine lungo la strada verso la destinazione dell'auto.",
    dashboardInfo: "Colonnine vicine e lungo il viaggio, pronta senza configurare nulla.",
  },
};

const SOURCES = { osm: "OpenStreetMap", ocm: "Open Charge Map" };
const SOCKETS = {
  type2: "Type 2",
  ccs2: "CCS2",
  chademo: "CHAdeMO",
  tesla: "Tesla",
  type1: "Type 1",
  ccs1: "CCS1",
  type3: "Type 3",
  schuko: "Schuko",
};
const COLORS = { ac: "#1f8a70", dc: "#d9731a", hpc: "#c2255c", unknown: "#7a7f87" };
const ICONS = { ac: "mdi:ev-plug-type2", dc: "mdi:ev-plug-ccs2", hpc: "mdi:lightning-bolt", unknown: "mdi:help" };

// The line of the route: a dark border under a bright line, each with its width.
const ROUTE = { road: ["#0b2f7a", "#1f7bff"], straight: ["#3d4148", "#9aa1ab"] };
const WIDTHS = { [ROUTE.road[0]]: 12, [ROUTE.road[1]]: 7, [ROUTE.straight[0]]: 9, [ROUTE.straight[1]]: 5 };
// The list next to the map: whole, a narrow column, or none. The button goes to the next.
const LISTS = {
  open: ["narrow", "mdi:arrow-collapse-right", "narrowList"],
  narrow: ["closed", "mdi:arrow-expand", "hideList"],
  closed: ["open", "mdi:format-list-bulleted", "showList"],
};
// The backgrounds that the map of Home Assistant can draw.
const STYLES = {
  default: ["Home Assistant", "Home Assistant"],
  colorful: ["Colorful", "Colorata"],
  natural: ["Natural", "Naturale"],
  muted: ["Muted", "Tenue"],
  gray: ["Gray", "Grigia"],
  toner: ["High contrast", "Contrasto alto"],
  neon: ["Neon, dark", "Neon, scura"],
};

// --- Pure functions ------------------------------------------------------------

export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** Fill the {placeholders} of a text. */
export const fill = (text, values = {}) =>
  text.replace(/\{(\w+)\}/g, (all, key) => (key in values ? values[key] : all));

export const textsFor = (language) =>
  TEXT[String(language || "en").toLowerCase().split(/[-_]/)[0]] || TEXT.en;

/** Class of a station, that gives its colour. */
export function speed(station) {
  if (!station.power_kw) return "unknown";
  if (station.current === "dc") return station.power_kw >= 100 ? "hpc" : "dc";
  return station.current === "ac" ? "ac" : "unknown";
}

/** Symbol of a station: the one chosen for its network, or the one of its class. */
export function symbolHtml(station, symbols, size) {
  const chosen = (symbols && Object.hasOwn(symbols, station.network) && symbols[station.network]) || {};
  if (chosen.image) {
    return `<img src="${esc(chosen.image)}" alt="" style="width:${size}px;height:${size}px;object-fit:contain;border-radius:3px;background:#fff">`;
  }
  return `<ha-icon icon="${esc(chosen.icon || ICONS[speed(station)])}" style="--mdc-icon-size:${size}px;display:flex;color:#fff"></ha-icon>`;
}

/** Choices of a numeric filter: the usual ones plus the one in use. */
export function choices(usual, current) {
  const all = new Set(usual);
  if (Number.isFinite(current)) all.add(current);
  return [...all].sort((a, b) => a - b);
}

/** Address that opens a place in the maps of the phone, for the directions. */
export const mapsUrl = (station) =>
  "https://www.google.com/maps/dir/?" +
  new URLSearchParams({
    api: "1",
    destination: `${station.latitude},${station.longitude}`,
    travelmode: "driving",
  });

/** Distance in km between two places, good enough for a map. */
export function kmBetween([lat1, lon1], [lat2, lon2]) {
  const rad = Math.PI / 180;
  const x = (lon2 - lon1) * rad * Math.cos(((lat1 + lat2) / 2) * rad);
  return Math.hypot(x, (lat2 - lat1) * rad) * 6371;
}

/** Direction from a place to another, in degrees clockwise from north. */
export function bearing([lat1, lon1], [lat2, lon2]) {
  const east = (lon2 - lon1) * Math.cos((((lat1 + lat2) / 2) * Math.PI) / 180);
  return ((Math.atan2(east, lat2 - lat1) * 180) / Math.PI + 360) % 360;
}

/** Direction of a route where it passes by a place, or null when it does not. */
export function routeBearing(route, [lat, lon]) {
  const x = Math.cos((lat * Math.PI) / 180);
  let best = null;
  let least = 0.1; // km
  for (let i = 1; i < (route || []).length; i += 1) {
    const [a, b] = [route[i - 1], route[i]];
    const [dx, dy] = [(b[1] - a[1]) * x, b[0] - a[0]];
    const length = dx * dx + dy * dy;
    if (!length) continue;
    const along = Math.min(1, Math.max(0, ((lon - a[1]) * x * dx + (lat - a[0]) * dy) / length));
    const km = kmBetween([lat, lon], [a[0] + along * (b[0] - a[0]), a[1] + along * (b[1] - a[1])]);
    if (km < least) [least, best] = [km, bearing(a, b)];
  }
  return best;
}

/** The first station the car gets to, whatever the order of the list. */
export function nearestStation(stations) {
  let first = null;
  for (const s of stations) if (!first || s.distance_km + s.detour_km < first.distance_km + first.detour_km) first = s;
  return first?.id;
}

/** The numbers shown big above the map. */
export function hudTiles({ car, trip }, T, num, time) {
  const tiles = [];
  const add = (label, value, note = "", kind = "") => tiles.push({ label, value, note, kind });
  const battery = car.battery_now ?? car.battery;
  if (battery !== null && battery !== undefined) add(T.hudBattery, `${num(battery)}%`);
  if (Number.isFinite(car.range_km)) {
    const differs = Math.abs(car.consumption - 1) >= 0.05 && Number.isFinite(car.declared_range_km);
    add(T.hudRange, `${num(car.range_km)} km`, differs ? fill(T.declared, { n: num(car.declared_range_km) }) : "");
  }
  if (!trip) return tiles;
  // What the car says is about its own destination.
  const said = car.destination ? car.forecast : null;
  add(T.hudDistance, `${num(trip.distance_km)} km`);
  const stops = trip.minimum_stops > 0 ? fill(trip.minimum_stops === 1 ? T.hudStop : T.hudStops, { n: num(trip.minimum_stops) }) : "";
  const note = [Number.isFinite(said?.battery) ? fill(T.carSays, { n: num(said.battery) }) : "", stops].filter(Boolean).join(", ");
  if (trip.reach === "no") add(T.hudArrival, T.notEnough, note, "no");
  else if (trip.battery_on_arrival !== null) add(T.hudArrival, `${num(trip.battery_on_arrival)}%`, note, trip.reach);
  if (said?.at) add(T.hudTime, time(said.at));
  else if (Number.isFinite(trip.minutes)) add(T.hudTime, time(Date.now() + trip.minutes * 60000), T.noTraffic);
  return tiles;
}

/** What the estimate is made on, when it is not simply what the car declares. */
export function consumptionNote(consumption, T, num) {
  const percent = Math.round((consumption - 1) * 100);
  if (!Number.isFinite(percent) || Math.abs(percent) < 5) return "";
  return fill(percent > 0 ? T.usesMore : T.usesLess, { n: num(Math.abs(percent)) });
}

/** Where an entity is now, ahead of the results that come every few seconds. */
export function livePosition(state) {
  const { latitude, longitude } = state?.attributes || {};
  if (["unavailable", "unknown"].includes(state?.state)) return null;
  return Number.isFinite(latitude) && Number.isFinite(longitude) ? [latitude, longitude] : null;
}

/** Cars for the map, the chosen one last; those parked together stand side by side. */
export function carPins(chosen, others) {
  const placed = [{ ...chosen, chosen: true, shift: 0 }];
  for (const car of others) {
    const together = placed.filter((p) => kmBetween(p.position, car.position) < 0.15).length;
    placed.push({ ...car, chosen: false, shift: together });
  }
  return placed.reverse();
}

/** Zones of Home Assistant whose name contains a text. */
export function zonesLike(states, text, detail) {
  const plain = (value) => String(value).normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const wanted = plain(text.trim());
  return Object.values(states || {})
    .filter((s) => s.entity_id.startsWith("zone.") && Number.isFinite(s.attributes.latitude) && Number.isFinite(s.attributes.longitude))
    .map((s) => ({ name: s.attributes.friendly_name || s.entity_id, detail, position: [s.attributes.latitude, s.attributes.longitude] }))
    .filter((p) => plain(p.name).includes(wanted))
    .sort((a, b) => a.name.localeCompare(b.name))
    .slice(0, 5);
}

/** What can be sent to the car: a stop only when the car has a trip, or was just sent one. */
export function sendModes(device, carHasTrip) {
  if (!device) return [];
  return carHasTrip
    ? [
        ["next_stop", "sendStop"],
        ["replace", "sendReplace"],
      ]
    : [["replace", "send"]];
}

/** The message for the search, from what the card shows now. */
export function searchMessage(car, filters, { along, picked }) {
  const message = {
    type: `${DOMAIN}/stations`,
    config_entry_id: car,
    along_route: along,
    reachable_only: filters.reachable,
    sort: filters.sort,
    limit: MOST,
  };
  if (Number.isFinite(filters.radius)) message.radius = filters.radius;
  if (Number.isFinite(filters.minPower)) message.min_power = filters.minPower;
  if (filters.network) message.networks = [filters.network];
  if (along && picked) message.destination = picked;
  return message;
}

/** Title and lines of the box above the trip. */
export function tripSummary(trip, T, num) {
  const title = { ok: T.tripOk, limit: T.tripLimit, no: T.tripNo }[trip.reach] || T.tripUnknown;
  const parts = [fill(trip.road ? T.tripKm : T.tripAbout, { n: num(trip.distance_km) })];
  if (trip.reach === "ok" || trip.reach === "limit") {
    parts.push(fill(T.tripArrive, { n: num(trip.battery_on_arrival) }));
  }
  if (trip.empty_after_km !== null) parts.push(fill(T.tripEmpty, { n: num(trip.empty_after_km) }));
  let text = `${parts.join(", ")}.`;
  if (trip.minimum_stops === 1) text += ` ${T.stop}`;
  else if (trip.minimum_stops > 1) text += ` ${fill(T.stops, { n: num(trip.minimum_stops) })}`;
  return { title, text, warning: trip.road ? "" : T.straight };
}

// --- Cards ---------------------------------------------------------------------

const Base = globalThis.HTMLElement ?? class {};

const CSS = `
:host { display:block; container-type:inline-size; }
* { box-sizing:border-box; }
[hidden] { display:none !important; }
ha-card { padding:12px; color:var(--primary-text-color); }
.map { height:clamp(260px, 42vh, 460px); border-radius:10px; overflow:hidden; background:var(--secondary-background-color); position:relative; z-index:0; }
.map ha-map { height:100%; width:100%; }
.map p { margin:0; padding:16px; }
.left { min-width:0; }
.hud { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }
.tile { flex:1 1 90px; min-width:0; padding:8px 10px; border-radius:10px; background:var(--secondary-background-color); border-bottom:3px solid transparent; }
.tile b { display:block; font-size:22px; line-height:1.25; font-weight:600; white-space:nowrap; }
.tile .small { display:block; line-height:1.3; }
.tile.ok { border-color:var(--success-color); }
.tile.limit { border-color:var(--warning-color); }
.tile.no { border-color:var(--error-color); }
.tile.no b { font-size:18px; line-height:1.53; }
.tools { position:absolute; z-index:2; right:10px; top:10px; display:flex; flex-direction:column; align-items:flex-end; gap:8px; pointer-events:none; }
.tools > * { pointer-events:auto; }
.tool { position:relative; width:40px; height:40px; padding:0; display:inline-flex; align-items:center; justify-content:center; border:0; border-radius:50%; background:var(--card-background-color); color:var(--primary-text-color); box-shadow:0 1px 4px #0006; cursor:pointer; }
.tool[aria-pressed=true] { background:var(--primary-color); color:var(--text-primary-color, #fff); }
.tool select { position:absolute; inset:0; width:100%; height:100%; padding:0; border-radius:50%; opacity:0; cursor:pointer; }
.tool:focus-within { outline:2px solid var(--primary-color); outline-offset:2px; }
.follow { height:40px; padding:0 14px 0 10px; display:inline-flex; align-items:center; gap:6px; font:inherit; font-size:14px; font-weight:500; border:0; border-radius:20px; background:var(--card-background-color); color:var(--primary-text-color); box-shadow:0 1px 4px #0006; cursor:pointer; }
.follow[aria-pressed=true] { background:var(--primary-color); color:var(--text-primary-color, #fff); }
.banner { border-radius:10px; padding:12px; margin-bottom:12px; background:var(--secondary-background-color); border-left:4px solid var(--divider-color); }
.banner b { display:block; }
.banner.ok { border-color:var(--success-color); }
.banner.limit { border-color:var(--warning-color); }
.banner.no { border-color:var(--error-color); }
.search { position:relative; margin-bottom:12px; }
.search input { box-sizing:border-box; width:100%; height:44px; font:inherit; font-size:16px; color:inherit; background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:22px; padding:0 16px; }
.places { position:absolute; z-index:5; left:0; right:0; top:48px; max-height:320px; overflow:auto; background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; box-shadow:0 4px 12px rgba(0,0,0,.25); }
.places [role=option] { padding:10px 16px; cursor:pointer; overflow-wrap:anywhere; }
.places [aria-selected=true], .places [role=option]:hover { background:var(--secondary-background-color); }
.places p { margin:0; padding:10px 16px; }
.bar { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0; }
select, .check { height:40px; max-width:100%; font:inherit; font-size:14px; color:inherit; background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:20px; padding:0 12px; }
.check { display:inline-flex; align-items:center; gap:8px; cursor:pointer; }
.check input { width:18px; height:18px; margin:0; accent-color:var(--primary-color); }
.small { color:var(--secondary-text-color); font-size:13px; line-height:1.4; overflow-wrap:anywhere; }
.since { margin:0 0 8px; }
.count { margin:0 0 4px; }
ul { list-style:none; margin:0; padding:0; }
li { border-top:1px solid var(--divider-color); }
.row { width:100%; display:flex; gap:10px; align-items:center; padding:11px 0; font:inherit; text-align:left; color:inherit; background:none; border:0; cursor:pointer; }
.grow { flex:1; min-width:0; }
.right { text-align:right; flex:none; max-width:40%; }
.name { font-weight:600; overflow-wrap:anywhere; }
.kw { display:flex; flex-direction:column; align-items:center; gap:2px; flex:none; width:64px; text-align:center; border-radius:8px; padding:6px 0; font-size:13px; font-weight:600; color:#fff; }
.far .kw { opacity:.45; }
.nearest { box-shadow:inset 4px 0 0 var(--primary-color); background:color-mix(in srgb, var(--primary-color) 14%, transparent); border-radius:10px; }
.nearest .row { padding-left:12px; padding-right:10px; }
.badge { display:inline-block; margin-bottom:2px; padding:1px 8px; border-radius:9px; font-size:12px; line-height:16px; font-weight:600; background:var(--primary-color); color:var(--text-primary-color, #fff); }
.open { background:var(--secondary-background-color); border-radius:10px; }
.open .row, .open .more-info { padding-left:10px; padding-right:10px; }
.more-info { padding-bottom:12px; display:grid; gap:6px; font-size:14px; }
.actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:4px; }
.button { min-height:40px; display:inline-flex; align-items:center; font:inherit; font-size:14px; font-weight:500; padding:0 16px; border-radius:20px; border:1px solid var(--primary-color); color:var(--primary-color); background:none; text-decoration:none; cursor:pointer; }
.button.main { background:var(--primary-color); color:var(--text-primary-color, #fff); }
.button:disabled { opacity:.5; cursor:default; }
.link { font:inherit; min-height:40px; border:0; background:none; color:var(--primary-color); cursor:pointer; padding:0 4px; }
.error { color:var(--error-color); }
.footer { margin:12px 0 0; }
:is(button, a, select, input):focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
/* Without the list: a wide map, and only the station touched, over it. The numbers
   above the map already say what the banner does. */
.slim .banner.told { display:none; }
.closed, .narrow { position:relative; }
.closed .map, .narrow .map, .narrow .side { height:calc(100vh - var(--header-height, 56px) - 236px); min-height:300px; }
.closed .side { position:absolute; z-index:3; left:10px; right:10px; bottom:34px; max-width:460px; max-height:55%; overflow:auto; border-radius:10px; box-shadow:0 2px 10px #0006; }
.closed .side > :not(ul), .closed li:not(.open) { display:none; }
.closed li { border:0; }
/* A narrow column: power, distance and battery on arrival; the rest opens over the map. */
.tiny, .head { display:none; }
.narrow { display:grid; grid-template-columns:minmax(0,1fr) 76px; column-gap:8px; }
.narrow .left { display:contents; }
.narrow .hud { grid-column:1 / -1; }
.narrow .side { overflow:hidden auto; scrollbar-width:none; }
.narrow .side > :not(ul), .narrow .grow, .narrow .right { display:none; }
.narrow .row { flex-direction:column; gap:3px; padding:8px 4px; text-align:center; }
.narrow .tiny { display:block; font-size:14px; line-height:1.25; }
.narrow .tiny b { display:block; }
.narrow .more-info { position:absolute; z-index:3; left:10px; right:94px; bottom:34px; max-width:460px; max-height:50%; overflow:auto; padding-top:10px; border-radius:10px; background:var(--secondary-background-color); box-shadow:0 2px 10px #0006; }
.narrow .head { display:flex; width:100%; padding:0; justify-content:space-between; gap:10px; font:inherit; font-weight:600; text-align:left; color:inherit; background:none; border:0; cursor:pointer; }
@container (min-width:800px) {
  .body.open-list { display:grid; grid-template-columns:minmax(0,1.4fr) minmax(340px,1fr); gap:16px; align-items:start; }
  .body:not(.narrow) .left { position:sticky; top:calc(var(--header-height, 56px) + 12px); height:calc(100vh - var(--header-height, 56px) - 48px); min-height:360px; display:flex; flex-direction:column; }
  .narrow .map, .narrow .side { height:calc(100vh - var(--header-height, 56px) - 140px); }
  .body:not(.narrow) .left .map { flex:1; height:auto; min-height:0; }
  .bar { margin-top:0; }
}
`;

class FinderCard extends Base {
  constructor() {
    super();
    this._filters = { network: "", sort: "distance", reachable: false };
    this._shown = PAGE;
    this._dots = new Map();
    this._token = 0;
    this._view = readView();
  }

  static getConfigForm() {
    const T = textsFor(document.documentElement.lang);
    const number = (max, unit) => ({ number: { min: 0, max, mode: "box", unit_of_measurement: unit } });
    return {
      schema: [
        { name: "car", selector: { config_entry: { integration: DOMAIN } } },
        { name: "radius", selector: number(300, "km") },
        { name: "min_power", selector: number(1000, "kW") },
      ],
      computeLabel: (field) => ({ car: T.car, radius: T.radius, min_power: T.minPower })[field.name],
    };
  }

  setConfig(config) {
    this._config = config || {};
    const { radius, min_power: power } = this._config;
    // A radius of zero finds nothing: it means "as in the options of the car".
    this._filters.radius = Number(radius) > 0 ? Number(radius) : undefined;
    this._filters.minPower = power === undefined || power === null ? this.defaultPower : Number(power);
    if (this._hass && this.isConnected) this._start();
  }

  set hass(hass) {
    const first = !this._hass;
    const language = this._hass?.locale?.language;
    const before = this._hass?.states;
    this._hass = hass;
    if (this._map) this._map.hass = hass;
    if (this._data && this._cars?.some((c) => before?.[c.location] !== hass.states?.[c.location])) this._moved();
    if (first && this.isConnected) this._start();
    else if (language !== hass.locale?.language && this._built) {
      this._build();
      this._render();
    }
  }

  connectedCallback() {
    if (this._hass && this._config) this._start();
  }

  disconnectedCallback() {
    this._stop();
  }

  getCardSize() {
    return 12;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6 };
  }

  get T() {
    return textsFor(this._hass?.locale?.language || this._hass?.language);
  }

  num(value, digits = 0) {
    return Number(value).toLocaleString(this._hass?.locale?.language, { maximumFractionDigits: digits });
  }

  day(value) {
    const date = new Date(`${String(value).slice(0, 10)}T12:00:00`);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString(this._hass?.locale?.language);
  }

  /** Date and time, only the time when it is today. */
  moment(value) {
    const date = new Date(value);
    const time = { hour: "2-digit", minute: "2-digit" };
    const today = date.toDateString() === new Date().toDateString();
    return date.toLocaleString(this._hass?.locale?.language, today ? time : { day: "numeric", month: "short", ...time });
  }

  // --- Data

  async _start() {
    this._stop();
    this._build();
    const run = ++this._run || (this._run = 1);
    const connection = this._hass.connection;
    this._ready = () => this._start();
    connection.addEventListener?.("ready", this._ready);
    this._readyOn = connection;
    try {
      this._cars = await this._hass.callWS({ type: `${DOMAIN}/cars` });
    } catch {
      if (run === this._run) this._message(this.T.failed);
      return;
    }
    if (run !== this._run) return;
    this._car = this._chooseCar();
    this._fillControls();
    if (!this._car) {
      this._message(this._config.car && this._cars.length ? this.T.unknownCar : this.T.noCars);
      return;
    }
    // The other cars are followed too: they are on the map.
    const unsubscribe = await Promise.all(
      this._cars.map((c) =>
        connection
          .subscribeMessage(() => this._changed(), { type: `${DOMAIN}/follow`, config_entry_id: c.entry_id })
          .catch(() => undefined),
      ),
    );
    if (run !== this._run) {
      for (const stop of unsubscribe) stop?.();
      return;
    }
    this._unsubscribe = unsubscribe;
    this._load();
  }

  _stop() {
    this._run = (this._run || 0) + 1;
    this._token += 1;
    this._loading = this._again = false;
    this._endDrag();
    clearTimeout(this._later);
    this._readyOn?.removeEventListener?.("ready", this._ready);
    this._readyOn = undefined;
    const unsubscribe = this._unsubscribe || [];
    this._unsubscribe = undefined;
    // After a lost connection there is nothing left to unsubscribe from.
    for (const stop of unsubscribe) if (stop) Promise.resolve(stop()).catch(() => undefined);
  }

  _chooseCar() {
    if (this._config.car) return this._cars.find((c) => c.entry_id === this._config.car);
    let last = this._wanted;
    try {
      last ??= localStorage.getItem(CAR_KEY);
    } catch {
      /* no storage: the first car */
    }
    return this._cars.find((c) => c.entry_id === last) || this._cars[0];
  }

  _changed() {
    // The car that was not ready may be so now: its networks are needed too.
    if (!this._car.loaded) {
      this._start();
      return;
    }
    // An answer may take longer than the time between two changes, when the road is
    // asked: it is waited for, or nothing would ever be shown while driving.
    if (this._loading) {
      this._again = true;
      return;
    }
    clearTimeout(this._later);
    this._later = setTimeout(() => this._load(), 200);
  }

  async _load() {
    if (!this._car) return;
    const token = ++this._token;
    this._loading = true;
    this._again = false;
    if (!this._data) this._message(this.T.loading);
    try {
      const data = await this._hass.callWS(
        searchMessage(this._car.entry_id, this._filters, { along: this.along, picked: this._picked }),
      );
      if (token !== this._token) return;
      this._loading = false;
      this._data = data;
      this._nearest = nearestStation(data.stations);
    } catch (err) {
      if (token !== this._token) return;
      this._loading = false;
      this._data = undefined;
      this._message(err?.code === "not_loaded" ? this.T.notLoaded : this.T.failed);
      return;
    }
    this._fillControls();
    this._render();
    if (this._again) this._changed();
  }

  // --- Page

  _build() {
    const T = this.T;
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${CSS}</style><ha-card>
      <div class="banner" role="status" hidden></div>
      <div class="search" hidden>
        <input type="search" role="combobox" aria-expanded="false" aria-controls="places" aria-autocomplete="list" autocomplete="off" enterkeyhint="search" maxlength="100" aria-label="${esc(T.search)}" placeholder="${esc(T.search)}">
        <div class="places" hidden><div id="places" role="listbox" aria-label="${esc(T.search)}"></div><p class="small" role="status" hidden></p></div>
      </div>
      <div class="body"><div class="left"><div class="hud" hidden></div><div class="map"></div></div><div class="side">
        <div class="bar">
          <select id="car" aria-label="${esc(T.car)}" hidden></select>
          <select id="radius" aria-label="${esc(T.radiusLabel)}"></select>
          <select id="minPower" aria-label="${esc(T.powerLabel)}"></select>
          <select id="network" aria-label="${esc(T.networkLabel)}"></select>
          <select id="sort" aria-label="${esc(T.sortLabel)}"></select>
          <label class="check"><input type="checkbox" id="reachable">${esc(T.reachable)}</label>
        </div>
        <p class="since small" hidden></p><p class="count small" aria-live="polite"></p><ul></ul><p class="footer small"></p>
      </div></div></ha-card>`;
    this._built = true;
    this._map = undefined;
    this._frame = undefined;
    this._endDrag();
    root.querySelector(".bar").addEventListener("change", (ev) => this._filter(ev.target));
    root.querySelector("ha-card").addEventListener("click", (ev) => this._click(ev));
    this.listenSearch();
    this._fillControls();
    this._loadMap();
  }

  $(selector) {
    return this.shadowRoot.querySelector(selector);
  }

  _fillControls() {
    const T = this.T;
    const used = this._data?.filters;
    const options = (id, list, value) => {
      const select = this.$(`#${id}`);
      const html = list.map(([v, text]) => `<option value="${esc(v)}">${esc(text)}</option>`).join("");
      if (select._html !== html) select.innerHTML = select._html = html;
      select.value = String(value);
    };
    const radius = this._filters.radius ?? used?.radius;
    const power = this._filters.minPower ?? used?.min_power ?? 0;
    options("radius", choices(this.radii, radius).map((n) => [n, fill(this.along ? T.fromRoute : T.within, { n: this.num(n, 1) })]), radius);
    options("minPower", choices([0, 22, 50, 100, 150], power).map((n) => [n, n ? fill(T.fromPower, { n: this.num(n, 1) }) : T.anyPower]), power);
    options("network", [["", T.anyNetwork], ...(this._car?.networks || []).map((n) => [n, n])], this._filters.network);
    options("sort", this.sorts.map(([value, text]) => [value, T[text]]), this._filters.sort);
    this.$("#reachable").checked = this._filters.reachable;
    options("car", (this._cars || []).map((c) => [c.entry_id, c.name]), this._car?.entry_id);
    this.$("#car").hidden = Boolean(this._config.car) || (this._cars || []).length < 2;
  }

  _filter(control) {
    if (control.id === "car") {
      this._switchCar(control.value);
      return;
    }
    const value = control.type === "checkbox" ? control.checked : control.value;
    this._filters[control.id] = ["radius", "minPower"].includes(control.id) ? Number(value) : value;
    this._shown = PAGE;
    if (control.id === "radius") this._frame = undefined;
    this._load();
  }

  _switchCar(id) {
    try {
      localStorage.setItem(CAR_KEY, id);
    } catch {
      /* not remembered: chosen again in _chooseCar */
    }
    this._wanted = id;
    this._following = false;
    this._heading = this._from = undefined;
    this._data = this._picked = this._pickedName = this._opened = this._sent = undefined;
    this._filters.network = "";
    this._start();
  }

  _click(ev) {
    const target = ev.target.closest?.("[data-do]");
    if (!target) return;
    const { do: what, id, mode } = target.dataset;
    if (what === "open") this._open(this._opened === id ? undefined : id, true);
    else if (what === "more") {
      this._shown += PAGE;
      this._renderList();
    } else if (what === "send") this._send(id, mode);
    else if (what === "forget") this._pick(undefined);
    else if (what === "follow") {
      const on = !this._following;
      this._follow(on);
      if (!on) {
        this._frame = undefined; // back to the whole picture
        this._drawMap();
      }
    }
    else if (what === "turn") this._turn();
    else if (what === "list") this._toggleList();
    else if (what === "place") this._take(this._places[Number(target.dataset.index)]);
  }

  _message(text) {
    this.$(".count").textContent = text;
    this.$("ul").innerHTML = "";
    this.$("ul")._html = "";
    this.$(".footer").textContent = "";
    this.$(".banner").hidden = this.$(".since").hidden = this.$(".search").hidden = this.$(".hud").hidden = true;
    this._drawMap();
  }

  _render() {
    const { car, stations, total, attribution, data_built: built } = this._data || {};
    if (!stations) return;
    const T = this.T;
    this._renderBanner();
    this._renderHud();
    this.$(".since").hidden = !car.since;
    if (car.since) this.$(".since").textContent = fill(T.silent, { d: this.moment(car.since) });
    if (!car.position) this.$(".count").textContent = T.noPosition;
    else if (this.along && !this._data.trip) this.$(".count").textContent = "";
    else if (!total) this.$(".count").textContent = T.none;
    else if (total === 1) this.$(".count").textContent = T.one;
    else {
      const text = total > stations.length ? T.capped : T.many;
      this.$(".count").textContent = fill(text, { n: this.num(total), m: this.num(stations.length) });
    }
    const oldest = Object.values(built || {}).filter(Boolean).sort()[0];
    this.$(".footer").textContent = [T.note, oldest && fill(T.built, { d: this.day(oldest) }), attribution].filter(Boolean).join(" ");
    this._renderList();
    this._drawMap();
  }

  _renderBanner() {}

  _renderHud() {
    const time = (value) => new Date(value).toLocaleTimeString(this._hass?.locale?.language, { hour: "2-digit", minute: "2-digit" });
    const tiles = hudTiles(this._data, this.T, (n) => this.num(n), time);
    const hud = this.$(".hud");
    hud.hidden = !tiles.length;
    const html = tiles
      .map((x) => `<div class="tile ${x.kind}"><span class="small">${esc(x.label)}</span><b>${esc(x.value)}</b>${x.note ? `<span class="small">${esc(x.note)}</span>` : ""}</div>`)
      .join("");
    if (hud._html !== html) hud.innerHTML = hud._html = html;
  }

  listenSearch() {}

  _renderList() {
    const list = this.$("ul");
    const stations = this._data?.stations || [];
    const html =
      stations.slice(0, this._shown).map((s) => this._row(s)).join("") +
      (stations.length > this._shown ? `<li><button class="link" data-do="more">${esc(this.T.more)}</button></li>` : "");
    if (list._html === html) return;
    // The list is written again when the car moves: the keyboard stays where it was.
    const focused = this.shadowRoot.activeElement?.dataset?.key;
    list.innerHTML = list._html = html;
    if (focused) list.querySelector(`[data-key="${CSS_escape(focused)}"]`)?.focus();
  }

  _row(s) {
    const T = this.T;
    const open = s.id === this._opened;
    const near = s.id === this._nearest;
    const price = s.price ? fill(T.about, { p: this._price(s.price) }) : T.unknownPrice;
    const kw = s.power_kw ? `${this.num(s.power_kw)} kW` : "? kW";
    return `<li class="${open ? "open" : ""} ${near ? "nearest" : ""} ${s.reach === "no" ? "far" : ""}">
      <button class="row" data-do="open" data-id="${esc(s.id)}" data-key="${esc(s.id)}" aria-expanded="${open}" title="${esc(this.title(s))}">
        <span class="kw" style="background:${COLORS[speed(s)]}"${s.power_kw ? "" : ` title="${esc(T.unknownPower)}"`}>${symbolHtml(s, this._data.symbols, 20)}<span>${kw}</span></span>
        <span class="grow">${near ? `<span class="badge">${esc(this.along ? T.next : T.nearest)}</span><br>` : ""}<span class="name">${esc(this.title(s))}</span>
          <span class="small" style="display:block">${esc(this.where(s))}</span></span>
        <span class="right"><span>${esc(this.reach(s))}</span><span class="small" style="display:block">${esc(price)}</span></span>
        <span class="tiny"><b>${this.num(s.distance_km + s.detour_km, 0)} km</b>${esc(s.reach === "no" ? T.outOfReach : s.battery_on_arrival === null ? "" : `${this.num(s.battery_on_arrival)}%`)}</span>
      </button>${open ? this._details(s) : ""}</li>`;
  }

  _price(price) {
    const value = new Intl.NumberFormat(this._hass?.locale?.language, { style: "currency", currency: price.currency }).format(price.per_kwh);
    return `${value}/kWh`;
  }

  title(s) {
    const own = s.name && s.name !== s.address && s.name !== s.city ? s.name : "";
    return s.network || own || this.T.unknownNetwork;
  }

  address(s) {
    if (!s.address && s.near) return fill(this.T.near, { a: s.near });
    if (!s.address && s.id === this._seeking) return this.T.seeking;
    return [s.address, s.city].filter(Boolean).join(", ") || this.T.noAddress;
  }

  arrival(s) {
    if (s.reach === "no") return this.T.outOfReach;
    if (s.battery_on_arrival === null) return "";
    return fill(this.T.arrive, { n: this.num(s.battery_on_arrival) });
  }

  _details(s) {
    const T = this.T;
    const sockets = s.sockets.map((k) => {
      const name = `${k.count ? `${k.count} × ` : ""}${SOCKETS[k.type] || k.type || "?"}`;
      return k.power_kw ? `${name} ${this.num(k.power_kw, 1)} kW` : name;
    });
    const lines = [
      s.network && s.name !== s.network ? s.name : "",
      this.detailWhere(s),
      sockets.length ? `${T.sockets}: ${sockets.join(", ")}` : T.noSockets,
      T.free,
      s.access === "customers" ? T.customers : "",
    ];
    if (s.price) {
      const { dated, read_on: read, kind } = s.price;
      const when = dated ? fill(T.listDated, { d: this.day(dated) }) : fill(T.listRead, { d: this.day(read) });
      lines.push(fill(kind === "enel_app" ? T.priceEnel : T.priceFrom, { d: when }));
    }
    const sources = [...new Set(s.sources.map((x) => SOURCES[x.split(":")[0]] || x))].join(", ");
    const checked = s.updated ? `, ${fill(T.checked, { d: this.day(s.updated) })}` : "";
    lines.push(`${T.source}: ${sources}${checked}`);
    const sent = this._sent?.id === s.id ? this._sent : undefined;
    const busy = this._sent?.state === "sending";
    const buttons = sendModes(this._car?.send_device, this._hasTrip()).map(
      ([mode, text], i) =>
        `<button class="button ${i ? "" : "main"}" data-do="send" data-mode="${mode}" data-id="${esc(s.id)}" data-key="${esc(`${mode} ${s.id}`)}"${busy ? " disabled" : ""}>${esc(T[text])}</button>`,
    );
    const head = `<button type="button" class="head" data-do="open" data-id="${esc(s.id)}"><span>${esc(this.title(s))}<span class="small" style="display:block">${esc(this.where(s))}</span></span><ha-icon icon="mdi:close"></ha-icon></button>`;
    return `<div class="more-info">${head}${lines.filter(Boolean).map((x) => `<div>${esc(x)}</div>`).join("")}
      <div class="actions">${buttons.join("")}<a class="button" href="${esc(mapsUrl(s))}" target="_blank" rel="noreferrer noopener">${esc(T.openMaps)}</a></div>
      ${sent ? `<div role="status" class="${sent.state === "error" ? "error" : ""}">${esc(sent.text)}</div>` : ""}</div>`;
  }

  _open(id, fromList) {
    this._opened = id;
    if (this._sent?.state !== "sending") this._sent = undefined;
    const stations = this._data?.stations || [];
    const index = stations.findIndex((s) => s.id === id);
    if (index >= this._shown) this._shown = index + 1;
    this._renderList();
    if (index < 0) this._frame = undefined; // closed: back to the whole picture
    this._drawMap();
    if (index < 0) return;
    this._seek(stations[index]);
    if (fromList) {
      this._follow(false);
      this._straighten();
      const zoom = Math.max(this._map?.getView?.()?.zoom ?? 0, 14);
      this._map?.setView([stations[index].latitude, stations[index].longitude], zoom);
    } else this.$(`[data-key="${CSS_escape(id)}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  /** Ask where a station without an address is: only when the user opens it. */
  async _seek(station) {
    if (station.address || typeof station.near === "string" || !this._data.find_addresses) return;
    const { id } = station;
    if (this._seeking === id) return;
    this._seeking = id;
    this._renderList();
    let near;
    try {
      ({ near } = await this._hass.callWS({
        type: `${DOMAIN}/address`,
        config_entry_id: this._car.entry_id,
        station_id: id,
      }));
    } catch {
      /* it stays without an address, and is asked again when opened again */
    }
    if (this._seeking === id) this._seeking = undefined;
    // The stations may have been read again meanwhile.
    const now = this._data?.stations.find((s) => s.id === id);
    if (now && near !== undefined) now.near = near;
    this._renderList();
  }

  /** The car tells its trip minutes later: the one just sent from here counts at once. */
  _hasTrip() {
    return Boolean(this._data.car.destination || (this._picked && this._picked === this._pickedSent));
  }

  /** Send a station, or the destination chosen on the card. */
  async _send(id, mode) {
    const picked = id === PICKED ? this._picked : undefined;
    const station = this._data?.stations.find((s) => s.id === id);
    const place = picked || (station && [station.latitude, station.longitude]);
    const device = this._car?.send_device;
    if (!place || !device || this._sent?.state === "sending") return;
    this._sent = { id, state: "sending", text: this.T.sending };
    this._renderSent();
    try {
      await this._hass.callService(
        "tesla_dashboard",
        "navigate",
        { device_id: device, latitude: place[0], longitude: place[1], mode },
        undefined,
        false,
      );
      this._sent = { id, state: "sent", text: this.T.sent };
      if (picked) this._pickedSent = picked;
    } catch (err) {
      this._sent = { id, state: "error", text: fill(this.T.sendError, { e: err?.message || "?" }) };
    }
    this._renderSent();
  }

  _renderSent() {
    if (!this._data) return; // another car was chosen meanwhile
    this._renderBanner();
    this._renderList();
  }

  // --- Map

  async _loadMap() {
    const holder = this.$(".map");
    const found = await loadHaMap();
    if (holder !== this.$(".map")) return; // built again meanwhile
    // The points of the card are the "editable locations" of the map, never editable.
    if (!found || !("editableLocations" in found.prototype)) {
      holder.innerHTML = `<p class="small">${esc(this.T.noMap)}</p>`;
      holder.style.height = "auto";
      return;
    }
    const map = document.createElement("ha-map");
    map.hass = this._hass;
    map.clickable = true;
    map.zoom = 15;
    withoutDots(map);
    map.addEventListener("editable-location-clicked", (ev) => {
      ev.stopPropagation();
      const { id } = ev.detail;
      const other = this._data?.other_cars.find((c) => `car:${c.entry_id}` === id);
      if (other) {
        if (!this._config.car) this._switchCar(other.entry_id);
      } else if (this._data?.stations.some((s) => s.id === id)) this._open(id, false);
    });
    map.addEventListener("map-clicked", (ev) => {
      ev.stopPropagation();
      this.mapClicked(ev.detail.location);
    });
    const tools = document.createElement("div");
    tools.className = "tools";
    const T = this.T;
    const names = Object.entries(STYLES).map(([id, [en, it]]) => `<option value="${id}">${esc(T === TEXT.it ? it : en)}</option>`);
    tools.innerHTML = `<button type="button" class="follow" data-do="follow" hidden><ha-icon icon="mdi:crosshairs-gps"></ha-icon>${esc(T.followCar)}</button>
      <button type="button" class="tool" data-do="turn" hidden><ha-icon></ha-icon></button>
      <button type="button" class="tool" data-do="list"><ha-icon></ha-icon></button>
      ${"mapStyle" in found.prototype ? `<label class="tool" title="${esc(T.background)}"><ha-icon icon="mdi:layers-outline"></ha-icon><select aria-label="${esc(T.background)}">${names.join("")}</select></label>` : ""}`;
    const styles = tools.querySelector("select");
    if (styles) {
      map.mapStyle = styles.value = this._view.style;
      styles.addEventListener("change", () => this._keepView({ style: (map.mapStyle = styles.value) }));
    }
    holder.replaceChildren(map, tools);
    this._watchDrag(holder);
    this._map = map;
    this._renderListButton();
    this._drawMap();
  }

  mapClicked() {}

  // --- How the map is shown, remembered by the browser

  _keepView(change) {
    Object.assign(this._view, change);
    try {
      localStorage.setItem(VIEW_KEY, JSON.stringify(this._view));
    } catch {
      /* no storage: until the page is closed */
    }
  }

  _toggleList() {
    this._keepView({ list: LISTS[this._view.list][0] });
    this._renderListButton();
  }

  _renderListButton() {
    const { list } = this._view;
    const body = this.$(".body");
    body.classList.toggle("open-list", list === "open");
    body.classList.toggle("narrow", list === "narrow");
    body.classList.toggle("closed", list === "closed");
    this.$("ha-card").classList.toggle("slim", list !== "open");
    const button = this.$("[data-do=list]");
    const [, icon, text] = LISTS[list];
    button.querySelector("ha-icon").setAttribute("icon", icon);
    button.title = this.T[text];
    button.setAttribute("aria-label", button.title);
  }

  /** What is under the map, that can turn; if it changes one day the map stays north up. */
  _camera() {
    const camera = this._map?._engine?._map;
    return typeof camera?.easeTo === "function" && typeof camera.getBearing === "function" ? camera : null;
  }

  _turn() {
    // Left turned after a drag: the first touch puts it straight.
    if (!this._following) this._straighten();
    else {
      this._keepView({ headUp: !this._view.headUp });
      this._centred = undefined;
      if (this._view.headUp) this._keepUp();
      else {
        this._straighten();
        this._keepUp();
      }
    }
    this._renderFollow();
  }

  _straighten() {
    const camera = this._camera();
    if (!camera?.getBearing()) return;
    camera.jumpTo({ bearing: 0 });
    this._renderFollow();
  }

  /** Remember which way the car goes, from where it was a few metres ago. */
  _track(place) {
    if (this._from && kmBetween(this._from, place) < STEP) return;
    if (this._from) this._heading = bearing(this._from, place);
    this._from = place;
  }

  // --- The car, live

  _position(car, known) {
    const id = this._cars?.find((c) => c.entry_id === car)?.location;
    return livePosition(this._hass.states?.[id]) || known;
  }

  /** The car moved: only the cars are placed again, the rest waits for the new results. */
  _moved() {
    if (!this._map || !this._data?.car.position) return;
    this._map.editableLocations = [...(this._pins || []), ...this._carPins()];
    this._keepUp();
  }

  _carPins() {
    const { car, other_cars: others } = this._data;
    if (!car.position) return [];
    const { entry_id: id, name } = this._car;
    const live = this._position(id, null);
    const chosen = { entry_id: id, name, position: live || car.position, since: live ? null : car.since };
    const cars = carPins(chosen, others.map((c) => ({ ...c, position: this._position(c.entry_id, c.position) })));
    return cars.map((c) => this._carPin(c, cars.length > 1));
  }

  _follow(on) {
    if (Boolean(this._following) === on) return;
    this._following = on;
    this._renderFollow();
    if (on) this._keepUp(Math.max(this._map?.getView?.()?.zoom ?? 0, FOLLOW_ZOOM));
  }

  /** Keep the followed car in the middle; the zoom is left to the user. */
  _keepUp(zoom) {
    if (!this._following || !this._map || !this._data?.car.position) return;
    const place = this._position(this._car.entry_id, this._data.car.position);
    this._track(place);
    const camera = this._view.headUp && this._camera();
    if (camera) {
      if (this._touched) return; // the map is not moved under the fingers
      const turn = this._heading ?? routeBearing(this._data.route, place);
      const key = `${place} ${turn}`;
      if (!zoom && key === this._centred) return;
      this._centred = key;
      // The car sits below the middle, to see more of the road ahead.
      const offset = [0, Math.round(this.$(".map").clientHeight * 0.2)];
      const view = { center: [place[1], place[0]], offset, duration: 900, easing: (x) => x };
      if (turn !== null) view.bearing = turn;
      if (zoom) view.zoom = camera.getZoom() + zoom - this._map.getView().zoom;
      camera.easeTo(view);
      return;
    }
    if (zoom) this._map.setView(place, zoom);
    else if (String(place) !== String(this._centred)) this._map.panTo(place);
    this._centred = place;
  }

  _renderFollow() {
    const button = this.$(".follow");
    if (!button) return;
    button.hidden = !this._data?.car.position;
    button.setAttribute("aria-pressed", String(Boolean(this._following)));
    const turn = this.$("[data-do=turn]");
    const headUp = Boolean(this._following && this._view.headUp);
    const camera = this._camera();
    turn.hidden = button.hidden || !camera || !(this._following || camera.getBearing());
    turn.querySelector("ha-icon").setAttribute("icon", headUp ? "mdi:navigation" : "mdi:compass-outline");
    turn.setAttribute("aria-pressed", String(headUp));
    turn.title = headUp || !this._following ? this.T.northUp : this.T.headUp;
    turn.setAttribute("aria-label", turn.title);
  }

  /** The listeners outside the card end when the map is built again or removed. */
  _dragSignal() {
    this._dragging ??= new AbortController();
    return this._dragging.signal;
  }

  _endDrag() {
    this._dragging?.abort();
    this._dragging = undefined;
    this._touched = false;
  }

  /** Dragging the map with one finger stops following; two fingers only zoom. */
  _watchDrag(holder) {
    let from;
    const fingers = new Set();
    const lift = (ev) => {
      fingers.delete(ev.pointerId);
      this._touched = fingers.size > 0;
    };
    holder.addEventListener(
      "pointerdown",
      (ev) => {
        const onMap = !ev.target.closest?.(".tools");
        from = ev.isPrimary && onMap ? [ev.clientX, ev.clientY] : undefined;
        if (!onMap) return;
        if (ev.isPrimary) fingers.clear(); // a lift may have been lost
        fingers.add(ev.pointerId);
        this._touched = true;
      },
      true,
    );
    for (const event of ["pointerup", "pointercancel"]) holder.ownerDocument.addEventListener(event, lift, { capture: true, signal: this._dragSignal() });
    holder.addEventListener(
      "pointermove",
      (ev) => {
        if (!from || !this._following || !ev.buttons || !ev.isPrimary) return;
        if (Math.hypot(ev.clientX - from[0], ev.clientY - from[1]) > 10) this._follow(false);
      },
      true,
    );
  }

  _drawMap() {
    if (!this._map) return;
    const data = this._data;
    const stations = data?.stations || [];
    // The most interesting ones are drawn last, over the others: see also _dot.
    const places = [...stations].reverse().map((s) => ({
      id: s.id,
      location: [s.latitude, s.longitude],
      element: this._dot(s),
      elementSize: [28, 28],
      title: this.title(s),
      activatable: true,
    }));
    const to = this.along && data ? data.car.destination || this._picked : null;
    if (to) places.push(this._pin("destination", "mdi:flag-checkered", to, this.T.destination));
    this._pins = places;
    this._map.editableLocations = data ? [...places, ...this._carPins()] : places;
    this._drawRoute(data);
    this._renderFollow();
    if (this._following) this._keepUp();
    else if (data) this._fit(data);
  }

  _drawRoute(data) {
    if (!data?.route) {
      if (this._map.paths?.length) this._map.paths = [];
      return;
    }
    const key = JSON.stringify(data.route);
    if (this._map._route === key && this._map.paths?.length) return;
    this._map._route = key;
    const points = data.route.map((point) => ({ point, timestamp: new Date(0) }));
    this._map.paths = ROUTE[data.trip.road ? "road" : "straight"].map((color) => ({ points, color, fullDatetime: true }));
  }

  _fit(data) {
    const { position } = data.car;
    if (this.along && !data.route) {
      // Wide enough to find another city, where the destination may be.
      if (position && this._frame !== "choose") {
        this._straighten();
        this._map.setView(position, 7);
      }
      this._frame = position ? "choose" : undefined;
      return;
    }
    // The other cars are framed only when they are in the area searched.
    const close = data.route || !position ? [] : data.other_cars.filter((c) => kmBetween(position, c.position) <= data.filters.radius);
    const points = data.route || (position && [position, ...close.map((c) => c.position), ...[...data.stations].sort((a, b) => a.distance_km - b.distance_km).slice(0, FRAMED).map((s) => [s.latitude, s.longitude])]);
    if (!points?.length) return;
    // Framed again only for another place or trip, not every time the car moves a bit.
    const key = (data.route ? [points.at(-1), data.trip.road] : [this._car.entry_id, position.map((x) => x.toFixed(1)), close.map((c) => c.entry_id)]).join();
    if (key === this._frame) return;
    this._frame = key;
    this._straighten();
    this._map.fitBounds(points, { pad: 0.1, zoom: 15 });
  }

  // The map keeps a point while its element is the same: only the style changes.
  _dot(s) {
    let holder = this._dots.get(s.id);
    if (!holder) {
      holder = document.createElement("div");
      holder.style.cssText = "display:flex;align-items:center;justify-content:center;width:28px;height:28px;cursor:pointer";
      holder.append(document.createElement("div"));
      this._dots.set(s.id, holder);
    }
    const chosen = s.id === this._opened;
    const near = s.id === this._nearest;
    const size = chosen ? 46 : near ? 32 : speed(s) === "hpc" ? 24 : 20;
    const symbol = symbolHtml(s, this._data.symbols, chosen ? 28 : size - 8);
    const dot = holder.firstChild;
    if (dot._symbol !== symbol) dot.innerHTML = dot._symbol = symbol;
    const edge = chosen ? "4px solid #ffd600" : near ? "3px solid #fff" : "2px solid #fff";
    const around = chosen ? "0 0 0 3px #111, 0 3px 10px 4px #000a" : near ? "0 0 0 4px var(--primary-color), 0 1px 5px 4px #0006" : "0 1px 3px #0006";
    dot.style.cssText =
      `display:flex;align-items:center;justify-content:center;flex:none;box-sizing:border-box;width:${size}px;height:${size}px;border-radius:50%;background:${COLORS[speed(s)]};` +
      `border:${edge};box-shadow:${around};opacity:${s.reach === "no" && !chosen ? 0.45 : 1}`;
    holder.style.zIndex = chosen ? "3" : near ? "2" : "";
    this._markChosen(holder, chosen ? [this.title(s), s.power_kw && `${this.num(s.power_kw)} kW`].filter(Boolean).join(" · ") : "");
    return holder;
  }

  /** The station opened has its name below, and waves around to be found at once. */
  _markChosen(holder, text) {
    let mark = holder._mark;
    if (!text) {
      mark?.remove();
      holder._mark = undefined;
      return;
    }
    if (!mark) {
      mark = holder._mark = document.createElement("div");
      mark.style.cssText = "position:absolute;inset:0;pointer-events:none";
      const wave = document.createElement("div");
      wave.style.cssText = "position:absolute;left:50%;top:50%;width:46px;height:46px;margin:-23px;box-sizing:border-box;border-radius:50%;border:4px solid #ffd600;opacity:0";
      const label = document.createElement("span");
      label.style.cssText =
        "position:absolute;left:50%;top:44px;transform:translateX(-50%);max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" +
        "padding:3px 10px;border-radius:12px;font-size:14px;line-height:18px;font-weight:600;background:#ffd600;color:#111;box-shadow:0 1px 4px #0008";
      mark.append(wave, label);
      holder.append(mark);
      if (!globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
        wave.animate([{ transform: "scale(1)", opacity: 0.9 }, { transform: "scale(2.2)", opacity: 0 }], { duration: 1400, iterations: 6 });
      }
    }
    mark.lastChild.textContent = text;
  }

  _pin(id, icon, location, title) {
    // The map places the holder: only what is inside may be moved.
    let element = this._dots.get(id);
    if (!element) {
      element = document.createElement("div");
      element.style.cssText = "width:34px;height:34px";
      const circle = document.createElement("div");
      circle.style.cssText =
        "position:relative;box-sizing:border-box;display:flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;" +
        "background:var(--primary-color);color:var(--text-primary-color,#fff);border:2px solid #fff;box-shadow:0 1px 4px #0008";
      const inner = document.createElement("ha-icon");
      inner.setAttribute("icon", icon);
      circle.append(inner);
      element.append(circle);
      this._dots.set(id, element);
    }
    return { id, location, element, elementSize: [34, 34], title };
  }

  /** A car: coloured the chosen one, grey the others, with the names if they are many. */
  _carPin({ entry_id: key, name, position, since, chosen, shift }, named) {
    const id = `car:${key}`;
    const pin = this._pin(id, "mdi:car", position, name);
    const circle = pin.element.firstChild;
    const { icon, image } = this._cars?.find((c) => c.entry_id === key) || {};
    const face = image
      ? `<img src="${esc(image)}" alt="" style="width:30px;height:30px;border-radius:50%;object-fit:cover">`
      : `<ha-icon icon="${esc(icon || "mdi:car")}"></ha-icon>`;
    if (circle._face !== face) {
      circle.firstElementChild.outerHTML = face;
      circle._face = face;
    }
    const { style } = circle;
    style.background = chosen ? "var(--primary-color)" : "#5f6670";
    style.left = `${shift * 40}px`;
    style.cursor = chosen || this._config.car ? "" : "pointer";
    let label = circle.querySelector("span");
    if (!label) {
      label = document.createElement("span");
      label.style.cssText =
        "position:absolute;left:50%;transform:translateX(-50%);max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" +
        "padding:1px 6px;border-radius:8px;font-size:11px;line-height:16px;background:#fffd;color:#222;box-shadow:0 1px 2px #0005";
      circle.append(label);
    }
    label.textContent = since ? `${name} · ${this.moment(since)}` : name;
    // Side by side the names would overlap: every other one goes above.
    label.style[shift % 2 ? "bottom" : "top"] = "33px";
    label.style[shift % 2 ? "top" : "bottom"] = "auto";
    label.style.display = named ? "" : "none";
    return { ...pin, activatable: !chosen };
  }
}

/** How this browser showed the map the last time. */
function readView() {
  let view = {};
  try {
    view = JSON.parse(localStorage.getItem(VIEW_KEY)) || {};
  } catch {
    /* nothing remembered */
  }
  return { list: Object.hasOwn(LISTS, view.list) ? view.list : "open", headUp: view.headUp === true, style: Object.hasOwn(STYLES, view.style) ? view.style : "default" };
}

const CSS_escape = (value) => String(value).replace(/["\\]/g, "\\$&");

/** Load the map of Home Assistant, that comes only with its map card. */
async function loadHaMap() {
  if (!customElements.get("ha-map")) {
    try {
      const helpers = await window.loadCardHelpers();
      await helpers.createCardElement({ type: "map", entities: ["zone.home"] });
    } catch {
      /* the wait below tells whether it came */
    }
    await Promise.race([customElements.whenDefined("ha-map"), new Promise((done) => setTimeout(done, 8000))]);
  }
  return customElements.get("ha-map");
}

/**
 * Draw paths as plain lines. The map is made for the history of a person: it puts a
 * dot with a time on every point, big on phones, and a road has neither. This reaches
 * inside the map: if it changes one day, the dots come back and nothing else. The same
 * goes for the width of the lines, that the map always draws thin.
 */
export function withoutDots(map) {
  const plain = (path) => ({ ...path, markers: [] });
  let engine = map._engine;
  Object.defineProperty(map, "_engine", {
    configurable: true,
    get: () => engine,
    set: (value) => {
      engine = value;
      if (typeof value?.addPath !== "function") return;
      let width;
      if (typeof value._addCustomLayer === "function") {
        const layer = value._addCustomLayer.bind(value);
        value._addCustomLayer = (next) =>
          layer(
            width && next.type === "line"
              ? { ...next, layout: { ...next.layout, "line-cap": "round", "line-join": "round" }, paint: { ...next.paint, "line-width": width, "line-opacity": 1 } }
              : next,
          );
      }
      const add = value.addPath.bind(value);
      value.addPath = (path) => {
        width = WIDTHS[path.color];
        const handle = add(plain(path));
        width = undefined;
        return { update: (next) => handle.update(plain(next)), remove: () => handle.remove() };
      };
    },
  });
}

export class NearbyCard extends FinderCard {
  along = false;
  radii = [5, 10, 20, 50, 100];
  sorts = [["distance", "distance"], ["price", "price"], ["power", "power"]];
  defaultPower = undefined;

  where(s) {
    return this.address(s);
  }

  detailWhere(s) {
    const text = this.arrival(s);
    return text && text[0].toUpperCase() + text.slice(1);
  }

  reach(s) {
    return fill(this.T.away, { n: this.num(s.distance_km, 1) });
  }
}

export class TripCard extends FinderCard {
  along = true;
  radii = [1, 3, 5, 10];
  sorts = [["distance", "order"], ["farthest", "farthest"], ["price", "price"], ["power", "power"]];
  defaultPower = 50;

  constructor() {
    super();
    Object.assign(this._filters, { reachable: true });
  }

  where(s) {
    const detour = s.detour_km < 0.15 ? this.T.onRoute : fill(this.T.detour, { n: this.num(s.detour_km, 1) });
    return `${fill(this.T.after, { n: this.num(s.distance_km) })}, ${detour}`;
  }

  detailWhere(s) {
    const { reserve, target } = this._data.filters;
    const lines = [this.address(s)];
    if (s.battery_at_destination !== null && s.reach !== "no") {
      lines.push(
        s.battery_at_destination >= reserve
          ? fill(this.T.endOk, { t: this.num(target), n: this.num(s.battery_at_destination) })
          : this.T.endNo,
      );
    }
    return lines.join(". ");
  }

  reach(s) {
    return this.arrival(s);
  }

  mapClicked(location) {
    if (this._data && !this._data.car.destination && this._data.car.position) this._pick(location);
  }

  _pick(location, name) {
    this._follow(false); // the whole trip is shown first
    this._picked = location;
    this._pickedName = name;
    this.$(".search input").value = name || "";
    this._opened = undefined;
    this._frame = undefined;
    if (this._sent?.state !== "sending") this._sent = undefined;
    this._load();
  }

  // --- Search of the destination

  listenSearch() {
    const input = this.$(".search input");
    input.addEventListener("input", () => this._suggest());
    input.addEventListener("focus", () => this._suggest());
    input.addEventListener("blur", () => this._closePlaces());
    input.addEventListener("keydown", (ev) => this._searchKey(ev));
    // The field keeps the focus while a place is touched, or the list would close first.
    this.$(".places").addEventListener("mousedown", (ev) => ev.preventDefault());
  }

  /** Zones at once; the other places after a pause in the typing. */
  _suggest() {
    const T = this.T;
    const text = this.$(".search input").value.trim();
    const run = (this._asked = (this._asked || 0) + 1);
    clearTimeout(this._typing);
    const zones = text === this._pickedName ? [] : zonesLike(this._hass.states, text, T.zone);
    if (text.length < 3 || text === this._pickedName) {
      this._showPlaces(zones, "");
      return;
    }
    if (!this._data?.search_places) {
      this._showPlaces(zones, T.searchOff);
      return;
    }
    this._showPlaces(zones, T.searching);
    this._typing = setTimeout(async () => {
      let found = [];
      let note = "";
      try {
        found = await this._hass.callWS({ type: `${DOMAIN}/places`, config_entry_id: this._car.entry_id, text });
        if (!found.length && !zones.length) note = T.nothing;
      } catch {
        note = T.searchFailed;
      }
      if (run === this._asked) this._showPlaces([...zones, ...found], note);
    }, 350);
  }

  _showPlaces(places, note) {
    this._places = places;
    this._marked = -1;
    this.$("#places").innerHTML = places
      .map(
        (p, i) => `<div role="option" id="place-${i}" aria-selected="false" data-do="place" data-index="${i}">
          <div class="name">${esc(p.name)}</div><div class="small">${esc(p.detail)}</div></div>`,
      )
      .join("");
    const line = this.$(".places p");
    line.textContent = note;
    line.hidden = !note;
    const open = Boolean(places.length || note);
    this.$(".places").hidden = !open;
    const input = this.$(".search input");
    input.setAttribute("aria-expanded", String(open));
    input.removeAttribute("aria-activedescendant");
  }

  _closePlaces() {
    this._asked = (this._asked || 0) + 1;
    clearTimeout(this._typing);
    this._showPlaces([], "");
  }

  _searchKey(ev) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    if (step && this._places?.length) {
      ev.preventDefault();
      const n = this._places.length;
      this._marked = this._marked < 0 ? (step > 0 ? 0 : n - 1) : (this._marked + step + n) % n;
      this.shadowRoot.querySelectorAll("#places [role=option]").forEach((option, i) => {
        option.setAttribute("aria-selected", String(i === this._marked));
        if (i === this._marked) option.scrollIntoView({ block: "nearest" });
      });
      ev.target.setAttribute("aria-activedescendant", `place-${this._marked}`);
    } else if (ev.key === "Enter" && this._places?.length) {
      ev.preventDefault();
      this._take(this._places[Math.max(0, this._marked)]);
    } else if (ev.key === "Escape") this._closePlaces();
  }

  _take(place) {
    if (!place) return;
    this._pick(place.position, place.name);
    this._closePlaces();
    this.$(".search input").blur();
  }

  _renderBanner() {
    const T = this.T;
    const { car, trip } = this._data;
    const banner = this.$(".banner");
    // The car has its own destination now: the chosen one is not needed any more.
    if (car.destination) this._picked = this._pickedName = undefined;
    banner.hidden = !car.position;
    this.$(".search").hidden = !car.position || Boolean(car.destination);
    if (!trip) {
      banner.className = "banner";
      banner.textContent = banner._html = T.noDestination;
      return;
    }
    const { title, text, warning } = tripSummary(trip, T, (n) => this.num(n));
    banner.className = `banner ${trip.reach} ${this._picked ? "" : "told"}`;
    const html = `<b>${esc(title)}</b>${esc(text)}
      ${[warning, trip.battery_on_arrival === null ? "" : consumptionNote(car.consumption, T, (n) => this.num(n))].map((x) => (x ? `<div class="small">${esc(x)}</div>` : "")).join("")}
      ${this._picked ? `<div class="small">${esc(this._pickedName ? `${T.destination}: ${this._pickedName}` : T.picked)} <button class="link" data-do="forget">${esc(T.forget)}</button></div>${this._sendPicked()}` : ""}`;
    // Written only when it changes, or the keyboard would lose the button.
    if (banner._html !== html) banner.innerHTML = banner._html = html;
  }

  _sendPicked() {
    if (!this._car?.send_device) return "";
    const sent = this._sent?.id === PICKED ? this._sent : undefined;
    const busy = this._sent?.state === "sending";
    return `<div class="actions"><button class="button main" data-do="send" data-mode="replace" data-id="${PICKED}"${busy ? " disabled" : ""}>${esc(this.T.send)}</button></div>
      ${sent ? `<div class="small ${sent.state === "error" ? "error" : ""}">${esc(sent.text)}</div>` : ""}`;
  }
}

// --- Dashboard -----------------------------------------------------------------

export class FinderStrategy extends Base {
  static async generate(_config, hass) {
    const T = textsFor(hass?.locale?.language || hass?.language);
    const view = (path, title, icon, card) => ({ path, title, icon, type: "panel", cards: [{ type: `custom:${card}` }] });
    return {
      title: T.dashboard,
      views: [
        view("nearby", T.nearby, "mdi:ev-station", "ev-charge-finder-nearby-card"),
        view("trip", T.trip, "mdi:map-marker-path", "ev-charge-finder-trip-card"),
      ],
    };
  }
}

// --- Registration --------------------------------------------------------------

if (typeof window !== "undefined" && typeof customElements !== "undefined") {
  const define = (name, cls) => {
    if (!customElements.get(name)) customElements.define(name, cls);
  };
  define("ev-charge-finder-nearby-card", NearbyCard);
  define("ev-charge-finder-trip-card", TripCard);
  define("ll-strategy-dashboard-ev-charge-finder", FinderStrategy);

  const T = textsFor(document.documentElement.lang || navigator.language);
  const add = (list, item, same) => {
    window[list] = window[list] || [];
    if (!window[list].some(same)) window[list].push({ ...item, documentationURL: HOME });
  };
  for (const [type, title, description] of [
    ["ev-charge-finder-nearby-card", T.nearby, T.nearbyInfo],
    ["ev-charge-finder-trip-card", T.trip, T.tripInfo],
  ]) {
    add("customCards", { type, name: `EV Charge Finder – ${title}`, description }, (c) => c.type === type);
  }
  add(
    "customStrategies",
    { type: "ev-charge-finder", strategyType: "dashboard", name: "EV Charge Finder", description: T.dashboardInfo },
    (c) => c.type === "ev-charge-finder",
  );
}
