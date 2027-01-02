"""The commands of the cards, and the files they need."""

from __future__ import annotations

from homeassistant.auth.permissions import PolicyPermissions
from homeassistant.auth.permissions.models import PermissionLookup
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ev_charge_finder.const import (
    DEFAULT_ROUTE_URL,
    DOMAIN,
    FRONTEND_URL,
)
from custom_components.ev_charge_finder.coordinator import signal_changed
from custom_components.ev_charge_finder.store import DATA_STORE
from custom_components.ev_charge_finder.trip import drawing, make_route, simplify

from .conftest import CAR
from .test_integration import ROAD, settle, setup


@pytest.fixture
async def ask(hass, entry, hass_ws_client):
    """Return a function that sends a command about the car."""
    await setup(hass, entry)
    client = await hass_ws_client(hass)

    async def ask(name, **values):
        if name != "cars":
            values = {"config_entry_id": entry.entry_id, **values}
        await client.send_json_auto_id({"type": f"ev_charge_finder/{name}", **values})
        return await client.receive_json()

    ask.client = client
    return ask


async def test_cars(hass, entry, ask) -> None:
    (car,) = (await ask("cars"))["result"]
    assert (car["entry_id"], car["name"], car["loaded"]) == (
        entry.entry_id,
        "Prova",
        True,
    )
    assert "Enel" in car["networks"]
    assert car["location"] == CAR["location"]
    assert car["send_device"] is None
    await hass.config_entries.async_unload(entry.entry_id)
    (car,) = (await ask("cars"))["result"]
    assert (car["loaded"], car["networks"]) == (False, [])


async def test_send_needs_the_action_and_a_tesla(hass, entry, ask) -> None:
    hass.states.async_remove(CAR["battery"])
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("tesla_fleet", "VINTEST1")}
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        "tesla_fleet",
        "VINTEST1-battery",
        suggested_object_id="car_battery",
        device_id=device.id,
        config_entry=entry,
    )
    assert (await ask("cars"))["result"][0]["send_device"] is None
    hass.services.async_register("tesla_dashboard", "navigate", lambda call: None)
    assert (await ask("cars"))["result"][0]["send_device"] == device.id
    er.async_get(hass).async_remove(CAR["battery"])
    assert (await ask("cars"))["result"][0]["send_device"] is None


async def test_nearby(ask) -> None:
    result = (await ask("stations", limit=1))["result"]
    assert result["car"] == {
        "position": [45.0, 9.0],
        "battery": 50.0,
        "battery_now": 50,
        "range_km": 200,
        "declared_range_km": 200,
        "consumption": 1,
        "destination": None,
        "since": None,
        "forecast": None,
    }
    assert result["filters"]["radius"] == 20
    assert (result["total"], len(result["stations"])) == (1, 1)
    assert result["trip"] is result["route"] is None
    assert "OpenStreetMap" in result["attribution"]


async def test_other_cars(hass, ask, hass_admin_user) -> None:
    assert (await ask("stations"))["result"]["other_cars"] == []
    data = {"battery": "sensor.second", "location": "device_tracker.second"}
    hass.states.async_set("sensor.second", "70")
    place = {"latitude": 45.2, "longitude": 9.1}
    hass.states.async_set("device_tracker.second", "not_home", place)
    second = MockConfigEntry(domain=DOMAIN, title="Seconda", data=data)
    second.add_to_hass(hass)
    await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    assert (await ask("stations"))["result"]["other_cars"] == [
        {
            "entry_id": second.entry_id,
            "name": "Seconda",
            "position": [45.2, 9.1],
            "since": None,
        }
    ]
    # Who may not see where the second car is does not learn it from the first.
    lookup = PermissionLookup(er.async_get(hass), dr.async_get(hass))
    hass_admin_user.groups = []
    hass_admin_user.__dict__["permissions"] = PolicyPermissions(
        {"entities": {"entity_ids": {CAR["location"]: True}}}, lookup
    )
    hass_admin_user.__dict__["is_admin"] = False
    assert (await ask("stations"))["result"]["other_cars"] == []


async def test_trip_of_the_car(hass, ask, car) -> None:
    car(to=(46.0, 9.0))
    await settle(hass)
    result = (await ask("stations", along_route=True, sort="farthest"))["result"]
    assert [s["latitude"] for s in result["stations"]] == [45.8, 45.5, 45.05]
    assert result["trip"]["road"] is False
    # A straight line needs only its ends.
    assert result["route"] == [[45.0, 9.0], [46.0, 9.0]]


async def test_picked_destination(hass, entry, ask) -> None:
    result = (await ask("stations", along_route=True))["result"]
    assert (result["trip"], result["stations"]) == (None, [])
    result = (await ask("stations", along_route=True, destination=[45.6, 9]))["result"]
    assert result["trip"]["reach"] == "ok"
    assert [s["latitude"] for s in result["stations"]] == [45.05, 45.5]
    # The sensors speak of the trip set in the car, that is still none.
    assert entry.runtime_data.data.trip is None
    answer = await ask("stations", along_route=True, destination=[145.6, 9])
    assert not answer["success"]


