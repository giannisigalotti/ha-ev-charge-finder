"""Diagnostics, without positions, names or addresses of services."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CAR_ENTITIES, CONF_ADDRESS_URL, CONF_ROUTE_URL, CONF_SEARCH_URL
from .coordinator import FinderConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FinderConfigEntry
) -> dict[str, Any]:
    """Return what helps to understand a problem."""
    coordinator = entry.runtime_data
    data, store = coordinator.data, coordinator.store
    return {
        "configured": sorted(k for k in CAR_ENTITIES if entry.data.get(k)),
        "options": async_redact_data(
            dict(entry.options), {CONF_ADDRESS_URL, CONF_ROUTE_URL, CONF_SEARCH_URL}
        ),
        "data": {
            "country": store.country,
            "built": store.built,
            "sites": len(store.sites),
        },
        "car": {
            "position": data.car.lat is not None,
            "battery": data.car.battery,
            "remembered": data.car.since is not None,
            "range_km": data.car.range_km,
            "consumption": data.consumption,
            "destination": data.car.destination is not None,
        },
        "nearby": len(data.nearby),
        "route": None if data.route is None else {"road": data.route.route.exact},
    }
