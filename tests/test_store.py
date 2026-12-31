"""Download and safekeeping of the data files."""

from __future__ import annotations

import os
import time

import pytest

from custom_components.ev_charge_finder.const import DATA_URL
from custom_components.ev_charge_finder.store import DataStore, NoDataError

from .conftest import OCM, OSM, PLACES, data_file, places_file

URLS = [f"{DATA_URL}/IT-osm.json.gz", f"{DATA_URL}/IT-ocm.json.gz"]
PLACES_URL = f"{DATA_URL}/IT-places.json.gz"


async def test_download(hass, config_dir, aioclient_mock) -> None:
    aioclient_mock.get(URLS[0], content=data_file(OSM))
    aioclient_mock.get(URLS[1], content=data_file(OCM))
    aioclient_mock.get(PLACES_URL, content=places_file(PLACES))
    store = DataStore(hass)
    assert await store.async_update()
    assert len(store.sites) == 5
    assert store.built == {"osm": "2026-01-01", "ocm": "2026-01-01"}
    assert [s.near for s in store.sites if s.near] == ["Via Finta, Prova"]
    assert not await store.async_update()
    assert aioclient_mock.call_count == 3


async def test_one_source_is_enough(hass, config_dir, aioclient_mock) -> None:
    aioclient_mock.get(URLS[0], content=data_file(OSM))
    aioclient_mock.get(URLS[1], status=404)
    aioclient_mock.get(PLACES_URL, content=b"broken")
    store = DataStore(hass)
    assert await store.async_update()
    assert store.built == {"osm": "2026-01-01"}


async def test_no_source(hass, config_dir, aioclient_mock) -> None:
    for url in (*URLS, PLACES_URL):
        aioclient_mock.get(url, exc=TimeoutError())
    with pytest.raises(NoDataError):
        await DataStore(hass).async_update()


@pytest.mark.parametrize(
    "bad", [b"broken", data_file([]), data_file(OSM, format=9), data_file(OSM)[:50]]
)
async def test_a_bad_file_never_replaces_a_good_one(
    hass, data_files, aioclient_mock, bad
) -> None:
    path = data_files / "IT-osm.json.gz"
    before = path.read_bytes()
    old = time.time() - 30 * 86400
    os.utime(path, (old, old))
    aioclient_mock.get(URLS[0], content=bad)
    store = DataStore(hass)
    assert await store.async_update()
    assert aioclient_mock.call_count == 1
    assert path.read_bytes() == before
    assert len(store.sites) == 5
    assert not list(data_files.glob("*.tmp"))


async def test_a_bad_places_file_takes_nothing_else_away(hass, data_files) -> None:
    for bad in (b"broken", places_file(PLACES, format=9), places_file([])):
        (data_files / "IT-places.json.gz").write_bytes(bad)
        store = DataStore(hass)
        assert await store.async_update()
        assert len(store.sites) == 5
        assert not any(site.near for site in store.sites)
