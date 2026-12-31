"""Base of the entities of a car."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .coordinator import FinderCoordinator


class FinderEntity(CoordinatorEntity[FinderCoordinator]):
    """An entity computed from the car and the charging sites."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: FinderCoordinator, key: str) -> None:
        """Set the ids of the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}-{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details, and when the car was last heard if it is silent."""
        details = self.details
        if since := self.coordinator.data.car.since:
            return {**(details or {}), "car_last_seen": since}
        return details

    @property
    def details(self) -> dict[str, Any] | None:
        """Return the attributes of the entity."""
        return None
