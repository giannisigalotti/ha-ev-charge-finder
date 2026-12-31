"""The tool that finds the streets."""

from __future__ import annotations

import pytest

from tools.build_places import metres, query, read_answer


def street(name, *points):
    geometry = [{"lat": lat, "lon": lon} for lat, lon in points]
    return {"type": "way", "tags": {"name": name}, "geometry": geometry}


def town(i, name):
    return {"type": "town", "tags": {"i": str(i), "name": name}}


def test_metres() -> None:
    assert metres((45, 9), (45.001, 8), (45.001, 10)) == pytest.approx(111, abs=1)
    assert metres((45, 9), (45, 9.001), (45, 9.002)) == pytest.approx(79, abs=1)
    assert metres((45, 9), (45, 9), (45, 9)) == 0


def test_nearest_street_and_town() -> None:
    points = [(45.0, 9.0), (45.5, 9.0), (46.0, 9.0)]
    elements = [
        # Its middle is far, but it passes right by the first point.
        street("Via Lunga", (45.0001, 8.0), (45.0001, 9.5)),
        street("Via Vicina", (45.0005, 9.0), (45.0005, 9.0001)),
        town(0, "Prova"),
        town(1, "Finta"),
        town(2, "<multiple values found>"),
    ]
    assert read_answer(points, elements) == ["Via Lunga, Prova", "Finta", ""]


def test_query_asks_every_point() -> None:
    text = query([(45.0, 9.0), (45.5, 9.1)], 8)
    assert text.count("way(around") == text.count("is_in(") == 2
    assert "45.50000,9.10000" in text
