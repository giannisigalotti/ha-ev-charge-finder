"""Missing addresses and chosen symbols."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ev_charge_finder.addresses import AddressError, read_address
from custom_components.ev_charge_finder.const import DEFAULT_ADDRESS_URL, DOMAIN

from .test_integration import setup

URL = f"{DEFAULT_ADDRESS_URL}/reverse"
ANSWER = {"address": {"road": "Via Finta", "house_number": "3", "town": "Provaglio"}}
STATION = "osm:n1"


@pytest.fixture
async def ask(hass, entry, hass_ws_client, monkeypatch, aioclient_mock):
    """Return a function that sends a command, with the search turned on."""
    monkeypatch.setattr("custom_components.ev_charge_finder.addresses.PACE", 0.01)
    symbols = [{"network": "Enel", "icon": "mdi:star"}, {"network": "Tesla"}]
    hass.config_entries.async_update_entry(
        entry, options={"find_addresses": True, "symbols": symbols}
    )
    await setup(hass, entry)
    client = await hass_ws_client(hass)

    async def ask(name, **values):
        values = {"config_entry_id": entry.entry_id, **values}
        await client.send_json_auto_id({"type": f"ev_charge_finder/{name}", **values})
        return await client.receive_json()

    return ask


async def station(ask) -> dict:
    stations = (await ask("stations"))["result"]["stations"]
    return next(s for s in stations if s["network"] == "Enel")


async def test_asked_once_and_only_for_the_station(ask, aioclient_mock) -> None:
    aioclient_mock.get(URL, json=ANSWER)
    found = await station(ask)
    assert (found["address"], found["near"]) == (None, None)
    assert aioclient_mock.call_count == 0  # reading the list asks nothing
    for _ in range(2):
        answer = await ask("address", station_id=found["id"])
        assert answer["result"] == {"near": "Via Finta, Provaglio"}
    assert aioclient_mock.call_count == 1
    sent = aioclient_mock.mock_calls[0]
    assert float(sent[1].query["lat"]) == pytest.approx(found["latitude"])
    assert sent[3]["User-Agent"] == "HomeAssistant-ev_charge_finder"
    assert (await station(ask))["near"] == "Via Finta, Provaglio"


async def test_failures_are_not_remembered(ask, aioclient_mock) -> None:
    ident = (await station(ask))["id"]
    aioclient_mock.get(URL, status=503)
    assert (await ask("address", station_id=ident))["error"]["code"] == "no_answer"
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json={"error": "Unable to geocode"})
    assert (await ask("address", station_id=ident))["result"] == {"near": ""}


async def test_off_or_unknown_station(hass, entry, ask, aioclient_mock) -> None:
    ident = (await station(ask))["id"]
    assert (await ask("address", station_id="osm:x"))["error"]["code"] == "not_found"
    hass.config_entries.async_update_entry(entry, options={})
    await hass.config_entries.async_reload(entry.entry_id)
    assert (await ask("address", station_id=ident))["error"]["code"] == "not_found"
    assert aioclient_mock.call_count == 0


async def test_symbols(hass, ask) -> None:
    result = (await ask("stations"))["result"]
    assert result["symbols"] == {"Enel": {"icon": "mdi:star"}}
    # The symbols chosen for another car are used too, after the ones of this car.
    symbols = [{"network": "Enel", "icon": "x"}, {"network": "Tesla", "image": "/t"}]
    other = MockConfigEntry(domain=DOMAIN, data={}, options={"symbols": symbols})
    other.add_to_hass(hass)
    result = (await ask("stations", sockets=["type2", "tesla"]))["result"]
    assert result["symbols"] == {"Enel": {"icon": "mdi:star"}, "Tesla": {"image": "/t"}}


def test_read_address() -> None:
    assert read_address({"address": {"village": "Provaglio"}}) == "Provaglio"
    assert read_address({"address": {}}) == ""
    for wrong in (None, [], {}, {"address": "text"}):
        with pytest.raises(AddressError):
            read_address(wrong)
