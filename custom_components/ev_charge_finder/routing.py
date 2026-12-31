"""Ask an OSRM server for the road to the destination."""

from __future__ import annotations

import asyncio
import logging
import time

import aiohttp

from .const import DOMAIN
from .trip import Point, Route, locate, make_route, straight_route

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=20)
# Enough for the road, without giving the exact address away.
DECIMALS = 3
OFF_ROUTE_KM = 2  # farther than this, the road is asked again
ROUTE_PAUSE = 300  # seconds between two questions for the same destination
PACE = 1  # seconds between two questions of this Home Assistant


class RouteError(Exception):
    """The service gave no usable route."""


async def async_fetch_route(
    session: aiohttp.ClientSession, base_url: str, start: Point, end: Point
) -> Route:
    """Return the road between two points."""
    places = ";".join(
        f"{lon:.{DECIMALS}f},{lat:.{DECIMALS}f}" for lat, lon in (start, end)
    )
    try:
        async with session.get(
            f"{base_url.rstrip('/')}/route/v1/driving/{places}",
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": f"HomeAssistant-{DOMAIN}"},
            timeout=TIMEOUT,
        ) as response:
            response.raise_for_status()
            data = await response.json(content_type=None)
        road = data["routes"][0]
        points = [(float(p[1]), float(p[0])) for p in road["geometry"]["coordinates"]]
        return make_route(points, float(road["distance"]) / 1000, True)
    except (aiohttp.ClientError, TimeoutError) as err:
        # The address of the request holds the position: keep it out of the log.
        raise RouteError(type(err).__name__) from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise RouteError("unexpected answer") from None


class RouteService:
    """The questions of all the cars, one at a time and never too close."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Start with nothing asked."""
        self._session = session
        self._lock = asyncio.Lock()
        self._free_at = 0.0

    async def async_ask(self, base_url: str, start: Point, end: Point) -> Route:
        """Return the road between two points, waiting for the turn."""
        async with self._lock:
            if (wait := self._free_at - time.monotonic()) > 0:
                await asyncio.sleep(wait)
            try:
                return await async_fetch_route(self._session, base_url, start, end)
            finally:
                self._free_at = time.monotonic() + PACE


class RouteKeeper:
    """The route to one destination, kept while the car follows it."""

    def __init__(self, service: RouteService, base_url: str | None) -> None:
        """Without an address only straight lines are used."""
        self._service = service
        self._url = base_url
        self._lock = asyncio.Lock()
        self._road: Route | None = None
        self._to: Point | None = None
        self._ask_after = 0.0

    async def async_get(self, start: Point, end: Point) -> tuple[Route, float]:
        """Return the route and how many km of it are behind."""
        if self._url is None:
            return straight_route(start, end), 0
        async with self._lock:
            if self._to != end:
                self._road, self._to, self._ask_after = None, end, 0.0
            if self._road and (place := locate(self._road, *start, OFF_ROUTE_KM)):
                return self._road, place[1]
            if time.monotonic() >= self._ask_after:
                self._ask_after = time.monotonic() + ROUTE_PAUSE
                try:
                    self._road = await self._service.async_ask(self._url, start, end)
                except RouteError as err:
                    _LOGGER.warning("No road from the route service: %s", err)
                else:
                    return self._road, 0
        return straight_route(start, end), 0
