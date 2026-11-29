"""Optional registers: values, writes, schedule and polling behaviour."""
from __future__ import annotations

import datetime as dt

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.thessla_green.const import DOMAIN


def _eid(hass, platform: str, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"thessla_opt_{key}_10")
    assert entity_id, f"no {platform} entity thessla_opt_{key}_10"
    return entity_id


def _state(hass, platform: str, key: str):
    return hass.states.get(_eid(hass, platform, key))


def _coordinator(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]["coordinator"]


async def test_sensors(hass, setup_integration):
    assert _state(hass, "sensor", "nominal_supply_flow").state == "400"
    assert _state(hass, "sensor", "supply_percentage").state == "60"
    assert _state(hass, "sensor", "max_percentage").state == "102"
    assert _state(hass, "sensor", "clock").state == "2026-11-27 22:16:24"
    assert _state(hass, "sensor", "firmware_build").state.startswith("2023-")
    assert _state(hass, "sensor", "cf_version").state == "0.30"
    assert _state(hass, "sensor", "expansion_version").state == "unknown"   # 0 = no module
    assert float(_state(hass, "sensor", "dac_supply").state) == pytest.approx(5.89, abs=0.01)
    assert float(_state(hass, "sensor", "required_temp").state) == 20.0
    assert _state(hass, "sensor", "filter_type").state == "CleanPad Pure"
    assert _state(hass, "sensor", "current_day").state == "Piątek"
    assert _state(hass, "sensor", "gwc_mode").state == "nieaktywny"
    assert _state(hass, "sensor", "device_name").state == "unknown"        # empty name
    assert float(_state(hass, "sensor", "duct_supply_temperature").state) == 0.0


async def test_binary_sensors(hass, setup_integration):
    assert _state(hass, "binary_sensor", "alarm_s10").state == "off"
    assert _state(hass, "binary_sensor", "alarm_e100").state == "off"
    assert _state(hass, "binary_sensor", "out_fan_power").state == "on"
    assert _state(hass, "binary_sensor", "constant_flow_active").state == "on"
    assert _state(hass, "binary_sensor", "in_fire_alarm").state == "on"


async def test_alarm_becomes_active(hass, fake_unit, setup_integration):
    fake_unit.holding[0x2064] = 1
    await _coordinator(hass, setup_integration).async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", "alarm_e100").state == "on"


async def test_fpx_stage(hass, fake_unit, setup_integration):
    """FPX stage shows OFF/FPX1/FPX2; the original "FPX tryb" binary is ON for FPX1 and FPX2."""
    fpx_mode = er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, "thessla_binary_sensor_10_4198")
    assert _state(hass, "sensor", "fpx_stage").state == "OFF"
    assert hass.states.get(fpx_mode).state == "off"

    for raw, stage in ((1, "FPX1"), (2, "FPX2")):
        fake_unit.holding[0x1066] = raw
        await _coordinator(hass, setup_integration).async_refresh()
        await hass.async_block_till_done()
        assert _state(hass, "sensor", "fpx_stage").state == stage
        assert hass.states.get(fpx_mode).state == "on"


async def test_schedule_values(hass, setup_integration):
    assert _state(hass, "time", "schedule_summer_mon_1_start").state == "06:00:00"
    assert _state(hass, "time", "schedule_winter_sun_4_start").state == "22:00:00"
    off = _state(hass, "time", "schedule_summer_sun_3_start")
    assert off.state == "unknown"
    assert off.attributes["aktywny"] is False
    assert float(_state(hass, "number", "schedule_summer_mon_1_rate").state) == 60
    assert float(_state(hass, "number", "schedule_summer_mon_1_temp").state) == 20.0
    assert _state(hass, "time", "airing_winter_fri").state == "17:45:00"


async def test_schedule_writes_keep_the_other_byte(hass, setup_integration, fake_unit):
    await hass.services.async_call("number", "set_value",
        {"entity_id": _eid(hass, "number", "schedule_summer_mon_1_rate"), "value": 70}, blocking=True)
    assert fake_unit.writes[-1] == (0x0048, 0x4628)   # 70 %, 20 °C kept
    await hass.services.async_call("number", "set_value",
        {"entity_id": _eid(hass, "number", "schedule_summer_mon_1_temp"), "value": 21.5}, blocking=True)
    assert fake_unit.writes[-1] == (0x0048, 0x462B)   # 70 % kept, 21.5 °C
    await hass.services.async_call("time", "set_value",
        {"entity_id": _eid(hass, "time", "schedule_winter_tue_2_start"), "time": "07:30:00"}, blocking=True)
    assert fake_unit.writes[-1] == (0x002C + 4 + 1, 0x0730)


