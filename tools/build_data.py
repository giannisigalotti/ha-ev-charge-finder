"""Build the weekly data files: one per country and per source, never merged together.

Sources stay apart because their licences differ (ODbL and CC BY 4.0): the
integration merges them inside the user's Home Assistant.

    python3 tools/build_data.py --osm osm.json --ocm ocm.json --ocm-reference ref.json --out data
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable
from datetime import date
import gzip
import json
from pathlib import Path
import re
from typing import Any

FORMAT = 1
FIELDS = (
    "id",
    "lat",
    "lon",
    "name",
    "address",
    "city",
    "postcode",
    "network",
    "access",
    "updated",
    "sockets",  # [type, "ac" | "dc" | None, kW, how many]
)
MAX_AC_KW = 43.5
MAX_KW = 1000
# A new file with fewer points than this share of the old one is not published.
MIN_SHARE = 0.8

SOURCES = {
    "osm": {
        "license": "ODbL 1.0",
        "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "© OpenStreetMap contributors",
        "url": "https://www.openstreetmap.org/copyright",
    },
    "ocm": {
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Open Charge Map contributors",
        "url": "https://openchargemap.org",
    },
}

type Row = list[Any]
type Outcome = tuple[Row | None, str | None]

OSM_SOCKETS = {
    "type2": ("type2", "ac"),
    "type2_cable": ("type2", "ac"),
    "type2_combo": ("ccs2", "dc"),
    "chademo": ("chademo", "dc"),
    "tesla_supercharger": ("tesla", "dc"),
    "tesla_supercharger_ccs": ("ccs2", "dc"),
    "type1": ("type1", "ac"),
    "type1_combo": ("ccs1", "dc"),
    "type3": ("type3", "ac"),
    "type3a": ("type3", "ac"),
    "type3c": ("type3", "ac"),
    "schuko": ("schuko", "ac"),
    "typee": ("schuko", "ac"),
}
OSM_CAR_SOCKETS = {
    "type2",
    "type2_cable",
    "type2_combo",
    "chademo",
    "tesla_supercharger",
    "tesla_supercharger_ccs",
    "type3c",
}
OCM_SOCKETS = {
    1: "type1",
    2: "chademo",
    25: "type2",
    26: "type3",
    27: "tesla",
    28: "schuko",
    30: "tesla",
    32: "ccs1",
    33: "ccs2",
    36: "type3",
    1036: "type2",
}
OCM_CONTRIBUTORS = 1  # data provider licensed CC BY 4.0
OCM_CLOSED = {30, 100, 150, 200, 210}  # out of order, planned, removed
OCM_ACCESS = {1: "public", 4: "public", 5: "public", 7: "public", 3: "customers"}
OCM_ACCESS[6] = "customers"
OCM_PRIVATE = 2


def text(value: object) -> str | None:
    """Return a one-line text, or None when empty."""
    return " ".join(str(value).split()) or None if value is not None else None


def kilowatts(value: object) -> float | None:
    """Return the highest power written in a free text such as ``22 kW;50 kW``."""
    found = []
    for number, unit in re.findall(
        r"(\d+(?:[.,]\d+)?)\s*(kw|kva|w)?", str(value or "").lower()
    ):
        power = float(number.replace(",", "."))
        if unit == "w" or power > MAX_KW:
            power /= 1000
        if 1 <= power <= MAX_KW:
            found.append(round(power, 1))
    return max(found, default=None)


def how_many(value: object) -> int | None:
    """Return a number of sockets, when it is one."""
    match = re.fullmatch(r"\d{1,3}", str(value).strip())
    return int(match[0]) or None if match else None


def checked(kind: str | None, power: float | None) -> float | None:
    """Drop a power that no AC socket can give."""
    return None if kind == "ac" and power and power > MAX_AC_KW else power


def osm_row(element: dict[str, Any]) -> Outcome:
    """Turn an OpenStreetMap element into a row, or say why it is left out."""
    tags = element.get("tags", {})
    position = element.get("center", element)
    if "lat" not in position:
        return None, "no position"
    if tags.get("motorcar") == "no":
        return None, "not for cars"
    sockets = {
        key.removeprefix("socket:"): value
        for key, value in tags.items()
        if key.count(":") == 1 and key.startswith("socket:") and value != "no"
    }
    for_cars = OSM_CAR_SOCKETS & sockets.keys() or tags.get("motorcar") in (
        "yes",
        "designated",
    )
    names = " ".join(str(tags.get(k, "")) for k in ("name", "brand", "operator"))
    two_wheels = any(
        tags.get(k) in ("yes", "designated", "only") for k in ("bicycle", "scooter")
    )
    if not for_cars and (
        two_wheels or re.search(r"e-?bike|pradella|bike-energy", names.lower())
    ):
        return None, "bicycles only"
    if tags.get("access") in ("private", "no"):
        return None, "private"

    found = []
    for name, value in sockets.items():
        if name in OSM_SOCKETS:
            kind, current = OSM_SOCKETS[name]
            power = kilowatts(tags.get(f"socket:{name}:output"))
            found.append([kind, current, checked(current, power), how_many(value)])
    overall = kilowatts(tags.get("charging_station:output") or tags.get("maxpower"))
    if overall and not any(s[2] for s in found):
        # The power of the whole station belongs to its fastest kind of socket.
        fast = [s for s in found if s[1] == "dc"]
        if fast or found:
            for socket in fast or found:
                socket[2] = checked(socket[1], overall)
        else:
            found.append([None, "dc" if overall > MAX_AC_KW else "ac", overall, None])

    street = text(tags.get("addr:street"))
    number = text(tags.get("addr:housenumber"))
    access = tags.get("access")
    return [
        f"{element['type'][0]}{element['id']}",
        round(position["lat"], 5),
        round(position["lon"], 5),
        text(tags.get("name")),
        f"{street} {number}" if street and number else street,
        text(tags.get("addr:city")),
        text(tags.get("addr:postcode")),
        text(tags.get("operator") or tags.get("network") or tags.get("brand")),
        "customers"
        if access in ("customers", "permit")
        else "public"
        if access in ("yes", "permissive")
        else None,
        text(tags.get("check_date")),
        found,
    ], None


def ocm_row(poi: dict[str, Any], operators: dict[int, str]) -> Outcome:
    """Turn an Open Charge Map record into a row, or say why it is left out."""
    if poi.get("DataProviderID") != OCM_CONTRIBUTORS:
        return None, "other licence"
    if poi.get("StatusTypeID") in OCM_CLOSED:
        return None, "closed, planned or removed"
    if poi.get("UsageTypeID") == OCM_PRIVATE:
        return None, "private"
    place = poi["AddressInfo"]
    sockets = []
    for connection in poi.get("Connections") or []:
        if connection.get("StatusTypeID") in OCM_CLOSED:
            continue
        kind = OCM_SOCKETS.get(connection.get("ConnectionTypeID"))
        if kind is None and connection.get("ConnectionTypeID") not in (None, 0):
            kind = "other"
        current = {10: "ac", 20: "ac", 30: "dc"}.get(connection.get("CurrentTypeID"))
        if kind in ("ccs1", "ccs2", "chademo"):
            current = "dc"
        power = checked(current, kilowatts(connection.get("PowerKW")))
        sockets.append([kind, current, power, connection.get("Quantity") or None])
    operator = operators.get(poi.get("OperatorID") or 0) or ""
    return [
        str(poi["ID"]),
        round(place["Latitude"], 5),
        round(place["Longitude"], 5),
        text(place.get("Title")),
        text(place.get("AddressLine1")),
        text(place.get("Town")),
        text(place.get("Postcode")),
        None if operator.startswith("(") else text(operator),
        OCM_ACCESS.get(poi.get("UsageTypeID") or 0),
        (poi.get("DateLastVerified") or "")[:10] or None,
        sockets,
    ], None


def collect(outcomes: Iterable[Outcome]) -> tuple[list[Row], Counter[str]]:
    """Split the rows from the reasons of those left out."""
    rows, dropped = [], Counter()
    for row, reason in outcomes:
        if row is None:
            dropped[reason or "?"] += 1
        else:
            rows.append(row)
    return sorted(rows, key=lambda r: r[0]), dropped


def write(out: Path, country: str, source: str, built: str, rows: list[Row]) -> Path:
    """Write one file, unless it lost too many points since the previous one."""
    path = out / f"{country}-{source}.json.gz"
    if path.exists():
        before = len(json.loads(gzip.decompress(path.read_bytes()))["points"])
        if len(rows) < before * MIN_SHARE:
            raise SystemExit(f"{path.name}: {len(rows)} points, they were {before}")
    content = {
        "format": FORMAT,
        "country": country,
        "source": source,
        "built": built,
        **SOURCES[source],
        "fields": FIELDS,
        "points": rows,
    }
    raw = json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode()
    out.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, 9, mtime=0))
    return path


def main() -> None:
    """Read the downloaded dumps and write the files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--country", default="IT")
    parser.add_argument("--built", default=date.today().isoformat())
    parser.add_argument("--osm", type=Path, required=True)
    parser.add_argument("--ocm", type=Path, required=True)
    parser.add_argument("--ocm-reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    reference = json.loads(args.ocm_reference.read_bytes())
    operators = {o["ID"]: o["Title"] for o in reference["Operators"]}
    sources = {
        "osm": (osm_row(e) for e in json.loads(args.osm.read_bytes())["elements"]),
        "ocm": (ocm_row(p, operators) for p in json.loads(args.ocm.read_bytes())),
    }
    for source, outcomes in sources.items():
        rows, dropped = collect(outcomes)
        path = write(args.out, args.country, source, args.built, rows)
        size = path.stat().st_size // 1024
        print(f"{path.name}: {len(rows)} points, {size} KB, left out {dict(dropped)}")


if __name__ == "__main__":
    main()
