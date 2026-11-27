"""Entities for the optional registers in optional_registers.py.

An entity is created only when the unit answered its register during setup, so
units without these registers get exactly the original entity set.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import ThesslaGreenCoordinator
from .optional_registers import (
    BINARY_SENSORS, NUMBERS, SELECTS, SENSORS, SWITCHES, TIMES,
    BinaryDef, NumberDef, SelectDef, SensorDef, SwitchDef, TimeDef,
)

_LOGGER = logging.getLogger(__name__)

_CATEGORY = {"config": EntityCategory.CONFIG, "diagnostic": EntityCategory.DIAGNOSTIC, None: None}


def _table(coordinator: ThesslaGreenCoordinator, table: str) -> dict:
    return getattr(coordinator.safe_data, table)


def _present(coordinator: ThesslaGreenCoordinator, table: str, address: int) -> bool:
    """Create the entity unless the unit explicitly rejected the register."""
    return coordinator.controller.register_supported(table, address, coordinator.safe_data)


def bcd_to_time(raw: int | None, disabled_raw: int | None = None) -> time | None:
    if raw is None or raw == disabled_raw:
        return None
    digits = f"{raw:04x}"
    if not digits.isdigit():
        return None
    hour, minute = int(digits[:2]), int(digits[2:])
    if hour > 23 or minute > 59:
        return None
    return time(hour, minute)


def time_to_bcd(value: time) -> int:
    return int(f"{value.hour:02d}{value.minute:02d}", 16)


class _OptionalEntity(CoordinatorEntity[ThesslaGreenCoordinator]):
    def __init__(self, coordinator: ThesslaGreenCoordinator, slave: int, key: str, name: str,
                 icon: str | None, category: str | None) -> None:
        super().__init__(coordinator)
        self._attr_name = f"Rekuperator {name}"
        self._attr_unique_id = f"thessla_opt_{key}_{slave}"
        self._attr_icon = icon
        self._attr_entity_category = _CATEGORY[category]
        self._attr_device_info = {
            "identifiers": {(DOMAIN, f"{slave}")},
            "name": "Rekuperator Thessla",
            "manufacturer": "Thessla Green",
            "model": "Modbus Rekuperator",
        }

    async def _write(self, address: int, value: int) -> None:
        if await self.coordinator.controller.write_register(address, value):
            await self.coordinator.async_request_refresh()


# ---------------- sensor ----------------

class OptionalSensor(_OptionalEntity, SensorEntity):
    def __init__(self, coordinator, slave, d: SensorDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, d.category)
        self._d = d
        self._attr_native_unit_of_measurement = d.unit
        if d.kind == "date_packed":
            self._attr_device_class = SensorDeviceClass.DATE
        elif d.options:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(d.options.values())
        elif d.unit == "°C":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE

    def _regs(self, count: int) -> list[int] | None:
        table = _table(self.coordinator, self._d.table)
        values = [table.get(self._d.address + i) for i in range(count)]
        return None if None in values else values

    @property
    def native_value(self):
        d = self._d
        if d.kind == "clock":
            regs = self._regs(4)
            return _decode_clock(regs) if regs else None
        if d.kind == "compile":
            regs = self._regs(2)
            if not regs:
                return None
            built = datetime.combine(date(2000, 1, 1), time()) + timedelta(days=regs[0], seconds=regs[1] * 2)
            return built.strftime("%Y-%m-%d %H:%M")
        if d.kind == "ascii":
            regs = self._regs(8)
            if not regs:
                return None
            text = b"".join(r.to_bytes(2, "big") for r in regs).split(b"\x00")[0].decode("latin1").strip()
            return text or None
        raw = _table(self.coordinator, d.table).get(d.address)
        if raw is None or raw == d.invalid:
            return None
        if d.kind == "date_packed":
            return _decode_packed_date(raw)
        if d.kind == "version_hex":
            return f"{raw >> 8}.{raw & 0xFF:02d}" if raw else None
        if d.options:
            return d.options.get(raw)
        if d.invalid == 0x8000 and raw > 0x7FFF:   # signed temperature
            raw -= 0x10000
        value = raw * d.scale
        return round(value, d.precision) if d.precision else int(round(value))


def _decode_packed_date(raw: int) -> date | None:
    """Day b0-b4, month b5-b8, year-2000 b9-b15 (e.g. 0x2d62 -> 2022-11-02)."""
    try:
        return date(2000 + (raw >> 9), (raw >> 5) & 0x0F, raw & 0x1F) if raw else None
    except ValueError:
        return None


def _decode_clock(regs: list[int]) -> str | None:
    """[RRMM] [DDTT] [GGmm] [sscc], two BCD digits per byte."""
    try:
        def b(v: int) -> tuple[int, int]:
            s = f"{v:04x}"
            return int(s[:2]), int(s[2:])
        yy, mm = b(regs[0])
        dd, _dow = b(regs[1])
        hh, mi = b(regs[2])
        ss, _cs = b(regs[3])
        return datetime(2000 + yy, mm, dd, hh, mi, ss).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _encode_clock(now: datetime) -> list[int]:
    def b(a: int, c: int) -> int:
        return int(f"{a:02d}{c:02d}", 16)
    return [b(now.year % 100, now.month), b(now.day, now.weekday()), b(now.hour, now.minute), b(now.second, 0)]


# ---------------- binary_sensor ----------------

class OptionalBinarySensor(_OptionalEntity, BinarySensorEntity):
    def __init__(self, coordinator, slave, d: BinaryDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, d.category)
        self._d = d
        self._attr_device_class = d.device_class

    @property
    def is_on(self):
        raw = _table(self.coordinator, self._d.table).get(self._d.address)
        return None if raw is None else bool(raw)


# ---------------- number ----------------

class OptionalNumber(_OptionalEntity, NumberEntity):
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, slave, d: NumberDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, d.category)
        self._d = d
        self._attr_native_min_value = d.min
        self._attr_native_max_value = d.max
        self._attr_native_step = d.step
        self._attr_native_unit_of_measurement = d.unit

    @property
    def native_value(self):
        raw = self.coordinator.safe_data.holding.get(self._d.address)
        if raw is None:
            return None
        if self._d.byte == "hi":
            raw >>= 8
        elif self._d.byte == "lo":
            raw &= 0xFF
        return raw * self._d.scale

    async def async_set_native_value(self, value: float) -> None:
        raw = int(round(value / self._d.scale))
        if self._d.byte:
            current = self.coordinator.safe_data.holding.get(self._d.address)
            if current is None:
                return
            raw = (raw << 8) | (current & 0xFF) if self._d.byte == "hi" else (current & 0xFF00) | raw
        await self._write(self._d.address, raw)


# ---------------- select ----------------

class OptionalSelect(_OptionalEntity, SelectEntity):
    def __init__(self, coordinator, slave, d: SelectDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, "config")
        self._d = d
        self._attr_options = list(d.options.values())

    @property
    def current_option(self):
        return self._d.options.get(self.coordinator.safe_data.holding.get(self._d.address))

    async def async_select_option(self, option: str) -> None:
        code = next(k for k, v in self._d.options.items() if v == option)
        await self._write(self._d.address, code)


# ---------------- switch ----------------

class OptionalSwitch(_OptionalEntity, SwitchEntity):
    def __init__(self, coordinator, slave, d: SwitchDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, "config")
        self._d = d

    @property
    def is_on(self):
        raw = self.coordinator.safe_data.holding.get(self._d.address)
        return None if raw is None else raw == self._d.on_value

    async def async_turn_on(self, **kwargs) -> None:
        await self._write(self._d.address, self._d.on_value)

    async def async_turn_off(self, **kwargs) -> None:
        await self._write(self._d.address, self._d.off_value)


# ---------------- time ----------------

class OptionalTime(_OptionalEntity, TimeEntity):
    def __init__(self, coordinator, slave, d: TimeDef) -> None:
        super().__init__(coordinator, slave, d.key, d.name, d.icon, "config")
        self._d = d

    @property
    def native_value(self) -> time | None:
        return bcd_to_time(self.coordinator.safe_data.holding.get(self._d.address), self._d.disabled_raw)

    @property
    def extra_state_attributes(self):
        if self._d.disabled_raw is None:
            return None
        return {"aktywny": self.coordinator.safe_data.holding.get(self._d.address) != self._d.disabled_raw}

    async def async_set_value(self, value: time) -> None:
        await self._write(self._d.address, time_to_bcd(value))


# ---------------- button ----------------

class ClockSyncButton(_OptionalEntity, ButtonEntity):
    """Set the controller clock to Home Assistant's local time."""

    def __init__(self, coordinator, slave) -> None:
        super().__init__(coordinator, slave, "clock_sync", "Synchronizuj zegar", "mdi:clock-check", "config")

    async def async_press(self) -> None:
        if await self.coordinator.controller.write_registers(0x0000, _encode_clock(dt_util.now())):
            await self.coordinator.async_request_refresh()


