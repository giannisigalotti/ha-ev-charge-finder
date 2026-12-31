"""Read the car from the entities chosen by the user."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math
from typing import Any

from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, UnitOfLength
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util.unit_conversion import DistanceConverter

from .const import (
    CONF_BATTERY,
    CONF_DESTINATION,
    CONF_FULL_RANGE,
    CONF_LOCATION,
    CONF_RANGE,
)
from .models import Car

# Tesla integrations whose entities are found on their own: field -> domain and
# keys, the best one first. The unique ids are "<VIN>-<key>".
TESLA_SOURCES = ("tesla_fleet", "teslemetry", "tessie")
TESLA_KEYS = {
    CONF_BATTERY: (
        "sensor",
        ("charge_state_battery_level", "charge_state_usable_battery_level"),
    ),
    CONF_RANGE: ("sensor", ("charge_state_battery_range",)),
    CONF_LOCATION: ("device_tracker", ("location",)),
    CONF_DESTINATION: ("device_tracker", ("route",)),
}


@dataclass(frozen=True, slots=True)
class DetectedCar:
    """A Tesla found in Home Assistant, with the entities it can be read from."""

    device_id: str
    name: str
    entities: dict[str, str]


def _number(state: State | None) -> float | None:
    try:
        value = float(state.state) if state else math.nan
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _position(state: State | None) -> tuple[float, float] | None:
    if state is None:
        return None
    lat, lon = state.attributes.get("latitude"), state.attributes.get("longitude")
    if not isinstance(lat, int | float) or not isinstance(lon, int | float):
        return None
    return (lat, lon) if abs(lat) <= 90 and abs(lon) <= 180 else None


def read_car(hass: HomeAssistant, data: Mapping[str, Any]) -> Car:
    """Return what the entities say now; what is missing stays unknown."""

    def state(field: str) -> State | None:
        return hass.states.get(data[field]) if data.get(field) else None

    battery = _number(state(CONF_BATTERY))
    if battery is not None and not 0 <= battery <= 100:
        battery = None
    range_km = None
    range_state = state(CONF_RANGE)
    if (distance := _number(range_state)) is not None and range_state:
        unit = range_state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        if unit not in DistanceConverter.VALID_UNITS:
            unit = UnitOfLength.KILOMETERS
        range_km = DistanceConverter.convert(distance, unit, UnitOfLength.KILOMETERS)
    elif battery is not None and data.get(CONF_FULL_RANGE):
        range_km = data[CONF_FULL_RANGE] * battery / 100
    lat, lon = _position(state(CONF_LOCATION)) or (None, None)
    return Car(lat, lon, battery, range_km, _position(state(CONF_DESTINATION)))


def find_teslas(hass: HomeAssistant) -> list[DetectedCar]:
    """Return the Teslas that have at least the battery and the position."""
    devices, entities = dr.async_get(hass), er.async_get(hass)
    cars = {}
    for source in TESLA_SOURCES:
        for entry in hass.config_entries.async_entries(source):
            for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
                by_key = {
                    (e.domain, e.unique_id.partition("-")[2]): e.entity_id
                    for e in er.async_entries_for_device(entities, device.id)
                    if e.platform == source
                }
                found = {}
                for field, (domain, keys) in TESLA_KEYS.items():
                    for key in keys:
                        if (domain, key) in by_key:
                            found[field] = by_key[domain, key]
                            break
                if CONF_BATTERY in found and CONF_LOCATION in found:
                    name = device.name_by_user or device.name or "Tesla"
                    cars[device.id] = DetectedCar(device.id, name, found)
    return list(cars.values())
