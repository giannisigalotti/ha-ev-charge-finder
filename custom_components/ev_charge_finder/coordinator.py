"""Recompute the results of a car when it moves or its battery changes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import partial
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CAR_ENTITIES,
    CONF_EXCLUDED_NETWORKS,
    CONF_MIN_POWER,
    CONF_RADIUS,
    CONF_RESERVE,
    CONF_ROUTE,
    CONF_ROUTE_URL,
    CONF_SOCKETS,
    CONF_TARGET,
    DEFAULT_OPTIONS,
    DOMAIN,
    ROUTE_ROAD,
)
from .consumption import Consumption
from .models import Car, Filters, Found, distance_km
from .nearby import nearby
from .routing import RouteKeeper
from .store import DataStore
from .tariffs import Networks
from .trip import Route, Trip, along_route, minutes_left, trip_status
from .vehicle import battery_read_at, read_car

_LOGGER = logging.getLogger(__name__)

COOLDOWN = 10  # seconds between two calculations
MOVED_KM = 0.1  # smaller moves are ignored

type FinderConfigEntry = ConfigEntry[FinderCoordinator]


@dataclass(frozen=True, slots=True)
class RouteResult:
    """A route as seen from the car."""

    route: Route
    done: float  # km of it already behind
    trip: Trip


@dataclass(slots=True)
class FinderData:
    """The results for the car now."""

    car: Car  # as it says
    estimate: Car  # battery now and range, from how it is being driven
    consumption: float  # times the declared one
    nearby: list[Found]
    route: RouteResult | None = None

    @property
    def trip(self) -> Trip | None:
        """How the trip of the car looks, if it has a destination."""
        return self.route.trip if self.route else None


def signal_changed(entry_id: str) -> str:
    """Return the signal sent when the results of a car change."""
    return f"{DOMAIN}_changed_{entry_id}"


def filters_from(options: Mapping[str, Any], networks: Networks) -> Filters:
    """Return the filters set in the options; networks are written by name."""
    options = {**DEFAULT_OPTIONS, **options}
    return Filters(
        radius=options[CONF_RADIUS],
        min_power=options[CONF_MIN_POWER],
        sockets=frozenset(options[CONF_SOCKETS]),
        excluded_networks=networks.keys(options[CONF_EXCLUDED_NETWORKS]),
        reserve=options[CONF_RESERVE],
        target=options[CONF_TARGET],
    )


class FinderCoordinator(DataUpdateCoordinator[FinderData]):
    """The results of one car."""

    config_entry: FinderConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: FinderConfigEntry, store: DataStore
    ) -> None:
        """Prepare the coordinator of a car."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            always_update=False,
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=COOLDOWN, immediate=True
            ),
        )
        self.store = store
        assert store.networks is not None
        self.filters = filters_from(entry.options, store.networks)
        self._sites_used: object = None
        self._consumption = Consumption(store.cars.async_consumption(entry.entry_id))
        options = {**DEFAULT_OPTIONS, **entry.options}
        url = options[CONF_ROUTE_URL] if options[CONF_ROUTE] == ROUTE_ROAD else None
        self._route = RouteKeeper(store.routes, url)
        # To a destination picked on the map, that the car knows nothing about.
        self._picked_route = RouteKeeper(store.routes, url)

    @callback
    def async_start(self) -> None:
        """Follow the entities of the car and the data files."""
        entry = self.config_entry
        entities = [entry.data[k] for k in CAR_ENTITIES if entry.data.get(k)]
        entry.async_on_unload(
            async_track_state_change_event(self.hass, entities, self._async_changed)
        )
        entry.async_on_unload(self.store.async_add_listener(self._async_changed))
        entry.async_on_unload(self.async_add_listener(self._async_tell_cards))
        self._async_tell_cards()  # the options may be new

    @callback
    def _async_tell_cards(self) -> None:
        async_dispatcher_send(self.hass, signal_changed(self.config_entry.entry_id))

    @callback
    def _async_changed(self, _event: Event[Any] | None = None) -> None:
        self.config_entry.async_create_task(
            self.hass, self.async_request_refresh(), eager_start=True
        )

    async def _async_update_data(self) -> FinderData:
        entry = self.config_entry
        car = self.store.cars.async_complete(
            entry.entry_id, entry.data, read_car(self.hass, entry.data)
        )
        if (
            self.data is not None
            and self._sites_used is self.store.sites
            and _same(self.data.car, car)
        ):
            return self.data
        read_at = battery_read_at(self.hass, entry.data)
        found_route = await self._async_road(self._route, car, car.destination)
        estimate = self._async_estimate(car, read_at, found_route)
        route = self._result(found_route, estimate)
        self._sites_used = self.store.sites
        assert self.store.networks is not None
        found = await self.hass.async_add_executor_job(
            nearby, self.store.sites, estimate, self.store.networks, self.filters
        )
        factor = round(self._consumption.factor, 2)
        return FinderData(car, estimate, factor, found, route)

    @callback
    def _async_estimate(
        self, car: Car, read_at: object, road: tuple[Route, float] | None
    ) -> Car:
        """Work out the battery now and the real range."""
        before = self.data.route if self.data else None
        km = None
        # On the same road the km are exact, even between two far positions.
        if before and road and road[0] is before.route and road[0].exact:
            km = road[1] - before.done
        estimate = self._consumption.update(
            car, read_at, km if km is not None and km >= 0 else None
        )
        if (latest := self._consumption.latest) is not None:
            cars, entry_id = self.store.cars, self.config_entry.entry_id
            if abs(latest - cars.async_consumption(entry_id)) >= 0.01:
                cars.async_keep_consumption(entry_id, latest)
        return estimate

    async def _async_road(
        self, keeper: RouteKeeper, car: Car, to: tuple[float, float] | None
    ) -> tuple[Route, float] | None:
        """Return the road and how much of it is behind."""
        if car.lat is None or car.lon is None or to is None:
            return None
        return await keeper.async_get((car.lat, car.lon), to)

    def _result(
        self, road: tuple[Route, float] | None, estimate: Car
    ) -> RouteResult | None:
        if road is None:
            return None
        route, done = road
        km = max(0.0, route.total - done)
        minutes = minutes_left(route, done)
        trip = trip_status(estimate, km, route.exact, self.filters, minutes)
        return RouteResult(route, done, trip)

    async def async_route(
        self, destination: tuple[float, float] | None = None
    ) -> RouteResult | None:
        """Return the route of the car, or the one to a chosen destination."""
        if destination is None:
            return self.data.route
        road = await self._async_road(self._picked_route, self.data.car, destination)
        return self._result(road, self.data.estimate)

    async def async_find(
        self, filters: Filters, position: tuple[float, float] | None = None
    ) -> list[Found]:
        """Search around the car, or around another place."""
        # From another place the battery on arrival cannot be told.
        car = self.data.estimate if position is None else Car(*position)
        return await self.hass.async_add_executor_job(
            nearby, self.store.sites, car, self.store.networks, filters
        )

    async def async_find_along(
        self, filters: Filters, result: RouteResult
    ) -> list[Found]:
        """Search along a route."""
        search = partial(along_route, done=result.done)
        return await self.hass.async_add_executor_job(
            search,
            self.store.sites,
            self.data.estimate,
            result.route,
            self.store.networks,
            filters,
        )


def _same(old: Car, new: Car) -> bool:
    """Tell whether nothing worth a new calculation has changed."""
    if replace(old, lat=None, lon=None) != replace(new, lat=None, lon=None):
        return False
    if old.lat is None or old.lon is None or new.lat is None or new.lon is None:
        return old.lat == new.lat and old.lon == new.lon
    return distance_km(old.lat, old.lon, new.lat, new.lon) < MOVED_KM
