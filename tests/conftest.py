"""Shared fixtures: a fake Thessla unit behind a fake pymodbus client."""
from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.thessla_green.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"

SLAVE = 10

# Register values taken from a real AirPack⁴ 400v (firmware 4.87.2).
DEFAULT_INPUT = {
    # firmware: VERSION_MAJOR, VERSION_MINOR, (day of week), (period), VERSION_PATCH
    0x0000: 4, 0x0001: 87, 0x0002: 4, 0x0003: 1, 0x0004: 2,
    # temperatures x0.1 °C: outside, supply, exhaust, after FPX
    16: 11, 17: 236, 18: 256, 19: 16,
    # PCB temperature
    22: 215,
    # serial number, one byte per register
    0x0018: 70, 0x0019: 179, 0x001A: 106, 0x001B: 30, 0x001C: 0, 0x001D: 0,
}
DEFAULT_HOLDING = {
    256: 240, 257: 240,             # supply / exhaust flow m3/h
    4192: 0, 4193: 0, 4198: 0,      # FPX flag / mode
    4208: 0, 4209: 1, 4210: 60,     # mode, season (winter), manual speed
    4224: 0,                        # special mode
    4304: 0, 4305: 0,               # ECO/KOMFORT
    4320: 0,                        # bypass function allowed (bypassOff)
    4330: 0,                        # bypassMode: actual bypass status (optional)
    4387: 1,                        # on/off
    4704: 0, 4711: 2,               # ERV status / mode
    8192: 0, 8193: 0, 8208: 0,      # alarm, error, FPX thermal protection
    8222: 0, 8223: 0,               # fan failures
    8330: 0, 8331: 0,               # CF failures
    8444: 0,                        # filter change
}
DEFAULT_COILS = {9: False, 10: False, 11: True}


@dataclass
class FakeUnit:
    """State of the simulated recuperator."""

    input: dict[int, int] = field(default_factory=lambda: dict(DEFAULT_INPUT))
    holding: dict[int, int] = field(default_factory=lambda: dict(DEFAULT_HOLDING))
    coil: dict[int, bool] = field(default_factory=lambda: dict(DEFAULT_COILS))
    reachable: bool = True
    writes: list[tuple[int, int]] = field(default_factory=list)


class _Result:
    def __init__(self, registers=None, bits=None, error=False):
        self.registers = registers or []
        self.bits = bits or []
        self._error = error

    def isError(self):  # noqa: N802 - pymodbus API
        return self._error


class FakeModbusClient:
    """Stands in for pymodbus.client.AsyncModbusTcpClient."""

    unit: FakeUnit

    def __init__(self, *args, **kwargs):
        self.connected = False

    async def connect(self):
        self.connected = self.unit.reachable
        return self.connected

    def close(self):
        self.connected = False

    def _read(self, table, address, count, device_id):
        if device_id != SLAVE:
            return _Result(error=True)
        addresses = range(address, address + count)
        if any(a not in table for a in addresses):
            return _Result(error=True)  # Modbus "illegal data address"
        return [table[a] for a in addresses]

    async def read_holding_registers(self, address, count, device_id):
        r = self._read(self.unit.holding, address, count, device_id)
        return r if isinstance(r, _Result) else _Result(registers=r)

    async def read_input_registers(self, address, count, device_id):
        r = self._read(self.unit.input, address, count, device_id)
        return r if isinstance(r, _Result) else _Result(registers=r)

    async def read_coils(self, address, count, device_id):
        r = self._read(self.unit.coil, address, count, device_id)
        return r if isinstance(r, _Result) else _Result(bits=r)

    async def write_register(self, address, value, device_id):
        if device_id != SLAVE:
            return _Result(error=True)
        self.unit.writes.append((address, value))
        self.unit.holding[address] = value
        return _Result()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading custom_components/ in every test."""
    yield


@pytest.fixture
def fake_unit():
    """A simulated unit; tests may tweak its registers before setup."""
    unit = FakeUnit()
    FakeModbusClient.unit = unit
    with patch(
        "custom_components.thessla_green.modbus_controller.AsyncModbusTcpClient",
        FakeModbusClient,
    ):
        yield unit


@pytest.fixture
def config_entry():
    return MockConfigEntry(
        domain=DOMAIN,
        title="Thessla Green",
        data={"host": "192.0.2.10", "port": 8899, "slave": SLAVE, "scan_interval": 30},
    )


@pytest.fixture
async def setup_integration(hass, fake_unit, config_entry):
    """Set up the integration against the fake unit."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return config_entry
