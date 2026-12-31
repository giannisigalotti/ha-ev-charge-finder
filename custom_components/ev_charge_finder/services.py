"""The find_stations action."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import ATTRIBUTION, DOMAIN, SERVICE_FIND_STATIONS
from .coordinator import FinderConfigEntry
from .output import found_dict, trip_dict
from .search import ATTR_ALONG, ATTR_ENTRY, ATTR_LIMIT, SEARCH_FIELDS, async_search

SCHEMA = vol.Schema(
    {
        **SEARCH_FIELDS,
        vol.Inclusive(ATTR_LATITUDE, "place"): cv.latitude,
        vol.Inclusive(ATTR_LONGITUDE, "place"): cv.longitude,
    }
)


async def _async_find_stations(call: ServiceCall) -> ServiceResponse:
    entry: FinderConfigEntry | None = call.hass.config_entries.async_get_entry(
        call.data[ATTR_ENTRY]
    )
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_car"
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="car_not_loaded"
        )
    coordinator = entry.runtime_data
    position = None
    if ATTR_LATITUDE in call.data:
        position = (call.data[ATTR_LATITUDE], call.data[ATTR_LONGITUDE])
    if call.data[ATTR_ALONG] and (position or coordinator.data.route is None):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_route"
        )
    if position is None and coordinator.data.car.lat is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_position"
        )
    result = await async_search(coordinator, call.data, position=position)
    response: ServiceResponse = {
        "total": len(result.found),
        "stations": [found_dict(f) for f in result.found[: call.data[ATTR_LIMIT]]],
        "attribution": ATTRIBUTION,
    }
    if result.route:
        response["trip"] = trip_dict(result.route.trip)
    return response


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the action."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_FIND_STATIONS,
        _async_find_stations,
        schema=SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
