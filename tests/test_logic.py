"""Merge, prices, search and trip: pure functions."""

from __future__ import annotations

import math
import random

import pytest

from custom_components.ev_charge_finder.merge import group, merge, read_points
from custom_components.ev_charge_finder.models import (
    Car,
    Filters,
    Origin,
    Reach,
    Site,
    Socket,
    distance_km,
)
from custom_components.ev_charge_finder.nearby import arrival, nearby
from custom_components.ev_charge_finder.store import read_networks
from custom_components.ev_charge_finder.trip import (
    along_route,
    locate,
    make_route,
    straight_route,
    trip_status,
)
from tools.build_data import FIELDS

from .conftest import FAST, point

NETWORKS = read_networks("IT")
CAR = Car(45, 9, 50, 200)  # 400 km at 100%
SLOW = Socket("type2", "ac", 22, 2)
DC = Socket("ccs2", "dc", 150, 2)


def site(lat, lon=9.0, network=None, sockets=(SLOW,), source="osm", **values):
    origin = Origin(source, f"{lat},{lon},{network}", None)
    return Site(lat, lon, [origin], network=network, sockets=sockets, **values)


def test_distance() -> None:
    assert distance_km(45, 9, 46, 9) == pytest.approx(111.2, abs=0.2)


def test_group_joins_close_points_of_the_same_network() -> None:
    sites = group([site(45, network="a"), site(45.0003), site(45.0002, network="b")])
    assert [s.network for s in sites] == ["a", "b"]
    assert sites[0].sockets == (Socket("type2", "ac", 22, 4),)


def test_unknown_count_stays_unknown() -> None:
    unknown = Socket("type2", "ac", 22, None)
    [joined] = group([site(45), site(45.0001, sockets=(unknown,))])
    assert joined.sockets == (unknown,)


def test_merge_never_joins_different_networks() -> None:
    merged = merge(
        {"osm": [site(45, network="a")], "ocm": [site(45, network="b", source="ocm")]}
    )
    assert len(merged) == 2


def test_merge_chooses_data_by_data() -> None:
    osm = site(45, sockets=(Socket("type2", "ac", None, None),))
    ocm = site(45.0005, network="tesla", sockets=(DC,), source="ocm", city="Prova")
    [merged] = merge({"ocm": [ocm], "osm": [osm]})
    assert (merged.lat, merged.network, merged.city) == (45, "tesla", "Prova")
    assert merged.sockets == (DC,)
    assert merged.taken_from == {"position": "osm", "network": "ocm", "sockets": "ocm"}
    assert [o.source for o in merged.origins] == ["osm", "ocm"]


def test_merge_pairs_each_site_once_with_the_closest() -> None:
    osm = [site(45), site(45.0008)]
    ocm = [site(45.0007, source="ocm")]
    merged = merge({"osm": osm, "ocm": ocm})
    assert [len(s.origins) for s in merged] == [1, 2]


def test_read_points() -> None:
    row = point("7", 45, network="ENEL X", postcode="20100", sockets=[FAST])
    [read] = read_points("ocm", FIELDS, [row], NETWORKS.identify)
    assert (read.network, read.network_name, read.id) == ("enelx", "Enel", "ocm:7")
    assert read.sockets == (DC,)
    [bad] = read_points(
        "ocm", FIELDS, [point("8", 45, postcode="I-201")], NETWORKS.identify
    )
    assert bad.postcode is None


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Enel X Way", "enelx"),
        ("Be Charge", "plenitude"),
        ("Giardina Srl", "giardinasrl"),
        ("Electrip", "electrip"),
        ("--", None),
        (None, None),
    ],
)
def test_network_names(name, key) -> None:
    assert NETWORKS.identify(name)[0] == key


def test_prices() -> None:
    def value(network, current, kw, **values):
        price = NETWORKS.price(site(45, network=network, **values), current, kw)
        return price and price.value

    assert value("enelx", "ac", 22) == 0.73
    assert value("enelx", "dc", 90) == 0.79
    assert value("plenitude", "dc", 90) == 0.9
    assert value("tesla", "dc", 250) is None
    assert value(None, "ac", 22) is None
    assert value("enelx", "ac", None) is None
    # Neogy asks less in South Tyrol: without the postcode it cannot be told.
    assert value("alperia", "ac", 22) is None
    assert value("alperia", "ac", 22, postcode="39100") == 0.45
    assert value("alperia", "ac", 22, postcode="38100") == 0.67


def test_arrival() -> None:
    assert arrival(CAR, 100, 10) == (25, Reach.OK)
    assert arrival(CAR, 180, 10)[1] is Reach.LIMIT
    assert arrival(CAR, 201, 10)[1] is Reach.NO
    assert arrival(Car(45, 9, 50), 10, 10) == (None, Reach.UNKNOWN)
    assert arrival(Car(45, 9, 0, 0), 10, 10) == (None, Reach.UNKNOWN)


