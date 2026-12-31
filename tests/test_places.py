"""Search of a destination by name."""

from __future__ import annotations

import pytest

from custom_components.ev_charge_finder.const import DEFAULT_SEARCH_URL
from custom_components.ev_charge_finder.places import PlaceError, read_places

from .test_addresses import ask  # noqa: F401

URL = f"{DEFAULT_SEARCH_URL}/api/"


def feature(lat=45.5, lon=9.5, **about):
    about = {"countrycode": "IT", "country": "Italia", **about}
    return {"properties": about, "geometry": {"coordinates": [lon, lat]}}


ANSWER = {"features": [feature(name="Prova", county="Finta")]}


@pytest.fixture
async def search(hass, entry, ask):  # noqa: F811
    """Return the function that sends commands, with the search turned on."""
    hass.config_entries.async_update_entry(entry, options={"search_places": True})
    await hass.config_entries.async_reload(entry.entry_id)
    return ask


async def test_search(search, aioclient_mock) -> None:
    aioclient_mock.get(URL, json=ANSWER)
    assert (await search("stations"))["result"]["search_places"]
    before = aioclient_mock.call_count
    for text in ("Pro va", " pro va "):
        (place,) = (await search("places", text=text))["result"]
        assert place["position"] == [45.5, 9.5]
    assert aioclient_mock.call_count == before + 1  # the same thing is asked once
    query = aioclient_mock.mock_calls[-1][1].query
    assert query["q"] == "Pro va"
    # Only the area of the car leaves Home Assistant.
    assert all(len(query[k].partition(".")[2]) == 1 for k in ("lat", "lon"))


async def test_errors(search, aioclient_mock) -> None:
    aioclient_mock.get(URL, status=503)
    assert (await search("places", text="prova"))["error"]["code"] == "no_answer"
    assert (await search("places", text=" a "))["error"]["code"] == "invalid_format"
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json=ANSWER)
    assert (await search("places", text="prova"))["result"]


async def test_turned_off(ask, aioclient_mock) -> None:  # noqa: F811
    assert (await ask("places", text="prova"))["error"]["code"] == "not_found"
    assert aioclient_mock.call_count == 0


def test_read_places() -> None:
    features = [
        feature(name="Prova", city="Prova", county="Finta"),
        feature(name="Prova", county="Finta"),  # the same, for who reads
        feature(street="Via Finta", housenumber="3", city="Prova"),
        feature(name="Bar", street="Via Finta", city="Prova"),
        feature(name="Loin", countrycode="FR", country="France"),
        feature(name="Grande", county="Grande", state="Regione"),
        feature(),
        feature(lat=99, name="Nowhere"),
        {"properties": {}},
        "text",
    ]
    found = read_places({"features": features}, "IT")
    assert [(p["name"], p["detail"]) for p in found] == [
        ("Prova", "Finta"),
        ("Via Finta 3", "Prova"),
        ("Bar", "Via Finta, Prova"),
        ("Loin", "France"),
        ("Grande", "Regione"),
    ]
    for wrong in (None, [], {}, {"features": None}):
        with pytest.raises(PlaceError):
            read_places(wrong, "IT")
