"""Config flow: the car first, then what to look for."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME, UnitOfLength, UnitOfPower
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    IconSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    ObjectSelector,
    ObjectSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
import voluptuous as vol
from yarl import URL

from .const import (
    CONF_ADDRESS_URL,
    CONF_BATTERY,
    CONF_CAR_ICON,
    CONF_CAR_IMAGE,
    CONF_DESTINATION,
    CONF_EXCLUDED_NETWORKS,
    CONF_FIND_ADDRESSES,
    CONF_FULL_RANGE,
    CONF_LOCATION,
    CONF_MIN_POWER,
    CONF_RADIUS,
    CONF_RANGE,
    CONF_RESERVE,
    CONF_ROUTE,
    CONF_ROUTE_URL,
    CONF_SEARCH_PLACES,
    CONF_SEARCH_URL,
    CONF_SOCKETS,
    CONF_SYMBOLS,
    CONF_TARGET,
    DEFAULT_OPTIONS,
    DOMAIN,
    ROUTE_ROAD,
    ROUTE_STRAIGHT,
    SOCKETS,
)
from .store import async_names
from .vehicle import DetectedCar, find_teslas

CONF_CAR = "car"
OTHER_CAR = "other"

NUMBERS = EntitySelector(
    EntitySelectorConfig(domain=["sensor", "number", "input_number"])
)
PLACES = EntitySelector(EntitySelectorConfig(domain=["device_tracker", "person"]))
DESTINATIONS = EntitySelector(
    EntitySelectorConfig(domain=["device_tracker", "person", "zone"])
)


def _box(low: float, high: float, unit: str | None = None) -> NumberSelector:
    config = NumberSelectorConfig(
        min=low, max=high, step=1, mode=NumberSelectorMode.BOX
    )
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _car_schema(values: Mapping[str, Any], named: bool) -> vol.Schema:
    def optional(key: str) -> vol.Optional:
        return vol.Optional(key, description={"suggested_value": values.get(key)})

    def required(key: str) -> vol.Required:
        return vol.Required(key, description={"suggested_value": values.get(key)})

    fields: dict[vol.Marker, Any] = {}
    if named:
        fields[required(CONF_NAME)] = TextSelector()
    fields |= {
        required(CONF_BATTERY): NUMBERS,
        required(CONF_LOCATION): PLACES,
        optional(CONF_RANGE): NUMBERS,
        optional(CONF_FULL_RANGE): _box(20, 1500, UnitOfLength.KILOMETERS),
        optional(CONF_DESTINATION): DESTINATIONS,
    }
    return vol.Schema(fields)


def _preferences_schema(values: Mapping[str, Any], networks: list[str]) -> vol.Schema:
    def field(key: str) -> vol.Required:
        return vol.Required(key, default=values.get(key, DEFAULT_OPTIONS[key]))

    return vol.Schema(
        {
            field(CONF_RADIUS): _box(1, 200, UnitOfLength.KILOMETERS),
            field(CONF_MIN_POWER): _box(0, 400, UnitOfPower.KILO_WATT),
            field(CONF_SOCKETS): SelectSelector(
                SelectSelectorConfig(
                    options=list(SOCKETS), multiple=True, translation_key=CONF_SOCKETS
                )
            ),
            field(CONF_EXCLUDED_NETWORKS): SelectSelector(
                SelectSelectorConfig(
                    options=networks,
                    multiple=True,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            field(CONF_RESERVE): _box(0, 50, "%"),
            field(CONF_TARGET): _box(50, 100, "%"),
            field(CONF_ROUTE): SelectSelector(
                SelectSelectorConfig(
                    options=[ROUTE_STRAIGHT, ROUTE_ROAD],
                    translation_key=CONF_ROUTE,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            field(CONF_ROUTE_URL): TextSelector(),
            field(CONF_FIND_ADDRESSES): BooleanSelector(),
            field(CONF_ADDRESS_URL): TextSelector(),
            field(CONF_SEARCH_PLACES): BooleanSelector(),
            field(CONF_SEARCH_URL): TextSelector(),
            vol.Optional(
                CONF_CAR_ICON,
                description={"suggested_value": values.get(CONF_CAR_ICON)},
            ): IconSelector(),
            vol.Optional(
                CONF_CAR_IMAGE,
                description={"suggested_value": values.get(CONF_CAR_IMAGE)},
            ): TextSelector(),
            field(CONF_SYMBOLS): ObjectSelector(
                ObjectSelectorConfig(
                    fields={
                        "network": {
                            "required": True,
                            "selector": SelectSelector(
                                SelectSelectorConfig(
                                    options=networks,
                                    custom_value=True,
                                    mode=SelectSelectorMode.DROPDOWN,
                                )
                            ),
                        },
                        "icon": {"selector": IconSelector()},
                        "image": {"selector": TextSelector()},
                    },
                    multiple=True,
                    label_field="network",
                    description_field="icon",
                    translation_key=CONF_SYMBOLS,
                )
            ),
        }
    )


def _is_url(text: str) -> bool:
    try:
        url = URL(text)
    except ValueError:
        return False
    return url.scheme in ("http", "https") and bool(url.host)


def _is_local(image: str | None) -> bool:
    return not image or (image.startswith("/") and not image.startswith(("//", "/\\")))


def _preferences_errors(user_input: Mapping[str, Any]) -> dict[str, str]:
    errors = {}
    if user_input[CONF_ROUTE] == ROUTE_ROAD and not _is_url(user_input[CONF_ROUTE_URL]):
        errors[CONF_ROUTE_URL] = "invalid_url"
    if user_input[CONF_FIND_ADDRESSES] and not _is_url(user_input[CONF_ADDRESS_URL]):
        errors[CONF_ADDRESS_URL] = "invalid_url"
    if user_input[CONF_SEARCH_PLACES] and not _is_url(user_input[CONF_SEARCH_URL]):
        errors[CONF_SEARCH_URL] = "invalid_url"
    # Only images of this Home Assistant: others would tell who is looking.
    if not all(_is_local(s.get("image")) for s in user_input[CONF_SYMBOLS]):
        errors[CONF_SYMBOLS] = "invalid_image"
    if not _is_local(user_input.get(CONF_CAR_IMAGE)):
        errors[CONF_CAR_IMAGE] = "invalid_image"
    return errors


def _car_errors(user_input: Mapping[str, Any]) -> dict[str, str]:
    if user_input.get(CONF_RANGE) == user_input[CONF_BATTERY]:
        return {CONF_RANGE: "same_entity"}
    return {}


class EVChargeFinderConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry per car."""

    VERSION = 1

    def __init__(self) -> None:
        """Start empty."""
        self._detected: dict[str, DetectedCar] = {}
        self._suggested: dict[str, Any] = {}
        self._car: dict[str, Any] = {}
        self._tesla = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer the Teslas found in Home Assistant, when there are any."""
        used = {
            entry.data.get(CONF_BATTERY)
            for entry in self._async_current_entries(include_ignore=False)
        }
        self._detected = {
            car.device_id: car
            for car in find_teslas(self.hass)
            if car.entities[CONF_BATTERY] not in used
        }
        if not self._detected:
            return await self.async_step_car()
        if user_input is not None:
            if car := self._detected.get(user_input[CONF_CAR]):
                self._tesla = True
                self._suggested = {CONF_NAME: car.name, **car.entities}
            return await self.async_step_car()
        options = [
            SelectOptionDict(value=car.device_id, label=car.name)
            for car in self._detected.values()
        ]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CAR): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                *options,
                                SelectOptionDict(value=OTHER_CAR, label=OTHER_CAR),
                            ],
                            translation_key=CONF_CAR,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def async_step_car(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the entities of the car."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _car_errors(user_input)
            if not errors:
                self._async_abort_entries_match(
                    {CONF_BATTERY: user_input[CONF_BATTERY]}
                )
                self._car = user_input
                return await self.async_step_preferences()
        return self.async_show_form(
            step_id="car",
            data_schema=_car_schema(user_input or self._suggested, named=True),
            errors=errors,
        )

    async def async_step_preferences(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose what to look for."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _preferences_errors(user_input)
            if not errors:
                data = dict(self._car)
                return self.async_create_entry(
                    title=data.pop(CONF_NAME), data=data, options=user_input
                )
        values = user_input or {}
        if not values and self._tesla:
            values = {CONF_SOCKETS: [*DEFAULT_OPTIONS[CONF_SOCKETS], "tesla"]}
        return self.async_show_form(
            step_id="preferences",
            data_schema=_preferences_schema(values, await async_names(self.hass)),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the entities of the car."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _car_errors(user_input)
            if not errors:
                if user_input[CONF_BATTERY] != entry.data[CONF_BATTERY]:
                    self._async_abort_entries_match(
                        {CONF_BATTERY: user_input[CONF_BATTERY]}
                    )
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_car_schema(user_input or entry.data, named=False),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return EVChargeFinderOptionsFlow()


class EVChargeFinderOptionsFlow(OptionsFlowWithReload):
    """Change what to look for."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the preferences."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _preferences_errors(user_input)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_preferences_schema(
                user_input or self.config_entry.options, await async_names(self.hass)
            ),
            errors=errors,
        )