def test_nearby_filters() -> None:
    sites = [
        site(45.5, network="enelx"),
        site(45.1, sockets=(SLOW, DC), network="plenitude"),
        site(46.4),
        site(45.2, access="customers"),
        site(45.3, sockets=()),
        site(48),
    ]

    def lats(**values):
        found = nearby(sites, CAR, NETWORKS, Filters(radius=200, **values))
        return [f.site.lat for f in found]

    assert lats() == [45.1, 45.3, 45.5, 46.4]
    assert lats(reachable=True) == [45.1, 45.3, 45.5]
    assert lats(min_power=50) == [45.1]
    assert lats(customers=True) == [45.1, 45.2, 45.3, 45.5, 46.4]
    assert lats(sockets=frozenset({"ccs2"})) == [45.1, 45.3]
    assert lats(networks=frozenset({"enelx"})) == [45.5]
    assert lats(excluded_networks=frozenset({"enelx"})) == [45.1, 45.3, 46.4]
    assert lats(sort="price")[:2] == [45.5, 45.1]
    assert lats(sort="power")[0] == 45.1
    assert nearby(sites, Car(), NETWORKS, Filters()) == []


def test_price_and_power_of_the_socket_the_car_can_use() -> None:
    filters = Filters(sockets=frozenset({"type2"}))
    both = site(45.01, sockets=(SLOW, DC), network="enelx")
    [found] = nearby([both], CAR, NETWORKS, filters)
    assert (found.kw, found.price.value) == (22, 0.73)


# L shaped road: 1 degree north, then 1 degree east; declared 200 km long.
BEND = make_route([(45, 9), (45.5, 9), (46, 9), (46, 10)], 200, True)


def test_locate() -> None:
    assert BEND.lengths[-1] == pytest.approx(200)
    off, along = locate(BEND, 45.5, 9.02, 5)
    assert off == pytest.approx(1.56, abs=0.02)
    assert along == pytest.approx(200 * 55.6 / (111.2 + 77.2), abs=0.5)
    assert locate(BEND, 45.5, 9.2, 5) is None
    assert locate(BEND, 44.9, 9, 5) is None


def test_locate_finds_the_same_as_a_full_scan() -> None:
    points = [(45 - i * 0.008, 9 + math.sin(i / 20) * 0.6) for i in range(400)]
    wavy = make_route(points, 500, True)
    full = make_route(points, 500, True)
    everything = set(range(1, len(full.points)))
    full._cells = type("All", (), {"get": lambda *_: everything})()
    picker = random.Random(1)
    hits = 0
    for _ in range(300):
        place = (picker.uniform(41.8, 45), picker.uniform(8.3, 9.8))
        got, want = locate(wavy, *place, 10), locate(full, *place, 10)
        assert got == pytest.approx(want) if want else got is None
        hits += got is not None
    assert hits > 30


def test_trip_status() -> None:
    def trip(km, car=CAR):
        return trip_status(car, km, True, Filters())

    assert (trip(100).reach, trip(100).stops) == (Reach.OK, 0)
    assert (trip(180).reach, trip(180).stops) == (Reach.LIMIT, 1)
    far = trip(600)  # 160 km usable now, 280 for each charge
    assert (far.reach, far.stops, far.empty_after) == (Reach.NO, 2, 200)
    assert trip(100, Car(45, 9, 50)).stops is None
    assert trip(100, Car(45, 9, 5, 20)).stops == 1


def test_along_route() -> None:
    sites = [
        site(46, 9.5, sockets=(DC,)),
        site(45.2, sockets=(DC,)),
        site(45.5, 9.5, sockets=(DC,)),
        site(45.3, 9.01),
    ]
    filters = Filters(radius=2, min_power=50)
    found = along_route(sites, CAR, BEND, NETWORKS, filters)
    assert [f.site.lat for f in found] == [45.2, 46]
    assert found[0].battery == pytest.approx(50 - found[0].km / 4)
    assert found[0].battery_at_destination == pytest.approx(
        80 - (200 - found[0].km) / 4
    )
    # Halfway, the first one is behind and the other is closer.
    later = along_route(sites, CAR, BEND, NETWORKS, filters, done=100)
    assert [f.site.lat for f in later] == [46]
    assert later[0].km == pytest.approx(found[1].km - 100)


def test_farthest_first_keeps_the_reserve() -> None:
    sites = [site(45.1), site(45.5), site(46, 9.05), site(46, 9.9)]
    low = Car(45, 9, 30, 120)
    found = along_route(sites, low, BEND, NETWORKS, Filters(radius=2, sort="farthest"))
    assert [f.reach for f in found] == [Reach.OK, Reach.OK, Reach.NO, Reach.NO]
    assert found[0].km > found[1].km
    assert found[2].km < found[3].km


def test_straight_route() -> None:
    route = straight_route((45, 9), (46, 9))
    assert not route.exact
    assert route.total == pytest.approx(111.2 * 1.3, abs=0.5)
    assert straight_route((45, 9), (45, 9)).total == 0
