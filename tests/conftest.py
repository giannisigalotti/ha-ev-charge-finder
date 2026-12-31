"""Shared fixtures: a few invented stations and one car."""

from __future__ import annotations

from collections.abc import Callable
import gzip
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ev_charge_finder.const import DOMAIN
from tools.build_data import FIELDS

CAR = {
    "battery": "sensor.car_battery",
    "location": "device_tracker.car",
    "range": "sensor.car_range",
    "destination": "device_tracker.car_route",
}
FAST = ["ccs2", "dc", 150, 2]
SLOW = ["type2", "ac", 22, 2]


def point(ident: str, lat: float, lon: float = 9.0, **values: Any) -> list[Any]:
    """Return a row of a data file."""
    row = {
        "id": ident,
        "lat": lat,
        "lon": lon,
        "access": "public",
        "sockets": [SLOW],
        **values,
    }
    return [row.get(field) for field in FIELDS]


def data_file(points: list[list[Any]], **values: Any) -> bytes:
    """Return the content of a data file."""
    content = {"format": 1, "built": "2026-01-01", "fields": FIELDS, "points": points}
    return gzip.compress(json.dumps(content | values).encode())


def places_file(places: dict[str, str], **values: Any) -> bytes:
    """Return the content of the file with the streets."""
    return gzip.compress(json.dumps({"format": 1, "places": places} | values).encode())


PLACES = {"45.50000,9.00000": "Via Finta, Prova"}
OSM = [
    point("n1", 45.05, network="Enel X", name="Prova A"),
    point("n2", 45.10, network="Tesla", sockets=[["tesla", "dc", 250, 8]]),
    point("n3", 45.50, network="Rete Finta"),
]
OCM = [
    point(
        "1", 45.0502, network="Enel X Way", sockets=[SLOW, FAST], updated="2025-02-03"
    ),
    point("2", 45.02, access="customers", network="Hotel Finto"),
    point("3", 45.80, network="Be Charge", sockets=[FAST]),
]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components in every test."""


@pytest.fixture
def config_dir(hass: HomeAssistant, tmp_path: Path) -> Path:
    """Use an empty configuration folder."""
    hass.config.config_dir = str(tmp_path)
    return tmp_path


@pytest.fixture
def data_files(config_dir: Path) -> Path:
    """Put fresh data files in place, so nothing is downloaded."""
    folder = config_dir / DOMAIN
    folder.mkdir()
    (folder / "IT-osm.json.gz").write_bytes(data_file(OSM))
    (folder / "IT-ocm.json.gz").write_bytes(data_file(OCM))
    (folder / "IT-places.json.gz").write_bytes(places_file(PLACES))
    return folder


@pytest.fixture
def car(hass: HomeAssistant) -> Callable[..., None]:
    """Set the states of the car; 400 km at 100%."""

    def set_car(
        lat: float | None = 45.0,
        lon: float = 9.0,
        battery: Any = 50,
        range_km: Any = 200,
        to: tuple[float, float] | None = None,
    ) -> None:
        place = {} if lat is None else {"latitude": lat, "longitude": lon}
        going = {} if to is None else {"latitude": to[0], "longitude": to[1]}
        hass.states.async_set(CAR["battery"], str(battery))
        hass.states.async_set(
            CAR["range"], str(range_km), {"unit_of_measurement": "km"}
        )
        hass.states.async_set(CAR["location"], "not_home", place)
        hass.states.async_set(CAR["destination"], "not_home", going)

    set_car()
    return set_car


@pytest.fixture
def entry(hass: HomeAssistant, data_files: Path, car: Any) -> MockConfigEntry:
    """Return the entry of the car, not set up yet."""
    entry = MockConfigEntry(domain=DOMAIN, title="Prova", data=CAR, options={})
    entry.add_to_hass(hass)
    return entry
