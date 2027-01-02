"""Estimate the battery now and the real range, from how the car is being driven.

Two things make the plain sum wrong. The battery is often read every few minutes
while the position is live: the kilometres driven since then are taken off. And the
range a car declares is seldom the real one: the battery used in the last kilometres
tells how far from it the car is. Pure module.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from .models import Car, distance_km

STEP_KM = 2  # a longer jump, off a known road, says little about the km driven
WINDOW = 25  # % of battery, as declared, the consumption is measured on
TRUST = 10  # % of battery after which what is measured counts as much as before
ENOUGH = 5  # % of battery measured before the consumption is worth remembering
CHARGED = 2  # % gained that can only come from a charge, not from a descent
PARKED_KM = 0.1  # battery lost within this was not used to drive
LOWEST, HIGHEST = 0.6, 2.0  # times the declared consumption


@dataclass(frozen=True, slots=True)
class _Reading:
    """The battery at some point of the drive."""

    used: float  # % used so far to drive
    declared: float  # % that would have been used at the declared range


class Consumption:
    """What the car really uses, compared with the range it declares."""

    def __init__(self, usual: float = 1) -> None:
        """Start from the consumption of the last drives."""
        self.usual = _bounded(usual)
        self.latest: float | None = None  # worth starting from, the next time
        self._readings: deque[_Reading] = deque()
        self._used = self._declared = 0.0
        self._battery: float | None = None  # at the last reading
        self._at: object = None  # when the battery was read
        self._since = 0.0  # km driven after that
        self._place: tuple[float, float] | None = None

    @property
    def factor(self) -> float:
        """Times the declared consumption; what was measured weighs more and more."""
        if not self._readings:
            return self.usual
        first, last = self._readings[0], self._readings[-1]
        declared = last.declared - first.declared
        used = last.used - first.used
        return _bounded((used + TRUST * self.usual) / (declared + TRUST))

    @property
    def measured(self) -> float:
        """Return the percent of battery, as declared, the measure is made on."""
        if not self._readings:
            return 0
        return self._readings[-1].declared - self._readings[0].declared

    def update(self, car: Car, read_at: object, road_km: float | None = None) -> Car:
        """Take what the car says now and return it as it is estimated to be.

        `read_at` changes every time the battery is read, even if it is the same.
        `road_km` is how far the car went on a known road since the last call.
        """
        full = car.full_range
        if car.lat is None or car.lon is None or full is None or car.battery is None:
            self._forget()
            return car
        here = (car.lat, car.lon)
        km = 0.0
        if self._place is not None:
            km = distance_km(*self._place, *here) if road_km is None else road_km
            if road_km is None and km > STEP_KM:
                # The road was longer than this, nobody knows by how much.
                self._readings.clear()
        self._place = here
        self._since += km
        self._declared += km / full * 100
        if read_at != self._at:
            self._read(car.battery)
            self._at = read_at
            self._since = 0.0
        factor = self.factor
        left = max(0.1, car.battery - self._since / full * 100 * factor)
        return replace(car, battery=left, range_km=left / 100 * full / factor)

    def _read(self, battery: float) -> None:
        readings = self._readings
        before, self._battery = self._battery, battery
        if before is not None and battery >= before + CHARGED:
            self.usual = self.latest or self.usual
            readings.clear()
        elif before is not None and self._since >= PARKED_KM:
            self._used += before - battery
        readings.append(_Reading(self._used, self._declared))
        while len(readings) > 2 and self._declared - readings[1].declared >= WINDOW:
            readings.popleft()
        if self.measured >= ENOUGH:
            self.latest = self.factor

    def _forget(self) -> None:
        self._readings.clear()
        self._at = self._place = self._battery = None
        self._since = 0.0


def _bounded(factor: float) -> float:
    return min(HIGHEST, max(LOWEST, factor))
