"""Entity values and the registers that writes go to."""
from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.thessla_green.const import DOMAIN


def _entity_id(hass, platform: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, f"no {platform} entity with unique_id {unique_id}"
    return entity_id


def _state(hass, platform: str, unique_id: str):
    return hass.states.get(_entity_id(hass, platform, unique_id))


async def test_sensor_values(hass, setup_integration):
    assert float(_state(hass, "sensor", "thessla_sensor_10_16").state) == 1.1   # outside
    assert float(_state(hass, "sensor", "thessla_sensor_10_17").state) == 23.6  # supply
    assert float(_state(hass, "sensor", "thessla_sensor_10_18").state) == 25.6  # exhaust
    assert float(_state(hass, "sensor", "thessla_sensor_10_22").state) == 21.5  # PCB
    assert float(_state(hass, "sensor", "thessla_sensor_10_256").state) == 240  # supply flow
    assert float(_state(hass, "sensor", "thessla_sensor_10_4210").state) == 60  # manual speed


async def test_computed_sensors(hass, setup_integration):
    # (23.6 - 1.1) / (25.6 - 1.1) * 100
    assert float(_state(hass, "sensor", "thessla_efficiency_10").state) == pytest.approx(91.8, abs=0.1)
    # 0.000335 * 240 * (23.6 - 1.1)
    assert float(_state(hass, "sensor", "thessla_recovery_power_10").state) == pytest.approx(1.809, abs=0.001)
    # no power sensor configured
    assert _state(hass, "sensor", "thessla_cop_10").state == "unavailable"


async def test_binary_sensors(hass, setup_integration):
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_11").state == "on"    # coil 11
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_9").state == "off"    # coil 9
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_8192").state == "off"  # alarm = 0
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_4320").state == "on"   # bypass, on_value 0
    assert _state(hass, "binary_sensor", "thessla_binary_sensor_10_4704").state == "on"   # ERV, on_value 0


async def test_select_states(hass, setup_integration):
    assert _state(hass, "select", "thessla_select_10_4224").state == "Brak trybu"
    assert _state(hass, "select", "thessla_sezon_select_10_4209").state == "Zima"
    assert _state(hass, "select", "thessla_erv_select_10_4711").state == "ERV tryb 2"
    assert _state(hass, "select", "thessla_komfort_select_10_4304").state == "EKO"


@pytest.mark.parametrize(
    ("unique_id", "service", "expected_write"),
    [
        ("thessla_switch_10_4387", "turn_off", (4387, 0)),
        ("thessla_switch_10_4387", "turn_on", (4387, 1)),
        ("thessla_switch_10_4320", "turn_on", (4320, 0)),
        ("thessla_switch_10_4320", "turn_off", (4320, 1)),
        ("thessla_switch_10_4208", "turn_on", (4208, 0)),
        ("thessla_switch_10_4208", "turn_off", (4208, 1)),
    ],
)
async def test_switch_writes(hass, setup_integration, fake_unit, unique_id, service, expected_write):
    await hass.services.async_call(
        "switch", service, {"entity_id": _entity_id(hass, "switch", unique_id)}, blocking=True
    )
    assert fake_unit.writes == [expected_write]


async def test_number_writes_speed(hass, setup_integration, fake_unit):
    await hass.services.async_call(
        "number", "set_value",
        {"entity_id": _entity_id(hass, "number", "thessla_number_10_4210"), "value": 75},
        blocking=True,
    )
    assert fake_unit.writes == [(4210, 75)]


@pytest.mark.parametrize(
    ("unique_id", "option", "expected_write"),
    [
        ("thessla_select_10_4224", "Kominek", (4224, 2)),
        ("thessla_select_10_4224", "Wietrzenie", (4224, 7)),
        ("thessla_select_10_4224", "Okna", (4224, 10)),
        ("thessla_select_10_4224", "Pusty Dom", (4224, 11)),
        ("thessla_sezon_select_10_4209", "Lato", (4209, 0)),
        ("thessla_erv_select_10_4711", "ERV nieaktywny", (4711, 0)),
        ("thessla_komfort_select_10_4304", "KOMFORT", (4304, 1)),
    ],
)
async def test_select_writes(hass, setup_integration, fake_unit, unique_id, option, expected_write):
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": _entity_id(hass, "select", unique_id), "option": option},
        blocking=True,
    )
    assert fake_unit.writes == [expected_write]
