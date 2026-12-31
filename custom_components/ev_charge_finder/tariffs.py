"""Networks and their price lists. Pure module: the caller reads the file."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import re
from typing import Any

from .models import Price, Site


class Networks:
    """Known networks of a country, with the pay-per-use prices they publish."""

    def __init__(self, data: Mapping[str, Any]) -> None:
        """Read the content of a tariffs file."""
        self._networks: Mapping[str, Mapping[str, Any]] = data["networks"]
        self._currency: str = data["currency"]
        self._read_on: str = data["read_on"]
        self._patterns = [
            (re.compile(network["match"], re.IGNORECASE), key)
            for key, network in self._networks.items()
        ]
        self._cache: dict[str, tuple[str | None, str | None]] = {}

    @property
    def names(self) -> list[str]:
        """Names of the known networks."""
        return sorted(network["name"] for network in self._networks.values())

    def keys(self, names: Iterable[str]) -> frozenset[str]:
        """Return the keys of the networks a user wrote."""
        return frozenset(key for name in names if (key := self.identify(name)[0]))

    def identify(self, name: str | None) -> tuple[str | None, str | None]:
        """Return the key and the name of the network written in a source."""
        if not name:
            return None, None
        if name not in self._cache:
            self._cache[name] = self._identify(name)
        return self._cache[name]

    def _identify(self, name: str) -> tuple[str | None, str | None]:
        for pattern, key in self._patterns:
            if pattern.search(name):
                return key, self._networks[key]["name"]
        key = re.sub(r"\W+", "", name.lower())
        return (key, name) if key else (None, None)

    def price(self, site: Site, current: str | None, kw: float | None) -> Price | None:
        """Return the list price for a socket, or None when it cannot be known."""
        network = self._networks.get(site.network or "")
        if not network or "prices" not in network or not current or not kw:
            return None
        prices = network["prices"]
        if by_postcode := network.get("postcode_prices"):
            if site.postcode is None:
                return None  # the price depends on where it is
            prices = by_postcode.get(site.postcode[:2], prices)
        band = "ac"
        if current == "dc":
            band = "hpc" if kw >= network["hpc_from"] else "dc"
        return Price(
            value=prices[band],
            currency=self._currency,
            kind=network["kind"],
            dated=network.get("dated"),
            read_on=self._read_on,
        )
