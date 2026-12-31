"""Ask a Nominatim server for the address of the stations that have none.

Only for a station the user has opened, one question at a time, and never twice:
the public server does not allow anything more. What is found stays in Home Assistant.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import Site

TIMEOUT = aiohttp.ClientTimeout(total=10)
PACE = 1.1  # seconds between two questions of this Home Assistant
SAVE_DELAY = 10
ROADS = ("road", "pedestrian", "square", "footway", "path")
TOWNS = ("city", "town", "village", "municipality", "hamlet")


class AddressError(Exception):
    """The service gave no usable answer."""


def read_address(data: Any) -> str:
    """Return the street and the town of an answer, empty when it has neither."""
    if not isinstance(data, dict):
        raise AddressError("unexpected answer")
    parts = data.get("address")
    if not isinstance(parts, dict):
        if "error" in data:  # nothing around there
            return ""
        raise AddressError("unexpected answer")

    def first(keys: tuple[str, ...]) -> str | None:
        return next((str(parts[key]) for key in keys if parts.get(key)), None)

    # The number would be the one of the nearest building: it is left out.
    return ", ".join(filter(None, (first(ROADS), first(TOWNS))))


def place_key(lat: float, lon: float) -> str:
    """Return the key of a position in the book and in the data file."""
    return f"{lat:.5f},{lon:.5f}"


def _key(site: Site) -> str:
    return place_key(site.lat, site.lon)


class AddressBook:
    """The addresses found so far, shared by all the cars."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare an empty book."""
        self._hass = hass
        self._store: Store[dict[str, str]] = Store(hass, 1, f"{DOMAIN}.addresses")
        self._found: dict[str, str] | None = None
        self._lock = asyncio.Lock()
        self._free_at = 0.0

    async def async_load(self) -> None:
        """Read the addresses found in the past, once."""
        async with self._lock:
            if self._found is None:
                self._found = await self._store.async_load() or {}

    @callback
    def get(self, site: Site) -> str | None:
        """Return what is around a site: empty if nothing, None if never asked."""
        return (self._found or {}).get(_key(site))

    async def async_ask(self, base_url: str, site: Site) -> str:
        """Return what is around a site, asking only the first time."""
        await self.async_load()
        async with self._lock:
            assert self._found is not None
            if (known := self.get(site)) is not None:
                return known
            if (wait := self._free_at - time.monotonic()) > 0:
                await asyncio.sleep(wait)
            try:
                text = await self._async_fetch(base_url, site)
            finally:
                self._free_at = time.monotonic() + PACE
            self._found[_key(site)] = text
            self._store.async_delay_save(lambda: self._found or {}, SAVE_DELAY)
            return text

    async def _async_fetch(self, base_url: str, site: Site) -> str:
        try:
            async with async_get_clientsession(self._hass).get(
                f"{base_url.rstrip('/')}/reverse",
                params={
                    "lat": f"{site.lat:.5f}",
                    "lon": f"{site.lon:.5f}",
                    "format": "jsonv2",
                    "zoom": "17",
                    "layer": "address",
                    "accept-language": self._hass.config.language,
                },
                headers={"User-Agent": f"HomeAssistant-{DOMAIN}"},
                timeout=TIMEOUT,
            ) as response:
                response.raise_for_status()
                return read_address(await response.json(content_type=None))
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise AddressError(type(err).__name__) from None
