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
# BASE_* are the registers the integration has always read; a unit with only these
# must get exactly the original entity set.
BASE_INPUT = {
    16: 11, 17: 236, 18: 256, 19: 16,   # temperatures x0.1 °C: outside, supply, exhaust, after FPX
    22: 215,                            # ambient (shown as "PCB")
}
BASE_HOLDING = {
    256: 240, 257: 240,             # supply / exhaust flow m3/h
    4192: 0, 4193: 0, 4198: 0,      # FPX flag / mode
    4208: 0, 4209: 1, 4210: 60,     # mode, season (winter), manual speed
    4224: 0,                        # special mode
    4304: 0, 4305: 0,               # ECO/KOMFORT
    4320: 0,                        # bypass function allowed (bypassOff)
    4387: 1,                        # on/off
    4704: 0, 4711: 2,               # ERV status / mode
    8192: 0, 8193: 0, 8208: 0,      # alarm, error, FPX thermal protection
    8222: 0, 8223: 0,               # fan failures
    8330: 0, 8331: 0,               # CF failures
    8444: 0,                        # filter change
}
BASE_COILS = {9: False, 10: False, 11: True}

# Optional registers (identity, status, settings, schedule), as read from the same unit.
EXTRA_INPUT = {
    0x0000: 4, 0x0001: 87, 0x0004: 2,            # firmware 4.87.2
    0x0002: 4, 0x0003: 1,                        # schedule: Friday, segment 2
    0x000E: 8433, 0x000F: 20598,                 # firmware build
    0x0014: 0, 0x0015: 0,                        # TN2, TZ3
    0x0018: 70, 0x0019: 179, 0x001A: 106, 0x001B: 30, 0x001C: 0, 0x001D: 0,  # serial
    0x010F: 1, 0x0110: 60, 0x0111: 60, 0x0112: 240, 0x0113: 240, 0x0114: 10, 0x0115: 102,
    0x012A: 0,
}
EXTRA_HOLDING = {
    0x0000: 0x2611, 0x0001: 0x2704, 0x0002: 0x2216, 0x0003: 0x2400,   # clock 2026-11-27 22:16:24
    0x00F0: 0x001E, 0x00F1: 0,
    0x0500: 2415, 0x0501: 2932, 0x0502: 0, 0x0503: 0,
    0x1015: 109, 0x1016: 150, 0x1017: 108, 0x1018: 150,
    0x1073: 60, 0x1074: 36, 0x1075: 36, 0x1076: 0, 0x1077: 0, 0x1078: 40, 0x1079: 60, 0x107A: 100, 0x107B: 0x2352,
    **{0x1082 + i: v for i, v in enumerate([100, 100, 20, 100, 100, 100, 70, 5, 5, 0, 0, 1, 100, 101])},
    0x1094: 0, 0x1095: 0x1200,
    **{0x10A0 + i: v for i, v in enumerate([0, 10, 50, 0, 0, 80, 0, 0, 4, 4, 0, 0x0500, 0x1700, 0x1900, 0x0700, 0])},
    0x10E1: 28, 0x10E2: 38, 0x10E3: 40,
    0x10EA: 0,                                   # bypassMode
    0x10EB: 1, 0x10EC: 50, 0x10ED: 50,
    0x1102: 400, 0x1103: 400, 0x1104: 110, 0x1105: 110,
    0x1120: 0,
    **{0x1FD0 + i: 0 for i in range(8)},
    0x1FFE: 40, 0x1FFF: 4,
    **{a: 0 for a in range(0x2000, 0x2021)},
    **{a: 0 for a in range(0x2063, 0x206B)},
    0x2098: 0, **{a: 0 for a in range(0x20C6, 0x20CC)}, **{a: 0 for a in range(0x20F9, 0x20FD)},
    # AirPack4 table (08.2022): E108, E140-E151, E156/E157, filter wear and change dates
    0x206B: 0, 0x206C: 0, **{a: 0 for a in range(0x208C, 0x2098)}, 0x2099: 0, 0x209A: 0, 0x209B: 0, 0x209C: 0, 0x209D: 0,
    0x1182: 10, 0x1183: 63, 0x1234: 14631, 0x1235: 0, 0x1236: 14100,
    # schedule start times [GGMM]: 06:00, 08:00, 16:00, 22:00; summer Sunday segments 3-4 off
    **{0x0010 + i: [0x0600, 0x0800, 0x1600, 0x2200][i % 4] for i in range(56)},
    0x002A: 0xA200, 0x002B: 0xA200,
    # schedule settings [AATT]: 60 %, 20 °C
    **{0x0048 + i: 0x3C28 for i in range(56)},
    # airing start, every 4th register (the ones in between don't exist): 17:45
    **{0x0080 + d * 4: 0x1745 for d in range(7)},
    **{0x009C + d * 4: 0x1745 for d in range(7)},
}
EXTRA_COILS = {5: False, 6: True, 7: False, 8: False, 12: False, 13: False, 14: False, 15: False}
EXTRA_DISCRETE = {a: v for a, v in enumerate([1, 0, 1, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 0])}


@dataclass
class FakeUnit:
    """State of the simulated recuperator."""

    input: dict[int, int] = field(default_factory=lambda: {**BASE_INPUT, **EXTRA_INPUT})
    holding: dict[int, int] = field(default_factory=lambda: {**BASE_HOLDING, **EXTRA_HOLDING})
    coil: dict[int, bool] = field(default_factory=lambda: {**BASE_COILS, **EXTRA_COILS})
    discrete: dict[int, bool] = field(default_factory=lambda: dict(EXTRA_DISCRETE))
    reachable: bool = True
    writes: list[tuple[int, int]] = field(default_factory=list)
    reads: int = 0
    timeouts: set = field(default_factory=set)   # {(table, address)}: next read raises TimeoutError

    def make_minimal(self):
        """Only the registers the integration has always read."""
        self.input = dict(BASE_INPUT)
        self.holding = dict(BASE_HOLDING)
        self.coil = dict(BASE_COILS)
        self.discrete = {}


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
        self.unit.reads += 1
        name = {id(self.unit.holding): "holding", id(self.unit.input): "input",
                id(self.unit.coil): "coil", id(self.unit.discrete): "discrete"}[id(table)]
        if (name, address) in self.unit.timeouts:
            self.unit.timeouts.discard((name, address))
            raise TimeoutError("simulated timeout")
        if device_id != SLAVE or count > 16:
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

    async def read_discrete_inputs(self, address, count, device_id):
        r = self._read(self.unit.discrete, address, count, device_id)
        return r if isinstance(r, _Result) else _Result(bits=r)

    async def write_registers(self, address, values, device_id):
        if device_id != SLAVE:
            return _Result(error=True)
        for i, value in enumerate(values):
            self.unit.writes.append((address + i, value))
            self.unit.holding[address + i] = value
        return _Result()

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
