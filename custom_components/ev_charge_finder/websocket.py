"""WebSocket commands used by the cards."""

from __future__ import annotations

from typing import Any

from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
import voluptuous as vol

from .addresses import AddressError
from .const import (
    ATTRIBUTION,
    CONF_ADDRESS_URL,
    CONF_CAR_ICON,
    CONF_CAR_IMAGE,
    CONF_FIND_ADDRESSES,
    CONF_LOCATION,
    CONF_MIN_POWER,
    CONF_RADIUS,
    CONF_SEARCH_PLACES,
    CONF_SEARCH_URL,
    CONF_SYMBOLS,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from .coordinator import FinderConfigEntry, FinderCoordinator, signal_changed
from .models import Found
from .output import found_dict, trip_dict
from .places import PlaceError
from .search import ATTR_ENTRY, ATTR_LIMIT, SEARCH_FIELDS, async_search
from .send import async_send_device
from .trip import drawing
from .vehicle import car_forecast

WS_ADDRESS = f"{DOMAIN}/address"
WS_CARS = f"{DOMAIN}/cars"
WS_FOLLOW = f"{DOMAIN}/follow"
WS_PLACES = f"{DOMAIN}/places"
WS_STATIONS = f"{DOMAIN}/stations"
ATTR_STATION = "station_id"
ATTR_TEXT = "text"
ATTR_TO = "destination"


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_address)
    websocket_api.async_register_command(hass, ws_cars)
    websocket_api.async_register_command(hass, ws_follow)
    websocket_api.async_register_command(hass, ws_places)
    websocket_api.async_register_command(hass, ws_stations)


def _may_see(user: User, entry: FinderConfigEntry) -> bool:
    """Tell whether a user may know where the car is, as the results reveal."""
    return user.permissions.check_entity(entry.data[CONF_LOCATION], POLICY_READ)


