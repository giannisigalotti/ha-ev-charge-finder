// The parts of the cards that do not need a browser. Run with: node --test tests/
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  FinderStrategy,
  TripCard,
  carPins,
  choices,
  esc,
  fill,
  livePosition,
  mapsUrl,
  searchMessage,
  sendModes,
  speed,
  symbolHtml,
  textsFor,
  tripSummary,
  withoutDots,
  zonesLike,
} from "../custom_components/ev_charge_finder/frontend/ev-charge-finder.js";

const num = (value) => String(Math.round(value));

test("texts: the same keys in both languages, English as fallback", () => {
  const [en, it] = [textsFor("en-GB"), textsFor("it-IT")];
  assert.deepEqual(Object.keys(it).sort(), Object.keys(en).sort());
  assert.equal(textsFor("de"), en);
  assert.equal(textsFor(undefined), en);
  for (const key of Object.keys(en)) {
    const holes = (text) => (text.match(/\{\w+\}/g) || []).sort();
    assert.deepEqual(holes(it[key]), holes(en[key]), key);
  }
});

test("text from the data files cannot become HTML", () => {
  assert.equal(esc(`<img src=x onerror="a('b')">&`).match(/[<>"']/), null);
  assert.equal(esc(null), "");
  assert.equal(fill("{n} of {m}", { n: 0 }), "0 of {m}");
});

test("speed: unknown power or current is never guessed", () => {
  assert.equal(speed({ power_kw: 22, current: "ac" }), "ac");
  assert.equal(speed({ power_kw: 50, current: "dc" }), "dc");
  assert.equal(speed({ power_kw: 100, current: "dc" }), "hpc");
  assert.equal(speed({ power_kw: null, current: "dc" }), "unknown");
  assert.equal(speed({ power_kw: 50, current: null }), "unknown");
});

test("choices keep the value in use", () => {
  assert.deepEqual(choices([5, 10, 20], 15), [5, 10, 15, 20]);
  assert.deepEqual(choices([5, 10], 10), [5, 10]);
  assert.deepEqual(choices([5, 10], undefined), [5, 10]);
});

test("a stop is offered only when the car has a trip", () => {
  assert.deepEqual(sendModes(null, true), []);
  assert.deepEqual(sendModes("id", false).map(([mode]) => mode), ["replace"]);
  assert.deepEqual(sendModes("id", true).map(([mode]) => mode), ["next_stop", "replace"]);
});

test("the chosen destination is sent, then a stop is offered at once", async () => {
  const card = Object.create(TripCard.prototype);
  const sent = [];
  let fail = false;
  const station = { id: "osm:1", latitude: 45.1, longitude: 9.1 };
  Object.assign(card, {
    _config: {},
    _car: { send_device: "id" },
    _data: { car: { destination: null }, stations: [station] },
    _picked: [45.4, 9.2],
    _renderBanner() {},
    _renderList() {},
    _hass: {
      callService: async (domain, service, data) => {
        if (fail) throw new Error("no");
        sent.push([domain, service, data]);
      },
    },
  });
  Object.defineProperty(card, "T", { value: textsFor("en") });
  fail = true;
  await card._send("picked", "replace");
  assert.equal(card._sent.state, "error");
  assert.equal(card._hasTrip(), false);
  fail = false;
  await card._send("picked", "replace");
  assert.deepEqual(sent.pop(), ["tesla_dashboard", "navigate", { device_id: "id", latitude: 45.4, longitude: 9.2, mode: "replace" }]);
  assert.equal(card._sent.state, "sent");
  assert.equal(card._hasTrip(), true);
  await card._send("osm:1", "next_stop");
  assert.deepEqual(sent.pop()[2], { device_id: "id", latitude: 45.1, longitude: 9.1, mode: "next_stop" });
  card._picked = [45.5, 9.3]; // another destination, not sent yet
  assert.equal(card._hasTrip(), false);
  card._picked = undefined;
  await card._send("picked", "replace");
  assert.equal(sent.length, 0);
});

test("live position: only a real one", () => {
  const at = (state, latitude, longitude) => livePosition({ state, attributes: { latitude, longitude } });
  assert.deepEqual(at("not_home", 45, 9), [45, 9]);
  assert.equal(at("unavailable", 45, 9), null);
  assert.equal(at("home", undefined, undefined), null);
  assert.equal(livePosition(undefined), null);
});

test("follow: the car stays in the middle, and the points are not made again", () => {
  const card = Object.create(TripCard.prototype);
  const moves = [];
  const state = (latitude, longitude) => ({ state: "not_home", attributes: { latitude, longitude } });
  Object.assign(card, {
    _places: [{ id: "osm:1" }],
    _cars: [{ entry_id: "a", location: "device_tracker.a" }],
    _car: { entry_id: "a", name: "A" },
    _data: { car: { position: [45, 9], since: null }, other_cars: [] },
    _hass: { states: { "device_tracker.a": state(45.1, 9.1) } },
    _map: { getView: () => ({ zoom: 10 }), setView: (...x) => moves.push(["set", ...x]), panTo: (x) => moves.push(["pan", x]) },
    _carPin: (car) => ({ id: "car", location: car.position }),
    _renderFollow() {},
  });
  card._moved();
  assert.deepEqual(card._map.editableLocations, [{ id: "osm:1" }, { id: "car", location: [45.1, 9.1] }]);
  assert.deepEqual(moves, []);
  card._follow(true);
  assert.deepEqual(moves.pop(), ["set", [45.1, 9.1], 16]);
  card._moved();
  assert.deepEqual(moves, []); // still in the same place
  card._hass.states["device_tracker.a"] = state(45.2, 9.1);
  card._moved();
  assert.deepEqual(moves.pop(), ["pan", [45.2, 9.1]]);
  card._follow(false);
  card._moved();
  assert.deepEqual(moves, []);
});

test("maps link", () => {
  const url = new URL(mapsUrl({ latitude: 45.1, longitude: 9.2 }));
  assert.equal(url.searchParams.get("destination"), "45.1,9.2");
});

test("search: what is not chosen is left to the options of the car", () => {
  const filters = { network: "", sort: "distance", reachable: false, radius: undefined, minPower: undefined };
  const near = searchMessage("car", filters, { along: false, picked: [1, 2] });
  assert.ok(!("radius" in near) && !("min_power" in near) && !("networks" in near));
  assert.ok(!("destination" in near));
  const trip = searchMessage("car", { ...filters, minPower: 0, network: "Rete" }, { along: true, picked: [1, 2] });
  assert.equal(trip.min_power, 0);
  assert.deepEqual(trip.networks, ["Rete"]);
  assert.deepEqual(trip.destination, [1, 2]);
});

test("summary of the trip", () => {
  const T = textsFor("en");
  const trip = { distance_km: 100, road: true, reach: "ok", battery_on_arrival: 40, empty_after_km: null, minimum_stops: 0 };
  let box = tripSummary(trip, T, num);
  assert.equal(box.text, "100 km, you arrive at about 40%.");
  assert.equal(box.warning, "");
  box = tripSummary({ ...trip, road: false, reach: "no", battery_on_arrival: -20, empty_after_km: 80, minimum_stops: 2 }, T, num);
  assert.equal(box.title, T.tripNo);
  assert.equal(box.text, "About 100 km, empty after about 80 km. At least 2 stops are needed.");
  assert.equal(box.warning, T.straight);
  box = tripSummary({ ...trip, reach: "unknown", battery_on_arrival: null, minimum_stops: null }, T, num);
  assert.equal(box.title, T.tripUnknown);
  assert.equal(box.text, "100 km.");
});

test("dashboard: the two views", async () => {
  const { views } = await FinderStrategy.generate({}, { locale: { language: "it" } });
  assert.deepEqual(views.map((v) => [v.path, v.title]), [["nearby", "Qui vicino"], ["trip", "In viaggio"]]);
});

test("paths lose their dots, for every engine the map loads", () => {
  const drawn = [];
  const engine = () => ({
    addPath: (path) => (drawn.push(path), { update: (next) => drawn.push(next), remove() {} }),
  });
  const map = {};
  withoutDots(map);
  for (let i = 0; i < 2; i++) {
    map._engine = engine();
    map._engine.addPath({ color: "red", markers: [1] }).update({ color: "blue", markers: [2] });
  }
  assert.deepEqual(drawn.map((p) => [p.color, p.markers]), [["red", []], ["blue", []], ["red", []], ["blue", []]]);
  map._engine = undefined;
  assert.equal(map._engine, undefined);
});

test("symbols: the chosen image, the chosen icon, or the one of the class", () => {
  const station = { network: "Enel", power_kw: 150, current: "dc" };
  assert.match(symbolHtml(station, {}, 16), /mdi:lightning-bolt/);
  assert.match(symbolHtml(station, { Enel: { icon: "mdi:star" } }, 16), /mdi:star/);
  assert.match(symbolHtml(station, { Enel: { icon: "mdi:star", image: "/local/a.png" } }, 16), /<img src="\/local\/a.png"/);
  assert.match(symbolHtml({ ...station, network: "constructor" }, {}, 16), /mdi:lightning-bolt/);
  assert.match(symbolHtml({ network: null }, undefined, 16), /mdi:help/);
  assert.doesNotMatch(symbolHtml(station, { Enel: { icon: '"><script>' } }, 16), /<script>/);
});

test("cars: the chosen one on top, side by side when parked together", () => {
  const me = { entry_id: "a", position: [45, 9] };
  const pins = carPins(me, [
    { entry_id: "b", position: [45.0005, 9] },
    { entry_id: "c", position: [45.1, 9] },
    { entry_id: "d", position: [45, 9.0005] },
  ]);
  assert.deepEqual(pins.map((p) => [p.entry_id, p.chosen, p.shift]), [
    ["d", false, 2],
    ["c", false, 0],
    ["b", false, 1],
    ["a", true, 0],
  ]);
  assert.deepEqual(carPins(me, []).map((p) => p.shift), [0]);
});

test("zones: by part of the name, without accents, only with a position", () => {
  const zone = (id, name, latitude = 45) => ({ entity_id: id, attributes: { friendly_name: name, latitude, longitude: 9 } });
  const states = Object.fromEntries(
    [zone("zone.a", "Città"), zone("zone.b", "Casa"), zone("zone.c", "Cava", null), zone("sensor.d", "Casa")].map((s, i) => [i, s]),
  );
  const names = (text) => zonesLike(states, text, "zone").map((p) => p.name);
  assert.deepEqual(names(""), ["Casa", "Città"]);
  assert.deepEqual(names(" citta"), ["Città"]);
  assert.deepEqual(names("x"), []);
  assert.deepEqual(zonesLike(undefined, "", ""), []);
});
