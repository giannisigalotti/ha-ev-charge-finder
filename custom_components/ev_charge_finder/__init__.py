"""EV Charge Finder: charging stations around the car and along the trip."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.event import async_track_entity_registry_updated_event
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import services, websocket
from .const import CAR_ENTITIES, DOMAIN, FRONTEND_FILE, FRONTEND_URL
from .coordinator import FinderConfigEntry, FinderCoordinator
from .store import NoDataError, async_get_store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.BINARY_SENSOR, Platform.SENSOR)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the action, the commands of the cards and the cards."""
    services.async_register(hass)
    websocket.async_register(hass)
    integration = await async_get_integration(hass, DOMAIN)
    path = Path(__file__).parent / "frontend" / FRONTEND_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(path), cache_headers=False)]
    )
    # The fingerprint makes browsers load the new cards after every update.
    content = await hass.async_add_executor_job(path.read_bytes)
    digest = hashlib.sha256(content).hexdigest()[:8]
    add_extra_js_url(hass, f"{FRONTEND_URL}?v={integration.version}-{digest}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FinderConfigEntry) -> bool:
    """Set up a car."""
    store = async_get_store(hass)
    try:
        await store.async_update()
    except NoDataError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="no_data"
        ) from err
    await store.addresses.async_load()
    await store.cars.async_load()
    coordinator = FinderCoordinator(hass, entry, store)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.async_start()
    _follow_renames(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _follow_renames(hass: HomeAssistant, entry: FinderConfigEntry) -> None:
    """Keep reading the car when one of its entities is renamed."""

    @callback
    def renamed(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        data = event.data
        if data["action"] != "update" or "old_entity_id" not in data:
            return
        old, new = data["old_entity_id"], data["entity_id"]
        hass.config_entries.async_update_entry(
            entry,
            data={k: new if v == old else v for k, v in entry.data.items()},
        )
        hass.config_entries.async_schedule_reload(entry.entry_id)

    entities = [entry.data[k] for k in CAR_ENTITIES if entry.data.get(k)]
    entry.async_on_unload(
        async_track_entity_registry_updated_event(hass, entities, renamed)
    )


async def async_unload_entry(hass: HomeAssistant, entry: FinderConfigEntry) -> bool:
    """Unload a car."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: FinderConfigEntry) -> None:
    """Forget where a removed car was."""
    store = async_get_store(hass)
    await store.cars.async_load()
    store.cars.async_forget(entry.entry_id)
