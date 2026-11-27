"""Register handling per the Thessla AirPack Home Modbus table (MODBUS_USER_AirPack_Home_06.2021.01)."""
from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.thessla_green.const import DOMAIN


def _state(hass, platform: str, unique_id: str):
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, f"no {platform} entity with unique_id {unique_id}"
    return hass.states.get(entity_id)


async def _setup(hass, config_entry):
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(("raw", "expected"), [(0, "nieaktywny"), (1, "grzanie"), (2, "chłodzenie")])
async def test_bypass_status(hass, fake_unit, config_entry, raw, expected):
    fake_unit.holding[4330] = raw
    await _setup(hass, config_entry)
    assert _state(hass, "sensor", "thessla_bypass_status_10").state == expected


async def test_bypass_status_absent_on_units_without_register(hass, fake_unit, config_entry):
    fake_unit.holding.pop(4330)
    await _setup(hass, config_entry)
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "thessla_bypass_status_10") is None
    # the rest still works
    assert float(_state(hass, "sensor", "thessla_sensor_10_256").state) == 240


async def test_work_confirmation_o1_reads_coil_10(hass, fake_unit, config_entry):
    fake_unit.coil[10] = True
    fake_unit.coil[11] = False
    await _setup(hass, config_entry)
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_10").state == "on"
    # the original entity keeps reading coil 11 (fan power relay)
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_11").state == "off"


async def test_ambient_temperature(hass, setup_integration):
    assert float(_state(hass, "sensor", "thessla_ambient_temperature_10").state) == 21.5
    # original PCB entity unchanged
    assert float(_state(hass, "sensor", "thessla_sensor_10_22").state) == 21.5


async def test_negative_temperature(hass, fake_unit, config_entry):
    fake_unit.input[16] = 0x10000 - 52  # -5.2 °C
    await _setup(hass, config_entry)
    assert float(_state(hass, "sensor", "thessla_sensor_10_16").state) == -5.2


async def test_missing_temperature_sensor_is_unknown(hass, fake_unit, config_entry):
    """0x8000 means 'no reading'; it must not show up as -3276.8 °C."""
    fake_unit.input[19] = 0x8000  # FPX sensor not connected
    fake_unit.input[16] = 0x8000  # outside sensor missing
    await _setup(hass, config_entry)
    assert _state(hass, "sensor", "thessla_sensor_10_19").state == "unknown"
    assert _state(hass, "sensor", "thessla_sensor_10_16").state == "unknown"
    # values derived from the outside temperature are unavailable, not garbage
    assert _state(hass, "sensor", "thessla_efficiency_10").state == "unavailable"
    assert _state(hass, "sensor", "thessla_recovery_power_10").state == "unavailable"


async def test_flow_unavailable_when_cf_inactive(hass, fake_unit, config_entry):
    """65535 means constant-flow is inactive; it must not show up as a flow value."""
    fake_unit.holding[256] = 0xFFFF
    fake_unit.holding[257] = 0xFFFF
    await _setup(hass, config_entry)
    assert _state(hass, "sensor", "thessla_sensor_10_256").state == "unknown"
    assert _state(hass, "sensor", "thessla_sensor_10_257").state == "unknown"
    assert _state(hass, "sensor", "thessla_recovery_power_10").state == "unavailable"


async def test_speed_range_matches_docs(hass, setup_integration):
    state = _state(hass, "number", "thessla_number_10_4210")
    assert state.attributes["min"] == 10
    assert state.attributes["max"] == 100