class FilterChangeButton(_OptionalEntity, ButtonEntity):
    """Confirm a filter change: rewrite the current filter type, which starts a new change period."""

    def __init__(self, coordinator, slave) -> None:
        super().__init__(coordinator, slave, "filter_changed", "Filtry wymienione", "mdi:air-filter", "config")

    async def async_press(self) -> None:
        filter_type = self.coordinator.safe_data.holding.get(0x1FFF)
        if filter_type:
            await self._write(0x1FFF, filter_type)


# ---------------- factories (only for registers the unit answered) ----------------

def sensors(coordinator, slave) -> list:
    return [OptionalSensor(coordinator, slave, d) for d in SENSORS if _present(coordinator, d.table, d.address)]


def binary_sensors(coordinator, slave) -> list:
    return [OptionalBinarySensor(coordinator, slave, d) for d in BINARY_SENSORS if _present(coordinator, d.table, d.address)]


def numbers(coordinator, slave) -> list:
    return [OptionalNumber(coordinator, slave, d) for d in NUMBERS if _present(coordinator, "holding", d.address)]


def selects(coordinator, slave) -> list:
    return [OptionalSelect(coordinator, slave, d) for d in SELECTS if _present(coordinator, "holding", d.address)]


def switches(coordinator, slave) -> list:
    return [OptionalSwitch(coordinator, slave, d) for d in SWITCHES if _present(coordinator, "holding", d.address)]


def times(coordinator, slave) -> list:
    return [OptionalTime(coordinator, slave, d) for d in TIMES if _present(coordinator, "holding", d.address)]


def buttons(coordinator, slave) -> list:
    result = []
    if all(_present(coordinator, "holding", a) for a in range(0x0000, 0x0004)):
        result.append(ClockSyncButton(coordinator, slave))
    if _present(coordinator, "holding", 0x1FFF):
        result.append(FilterChangeButton(coordinator, slave))
    return result