async def test_no_position(hass, ask, car) -> None:
    hass.data[DATA_STORE].cars._cars.clear()
    car(lat=None)
    await settle(hass)
    result = (await ask("stations"))["result"]
    assert (result["car"]["position"], result["stations"]) == (None, [])
    answer = await ask("stations", along_route=True, destination=[45.6, 9])
    assert answer["result"]["trip"] is None


async def test_errors(hass, entry, ask) -> None:
    answer = await ask("stations", config_entry_id="missing")
    assert answer["error"]["code"] == "not_found"
    await hass.config_entries.async_unload(entry.entry_id)
    assert (await ask("stations"))["error"]["code"] == "not_loaded"


async def test_who_cannot_see_the_car(hass, ask, hass_admin_user) -> None:
    lookup = PermissionLookup(er.async_get(hass), dr.async_get(hass))
    hass_admin_user.groups = []
    hass_admin_user.__dict__["permissions"] = PolicyPermissions(
        {"entities": {"entity_ids": {CAR["battery"]: True}}}, lookup
    )
    hass_admin_user.__dict__["is_admin"] = False
    assert (await ask("cars"))["result"] == []
    assert (await ask("stations"))["error"]["code"] == "unauthorized"


async def test_follow(hass, entry, ask, car) -> None:
    subscription = (await ask("follow"))["id"]
    car(lat=45.01)
    await settle(hass)
    event = await ask.client.receive_json()
    assert (event["id"], event["type"]) == (subscription, "event")
    # New options reload the car: the same subscription goes on.
    hass.config_entries.async_update_entry(entry, options={"radius": 5})
    await hass.config_entries.async_reload(entry.entry_id)
    assert (await ask.client.receive_json())["type"] == "event"
    result = (await ask("stations"))["result"]
    assert result["filters"]["radius"] == 5
    await ask.client.send_json_auto_id(
        {"type": "unsubscribe_events", "subscription": subscription}
    )
    assert (await ask.client.receive_json())["success"]
    assert not hass.data["dispatcher"].get(signal_changed(entry.entry_id))


async def test_new_destination_is_asked_at_once(
    hass, entry, car, aioclient_mock, monkeypatch
) -> None:
    monkeypatch.setattr("custom_components.ev_charge_finder.routing.PACE", 0.01)
    base = f"{DEFAULT_ROUTE_URL}/route/v1/driving/9.000,45.000;9.000"
    aioclient_mock.get(f"{base},45.400", json=ROAD)
    aioclient_mock.get(f"{base},45.300", json=ROAD)
    hass.config_entries.async_update_entry(entry, options={"route": "road"})
    car(to=(45.4, 9.0))
    await setup(hass, entry)
    car(to=(45.3, 9.0))
    await settle(hass)
    assert entry.runtime_data.data.trip.exact
    assert aioclient_mock.call_count == 2


async def test_cards_are_served(hass, entry, hass_client) -> None:
    await setup(hass, entry)
    client = await hass_client()
    response = await client.get(FRONTEND_URL)
    assert response.status == 200
    assert "ev-charge-finder-trip-card" in await response.text()


def test_simplify() -> None:
    corner = [(45.0, 9 + i / 100) for i in range(50)]
    corner += [(45.0 + i / 100, 9.49) for i in range(1, 50)]
    assert simplify(corner) == [corner[0], (45.0, 9.49), corner[-1]]
    zigzag = [(45 + (i % 2) / 100, 9 + i / 100) for i in range(1000)]
    short = simplify(zigzag, 100)
    assert len(short) == 100
    assert (short[0], short[-1]) == (zigzag[0], zigzag[-1])
    assert simplify(corner[:2]) == corner[:2]
    assert simplify([]) == []


def test_drawing_has_every_bend_only_around_the_car() -> None:
    # About 220 km to the north, with a bend of some 80 metres every 22.
    road = [(45 + i / 5000, 9 + (i % 4 == 0) / 1000) for i in range(10001)]
    route = make_route(road, 220, True)

    def bends(line: list[tuple[float, float]], low: float, high: float) -> int:
        return sum(low <= lat < high for lat, _ in line)

    for done in (0, 7, 100, 219.9, 220):
        line = drawing(route, done)
        assert (line[0], line[-1]) == (road[0], road[-1])
        assert line == sorted(line, key=lambda point: point[0])
        assert len(line) < 1400
    middle = drawing(route, 101)
    assert bends(middle, 45.91, 45.95) > 5 * bends(middle, 45.3, 45.34)
    assert drawing(route, 101) == drawing(route, 104)  # the same for a while
    assert drawing(make_route([(45, 9), (45, 9)], 0, True), 0) == [(45, 9)]
