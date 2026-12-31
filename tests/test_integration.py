"""The integration inside Home Assistant."""

from __future__ import annotations

from datetime import timedelta
import re
from types import SimpleNamespace

from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.ev_charge_finder import routing
from custom_components.ev_charge_finder.const import (
    DATA_URL,
    DEFAULT_ROUTE_URL,
    DOMAIN,
    SERVICE_FIND_STATIONS,
)
from custom_components.ev_charge_finder.diagnostics import (
    async_get_config_entry_diagnostics,
)

NEAREST = "sensor.prova_nearest_suitable_station"
REACHABLE = "sensor.prova_reachable_stations"
ARRIVAL = "sensor.prova_battery_on_arrival"
ENOUGH = "binary_sensor.prova_enough_battery"


async def setup(hass, entry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def settle(hass) -> None:
    """Let the debounced calculation run."""
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done(wait_background_tasks=True)


async def find(hass, entry, **values):
    return await hass.services.async_call(
        DOMAIN,
        SERVICE_FIND_STATIONS,
        {"config_entry_id": entry.entry_id, **values},
        blocking=True,
        return_response=True,
    )


async def test_sensors(hass, entry) -> None:
    await setup(hass, entry)
    nearest = hass.states.get(NEAREST)
    assert nearest.state == "Prova A"
    attributes = nearest.attributes
    assert attributes["power_kw"] == 150
    assert attributes["price"]["per_kwh"] == 0.82
    assert attributes["price"]["estimate"] is True
    assert attributes["sources"] == ["osm:n1", "ocm:1"]
    assert attributes["free_points"] is None
    assert "OpenStreetMap" in attributes["attribution"]
    # The Tesla one has a socket the car cannot use.
    assert hass.states.get(REACHABLE).state == "1"
    assert hass.states.get(ENOUGH).state == "unknown"
    assert hass.states.get(ARRIVAL).state == "unknown"


@pytest.mark.parametrize(
    ("language", "unit"),
    [("en", "stations"), ("it", "colonnine"), ("de", "stations")],
)
async def test_unit_follows_the_language(hass, entry, language, unit) -> None:
    hass.config.language = language
    await setup(hass, entry)
    states = [
        state
        for state in hass.states.async_all("sensor")
        if state.attributes.get("unit_of_measurement") == unit
    ]
    assert [state.state for state in states] == ["1"]


async def test_trip_follows_the_car(hass, entry, car) -> None:
    car(to=(45.4, 9.0))
    await setup(hass, entry)
    assert hass.states.get(ENOUGH).state == "on"
    assert hass.states.get(ENOUGH).attributes["road"] is False
    assert float(hass.states.get(ARRIVAL).state) == pytest.approx(35.5, abs=0.2)
    car(to=(47.0, 9.0))
    await settle(hass)
    state = hass.states.get(ENOUGH)
    assert state.state == "off"
    assert state.attributes["minimum_stops"] == 1
    assert hass.states.get(ARRIVAL).state == "0.0"


async def test_missing_data_stay_unknown(hass, entry, car) -> None:
    car(lat=None, battery="unavailable", range_km="unknown", to=(45.4, 9))
    await setup(hass, entry)
    for entity in (NEAREST, REACHABLE, ARRIVAL, ENOUGH):
        assert hass.states.get(entity).state == "unknown"
    with pytest.raises(ServiceValidationError):
        await find(hass, entry)
    car()
    await settle(hass)
    assert hass.states.get(NEAREST).state == "Prova A"


async def test_small_moves_are_ignored(hass, entry, car) -> None:
    await setup(hass, entry)
    before = entry.runtime_data.data
    car(lat=45.0003)
    await settle(hass)
    assert entry.runtime_data.data is before
    car(lat=45.01)
    await settle(hass)
    assert entry.runtime_data.data is not before


async def test_miles(hass, entry) -> None:
    hass.states.async_set("sensor.car_range", "100", {"unit_of_measurement": "mi"})
    await setup(hass, entry)
    assert entry.runtime_data.data.car.range_km == pytest.approx(160.9, abs=0.1)


async def test_action(hass, entry, car) -> None:
    car(to=(46.0, 9.0))
    await setup(hass, entry)
    answer = await find(hass, entry, radius=100)
    assert answer["total"] == 3
    assert [s["latitude"] for s in answer["stations"]] == [45.05, 45.5, 45.8]
    answer = await find(hass, entry, radius=100, limit=1, min_power=50, sort="power")
    assert (answer["total"], len(answer["stations"])) == (2, 1)
    answer = await find(hass, entry, radius=100, networks=["Enel X"])
    assert [s["network"] for s in answer["stations"]] == ["Enel"]
    answer = await find(hass, entry, include_customers_only=True)
    assert answer["stations"][0]["access"] == "customers"
    answer = await find(hass, entry, along_route=True, sort="farthest")
    assert [s["latitude"] for s in answer["stations"]] == [45.8, 45.5, 45.05]
    assert answer["trip"]["minimum_stops"] == 0
    answer = await find(hass, entry, latitude=45.81, longitude=9.0)
    assert answer["stations"][0]["network"] == "Plenitude"
    assert answer["stations"][0]["battery_on_arrival"] is None


async def test_action_errors(hass, entry) -> None:
    await setup(hass, entry)
    with pytest.raises(ServiceValidationError):
        await find(hass, entry, along_route=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_FIND_STATIONS,
            {"config_entry_id": "missing"},
            blocking=True,
            return_response=True,
        )


ROAD = {
    "routes": [
        {
            "distance": 50000,
            "geometry": {"coordinates": [[9.0, 45.0], [9.0, 45.2], [9.0, 45.4]]},
        }
    ]
}


async def test_road_is_asked_once_and_rounded(hass, entry, car, aioclient_mock) -> None:
    url = f"{DEFAULT_ROUTE_URL}/route/v1/driving/9.000,45.000;9.000,45.400"
    aioclient_mock.get(url, json=ROAD)
    hass.config_entries.async_update_entry(entry, options={"route": "road"})
    car(lat=45.00012, to=(45.40012, 9.0))
    await setup(hass, entry)
    trip = entry.runtime_data.data.trip
    assert trip.exact
    assert trip.km == pytest.approx(50)
    car(lat=45.2, to=(45.40012, 9.0))
    await settle(hass)
    assert entry.runtime_data.data.trip.km == pytest.approx(25, abs=0.1)
    assert aioclient_mock.call_count == 1


async def test_road_is_asked_again_off_the_route(
    hass, entry, car, aioclient_mock, monkeypatch
) -> None:
    now = 1000.0
    monkeypatch.setattr(routing, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(routing, "PACE", 0)
    aioclient_mock.get(re.compile(f"{DEFAULT_ROUTE_URL}/.*"), json=ROAD)
    hass.config_entries.async_update_entry(entry, options={"route": "road"})

    async def drive(lat: float, lon: float) -> int:
        car(lat=lat, lon=lon, to=(45.4, 9.0))
        await settle(hass)
        assert entry.runtime_data.data.trip.exact
        return aioclient_mock.call_count

    car(to=(45.4, 9.0))
    await setup(hass, entry)
    assert aioclient_mock.call_count == 1
    now += 61
    assert await drive(45.1, 9.002) == 1  # about 160 metres off: the same road
    assert await drive(45.1, 9.007) == 2  # about 550 metres off
    assert await drive(45.1, 9.014) == 2  # too soon: the old road stays
    now += 61
    assert await drive(45.1, 9.0085) == 2  # hardly moved since the last question
    assert await drive(45.1, 9.014) == 3


async def test_nothing_leaves_with_the_straight_line(
    hass, entry, car, aioclient_mock
) -> None:
    car(to=(45.4, 9.0))
    await setup(hass, entry)
    assert aioclient_mock.call_count == 0


async def test_route_service_down(hass, entry, car, aioclient_mock, caplog) -> None:
    url = f"{DEFAULT_ROUTE_URL}/route/v1/driving/9.000,45.000;9.000,45.400"
    aioclient_mock.get(url, status=503)
    hass.config_entries.async_update_entry(entry, options={"route": "road"})
    car(to=(45.4, 9.0))
    await setup(hass, entry)
    assert entry.runtime_data.data.trip.exact is False
    car(lat=45.1, to=(45.4, 9.0))
    await settle(hass)
    assert aioclient_mock.call_count == 1  # not asked again at every move
    assert "45.4" not in caplog.text


async def test_no_data_yet(hass, entry, data_files, aioclient_mock) -> None:
    for path in data_files.iterdir():
        path.unlink()
        aioclient_mock.get(f"{DATA_URL}/{path.name}", status=404)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_rename(hass, entry) -> None:
    registry = er.async_get(hass)
    hass.states.async_remove("sensor.car_battery")
    registry.async_get_or_create(
        "sensor", "test", "battery", suggested_object_id="car_battery"
    )
    await setup(hass, entry)
    registry.async_update_entity(
        "sensor.car_battery", new_entity_id="sensor.new_battery"
    )
    await hass.async_block_till_done()
    assert entry.data["battery"] == "sensor.new_battery"
    assert entry.state is ConfigEntryState.LOADED


async def test_unload_and_diagnostics(hass, entry) -> None:
    await setup(hass, entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["data"]["sites"] == 5
    assert "45.0" not in str(diagnostics)
    store = entry.runtime_data.store
    assert store._stop is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert store._stop is None
