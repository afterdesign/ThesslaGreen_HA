import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Dict

from pymodbus.client import AsyncModbusTcpClient

from .optional_registers import OPTIONAL_BLOCKS, SLOW_EVERY

_LOGGER = logging.getLogger(__name__)


@dataclass
class ControllerData:
    holding: Dict[int, int] = field(default_factory=dict)
    input: Dict[int, int] = field(default_factory=dict)
    coil: Dict[int, bool] = field(default_factory=dict)
    update_interval: float = 0.0
    discrete: Dict[int, bool] = field(default_factory=dict)


class ControllerException(Exception):
    def __init__(self, message):
        super().__init__(message)


class ThesslaGreenModbusController:

    def __init__(self, host: str, port: int, slave_id: int, update_interval: int = 30):
        self._host = host
        self._port = port
        self._slave = slave_id
        self._update_interval = update_interval

        self._client = AsyncModbusTcpClient(
            host=self._host,
            port=self._port,
            reconnect_delay=1,
            reconnect_delay_max=300,
            retries=10,
        )
        self._controller_lock = asyncio.Lock()

        self._last_update_timestamp: float = 0
        self._last_update_interval: float = 0

        self._holding_blocks = [
            (256, 2), (4192, 2), (4198, 1), (4208, 3), (4210, 1),
            (4224, 1), (4320, 1), (4387, 1),
            (8192, 2), (8208, 1), (8222, 2), (8330, 2), (4704, 1), (4711, 1), (8444, 1), (4304, 2)
        ]
        self._input_blocks = [(16, 4), (22, 1)]
        self._coil_blocks = [(9, 3)]
        # Read best-effort: a unit that doesn't have these registers keeps working,
        # the values are just absent from the data. See optional_registers.py.
        self._optional_blocks = OPTIONAL_BLOCKS
        self._slow_cache: dict[str, dict[int, int | bool]] = {}
        self._cycle = 0
        self._force_slow = True
        self._dead_blocks: set[tuple[str, int, int]] = set()
        self._partial_blocks: dict[tuple[str, int, int], list[int]] = {}

    async def stop(self):
        async with self._controller_lock:
            _LOGGER.info("Stopping Modbus controller for %s:%d", self._host, self._port)
            self._client.close()

    async def fetch_data(self) -> ControllerData:
        async with self._controller_lock:
            await self._ensure_connected()

            data_holding: dict[int, int] = {}
            data_input: dict[int, int] = {}
            data_coil: dict[int, bool] = {}

            now = time.time()
            if self._last_update_timestamp:
                self._last_update_interval = now - self._last_update_timestamp
                _LOGGER.debug("Time since last update: %.2f seconds", self._last_update_interval)
            self._last_update_timestamp = now

            _LOGGER.debug("Reading all register blocks for slave %d", self._slave)

            # Read holding registers
            for start, count in self._holding_blocks:
                try:
                    result = await self._client.read_holding_registers(address=start, count=count,
                                                                       device_id=self._slave)
                    if result.isError():
                        raise ControllerException(f"Error reading holding registers {start}-{start + count - 1}")
                    for i, val in enumerate(result.registers):
                        data_holding[start + i] = val
                    _LOGGER.debug("Holding registers %d-%d read: %s", start, start + count - 1, result.registers)
                except Exception as e:
                    raise ControllerException(
                        f"Exception reading holding registers {start}-{start + count - 1}: {e}") from e

            # Read input registers
            for start, count in self._input_blocks:
                try:
                    result = await self._client.read_input_registers(address=start, count=count, device_id=self._slave)
                    if result.isError():
                        raise ControllerException(f"Error reading input registers {start}-{start + count - 1}")
                    for i, val in enumerate(result.registers):
                        data_input[start + i] = val
                    _LOGGER.debug("Input registers %d-%d read: %s", start, start + count - 1, result.registers)
                except Exception as e:
                    raise ControllerException(
                        f"Exception reading input registers {start}-{start + count - 1}: {e}") from e

            # Read coils
            for start, count in self._coil_blocks:
                try:
                    result = await self._client.read_coils(address=start, count=count, device_id=self._slave)
                    if result.isError():
                        raise ControllerException(f"Error reading coils {start}-{start + count - 1}")
                    for i, val in enumerate(result.bits):
                        data_coil[start + i] = bool(val)
                    _LOGGER.debug("Coils %d-%d read: %s", start, start + count - 1, result.bits)
                except Exception as e:
                    raise ControllerException(f"Exception reading coils {start}-{start + count - 1}: {e}") from e

            # Optional registers (never fail the update). Slow blocks (settings, schedule)
            # are read on the first update, every SLOW_EVERY updates and after a write;
            # in between their last values are reused.
            data = {"holding": data_holding, "input": data_input, "coil": data_coil, "discrete": {}}
            read_slow = self._force_slow or self._cycle % SLOW_EVERY == 0
            self._cycle += 1
            if read_slow:
                self._force_slow = False
            for table, start, count, slow in self._optional_blocks:
                if slow and not read_slow:
                    continue
                values = await self._read_optional(table, start, count, data[table])
                if slow:
                    # keep the last known values if a block times out
                    self._slow_cache.setdefault(table, {}).update(values)
                else:
                    for address, val in values.items():
                        data[table].setdefault(address, val)
            for table, values in self._slow_cache.items():
                for address, val in values.items():
                    data[table].setdefault(address, val)

            return ControllerData(
                holding=data_holding,
                input=data_input,
                coil=data_coil,
                update_interval=round(self._last_update_interval, 2),
                discrete=data["discrete"],
            )

    async def _read_optional(self, table: str, start: int, count: int, known=()) -> dict:
        """Read a block; if the unit rejects it, fall back to single registers. Never raises.

        Only explicit Modbus error responses ("no such register") are remembered. A timeout
        or connection problem just skips the block for this update and it is tried again later.
        """
        REJECTED = object()

        async def read(address: int, n: int):
            try:
                if table == "holding":
                    r = await self._client.read_holding_registers(address=address, count=n, device_id=self._slave)
                elif table == "input":
                    r = await self._client.read_input_registers(address=address, count=n, device_id=self._slave)
                elif table == "coil":
                    r = await self._client.read_coils(address=address, count=n, device_id=self._slave)
                else:
                    r = await self._client.read_discrete_inputs(address=address, count=n, device_id=self._slave)
                if r.isError():
                    return REJECTED
                if table in ("coil", "discrete"):
                    return [bool(b) for b in r.bits[:n]]
                return list(r.registers)
            except Exception as e:
                _LOGGER.debug("Optional %s %d-%d not read: %s", table, address, address + n - 1, e)
                return None

        block = (table, start, count)
        if block in self._dead_blocks:
            return {}
        if block in self._partial_blocks:
            # Block with gaps: only ask for the registers that answered before.
            addresses = self._partial_blocks[block]
        else:
            values = await read(start, count)
            if values is None:
                return {}  # timeout / connection problem: try again next update
            if values is not REJECTED:
                return {start + i: v for i, v in enumerate(values)}
            # Registers the integration already reads are skipped here.
            addresses = [a for a in range(start, start + count) if a not in known] if count > 1 else []
        result = {}
        for address in addresses:
            single = await read(address, 1)
            if single is None:
                return result  # timeout: don't draw conclusions from a half-read block
            if single is not REJECTED:
                result[address] = single[0]
        if block not in self._partial_blocks:
            if result:
                self._partial_blocks[block] = sorted(result)
            else:
                # The unit doesn't have this block at all: stop asking until the next restart.
                self._dead_blocks.add(block)
        return result

    def register_supported(self, table: str, address: int, data: ControllerData) -> bool:
        """False only if the unit explicitly rejected the register; a timeout counts as supported."""
        if address in getattr(data, table):
            return True
        for block in ((t, s, n) for t, s, n, _ in self._optional_blocks if t == table and s <= address < s + n):
            if block in self._dead_blocks:
                return False
            if block in self._partial_blocks and address not in self._partial_blocks[block]:
                return False
            return True
        return False

    async def read_device_info(self) -> Dict[str, str]:
        """Best-effort read of firmware version and serial number.

        Returns only the fields the device answered for; never raises, so units
        that do not expose these registers keep working as before.
        """
        info: Dict[str, str] = {}
        async with self._controller_lock:
            try:
                await self._ensure_connected()
            except Exception as e:
                _LOGGER.debug("Device info: connection failed: %s", e)
                return info

            async def read_input(address: int, count: int):
                try:
                    result = await self._client.read_input_registers(
                        address=address, count=count, device_id=self._slave
                    )
                    if result.isError():
                        return None
                    return result.registers
                except Exception as e:
                    _LOGGER.debug("Device info: reading input %d-%d failed: %s", address, address + count - 1, e)
                    return None

            # VERSION_MAJOR (0x0000), VERSION_MINOR (0x0001), VERSION_PATCH (0x0004)
            major_minor = await read_input(0x0000, 2)
            patch = await read_input(0x0004, 1)
            if major_minor and patch:
                info["sw_version"] = f"{major_minor[0]}.{major_minor[1]}.{patch[0]}"

            # SERIAL_NUMBER_1..6 (0x0018-0x001D), one byte per register, shown as "xxxx xxxx xxxx"
            serial = await read_input(0x0018, 6)
            if serial and any(serial):
                hex_str = "".join(f"{v & 0xFF:02x}" for v in serial)
                info["serial_number"] = " ".join(hex_str[i:i + 4] for i in range(0, len(hex_str), 4))

        _LOGGER.debug("Device info read: %s", info)
        return info

    async def write_register(self, address: int, value: int) -> bool:
        async with self._controller_lock:
            await self._ensure_connected()

            try:
                _LOGGER.debug("Writing register %d = %s (slave=%d)", address, value, self._slave)
                result = await self._client.write_register(address=address, value=value, device_id=self._slave)
                if result.isError():
                    raise ControllerException(f"Failed to write register {address} with value {value}")
                _LOGGER.info("Successfully wrote register %d = %s", address, value)
                self._force_slow = True
                return True
            except Exception as e:
                raise ControllerException(f"Exception writing register {address} = {value}: {e}") from e

    async def write_registers(self, address: int, values: list[int]) -> bool:
        """Write several consecutive holding registers in one request (e.g. the clock)."""
        async with self._controller_lock:
            await self._ensure_connected()
            try:
                result = await self._client.write_registers(address=address, values=values, device_id=self._slave)
                if result.isError():
                    raise ControllerException(f"Failed to write registers {address}: {values}")
                self._force_slow = True
                return True
            except Exception as e:
                raise ControllerException(f"Exception writing registers {address} = {values}: {e}") from e

    async def _ensure_connected(self):
        if self._client.connected:
            return

        _LOGGER.info("Attempting connection to Modbus server %s:%d", self._host, self._port)
        try:
            if await self._client.connect():
                _LOGGER.info("Successfully connected to Modbus server %s:%d", self._host, self._port)
                return
        except Exception as e:
            raise ControllerException(f"Exception during Modbus connection to {self._host}:{self._port}: {e}") from e

        raise ControllerException(f"Failed to connect to Modbus server {self._host}:{self._port}")
