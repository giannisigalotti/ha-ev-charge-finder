"""The tool that prepares the data files."""

from __future__ import annotations

import pytest

from custom_components.ev_charge_finder.store import parse
from tools.build_data import FIELDS, collect, kilowatts, ocm_row, osm_row, write


def osm(**tags):
    names = {k.replace("__", ":"): v for k, v in tags.items()}
    row, reason = osm_row({"type": "node", "id": 1, "lat": 45, "lon": 9, "tags": names})
    return dict(zip(FIELDS, row, strict=True)) if row else reason


def ocm(**values):
    poi = {
        "ID": 5,
        "DataProviderID": 1,
        "OperatorID": 3,
        "UsageTypeID": 1,
        "StatusTypeID": 50,
        "AddressInfo": {"Latitude": 45, "Longitude": 9, "Title": " Prova  A "},
        "Connections": [
            {"ConnectionTypeID": 33, "PowerKW": 150, "CurrentTypeID": 30, "Quantity": 2}
        ],
        **values,
    }
    row, reason = ocm_row(poi, {3: "Rete Finta", 4: "(Unknown Operator)"})
    return dict(zip(FIELDS, row, strict=True)) if row else reason


def test_kilowatts() -> None:
    assert kilowatts("22 kW;50 kW") == 50
    assert kilowatts("22000 W") == 22
    assert kilowatts("3,7 kW") == 3.7
    assert kilowatts("yes") is None
    assert kilowatts(None) is None


def test_osm_left_out() -> None:
    assert osm(bicycle="yes") == "bicycles only"
    assert osm(name="Pradella") == "bicycles only"
    assert osm(motorcar="no") == "not for cars"
    assert osm(access="private") == "private"
    assert osm(bicycle="yes", socket__type2="2")["id"] == "n1"


def test_osm_sockets() -> None:
    row = osm(
        socket__type2="2",
        socket__type2__output="22 kW",
        socket__type2_combo="1",
        socket__type2_combo__output="150 kW",
        socket__chademo="no",
        operator="Rete Finta",
    )
    assert row["sockets"] == [["type2", "ac", 22, 2], ["ccs2", "dc", 150, 1]]
    assert row["network"] == "Rete Finta"
    # The power of the station goes to its fast sockets, never to the slow ones.
    row = osm(socket__type2="2", socket__type2_combo="1", maxpower="150 kW")
    assert row["sockets"] == [["type2", "ac", None, 2], ["ccs2", "dc", 150, 1]]
    assert osm(socket__type2="yes", socket__type2__output="150 kW")["sockets"] == [
        ["type2", "ac", None, None]
    ]


def test_ocm() -> None:
    row = ocm()
    assert (row["name"], row["network"], row["access"]) == (
        "Prova A",
        "Rete Finta",
        "public",
    )
    assert row["sockets"] == [["ccs2", "dc", 150, 2]]
    assert ocm(OperatorID=4)["network"] is None
    assert ocm(UsageTypeID=6)["access"] == "customers"
    assert ocm(UsageTypeID=2) == "private"
    assert ocm(DataProviderID=20) == "other licence"
    assert ocm(StatusTypeID=150) == "closed, planned or removed"


def test_write_refuses_a_file_that_lost_points(tmp_path) -> None:
    rows, dropped = collect(
        [([str(i), 45, 9], None) for i in range(10)] + [(None, "x")]
    )
    assert dropped == {"x": 1}
    path = write(tmp_path, "IT", "osm", "2026-01-01", rows)
    data = parse(path.read_bytes())
    assert (len(data["points"]), data["license"]) == (10, "ODbL 1.0")
    with pytest.raises(SystemExit):
        write(tmp_path, "IT", "osm", "2026-01-08", rows[:5])
    assert len(parse(path.read_bytes())["points"]) == 10
