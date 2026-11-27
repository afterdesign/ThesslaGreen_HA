"""Options flow: choosing the power sensor used for COP."""
from __future__ import annotations

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.thessla_green.const import DOMAIN
from custom_components.thessla_green.options_flow import DISPLAY_KEY

POWER = "sensor.recuperator_power"


def _cop_state(hass):
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "thessla_cop_10")
    return hass.states.get(entity_id)


async def test_options_flow_shows_form(hass, setup_integration):
    result = await hass.config_entries.options.async_init(setup_integration.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"


async def test_options_flow_saves_power_sensor_and_cop_uses_it(hass, setup_integration):
    entry = setup_integration
    hass.states.async_set(POWER, "50", {"unit_of_measurement": "W"})

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {DISPLAY_KEY: POWER}
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"sensor_power": POWER}

    # Applied without a restart: 0.000335 * 240 * (23.6 - 1.1) / 0.050 kW
    assert float(_cop_state(hass).state) == pytest.approx(36.18, abs=0.01)


async def test_options_flow_rejects_energy_unit(hass, setup_integration):
    hass.states.async_set(POWER, "12", {"unit_of_measurement": "kWh"})

    result = await hass.config_entries.options.async_init(setup_integration.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {DISPLAY_KEY: POWER}
    )

    assert result["type"] is FlowResultType.FORM
    assert DISPLAY_KEY in result["errors"]
    assert setup_integration.options == {}
