"""Data shared by the pure modules. No Home Assistant imports here."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import math

EARTH_DIAMETER_KM = 12742


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the straight distance between two points."""
    a, b = math.radians(lat1), math.radians(lat2)
    h = (
        math.sin((b - a) / 2) ** 2
        + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return EARTH_DIAMETER_KM * math.asin(math.sqrt(h))


@dataclass(frozen=True, slots=True)
class Socket:
    """One kind of socket of a site. None means unknown, never zero."""

    type: str | None
    current: str | None  # "ac" or "dc"
    kw: float | None
    count: int | None = None


@dataclass(frozen=True, slots=True)
class Origin:
    """Where a site comes from."""

    source: str
    id: str
    updated: str | None


@dataclass(slots=True)
class Site:
    """A place with one or more charging points of the same network."""

    lat: float
    lon: float
    origins: list[Origin]
    name: str | None = None
    address: str | None = None
    city: str | None = None
    postcode: str | None = None
    near: str | None = None  # street and town around it, when there is no address
    network: str | None = None  # normalised key
    network_name: str | None = None
    access: str | None = None  # "public", "customers" or unknown
    sockets: tuple[Socket, ...] = ()
    # Which source each piece of data was taken from.
    taken_from: dict[str, str] = field(default_factory=dict)

    @property
    def id(self) -> str:
        """Id of the site: the first record it is made of."""
        return f"{self.origins[0].source}:{self.origins[0].id}"

    @property
    def updated(self) -> str | None:
        """Most recent check known."""
        return max((o.updated for o in self.origins if o.updated), default=None)


@dataclass(frozen=True, slots=True)
class Car:
    """What is known of the car now."""

    lat: float | None = None
    lon: float | None = None
    battery: float | None = None
    range_km: float | None = None
    destination: tuple[float, float] | None = None
    since: str | None = None  # when it was last heard, if some values are old

    @property
    def full_range(self) -> float | None:
        """Range at 100%, from what the car says now."""
        if not self.range_km or not self.battery:
            return None
        if self.range_km < 0 or self.battery < 0:
            return None
        return self.range_km / self.battery * 100


class Reach(StrEnum):
    """How the car would get there."""

    OK = "ok"
    LIMIT = "limit"  # below the reserve
    NO = "no"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Price:
    """A price per kWh from a list: always an estimate for the single station."""

    value: float
    currency: str
    kind: str  # "operator" or "enel_app"
    dated: str | None
    read_on: str


@dataclass(frozen=True, slots=True)
class Filters:
    """What the user looks for."""

    radius: float = 20
    min_power: float = 0
    sockets: frozenset[str] = frozenset()
    networks: frozenset[str] = frozenset()
    excluded_networks: frozenset[str] = frozenset()
    reachable: bool = False
    customers: bool = False
    reserve: float = 10
    target: float = 80
    sort: str = "distance"


@dataclass(frozen=True, slots=True)
class Found:
    """A site as seen from the car. Along a route, km counts from the car too."""

    site: Site
    km: float
    detour: float
    battery: float | None
    reach: Reach
    kw: float | None
    current: str | None
    price: Price | None
    battery_at_destination: float | None = None
