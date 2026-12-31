"""Binary sensor of a car: is the battery enough for the trip."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FinderConfigEntry, FinderCoordinator
from .entity import FinderEntity
from .models import Reach
from .output import trip_dict

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FinderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensor of a car."""
    async_add_entities([EnoughBattery(entry.runtime_data)])


class EnoughBattery(FinderEntity, BinarySensorEntity):
    """On when the destination can be reached keeping the reserve."""

    def __init__(self, coordinator: FinderCoordinator) -> None:
        """Set the key."""
        super().__init__(coordinator, "enough_battery")

    @property
    def is_on(self) -> bool | None:
        """Return the answer, unknown without a destination or a range."""
        trip = self.coordinator.data.trip
        if trip is None or trip.reach is Reach.UNKNOWN:
            return None
        return trip.reach is Reach.OK

    @property
    def details(self) -> dict[str, Any] | None:
        """Return the figures of the trip."""
        trip = self.coordinator.data.trip
        return trip_dict(trip) if trip else None
