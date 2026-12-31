"""Download, check and keep the data files, and merge them into sites.

The files stay in ``<config>/ev_charge_finder/``. A new file replaces the old
one only when it can be read; a source that fails never stops the others.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import gzip
import json
import logging
import os
from pathlib import Path
import time
from typing import Any
import zlib

import aiohttp
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util.hass_dict import HassKey

from .addresses import AddressBook, place_key
from .const import (
    COUNTRIES,
    DATA_CHECK_INTERVAL,
    DATA_MAX_AGE,
    DATA_URL,
    DOMAIN,
    PLACES,
)
from .memory import CarMemory
from .merge import merge, read_points
from .models import Site
from .places import PlaceSearch
from .routing import RouteService
from .tariffs import Networks

_LOGGER = logging.getLogger(__name__)

FORMAT = 1
MAX_BYTES = 20 * 1024 * 1024
TIMEOUT = aiohttp.ClientTimeout(total=60)
REQUIRED = {"id", "lat", "lon", "network", "sockets"}


class NoDataError(Exception):
    """No data file could be read."""


def parse(raw: bytes) -> dict[str, Any]:
    """Read a data file; raise ValueError when it is not a good one."""
    try:
        data = json.loads(gzip.decompress(raw))
    except (OSError, EOFError, zlib.error, ValueError) as err:
        raise ValueError(f"unreadable: {err}") from err
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unknown format")
    if not set(data.get("fields") or ()) >= REQUIRED or not data.get("points"):
        raise ValueError("no usable points")
    return data


def parse_places(raw: bytes) -> dict[str, str]:
    """Read the file of the places; raise ValueError when it is not a good one."""
    try:
        data = json.loads(gzip.decompress(raw))
    except (OSError, EOFError, zlib.error, ValueError) as err:
        raise ValueError(f"unreadable: {err}") from err
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unknown format")
    if not isinstance(places := data.get("places"), dict):
        raise ValueError("no places")
    return places


def read_networks(country: str) -> Networks:
    """Read the networks and price lists of a country."""
    path = Path(__file__).parent / f"tariffs_{country.lower()}.json"
    return Networks(json.loads(path.read_text(encoding="utf-8")))


class DataStore:
    """The charging sites, shared by all the cars."""

    def __init__(self, hass: HomeAssistant, country: str = "IT") -> None:
        """Prepare an empty store."""
        self.hass = hass
        self.country = country
        self.folder = Path(hass.config.path(DOMAIN))
        self.sites: list[Site] = []
        self.networks: Networks | None = None
        self.built: dict[str, str] = {}
        self.routes = RouteService(async_get_clientsession(hass))
        self.addresses = AddressBook(hass)
        self.cars = CarMemory(hass)
        self.places = PlaceSearch(hass)
        self._lock = asyncio.Lock()
        self._listeners: list[CALLBACK_TYPE] = []
        self._stop: CALLBACK_TYPE | None = None

    def path(self, source: str) -> Path:
        """Return the file of a source."""
        return self.folder / f"{self.country}-{source}.json.gz"

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Tell a car when the sites change; the weekly check runs while any is on."""
        self._listeners.append(listener)
        if self._stop is None:
            self._stop = async_track_time_interval(
                self.hass, self._async_check, DATA_CHECK_INTERVAL
            )

        @callback
        def remove() -> None:
            self._listeners.remove(listener)
            if not self._listeners and self._stop:
                self._stop()
                self._stop = None

        return remove

    async def _async_check(self, _now: datetime) -> None:
        try:
            changed = await self.async_update()
        except NoDataError as err:
            _LOGGER.warning("Charging data not updated: %s", err)
            return
        if changed:
            for listener in tuple(self._listeners):
                listener()

    async def async_update(self) -> bool:
        """Download what is old and merge again if needed. Tell if sites changed."""
        async with self._lock:
            sources = COUNTRIES[self.country]
            old = await self.hass.async_add_executor_job(
                self._old_sources, (*sources, PLACES)
            )
            results = [await self._async_download(source) for source in old]
            if self.sites and not any(results):
                return False
            await self.hass.async_add_executor_job(self._load, sources)
            return True

    def _old_sources(self, sources: tuple[str, ...]) -> list[str]:
        limit = time.time() - DATA_MAX_AGE.total_seconds()
        return [
            source
            for source in sources
            if not self.path(source).is_file()
            or self.path(source).stat().st_mtime < limit
        ]

    async def _async_download(self, source: str) -> bool:
        name = self.path(source).name
        try:
            async with async_get_clientsession(self.hass).get(
                f"{DATA_URL}/{name}", timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                raw = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    raw += chunk
                    if len(raw) > MAX_BYTES:
                        raise ValueError("too big")
            await self.hass.async_add_executor_job(self._save, source, bytes(raw))
        except (aiohttp.ClientError, TimeoutError, OSError, ValueError) as err:
            _LOGGER.warning("Could not update %s: %s", name, err)
            return False
        return True

    def _save(self, source: str, raw: bytes) -> None:
        (parse_places if source == PLACES else parse)(raw)
        self.folder.mkdir(exist_ok=True)
        path = self.path(source)
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(raw)
        os.replace(temporary, path)

    def _load(self, sources: tuple[str, ...]) -> None:
        networks = read_networks(self.country)
        points, built = {}, {}
        for source in sources:
            try:
                data = parse(self.path(source).read_bytes())
                points[source] = list(
                    read_points(
                        source, data["fields"], data["points"], networks.identify
                    )
                )
            except FileNotFoundError:
                continue
            except (OSError, ValueError, TypeError, KeyError) as err:
                _LOGGER.warning("Could not read %s: %s", self.path(source).name, err)
                continue
            built[source] = data.get("built")
        if not points:
            raise NoDataError("no data file available")
        sites = merge(points)
        places = self._places()
        for site in sites:
            if not site.address:
                site.near = places.get(place_key(site.lat, site.lon))
        self.sites, self.networks, self.built = sites, networks, built

    def _places(self) -> dict[str, str]:
        """Read the places; without them the sites only lack a street."""
        try:
            return parse_places(self.path(PLACES).read_bytes())
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as err:
            _LOGGER.warning("Could not read %s: %s", self.path(PLACES).name, err)
            return {}


DATA_STORE: HassKey[DataStore] = HassKey(DOMAIN)


@callback
def async_get_store(hass: HomeAssistant) -> DataStore:
    """Return the store shared by the entries."""
    return hass.data.setdefault(DATA_STORE, DataStore(hass))


async def async_names(hass: HomeAssistant) -> list[str]:
    """Return the names of the known networks, for the forms."""
    store = async_get_store(hass)
    networks = store.networks or await hass.async_add_executor_job(
        read_networks, store.country
    )
    return networks.names
