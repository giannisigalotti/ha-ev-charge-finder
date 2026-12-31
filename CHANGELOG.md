# Changelog

All notable changes to EV Charge Finder.

## 0.1.2 - 2026-12-31

- **Trip** card: where a station can be sent to the car, the destination chosen on the card can
  be sent too. A station can then be added as a stop at once, without waiting for the car to
  report its trip.
- **Follow the car**, on both maps: the car stays in the middle and moves as soon as its position
  changes in Home Assistant. Drag the map to stop. The road around the car is drawn with every
  bend.

## 0.1.1 - 2026-12-31

- The road on the **Trip** card is worked out again when the car is 300 metres away from
  it, instead of 2 km.
- The number of reachable stations has its unit in Italian when Home Assistant is in Italian.

## 0.1.0 - 2026-12-31

First version, for Italy.

- Charging stations from OpenStreetMap and Open Charge Map, merged inside Home Assistant.
- **Nearby** and **Trip** cards, and a ready-made dashboard with both.
- Works with any car that has a battery level and a position in Home Assistant; Tesla cars
  are recognised. More cars on the same map.
- Optional real road from an OSRM server; a straight line otherwise.
- Search of the destination by name, with suggestions while typing (optional, from a Photon
  server); the zones of Home Assistant are always suggested.
- Sensors for automations and the `ev_charge_finder.find_stations` action.
- Last known position and battery kept for up to 7 days while the car is asleep.
