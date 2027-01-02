"""Describe the results in plain values, for attributes and the action."""

from __future__ import annotations

from typing import Any

from .models import Found, Price
from .trip import Trip


def _round(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


def price_dict(price: Price | None) -> dict[str, Any] | None:
    """Describe a price: always with where it comes from."""
    if price is None:
        return None
    return {
        "per_kwh": price.value,
        "currency": price.currency,
        "kind": price.kind,
        "dated": price.dated,
        "read_on": price.read_on,
        "estimate": True,
    }


def found_dict(found: Found) -> dict[str, Any]:
    """Describe a site as seen from the car."""
    site = found.site
    return {
        "id": site.id,
        "name": site.name or site.network_name or site.address or site.city,
        "network": site.network_name,
        "address": site.address,
        "city": site.city,
        "near": site.near,
        "latitude": site.lat,
        "longitude": site.lon,
        "distance_km": _round(found.km),
        "detour_km": _round(found.detour),
        "power_kw": found.kw,
        "current": found.current,
        "sockets": [
            {
                "type": socket.type,
                "current": socket.current,
                "power_kw": socket.kw,
                "count": socket.count,
            }
            for socket in site.sockets
        ],
        "price": price_dict(found.price),
        "battery_on_arrival": _round(found.battery, 0),
        "battery_at_destination": _round(found.battery_at_destination, 0),
        "reach": found.reach.value,
        "access": site.access,
        "free_points": None,  # no live source yet
        "updated": site.updated,
        "sources": [f"{origin.source}:{origin.id}" for origin in site.origins],
        "taken_from": site.taken_from,
    }


def trip_dict(trip: Trip) -> dict[str, Any]:
    """Describe the trip."""
    return {
        "distance_km": _round(trip.km),
        "road": trip.exact,
        "battery_on_arrival": _round(trip.battery, 0),
        "reach": trip.reach.value,
        "minimum_stops": trip.stops,
        "empty_after_km": _round(trip.empty_after),
        "minutes": _round(trip.minutes, 0),
    }
