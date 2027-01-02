"""Constants of EV Charge Finder."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "ev_charge_finder"

# Countries with data files, and the sources each one is made of.
COUNTRIES = {"IT": ("osm", "ocm")}
# One more file: street and town of the sites that have no address.
PLACES = "places"
DATA_URL = (
    "https://raw.githubusercontent.com/giannisigalotti/ev-charge-finder-data/main"
)
DATA_MAX_AGE = timedelta(days=7)
DATA_CHECK_INTERVAL = timedelta(hours=12)

CONF_BATTERY = "battery"
CONF_LOCATION = "location"
CONF_RANGE = "range"
CONF_FULL_RANGE = "full_range"
CONF_DESTINATION = "destination"
CAR_ENTITIES = (CONF_BATTERY, CONF_LOCATION, CONF_RANGE, CONF_DESTINATION)

CONF_RADIUS = "radius"
CONF_MIN_POWER = "min_power"
CONF_SOCKETS = "sockets"
CONF_EXCLUDED_NETWORKS = "excluded_networks"
CONF_RESERVE = "reserve"
CONF_TARGET = "target"
CONF_ROUTE = "route"
CONF_ROUTE_URL = "route_url"
CONF_FIND_ADDRESSES = "find_addresses"
CONF_ADDRESS_URL = "address_url"
CONF_SEARCH_PLACES = "search_places"
CONF_SEARCH_URL = "search_url"
CONF_SYMBOLS = "symbols"
CONF_CAR_ICON = "car_icon"
CONF_CAR_IMAGE = "car_image"

ROUTE_STRAIGHT = "straight"
ROUTE_ROAD = "road"
DEFAULT_ROUTE_URL = "https://routing.openstreetmap.de/routed-car"
DEFAULT_ADDRESS_URL = "https://nominatim.openstreetmap.org"
DEFAULT_SEARCH_URL = "https://photon.komoot.io"

SOCKETS = ("type2", "ccs2", "chademo", "tesla", "type1", "ccs1", "type3", "schuko")
DEFAULT_OPTIONS = {
    CONF_RADIUS: 20,
    CONF_MIN_POWER: 0,
    CONF_SOCKETS: ["type2", "ccs2"],
    CONF_EXCLUDED_NETWORKS: [],
    CONF_RESERVE: 10,
    CONF_TARGET: 80,
    CONF_ROUTE: ROUTE_STRAIGHT,
    CONF_ROUTE_URL: DEFAULT_ROUTE_URL,
    CONF_FIND_ADDRESSES: False,
    CONF_ADDRESS_URL: DEFAULT_ADDRESS_URL,
    CONF_SEARCH_PLACES: False,
    CONF_SEARCH_URL: DEFAULT_SEARCH_URL,
    CONF_SYMBOLS: [],
}

SERVICE_FIND_STATIONS = "find_stations"

FRONTEND_FILE = "ev-charge-finder.js"
FRONTEND_URL = f"/{DOMAIN}/{FRONTEND_FILE}"

ATTRIBUTION = (
    "© OpenStreetMap contributors (ODbL 1.0), Open Charge Map contributors (CC BY 4.0)"
)
