"""Find the street and the town of the stations that have no address.

The answers come from the streets of OpenStreetMap, asked to an Overpass server in
batches, one at a time. What is already in the file is not asked again. The file
stays apart from the others: it is made of OpenStreetMap data only (ODbL).

    python3 -m tools.build_places --data data --country IT
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Iterator
from datetime import date
import gzip
from itertools import pairwise
import json
import math
from pathlib import Path
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

from custom_components.ev_charge_finder.addresses import place_key
from custom_components.ev_charge_finder.const import COUNTRIES
from custom_components.ev_charge_finder.merge import merge, read_points
from custom_components.ev_charge_finder.store import parse, read_networks

from .build_data import FORMAT, SOURCES

OVERPASS = "https://overpass-api.de/api/interpreter"
AGENT = "ev-charge-finder-data"
RADIUS = 120  # metres: farther than this a street says little
BATCH = 100
PAUSE = 10  # seconds between two questions
TRIES = 4
TOWN_LEVEL = {"IT": 8}

type Point = tuple[float, float]


def query(points: list[Point], level: int) -> str:
    """Ask the named streets around the points, and the town each one is in."""
    streets = "".join(
        f'way(around:{RADIUS},{lat:.5f},{lon:.5f})["highway"]["name"];'
        for lat, lon in points
    )
    towns = "".join(
        f"is_in({lat:.5f},{lon:.5f})->.a;"
        f'area.a["boundary"="administrative"]["admin_level"="{level}"]->.b;'
        f'make town i="{i}",name=b.u(t["name"]);out;'
        for i, (lat, lon) in enumerate(points)
    )
    return f"[out:json][timeout:120];({streets});out tags geom;{towns}"


def metres(point: Point, a: Point, b: Point) -> float:
    """Return the distance of a point from a stretch of street."""
    scale = math.cos(math.radians(point[0]))
    px, py = 0.0, 0.0
    ax, ay = (a[1] - point[1]) * scale, a[0] - point[0]
    bx, by = (b[1] - point[1]) * scale, b[0] - point[0]
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if not length else max(0.0, min(1.0, -(ax * dx + ay * dy) / length))
    px, py = ax + t * dx, ay + t * dy
    return math.hypot(px, py) * 111_195


def read_answer(points: list[Point], elements: Iterable[dict[str, Any]]) -> list[str]:
    """Return the nearest street and the town of every point."""
    towns: dict[int, str] = {}
    streets = []
    for element in elements:
        tags = element.get("tags", {})
        if element["type"] == "town":
            name = tags.get("name", "")
            # More towns, or none: better nothing than a wrong one.
            if name and not name.startswith("<"):
                towns[int(tags["i"])] = name
        elif geometry := element.get("geometry"):
            line = [(p["lat"], p["lon"]) for p in geometry]
            streets.append((tags["name"], line))
    found = []
    for i, point in enumerate(points):
        near = min(
            (
                (metres(point, a, b), name)
                for name, line in streets
                for a, b in pairwise(line)
            ),
            default=(math.inf, ""),
        )
        street = near[1] if near[0] <= RADIUS else ""
        found.append(", ".join(filter(None, (street, towns.get(i)))))
    return found


def ask(text: str) -> list[dict[str, Any]]:
    """Send a question, waiting longer every time the server is busy."""
    request = urllib.request.Request(
        OVERPASS,
        data=urllib.parse.urlencode({"data": text}).encode(),
        headers={"User-Agent": AGENT},
    )
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(request, timeout=150) as answer:
                data = json.load(answer)
            if "remark" in data:  # stopped half way
                raise ValueError(data["remark"])
            return data["elements"]
        except (urllib.error.URLError, TimeoutError, ValueError) as err:
            if attempt == TRIES - 1:
                raise
            print(f"waiting: {err}", flush=True)
            time.sleep(60 * (attempt + 1))
    raise AssertionError


def missing(data: Path, country: str) -> Iterator[Point]:
    """Return the positions of the sites without an address."""
    networks = read_networks(country)
    points = {}
    for source in COUNTRIES[country]:
        content = parse((data / f"{country}-{source}.json.gz").read_bytes())
        points[source] = list(
            read_points(source, content["fields"], content["points"], networks.identify)
        )
    for site in merge(points):
        if not site.address:
            yield site.lat, site.lon


def main() -> None:
    """Complete the file, saving after every batch."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--country", default="IT")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--batches", type=int, default=10_000)
    args = parser.parse_args()
    path = args.data / f"{args.country}-places.json.gz"
    old = (
        json.loads(gzip.decompress(path.read_bytes()))["places"]
        if path.exists()
        else {}
    )
    wanted = {place_key(*p): p for p in missing(args.data, args.country)}
    places = {key: old[key] for key in wanted if key in old}
    todo = [p for key, p in sorted(wanted.items()) if key not in places]
    print(f"{len(wanted)} sites without an address, {len(todo)} to ask", flush=True)
    for start in range(0, min(len(todo), args.batches * BATCH), BATCH):
        batch = todo[start : start + BATCH]
        answer = read_answer(batch, ask(query(batch, TOWN_LEVEL[args.country])))
        places |= {place_key(*p): t for p, t in zip(batch, answer, strict=True)}
        content = {
            "format": FORMAT,
            "country": args.country,
            "built": date.today().isoformat(),
            **SOURCES["osm"],
            "places": places,
        }
        raw = json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode()
        path.write_bytes(gzip.compress(raw, 9, mtime=0))
        print(f"{len(places)} done", flush=True)
        time.sleep(PAUSE)
    print(f"{sum(not t for t in places.values())} without anything around")


if __name__ == "__main__":
    main()
