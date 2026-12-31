"""Sensors of a car."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import MATCH_ALL, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FinderConfigEntry, FinderCoordinator
from .entity import FinderEntity
from .models import Reach
from .output import found_dict

PARALLEL_UPDATES = 0
MAX_STATE = 255
# Home Assistant always takes a translated unit from the English file, so the
# unit is chosen here from the language of the installation.
STATION_UNITS = {"en": "stations", "it": "colonnine"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FinderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of a car."""
    async_add_entities(
        sensor(entry.runtime_data)
        for sensor in (NearestStation, ReachableStations, BatteryOnArrival)
    )


class NearestStation(FinderEntity, SensorEntity):
    """The nearest site that suits the car."""

    # The details change all the time while driving: only the name is recorded.
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator: FinderCoordinator) -> None:
        """Set the key."""
        super().__init__(coordinator, "nearest_station")

    @property
    def native_value(self) -> str | None:
        """Return its name."""
        if not self.coordinator.data.nearby:
            return None
        found = found_dict(self.coordinator.data.nearby[0])
        return (found["name"] or found["id"])[:MAX_STATE]

    @property
    def details(self) -> dict[str, Any] | None:
        """Return the rest of what is known."""
        if not self.coordinator.data.nearby:
            return None
        return found_dict(self.coordinator.data.nearby[0])


class ReachableStations(FinderEntity, SensorEntity):
    """How many suitable sites in the radius can be reached above the reserve."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: FinderCoordinator) -> None:
        """Set the key."""
        super().__init__(coordinator, "reachable_stations")
        language = coordinator.hass.config.language.partition("-")[0]
        self._attr_native_unit_of_measurement = STATION_UNITS.get(
            language, STATION_UNITS["en"]
        )

    @property
    def native_value(self) -> int | None:
        """Return the number, unknown when position or range are."""
        data = self.coordinator.data
        if data.car.lat is None or data.car.full_range is None:
            return None
        return sum(found.reach is Reach.OK for found in data.nearby)


class BatteryOnArrival(FinderEntity, SensorEntity):
    """Battery left at the destination, estimated."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: FinderCoordinator) -> None:
        """Set the key."""
        super().__init__(coordinator, "battery_on_arrival")

    @property
    def native_value(self) -> float | None:
        """Return the percentage; zero when the car does not get there."""
        trip = self.coordinator.data.trip
        if trip is None or trip.battery is None:
            return None
        return round(max(0.0, trip.battery), 1)
