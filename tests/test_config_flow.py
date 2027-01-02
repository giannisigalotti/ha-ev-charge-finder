"""The forms."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ev_charge_finder.const import DEFAULT_OPTIONS, DOMAIN

from .conftest import CAR

ROOT = Path(__file__).parent.parent / "custom_components" / DOMAIN
FORM = {"name": "Prova", **CAR}


async def start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def go(hass, result, values):
    return await hass.config_entries.flow.async_configure(result["flow_id"], values)


def add_tesla(hass) -> dr.DeviceEntry:
    source = MockConfigEntry(domain="tesla_fleet")
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id,
        identifiers={("tesla_fleet", "VINTEST1")},
        name="Auto finta",
    )
    for domain, key in (
        ("sensor", "charge_state_battery_level"),
        ("sensor", "charge_state_battery_range"),
        ("device_tracker", "location"),
        ("device_tracker", "route"),
    ):
        er.async_get(hass).async_get_or_create(
            domain,
            "tesla_fleet",
            f"VINTEST1-{key}",
            config_entry=source,
            device_id=device.id,
            suggested_object_id=f"finta_{key}",
        )
    return device


async def test_any_car(hass, data_files, car) -> None:
    result = await start(hass)
    assert result["step_id"] == "car"
    result = await go(hass, result, {**FORM, "range": CAR["battery"]})
    assert result["errors"] == {"range": "same_entity"}
    result = await go(hass, result, FORM)
    assert result["step_id"] == "preferences"
    result = await go(
        hass, result, {**DEFAULT_OPTIONS, "route": "road", "route_url": "nowhere"}
    )
    assert result["errors"] == {"route_url": "invalid_url"}
    symbol = {"network": "Enel", "image": "https://example.com/a.png"}
    wrong = {
        "find_addresses": True,
        "address_url": "nowhere",
        "symbols": [symbol],
        "car_image": "//x/a.png",
    }
    wrong |= {"search_places": True, "search_url": "nowhere"}
    result = await go(hass, result, {**DEFAULT_OPTIONS, **wrong})
    assert result["errors"] == {
        "address_url": "invalid_url",
        "search_url": "invalid_url",
        "symbols": "invalid_image",
        "car_image": "invalid_image",
    }
    result = await go(hass, result, DEFAULT_OPTIONS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["title"], result["data"]) == ("Prova", CAR)
    assert result["options"] == DEFAULT_OPTIONS
    await hass.async_block_till_done()

    result = await go(hass, await start(hass), FORM)
    assert result["reason"] == "already_configured"


async def test_tesla_is_found(hass, data_files) -> None:
    device = add_tesla(hass)
    result = await start(hass)
    assert result["step_id"] == "user"
    result = await go(hass, result, {"car": device.id})
    suggested = {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
    }
    assert suggested["battery"] == "sensor.finta_charge_state_battery_level"
    assert suggested["destination"] == "device_tracker.finta_route"
    result = await go(
        hass, result, {k: v for k, v in suggested.items() if v is not None}
    )
    sockets = next(k for k in result["data_schema"].schema if k == "sockets")
    assert "tesla" in sockets.default()


async def test_other_car_when_a_tesla_is_there(hass) -> None:
    add_tesla(hass)
    result = await go(hass, await start(hass), {"car": "other"})
    assert result["step_id"] == "car"


async def test_reconfigure_and_options(hass, entry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await entry.start_reconfigure_flow(hass)
    values = {"battery": CAR["battery"], "location": CAR["location"], "full_range": 300}
    result = await go(hass, result, values)
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert dict(entry.data) == values
    assert entry.runtime_data.data.car.range_km == 150

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**DEFAULT_OPTIONS, "excluded_networks": ["Enel"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.filters.excluded_networks == {"enelx"}


def test_translations_have_the_same_keys() -> None:
    def keys(value, path=""):
        if not isinstance(value, dict):
            assert value.strip()
            return {path}
        return {k for name, v in value.items() for k in keys(v, f"{path}/{name}")}

    strings, en, it = (
        json.loads((ROOT / name).read_text(encoding="utf-8"))
        for name in ("strings.json", "translations/en.json", "translations/it.json")
    )
    assert strings == en
    assert keys(en) == keys(it)
