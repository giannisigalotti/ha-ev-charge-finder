"""Remember where a car was and its battery, for when it says nothing.

A sleeping car is often unknown after Home Assistant restarts. What is remembered
is always shown with its date, and is no longer used when it is too old.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import CONF_BATTERY, CONF_LOCATION, DOMAIN
from .models import Car

MAX_AGE = timedelta(days=7)
SAVE_DELAY = 15
CONSUMPTION = "consumption"


@dataclass(frozen=True, slots=True)
class _Seen:
    """Values read together, from which entity and when."""

    entity: str
    at: str
    values: tuple[float | None, float | None]


class CarMemory:
    """The last values known of every car, kept in Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare an empty memory."""
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.cars", private=True
        )
        self._cars: dict[str, dict[str, _Seen]] | None = None

    async def async_load(self) -> None:
        """Read what was remembered, once."""
        if self._cars is not None:
            return
        saved = await self._store.async_load() or {}
        if self._cars is None:
            self._cars = {
                car: {
                    kind: _Seen(x["entity"], x["at"], tuple(x["values"]))
                    for kind, x in kinds.items()
                }
                for car, kinds in saved.items()
            }

    @callback
    def async_forget(self, car_id: str) -> None:
        """Drop a car that was removed."""
        if self._cars and self._cars.pop(car_id, None):
            self._save()

    @callback
    def async_complete(self, car_id: str, data: Mapping[str, Any], car: Car) -> Car:
        """Remember what the car says, and fill in what it does not say."""
        assert self._cars is not None
        seen = self._cars.setdefault(car_id, {})
        now = dt_util.utcnow()
        since: list[str] = []

        def look(
            kind: str, known: bool, values: tuple[float | None, float | None]
        ) -> tuple[float | None, float | None]:
            entity = data[kind]
            if known:
                seen[kind] = _Seen(entity, now.isoformat(), values)
                self._save()
                return values
            last = seen.get(kind)
            if last is None or last.entity != entity or _too_old(last.at, now):
                return values
            since.append(last.at)
            return last.values

        lat, lon = look(CONF_LOCATION, car.lat is not None, (car.lat, car.lon))
        # The range belongs to the battery level it was read with.
        battery, range_km = look(
            CONF_BATTERY, car.battery is not None, (car.battery, car.range_km)
        )
        return replace(
            car,
            lat=lat,
            lon=lon,
            battery=battery,
            range_km=range_km,
            since=min(since, default=None),
        )

    @callback
    def async_consumption(self, car_id: str) -> float:
        """Return the consumption of the last drives, 1 being the declared one."""
        seen = (self._cars or {}).get(car_id, {}).get(CONSUMPTION)
        return seen.values[0] if seen and seen.values[0] else 1

    @callback
    def async_keep_consumption(self, car_id: str, factor: float) -> None:
        """Remember the consumption of the last drives."""
        assert self._cars is not None
        now = dt_util.utcnow().isoformat()
        seen = _Seen("", now, (round(factor, 3), None))
        self._cars.setdefault(car_id, {})[CONSUMPTION] = seen
        self._save()

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(
            lambda: {
                car: {kind: asdict(seen) for kind, seen in kinds.items()}
                for car, kinds in (self._cars or {}).items()
            },
            SAVE_DELAY,
        )


def _too_old(at: str, now: datetime) -> bool:
    when = dt_util.parse_datetime(at)
    return when is None or now - when > MAX_AGE
