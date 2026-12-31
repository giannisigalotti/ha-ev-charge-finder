"""Whether a station can be sent to the navigation of the car.

This integration never talks to the car: Tesla Dashboard, when it is installed, has
an action that does it. Without it, or for another make, the cards only offer to open
the station in the maps of the phone.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import CAR_ENTITIES

SEND_DOMAIN = "tesla_dashboard"
SEND_SERVICE = "navigate"
SEND_SOURCES = {"tesla_fleet", "teslemetry", "tessie", "tesla_custom"}


@callback
def async_send_device(hass: HomeAssistant, data: Mapping[str, Any]) -> str | None:
    """Return the device to send a destination to, or None when it cannot be done."""
    if not hass.services.has_service(SEND_DOMAIN, SEND_SERVICE):
        return None
    registry = er.async_get(hass)
    for key in CAR_ENTITIES:
        entity = registry.async_get(data[key]) if data.get(key) else None
        if entity and entity.platform in SEND_SOURCES and entity.device_id:
            return entity.device_id
    return None
