"""Battery now and real range, worked out from the drive."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ev_charge_finder.consumption import Consumption
from custom_components.ev_charge_finder.models import Car
from custom_components.ev_charge_finder.vehicle import car_forecast

KM = 1 / 111.195  # degrees of latitude
FULL = 400


def car(km: float, battery: float) -> Car:
    """Return a car that declares 400 km, some km north of the start."""
    return Car(45 + km * KM, 9, battery, battery / 100 * FULL)


def drive(use: Consumption, km: int, factor: float, start: float = 90) -> Car:
    """Drive reading the battery every 10 km, the position at every one."""
    now = Car()
    for i in range(km + 1):
        read = i // 10 * 10
        now = use.update(car(i, start - read / FULL * 100 * factor), read)
    return now


def test_a_car_that_keeps_its_word() -> None:
    now = drive(Consumption(), 100, 1)
    assert now.battery == pytest.approx(65, abs=0.1)
    assert now.range_km == pytest.approx(260, abs=1)


def test_a_car_that_uses_more() -> None:
    use = Consumption()
    now = drive(use, 200, 1.5, 95)
    assert use.factor == pytest.approx(1.35, abs=0.05)
    assert now.range_km == pytest.approx(20 / 100 * FULL / use.factor, abs=2)
    # The next drive starts from there, and gets closer.
    assert use.latest == use.factor
    again = Consumption(use.latest)
    drive(again, 200, 1.5, 95)
    assert use.factor < again.factor < 1.5


def test_km_since_the_battery_was_read() -> None:
    use = Consumption()
    use.update(car(0, 50), "first")
    assert use.update(car(2, 50), "first").battery == pytest.approx(49.5)
    # On a known road the km are the ones of the road.
    assert use.update(car(20, 50), "first", 38).battery == pytest.approx(40)
    assert use.update(car(20, 41), "second").battery == 41


def test_what_says_nothing_of_the_consumption() -> None:
    use = Consumption()
    use.update(car(0, 80), 1)
    use.update(car(0, 60), 2)  # lost while parked
    assert use.factor == 1
    use.update(car(0, 90), 3)  # charged
    assert (use.factor, use.measured) == (1, 0)
    use.update(car(50, 50), 4)  # far away by an unknown road
    assert (use.factor, use.measured) == (1, 0)
    silent = Car(45, 9, None, None)
    assert use.update(silent, 5) is silent


def test_never_beyond_reason() -> None:
    use = Consumption()
    drive(use, 100, 0, 90)
    assert use.factor == 0.6
    use = Consumption(9)
    assert use.factor == 2


async def test_remembered(hass, entry, car) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    cars = entry.runtime_data.store.cars
    assert cars.async_consumption(entry.entry_id) == 1
    cars.async_keep_consumption(entry.entry_id, 1.4)
    assert await hass.config_entries.async_reload(entry.entry_id)
    data = entry.runtime_data.data
    assert data.consumption == 1.4
    assert data.car.range_km == 200
    assert data.estimate.range_km == pytest.approx(200 / 1.4)


async def test_what_a_tesla_expects(hass) -> None:
    tesla = MockConfigEntry(domain="tesla_fleet")
    tesla.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=tesla.entry_id, identifiers={("tesla_fleet", "VINTEST1")}
    )

    def add(domain: str, key: str) -> str:
        return (
            er.async_get(hass)
            .async_get_or_create(
                domain,
                "tesla_fleet",
                f"VINTEST1-{key}",
                device_id=device.id,
                config_entry=tesla,
            )
            .entity_id
        )

    data = {"destination": add("device_tracker", "route")}
    battery = add("sensor", "drive_state_active_route_energy_at_arrival")
    time = add("sensor", "drive_state_active_route_minutes_to_arrival")
    assert car_forecast(hass, data) is None
    at = dt_util.utcnow() + timedelta(hours=1)
    hass.states.async_set(battery, "21")
    hass.states.async_set(time, at.isoformat())
    assert car_forecast(hass, data) == {"battery": 21, "at": at.isoformat()}
    hass.states.async_set(time, (at - timedelta(hours=2)).isoformat())
    hass.states.async_set(battery, "unavailable")
    assert car_forecast(hass, data) is None
    assert car_forecast(hass, {"destination": "zone.home"}) is None
    assert car_forecast(hass, {}) is None
