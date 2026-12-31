"""The last position and battery of a car that says nothing."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import flush_store

from custom_components.ev_charge_finder.store import DATA_STORE

from .conftest import CAR
from .test_integration import NEAREST, REACHABLE, settle, setup

KEY = "ev_charge_finder.cars"


async def restart(hass, entry) -> None:
    """Unload the car and forget everything that is not on disk."""
    await flush_store(hass.data[DATA_STORE].cars._store)
    await hass.config_entries.async_unload(entry.entry_id)
    hass.data.pop(DATA_STORE)


def saved(entry, days: float = 0, **values) -> dict:
    at = (dt_util.utcnow() - timedelta(days=days)).isoformat()
    kinds = {
        "location": {"entity": CAR["location"], "at": at, "values": [45.0, 9.0]},
        "battery": {"entity": CAR["battery"], "at": at, "values": [50, 200]},
    }
    for kind, entity in values.items():
        kinds[kind]["entity"] = entity
    return {"version": 1, "key": KEY, "data": {entry.entry_id: kinds}}


async def test_asleep_after_a_restart(hass, entry, car, hass_storage) -> None:
    await setup(hass, entry)
    assert "car_last_seen" not in hass.states.get(NEAREST).attributes
    await restart(hass, entry)
    car(lat=None, battery="unknown", range_km="unknown")
    await setup(hass, entry)
    seen = entry.runtime_data.data.car
    assert (seen.lat, seen.lon, seen.battery, seen.range_km) == (45, 9, 50, 200)
    assert hass.states.get(REACHABLE).state == "1"
    assert hass.states.get(REACHABLE).attributes["car_last_seen"] == seen.since
    # It wakes up somewhere else.
    car(lat=45.1, battery=70, range_km=280)
    await settle(hass)
    now = entry.runtime_data.data.car
    assert (now.lat, now.battery, now.since) == (45.1, 70, None)
    assert "car_last_seen" not in hass.states.get(REACHABLE).attributes


async def test_only_what_is_missing(hass, entry, car) -> None:
    await setup(hass, entry)
    car(battery="unknown", range_km=100, lat=45.2)
    await settle(hass)
    now = entry.runtime_data.data.car
    # The old battery keeps the range it had.
    assert (now.lat, now.battery, now.range_km) == (45.2, 50, 200)
    assert now.since


async def test_too_old_or_of_another_entity(hass, entry, car, hass_storage) -> None:
    car(lat=None, battery="unknown", range_km="unknown")
    hass_storage[KEY] = saved(entry, days=8)
    await setup(hass, entry)
    assert entry.runtime_data.data.car.lat is None
    await hass.config_entries.async_unload(entry.entry_id)
    hass.data.pop(DATA_STORE)
    hass_storage[KEY] = saved(entry, days=6, location="device_tracker.other")
    await setup(hass, entry)
    now = entry.runtime_data.data.car
    assert (now.lat, now.battery) == (None, 50)


async def test_removed_car_is_forgotten(hass, entry, hass_storage) -> None:
    await setup(hass, entry)
    store = hass.data[DATA_STORE].cars._store
    await flush_store(store)
    assert entry.entry_id in hass_storage[KEY]["data"]
    await hass.config_entries.async_remove(entry.entry_id)
    await flush_store(store)
    assert hass_storage[KEY]["data"] == {}
