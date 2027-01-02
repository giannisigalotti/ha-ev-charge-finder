"""Route geometry, sites along it and battery on the way. Pure module."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
import heapq
from itertools import pairwise
import math

from .models import Car, Filters, Found, Reach, Site, distance_km
from .nearby import KM_PER_DEGREE, ROAD_FACTOR, arrival, sort_key, suitable
from .tariffs import Networks

CELL = 0.1  # degrees
STEP_KM = 0.2  # points of the route closer than this are skipped
STRAIGHT_STEP_KM = 5
DETAIL_KM = 20  # of road drawn with every bend, from a bit behind the car
DETAIL_STEP_KM = 5
DETAIL_POINTS = 800
SAME_LINE = 1e-9  # square degrees: points that add nothing to the drawing

type Point = tuple[float, float]


@dataclass(slots=True)
class Route:
    """A road as a line; lengths are scaled to the declared one."""

    points: list[Point]
    lengths: list[float]  # km from the start, for each point
    total: float
    exact: bool  # False for a straight line
    full: list[Point]  # every point received, to draw the road
    at: list[int]  # where each of the points is in the full list
    minutes: float | None = None  # to drive it all, without traffic
    _cells: dict[tuple[int, int], set[int]] | None = field(default=None, repr=False)

    @property
    def cells(self) -> dict[tuple[int, int], set[int]]:
        """Segments by map cell, so a site is compared only with the near ones."""
        if self._cells is None:
            cells: dict[tuple[int, int], set[int]] = defaultdict(set)
            for i in range(1, len(self.points)):
                a, b = self.points[i - 1], self.points[i]
                span = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
                steps = math.ceil(span / CELL) or 1
                for k in range(steps + 1):
                    part = k / steps
                    cells[
                        _cell(a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part)
                    ].add(i)
            self._cells = dict(cells)
        return self._cells


@dataclass(frozen=True, slots=True)
class Trip:
    """Can the car get to the destination, and if not how many stops it needs."""

    km: float
    exact: bool
    battery: float | None
    reach: Reach
    stops: int | None  # at least, charging to the target each time
    empty_after: float | None
    minutes: float | None = None


def _cell(lat: float, lon: float) -> tuple[int, int]:
    return math.floor(lat / CELL), math.floor(lon / CELL)


def make_route(
    points: Sequence[Point], total: float, exact: bool, minutes: float | None = None
) -> Route:
    """Build a route from its points and its length on the road."""
    thin, at = [points[0]], [0]
    for i, point in enumerate(points[1:], 1):
        gap = distance_km(*thin[-1], *point)
        if gap >= STEP_KM or (i == len(points) - 1 and gap > 0):
            thin.append(point)
            at.append(i)
    lengths = [0.0]
    for a, b in pairwise(thin):
        lengths.append(lengths[-1] + distance_km(*a, *b))
    scale = total / lengths[-1] if lengths[-1] else 1
    lengths = [x * scale for x in lengths]
    return Route(thin, lengths, total, exact, list(points), at, minutes)


def straight_route(start: Point, end: Point) -> Route:
    """Build the fallback route: a straight line, longer by a rough factor."""
    km = distance_km(*start, *end)
    n = max(1, math.ceil(km / STRAIGHT_STEP_KM))
    points = [
        (
            start[0] + (end[0] - start[0]) * i / n,
            start[1] + (end[1] - start[1]) * i / n,
        )
        for i in range(n + 1)
    ]
    return make_route(points, km * ROAD_FACTOR, False)


def drawing(route: Route, done: float) -> list[Point]:
    """Return the line to draw: every bend around the car, less detail elsewhere.

    The detailed part changes only now and then, not every time the car moves.
    """
    if not route.exact:
        return simplify(route.points)
    first = (done // DETAIL_STEP_KM - 1) * DETAIL_STEP_KM
    low = max(0, bisect_right(route.lengths, first) - 1)
    high = bisect_left(route.lengths, first + DETAIL_KM, low)
    high = min(high, len(route.points) - 1)
    return [
        *simplify(route.points[:low]),
        *simplify(route.full[route.at[low] : route.at[high] + 1], DETAIL_POINTS),
        *simplify(route.points[high + 1 :]),
    ]


def simplify(points: Sequence[Point], most: int = 250) -> list[Point]:
    """Return at most some points that still draw the same line (Visvalingam).

    The point that changes the drawing the least goes first.
    """
    if len(points) <= 2:
        return list(points)
    squeeze = math.cos(math.radians(points[0][0]))

    def area(i: int, j: int, k: int) -> float:
        (ay, ax), (by, bx), (cy, cx) = points[i], points[j], points[k]
        return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) * squeeze

    last = len(points) - 1
    before = [i - 1 for i in range(last + 1)]
    after = [i + 1 for i in range(last + 1)]
    sizes = [0.0, *(area(i - 1, i, i + 1) for i in range(1, last)), 0.0]
    heap = [(sizes[i], i) for i in range(1, last)]
    heapq.heapify(heap)
    gone: set[int] = set()
    while heap:
        size, i = heapq.heappop(heap)
        if i in gone or size != sizes[i]:
            continue
        if len(points) - len(gone) <= most and size > SAME_LINE:
            break
        gone.add(i)
        a, b = before[i], after[i]
        after[a], before[b] = b, a
        for near in (a, b):
            if 0 < near < last:
                # Never less than the one just dropped, to keep the order.
                sizes[near] = max(size, area(before[near], near, after[near]))
                heapq.heappush(heap, (sizes[near], near))
    return [point for i, point in enumerate(points) if i not in gone]


def locate(
    route: Route, lat: float, lon: float, limit: float
) -> tuple[float, float] | None:
    """Return distance from the route and km from its start, or None if too far."""
    kx = KM_PER_DEGREE * math.cos(math.radians(lat))
    ky = KM_PER_DEGREE
    ny, nx = math.ceil(limit / ky / CELL), math.ceil(limit / kx / CELL)
    y, x = _cell(lat, lon)
    segments: set[int] = set()
    for dy in range(-ny, ny + 1):
        for dx in range(-nx, nx + 1):
            segments |= route.cells.get((y + dy, x + dx), set())
    best: tuple[float, float] | None = None
    for i in segments:
        a, b = route.points[i - 1], route.points[i]
        ax, ay = (a[1] - lon) * kx, (a[0] - lat) * ky
        vx, vy = (b[1] - a[1]) * kx, (b[0] - a[0]) * ky
        length = vx * vx + vy * vy
        t = min(1, max(0, -(ax * vx + ay * vy) / length)) if length else 0
        off = math.hypot(ax + t * vx, ay + t * vy)
        if off <= limit and (best is None or off < best[0]):
            before = route.lengths[i - 1]
            best = (off, before + t * (route.lengths[i] - before))
    return best


def minutes_left(route: Route, done: float) -> float | None:
    """Return the minutes to the end, when the service told how long it takes."""
    if route.minutes is None or not route.total:
        return None
    return max(0.0, route.minutes * (1 - done / route.total))


def trip_status(
    car: Car, km: float, exact: bool, filters: Filters, minutes: float | None = None
) -> Trip:
    """Tell whether the car gets there keeping the reserve."""
    battery, reach = arrival(car, km, filters.reserve)
    full = car.full_range
    if full is None or car.battery is None:
        return Trip(km, exact, battery, reach, None, None, minutes)
    stops: int | None = 0
    if reach is not Reach.OK:
        first = max(0.0, (car.battery - filters.reserve) / 100 * full)
        leg = (filters.target - filters.reserve) / 100 * full
        stops = math.ceil((km - first) / leg) if leg > 0 else None
    empty = car.battery / 100 * full if reach is Reach.NO else None
    return Trip(km, exact, battery, reach, stops, empty, minutes)


_ORDER = {Reach.OK: 0, Reach.UNKNOWN: 0, Reach.LIMIT: 1, Reach.NO: 2}


def _farthest(found: Found) -> tuple[int, float]:
    """Farthest first, but those under the reserve come after the safe ones."""
    away = found.km if found.reach is Reach.NO else -found.km
    return _ORDER[found.reach], away


def along_route(
    sites: Iterable[Site],
    car: Car,
    route: Route,
    networks: Networks,
    filters: Filters,
    *,
    done: float = 0,
) -> list[Found]:
    """Return the suitable sites near the route; `done` km are already behind."""
    full = car.full_range
    found = []
    for site in sites:
        socket = suitable(site, filters)
        if socket is None:
            continue
        place = locate(route, site.lat, site.lon, filters.radius)
        if place is None or place[1] < done:
            continue
        km, detour = place[1] - done, place[0] * ROAD_FACTOR
        battery, reach = arrival(car, km + detour, filters.reserve)
        if filters.reachable and reach is Reach.NO:
            continue
        end = None
        if full is not None and battery is not None:
            leaving = max(filters.target, battery)
            end = leaving - (route.total - place[1] + detour) / full * 100
        found.append(
            Found(
                site=site,
                km=km,
                detour=detour,
                battery=battery,
                reach=reach,
                kw=socket.kw,
                current=socket.current,
                price=networks.price(site, socket.current, socket.kw),
                battery_at_destination=end,
            )
        )
    return sorted(
        found, key=_farthest if filters.sort == "farthest" else sort_key(filters.sort)
    )
