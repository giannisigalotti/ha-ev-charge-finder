"""Search with the choices of an action call or of a card."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import CONF_MIN_POWER, CONF_RADIUS, CONF_SOCKETS, SOCKETS
from .coordinator import FinderCoordinator, RouteResult
from .models import Filters, Found

ATTR_ENTRY = "config_entry_id"
ATTR_ALONG = "along_route"
ATTR_NETWORKS = "networks"
ATTR_REACHABLE = "reachable_only"
ATTR_CUSTOMERS = "include_customers_only"
ATTR_SORT = "sort"
ATTR_LIMIT = "limit"
ROUTE_RADIUS = 3  # km from the road, unless asked otherwise

SEARCH_FIELDS: dict[vol.Marker, Any] = {
    vol.Required(ATTR_ENTRY): cv.string,
    vol.Optional(ATTR_ALONG, default=False): cv.boolean,
    vol.Optional(CONF_RADIUS): vol.All(vol.Coerce(float), vol.Range(0.1, 300)),
    vol.Optional(CONF_MIN_POWER): vol.All(vol.Coerce(float), vol.Range(0, 1000)),
    vol.Optional(CONF_SOCKETS): vol.All(cv.ensure_list, [vol.In(SOCKETS)]),
    vol.Optional(ATTR_NETWORKS): vol.All(cv.ensure_list, [cv.string]),
    vol.Optional(ATTR_REACHABLE, default=False): cv.boolean,
    vol.Optional(ATTR_CUSTOMERS, default=False): cv.boolean,
    vol.Optional(ATTR_SORT, default="distance"): vol.In(
        ("distance", "power", "price", "farthest")
    ),
    vol.Optional(ATTR_LIMIT, default=10): vol.All(vol.Coerce(int), vol.Range(1, 200)),
}


@dataclass(frozen=True, slots=True)
class SearchResult:
    """What was found, and the filters that were used."""

    found: list[Found]
    filters: Filters
    route: RouteResult | None = None


def _filters(coordinator: FinderCoordinator, values: Mapping[str, Any]) -> Filters:
    """Return the filters of the car, changed by what was asked."""
    filters = coordinator.filters
    if values[ATTR_ALONG]:
        filters = replace(filters, radius=ROUTE_RADIUS)
    changes = {
        key: values[key] for key in (CONF_RADIUS, CONF_MIN_POWER) if key in values
    }
    if CONF_SOCKETS in values:
        changes[CONF_SOCKETS] = frozenset(values[CONF_SOCKETS])
    if wanted := values.get(ATTR_NETWORKS):
        assert coordinator.store.networks is not None
        changes[ATTR_NETWORKS] = coordinator.store.networks.keys(wanted)
        changes["excluded_networks"] = frozenset()
    return replace(
        filters,
        reachable=values[ATTR_REACHABLE],
        customers=values[ATTR_CUSTOMERS],
        sort=values[ATTR_SORT],
        **changes,
    )


async def async_search(
    coordinator: FinderCoordinator,
    values: Mapping[str, Any],
    *,
    position: tuple[float, float] | None = None,
    destination: tuple[float, float] | None = None,
) -> SearchResult:
    """Search around the car or another place, or along a route.

    The route is the one of the car, or goes to a destination chosen by the user.
    Without a route or a position nothing is found.
    """
    filters = _filters(coordinator, values)
    if not values[ATTR_ALONG]:
        found = await coordinator.async_find(filters, position)
        return SearchResult(found, filters)
    route = await coordinator.async_route(destination)
    if route is None:
        return SearchResult([], filters)
    found = await coordinator.async_find_along(filters, route)
    return SearchResult(found, filters, route)
