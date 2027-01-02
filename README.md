# EV Charge Finder

[![Validate](https://github.com/giannisigalotti/ha-ev-charge-finder/actions/workflows/validate.yml/badge.svg)](https://github.com/giannisigalotti/ha-ev-charge-finder/actions/workflows/validate.yml)
[![Tests](https://github.com/giannisigalotti/ha-ev-charge-finder/actions/workflows/tests.yml/badge.svg)](https://github.com/giannisigalotti/ha-ev-charge-finder/actions/workflows/tests.yml)

🇮🇹 *[Leggi in italiano](README.it.md)*

Charging stations for your electric car in Home Assistant: around the car, or along the road
to its destination, with the ones you can reach on the current battery. For any brand. No
account and no key.

**This first version covers Italy only.**

| Nearby | Trip |
|:--:|:--:|
| ![Map and list of the stations around two cars](docs/images/nearby.jpg) | ![Stations along a trip from Milan to Bologna](docs/images/trip.jpg) |

*Invented cars. Map © OpenStreetMap contributors.*

## What it does not know

- **Free or busy**: no open source gives it for Italy, so the state is never shown.
- **The exact price**: prices are the public pay-per-use lists of some networks, read on
  29 December 2026, and always marked as estimates. Your app or contract may differ. Where
  there is no list, the price is *unknown*.
- **Every station**: the data come from volunteers. Some stations are missing, some no longer
  exist, and many have no network or power. Check before relying on a single one.

It does not plan the charging stops: it only estimates the least number of them.

## Requirements

- Home Assistant 2026.10 or later.
- A car already in Home Assistant, through any integration, with a **battery level** and a
  **position** (a tracker or a person). Range and destination are optional.

## Installation

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=giannisigalotti&repository=ha-ev-charge-finder&category=integration)

The button adds this repository to HACS as a custom one. Install **EV Charge Finder** and
restart Home Assistant.

**Manual:** copy `custom_components/ev_charge_finder` into your `custom_components` folder and
restart.

## Setup

1. *Settings → Devices & services → Add integration → EV Charge Finder*. Tesla cars from Tesla
   Fleet, Teslemetry or Tessie are proposed; for any other one pick its entities. One entry
   per car.
2. Reload the page, then *Settings → Dashboards → Add dashboard → EV Charge Finder*.

Radius, minimum power, sockets, networks to leave out, battery to keep on arrival, route and
symbols are in the options of each car.

## The cards

The dashboard has both; you can also use them on your own.

```yaml
type: custom:ev-charge-finder-nearby-card   # or custom:ev-charge-finder-trip-card
car: <entry id>                             # optional: without it the card lets you choose
```

- **Several cars** are all on the map; tap one to choose it.
- **Trip** uses the destination set in the car. Without one, search for a place by name or
  tap the map. Your zones are always suggested; other places need the online search, in the options.
- **Follow the car** keeps it in the middle of the map and moves it as soon as its position changes in
  Home Assistant. Drag the map to stop.
  The compass button turns the map the way the car goes.
- **The list** can be whole, a narrow column or hidden, with the button on the map. The one below it
  changes the background. Each browser remembers its own choice.
- **The battery on arrival** is worked out from what the car used on its last kilometres, when that
  differs from what it declares. It knows nothing of hills, wind or speed ahead: keep a margin.
- **A sleeping car** keeps its last position and battery for up to 7 days, with their time.
- **Symbols**: each network can have an icon, or an image of your own from the `www` folder. So can each car.
- **Open in maps** hands a station to the maps app of your phone.

## Entities and action

For each car: nearest suitable station, reachable stations, battery on arrival, enough battery.
The last two need a destination from the car or from the entity you chose.

`ev_charge_finder.find_stations` returns the stations to scripts and automations:

```yaml
action: ev_charge_finder.find_stations
data:
  config_entry_id: <entry id>
  min_power: 50
  reachable_only: true
  limit: 5
response_variable: found
```

## Where the data come from

Files for the whole country are prepared every week in
[ev-charge-finder-data](https://github.com/giannisigalotti/ev-charge-finder-data). Home Assistant
downloads them at the first start, looks every 12 hours, and downloads them again when they are more
than 7 days old. Searches run on your own copy: if the download fails, the last good files stay in use.

### What leaves Home Assistant

| To | What | When |
|:--|:--|:--|
| GitHub | the request for the files of the country | about once a week |
| Map background, through Home Assistant | the area on the screen | while a map is open |
| Route service (OSRM) | start and destination, rounded to about 100 m | only if you choose the real road |
| Search service (Photon) | the text you type and the area of the car, rounded to about 10 km | only if you turn it on, while you type a destination |
| Address service (Nominatim) | the position of a station without an address | only if you turn it on, when you open it |

The public route, search and address servers give no guarantees and are for light personal use. You can
write the address of your own in the options.

## License

[MIT](LICENSE) for the code. The data keep their own licences and are not part of this
repository: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL, and
[Open Charge Map](https://openchargemap.org) contributors, CC BY 4.0. Names of networks and cars
are trademarks of their owners; this project is not affiliated with any of them.
