"""Find the sites around the car. Pure module."""

from __future__ import annotations

from collections.abc import Callable, Iterable
import math
from typing import Any

from .models import Car, Filters, Found, Reach, Site, Socket, distance_km
from .tariffs import Networks

# Straight line to road distance: a rough estimate.
ROAD_FACTOR = 1.3
KM_PER_DEGREE = 111.2
NO_PRICE = math.inf


def arrival(car: Car, km: float, reserve: float) -> tuple[float | None, Reach]:
    """Return the battery left after some km, and whether it is enough."""
    full = car.full_range
    if full is None or car.battery is None:
        return None, Reach.UNKNOWN
    left = car.battery - km / full * 100
    if left >= reserve:
        return left, Reach.OK
    return left, Reach.LIMIT if left >= 0 else Reach.NO


def best_socket(site: Site, filters: Filters) -> Socket | None:
    """Return the fastest socket the car can use, or None when there is none.

    A site with no known sockets gives an all-unknown socket: it may be usable.
    """
    if not site.sockets:
        return Socket(None, None, None)
    usable = [
        s
        for s in site.sockets
        if not filters.sockets or s.type is None or s.type in filters.sockets
    ]
    return max(usable, key=lambda s: s.kw or 0, default=None)


def suitable(site: Site, filters: Filters) -> Socket | None:
    """Return the best socket of a site when it is what the user looks for."""
    if site.access == "customers" and not filters.customers:
        return None
    if filters.networks and site.network not in filters.networks:
        return None
    if site.network in filters.excluded_networks:
        return None
    socket = best_socket(site, filters)
    if socket and filters.min_power and (socket.kw or 0) < filters.min_power:
        return None
    return socket


_SORTS: dict[str, Callable[[Found], Any]] = {
    "distance": lambda f: f.km,
    "power": lambda f: (-(f.kw or 0), f.km),
    "price": lambda f: (f.price.value if f.price else NO_PRICE, f.km),
}


def sort_key(name: str) -> Callable[[Found], Any]:
    """Return how to order the results; by distance when the name is unknown."""
    return _SORTS.get(name, _SORTS["distance"])


def nearby(
    sites: Iterable[Site], car: Car, networks: Networks, filters: Filters
) -> list[Found]:
    """Return the suitable sites within the radius (straight line)."""
    if car.lat is None or car.lon is None:
        return []
    d_lat = filters.radius / KM_PER_DEGREE * 1.01
    d_lon = d_lat / max(0.01, math.cos(math.radians(car.lat)))
    found = []
    for site in sites:
        if abs(site.lat - car.lat) > d_lat or abs(site.lon - car.lon) > d_lon:
            continue
        socket = suitable(site, filters)
        if socket is None:
            continue
        straight = distance_km(car.lat, car.lon, site.lat, site.lon)
        if straight > filters.radius:
            continue
        km = straight * ROAD_FACTOR
        battery, reach = arrival(car, km, filters.reserve)
        if filters.reachable and reach is Reach.NO:
            continue
        found.append(
            Found(
                site=site,
                km=km,
                detour=0,
                battery=battery,
                reach=reach,
                kw=socket.kw,
                current=socket.current,
                price=networks.price(site, socket.current, socket.kw),
            )
        )
    return sorted(found, key=sort_key(filters.sort))
