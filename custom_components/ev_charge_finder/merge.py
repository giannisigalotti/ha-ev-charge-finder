"""Merge the points of the sources into sites. Pure module.

Points of one source become a site when close and of the same network; sites of
different sources are then paired. Two known and different networks never merge.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from .models import Origin, Site, Socket, distance_km

SITE_RADIUS = 0.06  # km, within a source
MATCH_RADIUS = 0.1  # km, between sources
CELL = 0.01  # degrees, wider than the radii up to 80° of latitude

# Best source first, for each piece of data.
POSITION_ORDER = ("osm", "ocm")
SOCKET_ORDER = ("ocm", "osm")

DIGITS = 5  # length of the postcodes in the supported countries


class _Grid:
    """Sites by map cell, to look only at the near ones."""

    def __init__(self) -> None:
        self._cells: dict[tuple[int, int], list[Site]] = defaultdict(list)

    def add(self, site: Site) -> None:
        self._cells[self._cell(site)].append(site)

    def near(self, site: Site, radius: float) -> Iterator[tuple[float, Site]]:
        x, y = self._cell(site)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other in self._cells.get((x + dx, y + dy), ()):
                    km = distance_km(site.lat, site.lon, other.lat, other.lon)
                    if km <= radius:
                        yield km, other

    @staticmethod
    def _cell(site: Site) -> tuple[int, int]:
        return int(site.lat // CELL), int(site.lon // CELL)


def read_points(
    source: str,
    fields: Sequence[str],
    points: Iterable[Sequence[Any]],
    network_of: Callable[[str | None], tuple[str | None, str | None]],
) -> Iterator[Site]:
    """Turn the rows of a data file into one-point sites."""
    for values in points:
        row = dict(zip(fields, values, strict=False))
        key, name = network_of(row.get("network"))
        postcode = str(row.get("postcode") or "")
        yield Site(
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            origins=[Origin(source, str(row["id"]), row.get("updated"))],
            name=row.get("name"),
            address=row.get("address"),
            city=row.get("city"),
            postcode=postcode
            if len(postcode) == DIGITS and postcode.isdigit()
            else None,
            network=key,
            network_name=name,
            access=row.get("access"),
            sockets=tuple(Socket(*s) for s in row.get("sockets") or ()),
        )


def _compatible(a: Site, b: Site) -> bool:
    return not (a.network and b.network and a.network != b.network)


def group(points: Iterable[Site], radius: float = SITE_RADIUS) -> list[Site]:
    """Join the close points of one source."""
    sites: list[Site] = []
    grid = _Grid()
    for point in points:
        near = [n for n in grid.near(point, radius) if _compatible(point, n[1])]
        if not near:
            sites.append(point)
            grid.add(point)
            continue
        site = min(near, key=lambda n: n[0])[1]
        site.origins += point.origins
        _fill(site, point)
        site.sockets = _join_sockets(site.sockets, point.sockets)
    return sites


def _join_sockets(a: tuple[Socket, ...], b: tuple[Socket, ...]) -> tuple[Socket, ...]:
    """Add up the sockets of two points of the same source."""
    counts: dict[tuple[str | None, str | None, float | None], int | None] = {}
    for socket in (*a, *b):
        key = (socket.type, socket.current, socket.kw)
        if key in counts:
            before = counts[key]
            # An unknown number stays unknown.
            counts[key] = before + socket.count if before and socket.count else None
        else:
            counts[key] = socket.count
    return tuple(Socket(*key, count) for key, count in counts.items())


def _fill(site: Site, other: Site) -> None:
    """Complete the missing data of a site with those of another record."""
    for name in ("name", "address", "city", "postcode"):
        if getattr(site, name) is None:
            setattr(site, name, getattr(other, name))
    if site.network is None:
        site.network, site.network_name = other.network, other.network_name
    if site.access is None or other.access == "public":
        site.access = other.access or site.access


def merge(by_source: Mapping[str, Iterable[Site]]) -> list[Site]:
    """Merge the points of every source into the final list of sites."""
    merged: list[Site] = []
    for source in sorted(by_source, key=_rank(POSITION_ORDER)):
        sites = group(by_source[source])
        for site in sites:
            _note_source(site, source)
        merged = _pair(merged, sites) if merged else sites
    return merged


def _rank(order: tuple[str, ...]) -> Callable[[str], int]:
    return lambda source: order.index(source) if source in order else len(order)


def _note_source(site: Site, source: str) -> None:
    site.taken_from = {"position": source}
    if site.network:
        site.taken_from["network"] = source
    if site.sockets:
        site.taken_from["sockets"] = source


def _pair(first: list[Site], second: list[Site]) -> list[Site]:
    """Pair the sites of two sources, closest first, each one at most once."""
    grid = _Grid()
    for site in first:
        grid.add(site)
    pairs = sorted(
        (
            (km, i, near)
            for i, site in enumerate(second)
            for km, near in grid.near(site, MATCH_RADIUS)
            if _compatible(site, near)
        ),
        key=lambda pair: pair[0],
    )
    paired: set[int] = set()
    taken: set[int] = set()
    for _, i, site in pairs:
        if i in paired or id(site) in taken:
            continue
        paired.add(i)
        taken.add(id(site))
        _combine(site, second[i])
    return first + [site for i, site in enumerate(second) if i not in paired]


def _combine(site: Site, other: Site) -> None:
    """Add the record of a second source to a site, choosing data by data."""
    if site.network is None and other.network:
        site.taken_from["network"] = other.taken_from["network"]
    if _better_sockets(other, site):
        site.sockets = other.sockets
        site.taken_from["sockets"] = other.taken_from["sockets"]
    _fill(site, other)
    site.origins += other.origins


def _better_sockets(new: Site, old: Site) -> bool:
    """Prefer known powers, then the source that is usually more complete."""
    if not new.sockets or not old.sockets:
        return bool(new.sockets)
    new_power = any(s.kw for s in new.sockets)
    old_power = any(s.kw for s in old.sockets)
    if new_power != old_power:
        return new_power
    rank = _rank(SOCKET_ORDER)
    return rank(new.taken_from["sockets"]) < rank(old.taken_from["sockets"])