@pytest.mark.parametrize(
    ("platform", "service", "key", "data", "expected"),
    [
        ("number", "set_value", "bypass_min_temp", {"value": 15}, (0x10E1, 30)),
        ("number", "set_value", "airing_rooms", {"value": 120}, (0x1086, 120)),
        ("select", "select_option", "bypass_user_mode", {"option": "tryb 2 - przepustnica + różnicowanie"}, (0x10EB, 2)),
        ("select", "select_option", "filter_check_day", {"option": "Środa"}, (0x1094, 2)),
        ("switch", "turn_off", "gwc_enabled", {}, (0x10A0, 1)),
        ("time", "set_value", "manual_airing_time", {"time": "13:30:00"}, (0x107B, 0x1330)),
        ("button", "press", "filter_changed", {}, (0x1FFF, 4)),
    ],
)
async def test_writes(hass, setup_integration, fake_unit, platform, service, key, data, expected):
    await hass.services.async_call(platform, service, {"entity_id": _eid(hass, platform, key), **data}, blocking=True)
    assert fake_unit.writes == [expected]


async def test_clock_sync_writes_all_four_registers(hass, setup_integration, fake_unit, freezer):
    freezer.move_to("2026-12-24 18:05:09")
    await hass.services.async_call("button", "press", {"entity_id": _eid(hass, "button", "clock_sync")}, blocking=True)
    addresses = [a for a, _ in fake_unit.writes]
    assert addresses == [0, 1, 2, 3]


async def test_settings_are_polled_slowly(hass, setup_integration, fake_unit):
    coordinator = _coordinator(hass, setup_integration)
    fake_unit.reads = 0
    await coordinator.async_refresh()
    fast = fake_unit.reads
    # a settings change on the unit is not picked up on a normal update...
    fake_unit.holding[0x10E1] = 30
    fake_unit.reads = 0
    await coordinator.async_refresh()
    assert fake_unit.reads == fast
    assert float(_state(hass, "number", "bypass_min_temp").state) == 14.0
    # ...but after a write the next update re-reads settings
    await hass.services.async_call("number", "set_value",
        {"entity_id": _eid(hass, "number", "airing_rooms"), "value": 110}, blocking=True)
    await hass.async_block_till_done()
    assert float(_state(hass, "number", "bypass_min_temp").state) == 15.0


async def test_minimal_unit_is_not_polled_for_missing_blocks(hass, fake_unit, config_entry):
    fake_unit.make_minimal()
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    fake_unit.reads = 0
    await _coordinator(hass, config_entry).async_refresh()
    # 16 holding + 2 input + 1 coil blocks: exactly what the integration always read
    assert fake_unit.reads == 19


async def test_timeout_at_setup_still_creates_entities(hass, fake_unit, config_entry):
    """A flaky link during setup must not permanently drop entities."""
    fake_unit.timeouts = {("holding", 0x1082), ("holding", 0x2063)}
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, "number", "airing_rooms").state == "unknown"
    assert _state(hass, "binary_sensor", "alarm_e100").state == "unknown"
    # the next updates fill them in
    coordinator = _coordinator(hass, config_entry)
    coordinator.controller._force_slow = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, "number", "airing_rooms").state) == 100
    assert _state(hass, "binary_sensor", "alarm_e100").state == "off"


async def test_timeout_during_slow_read_keeps_last_values(hass, setup_integration, fake_unit):
    coordinator = _coordinator(hass, setup_integration)
    fake_unit.timeouts = {("holding", 0x1082)}
    coordinator.controller._force_slow = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert float(_state(hass, "number", "airing_rooms").state) == 100
    # and the block is not written off
    block = ("holding", 0x1082, 14)
    assert block not in coordinator.controller._dead_blocks
    assert block not in coordinator.controller._partial_blocks


async def test_airpack4_filter_registers(hass, setup_integration):
    assert _state(hass, "sensor", "filter_wear_supply").state == "10"
    assert _state(hass, "sensor", "filter_wear_exhaust").state == "63"
    # packed date: day b0-4, month b5-8, year-2000 b9-15
    assert _state(hass, "sensor", "filter_date_supply").state == "2028-09-07"
    assert _state(hass, "sensor", "filter_date_exhaust").state == "2027-08-20"
    assert _state(hass, "binary_sensor", "alarm_f146").state == "off"
    assert _state(hass, "binary_sensor", "alarm_e203").state == "off"
    assert _state(hass, "binary_sensor", "alarm_s28").state == "off"


@pytest.mark.parametrize(("raw", "heater", "original"), [(0, "off", "on"), (1, "on", "off")])
async def test_erv_heater_status(hass, fake_unit, config_entry, raw, heater, original):
    """0x1260 postHeater_on: 1 = heater working. The original entity stays as it was (inverted)."""
    fake_unit.holding[0x1260] = raw
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, "binary_sensor", "erv_heater_active").state == heater
    entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, "thessla_binary_sensor_10_4704")
    assert hass.states.get(entity_id).state == original