@callback
def _entry_of(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> FinderConfigEntry | None:
    """Return the car of a command, or send why it cannot be used."""
    entry: FinderConfigEntry | None = hass.config_entries.async_get_entry(
        msg[ATTR_ENTRY]
    )
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown car")
    elif not _may_see(connection.user, entry):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Unauthorized")
    elif entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_loaded", "The car is not loaded")
    else:
        return entry
    return None


def _whole(value: float | None) -> int | None:
    return None if value is None else round(value)


def _station(coordinator: FinderCoordinator, found: Found) -> dict[str, Any]:
    """Describe a station, with what was found around it if it has no address."""
    site = found.site
    station = found_dict(found)
    if not site.address and not site.near:
        # An empty text means that nothing is around: it is not asked again.
        asked = coordinator.store.addresses.get(site)
        station["near"] = site.near if asked is None else asked
    return station


def _other_cars(
    hass: HomeAssistant, user: User, chosen: FinderConfigEntry
) -> list[dict[str, Any]]:
    """Return where the other cars are, for the map."""
    cars = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id == chosen.entry_id or not _may_see(user, entry):
            continue
        car = entry.runtime_data.data.car
        if car.lat is not None:
            cars.append(
                {
                    "entry_id": entry.entry_id,
                    "name": entry.title,
                    "position": [car.lat, car.lon],
                    "since": car.since,
                }
            )
    return cars


def _symbols(
    hass: HomeAssistant, chosen_car: FinderConfigEntry, found: list[Found]
) -> dict[str, dict[str, str]]:
    """Return the symbols chosen for the networks found, by the name shown.

    They are the same for all the cars; if two disagree, the chosen car wins.
    """
    networks = chosen_car.runtime_data.store.networks
    entries = [
        *hass.config_entries.async_entries(DOMAIN, include_disabled=False),
        chosen_car,
    ]
    assert networks is not None
    chosen = {
        key: {k: symbol[k] for k in ("icon", "image") if symbol.get(k)}
        for entry in entries
        for symbol in entry.options.get(CONF_SYMBOLS, [])
        if symbol.get("icon") or symbol.get("image")
        for key in networks.keys([symbol["network"]])
    }
    return {
        f.site.network_name: chosen[f.site.network]
        for f in found
        if f.site.network_name and f.site.network in chosen
    }


@websocket_api.websocket_command({vol.Required("type"): WS_CARS})
@callback
def ws_cars(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the cars set up, loaded or not."""
    cars = []
    for entry in hass.config_entries.async_entries(DOMAIN, include_disabled=False):
        if not _may_see(connection.user, entry):
            continue
        loaded = entry.state is ConfigEntryState.LOADED
        networks = entry.runtime_data.store.networks if loaded else None
        cars.append(
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "loaded": loaded,
                "location": entry.data[CONF_LOCATION],
                "networks": networks.names if networks else [],
                "send_device": async_send_device(hass, entry.data),
                "icon": entry.options.get(CONF_CAR_ICON),
                "image": entry.options.get(CONF_CAR_IMAGE),
            }
        )
    connection.send_result(msg["id"], cars)


@websocket_api.websocket_command(
    {vol.Required("type"): WS_FOLLOW, vol.Required(ATTR_ENTRY): cv.string}
)
@callback
def ws_follow(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send an empty event every time the results of a car change."""

    @callback
    def changed() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], None))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, signal_changed(msg[ATTR_ENTRY]), changed
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_STATIONS,
        **SEARCH_FIELDS,
        vol.Optional(ATTR_TO): vol.All(
            vol.ExactSequence([cv.latitude, cv.longitude]), vol.Coerce(tuple)
        ),
    }
)
@websocket_api.async_response
async def ws_stations(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return what a card shows: the car, the stations and the trip."""
    if (entry := _entry_of(hass, connection, msg)) is None:
        return
    options = {**DEFAULT_OPTIONS, **entry.options}
    coordinator = entry.runtime_data
    result = await async_search(coordinator, msg, destination=msg.get(ATTR_TO))
    data, filters = coordinator.data, result.filters
    car, estimate = data.car, data.estimate
    route, shown = result.route, result.found[: msg[ATTR_LIMIT]]
    connection.send_result(
        msg["id"],
        {
            "car": {
                "position": None if car.lat is None else [car.lat, car.lon],
                "battery": car.battery,
                "battery_now": _whole(estimate.battery),
                "range_km": _whole(estimate.range_km),
                "declared_range_km": _whole(car.range_km),
                "consumption": data.consumption,
                "destination": car.destination,
                "since": car.since,
                "forecast": car_forecast(hass, entry.data) if car.destination else None,
            },
            "other_cars": _other_cars(hass, connection.user, entry),
            "filters": {
                CONF_RADIUS: filters.radius,
                CONF_MIN_POWER: filters.min_power,
                "reserve": filters.reserve,
                "target": filters.target,
            },
            "total": len(result.found),
            "stations": [_station(coordinator, f) for f in shown],
            "symbols": _symbols(hass, entry, shown),
            "find_addresses": options[CONF_FIND_ADDRESSES],
            "search_places": options[CONF_SEARCH_PLACES],
            "trip": trip_dict(route.trip) if route else None,
            "route": drawing(route.route, route.done) if route else None,
            "data_built": coordinator.store.built,
            "attribution": ATTRIBUTION,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ADDRESS,
        vol.Required(ATTR_ENTRY): cv.string,
        vol.Required(ATTR_STATION): cv.string,
    }
)
@websocket_api.async_response
async def ws_address(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Find what is around a station that has no address."""
    if (entry := _entry_of(hass, connection, msg)) is None:
        return
    options = {**DEFAULT_OPTIONS, **entry.options}
    store = entry.runtime_data.store
    site = next((s for s in store.sites if s.id == msg[ATTR_STATION]), None)
    if site is None or site.address or not options[CONF_FIND_ADDRESSES]:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Nothing to find")
        return
    try:
        near = await store.addresses.async_ask(options[CONF_ADDRESS_URL], site)
    except AddressError as err:
        connection.send_error(msg["id"], "no_answer", str(err))
        return
    connection.send_result(msg["id"], {"near": near})


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_PLACES,
        vol.Required(ATTR_ENTRY): cv.string,
        vol.Required(ATTR_TEXT): vol.All(
            cv.string, vol.Strip, vol.Length(min=3, max=100)
        ),
    }
)
@websocket_api.async_response
async def ws_places(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Suggest the places for a text, as a destination."""
    if (entry := _entry_of(hass, connection, msg)) is None:
        return
    options = {**DEFAULT_OPTIONS, **entry.options}
    if not options[CONF_SEARCH_PLACES]:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Turned off")
        return
    coordinator = entry.runtime_data
    car = coordinator.data.car
    near = None if car.lat is None or car.lon is None else (car.lat, car.lon)
    try:
        places = await coordinator.store.places.async_ask(
            options[CONF_SEARCH_URL], msg[ATTR_TEXT], near
        )
    except PlaceError as err:
        connection.send_error(msg["id"], "no_answer", str(err))
        return
    connection.send_result(msg["id"], places)
