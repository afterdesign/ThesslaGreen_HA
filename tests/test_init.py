"""Setup, entity set and device info."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.thessla_green.const import DOMAIN

from .conftest import SLAVE

# The entity set users already have. Removing or changing any of these breaks their
# dashboards and history.
ORIGINAL_UNIQUE_IDS = {
    # sensor
    "thessla_sensor_10_16", "thessla_sensor_10_17", "thessla_sensor_10_18",
    "thessla_sensor_10_19", "thessla_sensor_10_22", "thessla_sensor_10_256",
    "thessla_sensor_10_257", "thessla_sensor_10_4208", "thessla_sensor_10_4210",
    "thessla_update_interval_10", "thessla_efficiency_10",
    "thessla_recovery_power_10", "thessla_cop_10",
    # switch
    "thessla_switch_10_4320", "thessla_switch_10_4387", "thessla_switch_10_4208",
    # binary_sensor
    "thessla_binary_sensor_10_9", "thessla_binary_sensor_10_11",
    "thessla_binary_sensor_10_8192", "thessla_binary_sensor_10_8193",
    "thessla_binary_sensor_10_8330", "thessla_binary_sensor_10_8331",
    "thessla_binary_sensor_10_8222", "thessla_binary_sensor_10_8223",
    "thessla_binary_sensor_10_4320", "thessla_binary_sensor_10_4192",
    "thessla_binary_sensor_10_4198", "thessla_binary_sensor_10_8208",
    "thessla_binary_sensor_10_4209", "thessla_binary_sensor_10_8444",
    "thessla_binary_sensor_10_4704",
    # select
    "thessla_select_10_4224", "thessla_sezon_select_10_4209",
    "thessla_erv_select_10_4711", "thessla_komfort_select_10_4304",
    # number
    "thessla_number_10_4210",
}

# Added later, alongside the originals.
ADDED_UNIQUE_IDS = {
    "thessla_binary_sensor_10_10",        # work confirmation output O1 (coil 10)
    "thessla_ambient_temperature_10",     # input 22, ambient temperature (TO)
    "thessla_opt_out_fan_power_10",       # coil 11 under its documented name
    "thessla_opt_comfort_status_10",      # 4305, KOMFORT status (already read before)
    "thessla_opt_erv_heater_active_10",   # 4704 (0x1260) ERV secondary heater, documented logic
    "thessla_opt_fpx_stage_10",           # 4198 (0x1066) FPX stage OFF/FPX1/FPX2 (already read before)
}
OPTIONAL_UNIQUE_IDS = {
    "thessla_bypass_status_10",           # holding 4330, only when the unit has it
}
EXPECTED_UNIQUE_IDS = ORIGINAL_UNIQUE_IDS | ADDED_UNIQUE_IDS | OPTIONAL_UNIQUE_IDS


def _device(hass, entry):
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1
    device = devices[0]
    assert (DOMAIN, f"{SLAVE}") in device.identifiers
    return device


async def test_setup_creates_expected_entities(hass, setup_integration):
    entry = setup_integration
    assert entry.state is ConfigEntryState.LOADED

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert EXPECTED_UNIQUE_IDS <= {e.unique_id for e in entities}


async def test_device_info_includes_firmware_and_serial(hass, setup_integration):
    device = _device(hass, setup_integration)
    assert device.name == "Rekuperator Thessla"
    assert device.manufacturer == "Thessla Green"
    assert device.model == "Modbus Rekuperator"
    assert device.sw_version == "4.87.2"
    assert device.serial_number == "46b3 6a1e 0000"


async def test_unit_without_identity_registers_works_as_before(
    hass, fake_unit, config_entry
):
    """Units without firmware/serial/bypass-status registers keep the original entities."""
    fake_unit.make_minimal()

    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert config_entry.state is ConfigEntryState.LOADED
    entities = er.async_entries_for_config_entry(er.async_get(hass), config_entry.entry_id)
    assert {e.unique_id for e in entities} == ORIGINAL_UNIQUE_IDS | ADDED_UNIQUE_IDS

    device = _device(hass, config_entry)
    assert device.sw_version is None
    assert device.serial_number is None
    assert device.model == "Modbus Rekuperator"


async def test_full_unit_adds_optional_entities_without_touching_originals(hass, setup_integration):
    entities = er.async_entries_for_config_entry(er.async_get(hass), setup_integration.entry_id)
    ids = {e.unique_id for e in entities}
    assert EXPECTED_UNIQUE_IDS <= ids
    optional = {i for i in ids - EXPECTED_UNIQUE_IDS}
    assert all(i.startswith("thessla_opt_") for i in optional)
    # 2 seasons x 7 days x 4 segments x (start, intensity, temperature) + 14 airing times
    assert len([i for i in optional if i.startswith("thessla_opt_schedule_")]) == 168
    assert len([i for i in optional if i.startswith(("thessla_opt_airing_summer_", "thessla_opt_airing_winter_"))]) == 14


async def test_serial_all_zero_is_not_set(hass, fake_unit, config_entry):
    for address in range(0x0018, 0x001E):
        fake_unit.input[address] = 0

    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    device = _device(hass, config_entry)
    assert device.sw_version == "4.87.2"
    assert device.serial_number is None


async def test_setup_fails_when_unit_unreachable(hass, fake_unit, config_entry):
    fake_unit.reachable = False

    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR


async def test_unload(hass, setup_integration):
    entry = setup_integration
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
