"""Ask a Photon server for the places whose name begins like a text.

Photon is made for suggestions while typing, that Nominatim does not allow. The
position of the car is sent only roughly, to put the nearest places first.
"""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

TIMEOUT = aiohttp.ClientTimeout(total=8)
MOST = 6
REMEMBERED = 50
LAYERS = ("house", "street", "locality", "district", "city")

type Place = dict[str, Any]


class PlaceError(Exception):
    """The service gave no usable answer."""


def read_places(data: Any, country: str | None) -> list[Place]:
    """Return name, detail and position of the places of an answer."""
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise PlaceError("unexpected answer")
    places: dict[tuple[str, str], Place] = {}
    for feature in data["features"]:
        try:
            lon, lat = (float(x) for x in feature["geometry"]["coordinates"][:2])
            about = feature["properties"]
            street = " ".join(
                str(about[k]) for k in ("street", "housenumber") if about.get(k)
            )
            name = str(about.get("name") or street)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if not name or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        abroad = about.get("countrycode") != country
        inside = [street, about.get("city"), about.get("county")]
        # A big town has the name of its province too: the region tells more.
        if all(not part or part == name for part in inside):
            inside.append(about.get("state"))
        parts = [*inside, about.get("country") if abroad else None]
        detail = ", ".join(dict.fromkeys(str(p) for p in parts if p and p != name))
        places.setdefault(
            (name, detail), {"name": name, "detail": detail, "position": [lat, lon]}
        )
    return list(places.values())


class PlaceSearch:
    """The search, shared by all the cars: one question at a time."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start with nothing asked."""
        self._hass = hass
        self._known: dict[tuple[Any, ...], list[Place]] = {}
        self._lock = asyncio.Lock()

    async def async_ask(
        self, base_url: str, text: str, near: tuple[float, float] | None
    ) -> list[Place]:
        """Return the places found, asking the same thing only once."""
        # One decimal is about 10 km.
        area = near and (round(near[0], 1), round(near[1], 1))
        key = (base_url, text.casefold(), area)
        async with self._lock:
            if key not in self._known:
                found = await self._async_fetch(base_url, text, area)
                self._known[key] = found
                if len(self._known) > REMEMBERED:
                    self._known.pop(next(iter(self._known)))
            return self._known[key]

    async def _async_fetch(
        self, base_url: str, text: str, area: tuple[float, float] | None
    ) -> list[Place]:
        params = [("q", text), ("limit", str(MOST))]
        params += [("layer", layer) for layer in LAYERS]
        if area:
            params += [("lat", str(area[0])), ("lon", str(area[1]))]
        try:
            async with async_get_clientsession(self._hass).get(
                f"{base_url.rstrip('/')}/api/",
                params=params,
                headers={"User-Agent": f"HomeAssistant-{DOMAIN}"},
                timeout=TIMEOUT,
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise PlaceError(type(err).__name__) from None
        return read_places(data, self._hass.config.country)
