"""Optional registers from the Thessla AirPack Home Modbus table (MODBUS_USER_AirPack_Home_06.2021.01).

Everything here is read best-effort: a unit that doesn't answer a register simply
doesn't get the entity. The original registers and entities are untouched.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Settings and schedule are read on the first update, every SLOW_EVERY updates and after a write.
SLOW_EVERY = 10

# (table, start, count, slow). At most 16 registers per request (Thessla limit).
OPTIONAL_BLOCKS: list[tuple[str, int, int, bool]] = [
    # --- status, every update ---
    ("holding", 0x10EA, 1, False),   # bypassMode
    ("input", 0x0002, 2, False),     # day_of_week, period
    ("input", 0x0014, 2, False),     # duct_supply_temperature, gwc_temperature
    ("input", 0x010F, 7, False),     # constant flow, setpoints, min/max intensity
    ("input", 0x012A, 1, False),     # water_removal_active (HEWR)
    ("holding", 0x0500, 4, False),   # DAC fan/heater/cooler control voltages
    ("holding", 0x10A7, 1, False),   # gwcMode
    ("holding", 0x10AF, 1, False),   # gwcRegenFlag
    ("holding", 0x1120, 1, False),   # stopAhuCode
    ("holding", 0x1FFE, 1, False),   # requiredTemp (KOMFORT)
    ("holding", 0x2000, 16, False),  # alarms S1..S15
    ("holding", 0x2010, 16, False),  # alarms S16..S31
    ("holding", 0x2020, 1, False),   # alarm S32
    ("holding", 0x2063, 10, False),  # alarms E99..E108
    ("holding", 0x208C, 12, False),  # alarms E140..E151 (AirPack4)
    ("holding", 0x2098, 6, False),   # alarms E152, E156, E157
    ("holding", 0x20C6, 6, False),   # alarms E196..E203
    ("holding", 0x20F9, 4, False),   # alarms E249..E252
    ("coil", 0x0005, 11, False),     # relay outputs
    ("discrete", 0x0000, 22, False), # digital inputs
    # --- settings, slow ---
    ("holding", 0x0000, 4, True),    # controller clock
    ("input", 0x000E, 2, True),      # firmware compilation date
    ("holding", 0x00F0, 2, True),    # CF/TG-02 and Expansion module versions
    ("holding", 0x1015, 4, True),    # max intensities (calibration)
    ("holding", 0x1073, 9, True),    # temporary/manual setpoints, AirS gears, manual airing time
    ("holding", 0x1082, 14, True),   # special function intensities and times
    ("holding", 0x1094, 2, True),    # filter check day/time
    ("holding", 0x10A0, 15, True),   # GWC settings
    ("holding", 0x10E1, 3, True),    # bypass temperatures
    ("holding", 0x10EB, 3, True),    # bypass mode and coefficients
    ("holding", 0x1102, 4, True),    # nominal air flows (calibration)
    ("holding", 0x1FD0, 8, True),    # device name
    ("holding", 0x1FFF, 1, True),    # filter type
    ("holding", 0x1182, 2, True),    # filter wear % (AirPack4)
    ("holding", 0x1234, 3, True),    # filter change dates (AirPack4)
    # --- weekly schedule, slow ---
    ("holding", 0x0010, 16, True), ("holding", 0x0020, 16, True), ("holding", 0x0030, 16, True),
    ("holding", 0x0040, 16, True), ("holding", 0x0050, 16, True), ("holding", 0x0060, 16, True),
    ("holding", 0x0070, 16, True),
    ("holding", 0x0080, 16, True), ("holding", 0x0090, 16, True), ("holding", 0x00A0, 16, True),
    ("holding", 0x00B0, 5, True),
]

DAYS = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"]
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
CFG = "config"
DIAG = "diagnostic"


@dataclass(frozen=True)
class SensorDef:
    key: str
    name: str
    table: str
    address: int
    scale: float = 1
    precision: int = 0
    unit: str | None = None
    icon: str | None = None
    invalid: int | None = None
    options: dict[int, str] | None = None   # enum sensor
    kind: str = "value"                     # value | version_hex | compile | clock | ascii | date_packed
    category: str | None = None


@dataclass(frozen=True)
class BinaryDef:
    key: str
    name: str
    table: str
    address: int
    category: str | None = DIAG
    device_class: str | None = None
    icon: str | None = None


@dataclass(frozen=True)
class NumberDef:
    key: str
    name: str
    address: int
    min: float
    max: float
    step: float = 1
    scale: float = 1
    unit: str | None = None
    byte: str | None = None    # None = whole register, "hi"/"lo" = one byte of [AATT]
    icon: str | None = None
    category: str | None = CFG


@dataclass(frozen=True)
class SelectDef:
    key: str
    name: str
    address: int
    options: dict[int, str] = field(default_factory=dict)
    icon: str | None = None


@dataclass(frozen=True)
class SwitchDef:
    key: str
    name: str
    address: int
    on_value: int
    off_value: int
    icon: str | None = None


@dataclass(frozen=True)
class TimeDef:
    key: str
    name: str
    address: int
    disabled_raw: int | None = None   # value meaning "segment/airing off"
    icon: str | None = None


TEMP = "°C"
PCT = "%"

SENSORS: list[SensorDef] = [
    SensorDef("duct_supply_temperature", "Temperatura za nagrzewnicą kanałową (TN2)", "input", 0x0014, 0.1, 1, TEMP, "mdi:thermometer", invalid=0x8000),
    SensorDef("gwc_temperature", "Temperatura przed GWC (TZ3)", "input", 0x0015, 0.1, 1, TEMP, "mdi:thermometer", invalid=0x8000),
    SensorDef("current_day", "Harmonogram - bieżący dzień", "input", 0x0002, options=dict(enumerate(DAYS)), icon="mdi:calendar-week", category=DIAG),
    SensorDef("current_period", "Harmonogram - bieżący odcinek", "input", 0x0003, options={0: "1", 1: "2", 2: "3", 3: "4"}, icon="mdi:timeline-clock", category=DIAG),
    SensorDef("supply_percentage", "Zadana intensywność nawiewu", "input", 0x0110, unit=PCT, icon="mdi:fan-chevron-down"),
    SensorDef("exhaust_percentage", "Zadana intensywność wywiewu", "input", 0x0111, unit=PCT, icon="mdi:fan-chevron-up"),
    SensorDef("supply_flowrate", "Zadany strumień nawiewu", "input", 0x0112, unit="m3/h", icon="mdi:fan-chevron-down"),
    SensorDef("exhaust_flowrate", "Zadany strumień wywiewu", "input", 0x0113, unit="m3/h", icon="mdi:fan-chevron-up"),
    SensorDef("min_percentage", "Minimalna intensywność", "input", 0x0114, unit=PCT, icon="mdi:speedometer-slow", category=DIAG),
    SensorDef("max_percentage", "Maksymalna intensywność", "input", 0x0115, unit=PCT, icon="mdi:speedometer", category=DIAG),
    SensorDef("dac_supply", "Napięcie sterujące wentylatorem nawiewnym", "holding", 0x0500, 0.00244, 2, "V", "mdi:sine-wave", category=DIAG),
    SensorDef("dac_exhaust", "Napięcie sterujące wentylatorem wywiewnym", "holding", 0x0501, 0.00244, 2, "V", "mdi:sine-wave", category=DIAG),
    SensorDef("dac_heater", "Napięcie sterujące nagrzewnicą kanałową", "holding", 0x0502, 0.00244, 2, "V", "mdi:sine-wave", category=DIAG),
    SensorDef("dac_cooler", "Napięcie sterujące chłodnicą kanałową", "holding", 0x0503, 0.00244, 2, "V", "mdi:sine-wave", category=DIAG),
    SensorDef("gwc_mode", "GWC status", "holding", 0x10A7, options={0: "nieaktywny", 1: "zima", 2: "lato"}, icon="mdi:earth"),
    SensorDef("stop_code", "Kod alarmu zatrzymującego", "holding", 0x1120, icon="mdi:alert-octagon", category=DIAG),
    SensorDef("required_temp", "Temperatura zadana KOMFORT", "holding", 0x1FFE, 0.5, 1, TEMP, "mdi:thermometer-check"),
    # 0x1066 antifreezStage: 0 OFF, 1 FPX1, 2 FPX2 (the original "FPX tryb" binary sensor can only say on/off)
    SensorDef("fpx_stage", "FPX stopień", "holding", 0x1066, options={0: "OFF", 1: "FPX1", 2: "FPX2"}, icon="mdi:snowflake-alert"),
    SensorDef("comfort_status", "KOMFORT status", "holding", 0x10D1, options={0: "nieaktywny", 1: "grzanie", 2: "chłodzenie"}, icon="mdi:sofa"),
    SensorDef("clock", "Zegar centrali", "holding", 0x0000, kind="clock", icon="mdi:clock-outline", category=DIAG),
    SensorDef("firmware_build", "Data kompilacji firmware", "input", 0x000E, kind="compile", icon="mdi:calendar", category=DIAG),
    SensorDef("cf_version", "Wersja modułu CF / TG-02", "holding", 0x00F0, kind="version_hex", icon="mdi:chip", category=DIAG),
    SensorDef("expansion_version", "Wersja modułu Expansion", "holding", 0x00F1, kind="version_hex", icon="mdi:chip", category=DIAG),
    SensorDef("max_supply_rate", "Maks. intensywność nawiewu (kalibracja)", "holding", 0x1015, unit=PCT, category=DIAG),
    SensorDef("max_supply_rate_gwc", "Maks. intensywność nawiewu z GWC (kalibracja)", "holding", 0x1016, unit=PCT, category=DIAG),
    SensorDef("max_exhaust_rate", "Maks. intensywność wywiewu (kalibracja)", "holding", 0x1017, unit=PCT, category=DIAG),
    SensorDef("max_exhaust_rate_gwc", "Maks. intensywność wywiewu z GWC (kalibracja)", "holding", 0x1018, unit=PCT, category=DIAG),
    SensorDef("nominal_supply_flow", "Nominalny strumień nawiewu", "holding", 0x1102, unit="m3/h", icon="mdi:fan", category=DIAG),
    SensorDef("nominal_exhaust_flow", "Nominalny strumień wywiewu", "holding", 0x1103, unit="m3/h", icon="mdi:fan", category=DIAG),
    SensorDef("nominal_supply_flow_gwc", "Nominalny strumień nawiewu z GWC", "holding", 0x1104, unit="m3/h", icon="mdi:fan", category=DIAG),
    SensorDef("nominal_exhaust_flow_gwc", "Nominalny strumień wywiewu z GWC", "holding", 0x1105, unit="m3/h", icon="mdi:fan", category=DIAG),
    SensorDef("device_name", "Nazwa urządzenia", "holding", 0x1FD0, kind="ascii", icon="mdi:tag", category=DIAG),
    SensorDef("filter_wear_supply", "Zużycie filtra nawiewnego", "holding", 0x1182, unit=PCT, icon="mdi:air-filter"),
    SensorDef("filter_wear_exhaust", "Zużycie filtra wywiewnego", "holding", 0x1183, unit=PCT, icon="mdi:air-filter"),
    SensorDef("filter_date_supply", "Termin wymiany filtra nawiewnego", "holding", 0x1234, kind="date_packed", icon="mdi:calendar-alert"),
    SensorDef("filter_date_exhaust", "Termin wymiany filtra wywiewnego", "holding", 0x1236, kind="date_packed", icon="mdi:calendar-alert"),
    SensorDef("filter_type", "Typ filtrów", "holding", 0x1FFF, options={1: "presostat", 2: "filtry płaskie", 3: "CleanPad", 4: "CleanPad Pure"}, icon="mdi:air-filter"),
]

# Alarm flags (holding, 0 = none, 1 = active). Code -> description.
_ALARMS = {
    0x2002: ("S2", "Błąd komunikacji I2C"),
    0x2006: ("S6", "Zabezpieczenie termiczne FPX zadziałało maksymalną ilość razy"),
    0x2007: ("S7", "Brak kalibracji - zbyt niska temperatura zewnętrzna"),
    0x2008: ("S8", "Wymagany klucz produktu"),
    0x2009: ("S9", "Centrala zatrzymana z panelu AirS"),
    0x200A: ("S10", "Zadziałał czujnik PPOŻ"),
    0x200D: ("S13", "Centrala zatrzymana z panelu"),
    0x200E: ("S14", "Zabezpieczenie przeciwzamrożeniowe nagrzewnicy wodnej - maks. ilość razy"),
    0x200F: ("S15", "Zabezpieczenie przeciwzamrożeniowe nagrzewnicy wodnej nieskuteczne"),
    0x2011: ("S17", "Niewymienione filtry (presostat)"),
    0x2013: ("S19", "Niewymienione filtry (bez presostatu)"),
    0x2014: ("S20", "Niewymieniony filtr kanałowy"),
    0x2016: ("S22", "Nie zadziałało zabezpieczenie przeciwzamrożeniowe FPX"),
    0x2017: ("S23", "Uszkodzony czujnik na wlocie do wymiennika"),
    0x2018: ("S24", "Uszkodzony czujnik za nagrzewnicą wodną"),
    0x2019: ("S25", "Uszkodzony czujnik temperatury zewnętrznej"),
    0x201A: ("S26", "Uszkodzone czujniki temperatury zewnętrznej i GWC"),
    0x201C: ("S28", "Awaria układu sterowania nagrzewnicy wtórnej"),
    0x201D: ("S29", "Zbyt wysoka temperatura przed rekuperatorem"),
    0x2020: ("S32", "Brak komunikacji z modułem TG-02"),
    0x2063: ("E99", "Wymagany klucz produktu"),
    0x2064: ("E100", "Brak odczytu czujnika czerpni (TZ1)"),
    0x2065: ("E101", "Brak odczytu czujnika nawiewu (TN1)"),
    0x2066: ("E102", "Brak odczytu czujnika wywiewu (TP)"),
    0x2067: ("E103", "Brak odczytu czujnika FPX (TZ2)"),
    0x2068: ("E104", "Brak odczytu czujnika otoczenia (TO)"),
    0x2069: ("E105", "Brak odczytu czujnika za wymiennikiem kanałowym (TN2)"),
    0x206A: ("E106", "Brak odczytu czujnika GWC (TZ3)"),
    0x206C: ("E108", "Brak odczytu czujnika za wymiennikiem (TW)"),
    0x208C: ("E140", "Awaria czujnika CF filtra nawiewnego"),
    0x208D: ("E141", "Awaria czujnika CF filtra wywiewnego"),
    0x208E: ("F142", "Brak filtra nawiewnego"),
    0x208F: ("F143", "Brak filtra wywiewnego"),
    0x2090: ("E144", "Błąd utrzymania przepływu - wentylator nawiewny"),
    0x2091: ("E145", "Błąd utrzymania przepływu - wentylator wywiewny"),
    0x2092: ("F146", "Konieczna wymiana filtra nawiewnego"),
    0x2093: ("F147", "Konieczna wymiana filtra wywiewnego"),
    0x2094: ("E148", "Zużycie filtra nawiewnego powyżej granicy"),
    0x2095: ("E149", "Zużycie filtra wywiewnego powyżej granicy"),
    0x2096: ("E150", "Konieczna wymiana filtra nawiewnego"),
    0x2097: ("E151", "Konieczna wymiana filtra wywiewnego"),
    0x2098: ("E152", "Temperatura wywiewu wyższa od maksymalnej"),
    0x209C: ("E156", "Upłynął czas użytkowania filtra nawiewnego"),
    0x209D: ("E157", "Upłynął czas użytkowania filtra wywiewnego"),
    0x20C6: ("E196-E199", "Regulacja instalacji / brak komunikacji z CF"),
    0x20C8: ("E200", "Zabezpieczenie termiczne nagrzewnicy elektrycznej w centrali"),
    0x20C9: ("E201", "Zabezpieczenie termiczne nagrzewnicy elektrycznej w kanale"),
    0x20CA: ("E202", "Awaria układu sterowania nagrzewnicy wtórnej"),
    0x20CB: ("E203", "Awaria układu sterowania nagrzewnicy wtórnej"),
    0x20F9: ("E249", "Brak komunikacji z modułem Expansion"),
    0x20FA: ("E250", "Wymiana filtrów (bez presostatu)"),
    0x20FB: ("E251", "Wymiana filtra kanałowego"),
}

BINARY_SENSORS: list[BinaryDef] = [
    BinaryDef(f"alarm_{code.lower().replace('-', '_')}", f"Alarm {code} - {desc}", "holding", address, device_class="problem")
    for address, (code, desc) in _ALARMS.items()
] + [
    BinaryDef("constant_flow_active", "Constant Flow aktywny", "input", 0x010F, category=None, icon="mdi:fan-auto"),
    BinaryDef("water_removal_active", "Procedura HEWR aktywna", "input", 0x012A, category=None, icon="mdi:water-remove"),
    # 0x1260 postHeater_on: 1 = ERV secondary heater working (the original "Status ERV" entity shows this inverted)
    BinaryDef("erv_heater_active", "Nagrzewnica wtórna ERV grzeje", "holding", 0x1260, category=None, device_class="heat", icon="mdi:radiator"),
    BinaryDef("gwc_regeneration", "Regeneracja GWC aktywna", "holding", 0x10AF, category=None, icon="mdi:earth"),
    # relay outputs (coils)
    BinaryDef("out_heater_pump", "Wyjście: pompa obiegowa nagrzewnicy", "coil", 0x0005, icon="mdi:pump"),
    BinaryDef("out_fan_power", "Wyjście: zasilanie wentylatorów", "coil", 0x000B, icon="mdi:fan"),
    BinaryDef("out_heating_cable", "Wyjście: kabel grzejny", "coil", 0x000C, icon="mdi:heating-coil"),
    BinaryDef("out_work_permit", "Wyjście: potwierdzenie pracy (Expansion)", "coil", 0x000D, icon="mdi:check-circle"),
    BinaryDef("out_gwc", "Wyjście: przekaźnik GWC", "coil", 0x000E, icon="mdi:earth"),
    BinaryDef("out_hood", "Wyjście: przepustnica okapu", "coil", 0x000F, icon="mdi:stove"),
    # digital inputs
    BinaryDef("in_duct_heater_protection", "Wejście: zabezpieczenie nagrzewnicy kanałowej", "discrete", 0x0000),
    BinaryDef("in_expansion", "Moduł Expansion podłączony", "discrete", 0x0001, device_class="connectivity"),
    BinaryDef("in_duct_filter", "Wejście: presostat filtra kanałowego", "discrete", 0x0003),
    BinaryDef("in_hood", "Wejście: włącznik OKAP", "discrete", 0x0004),
    BinaryDef("in_contamination", "Wejście: czujnik jakości powietrza", "discrete", 0x0005),
    BinaryDef("in_humidity", "Wejście: czujnik wilgotności", "discrete", 0x0006),
    BinaryDef("in_airing_switch", "Wejście: włącznik WIETRZENIE", "discrete", 0x0007),
    BinaryDef("in_airs_airing", "Wejście: AirS - Wietrzenie", "discrete", 0x000A),
    BinaryDef("in_airs_gear3", "Wejście: AirS - 3 bieg", "discrete", 0x000B),
    BinaryDef("in_airs_gear2", "Wejście: AirS - 2 bieg", "discrete", 0x000C),
    BinaryDef("in_airs_gear1", "Wejście: AirS - 1 bieg", "discrete", 0x000D),
    BinaryDef("in_fireplace", "Wejście: włącznik KOMINEK", "discrete", 0x000E),
    BinaryDef("in_fire_alarm", "Wejście: sygnał PPOŻ", "discrete", 0x000F),
    BinaryDef("in_filter_pressostat", "Wejście: presostat filtrów (DP1)", "discrete", 0x0012),
    BinaryDef("in_fpx_protection", "Wejście: zabezpieczenie termiczne FPX", "discrete", 0x0013),
    BinaryDef("in_empty_house", "Wejście: PUSTY DOM", "discrete", 0x0015),
]

NUMBERS: list[NumberDef] = [
    NumberDef("temporary_rate", "Intensywność - tryb chwilowy", 0x1073, 10, 100, unit=PCT, icon="mdi:fan"),
    NumberDef("manual_supply_temp", "Temperatura nawiewu - tryb manualny", 0x1074, 10, 45, 0.5, 0.5, TEMP, icon="mdi:thermometer"),
    NumberDef("temporary_supply_temp", "Temperatura nawiewu - tryb chwilowy", 0x1075, 10, 45, 0.5, 0.5, TEMP, icon="mdi:thermometer"),
    NumberDef("airs_gear1", "AirS - 1 bieg", 0x1078, 10, 45, unit=PCT, icon="mdi:fan-speed-1"),
    NumberDef("airs_gear2", "AirS - 2 bieg", 0x1079, 46, 75, unit=PCT, icon="mdi:fan-speed-2"),
    NumberDef("airs_gear3", "AirS - 3 bieg", 0x107A, 76, 100, unit=PCT, icon="mdi:fan-speed-3"),
    NumberDef("hood_supply", "OKAP - intensywność nawiewu", 0x1082, 100, 150, unit=PCT, icon="mdi:stove"),
    NumberDef("hood_exhaust", "OKAP - intensywność wywiewu", 0x1083, 100, 150, unit=PCT, icon="mdi:stove"),
    NumberDef("fireplace_diff", "KOMINEK - różnicowanie strumieni", 0x1084, 5, 50, unit=PCT, icon="mdi:fireplace"),
    NumberDef("airing_bathroom", "WIETRZENIE (łazienka) - intensywność", 0x1085, 100, 150, unit=PCT, icon="mdi:shower"),
    NumberDef("airing_rooms", "WIETRZENIE (pokoje) - intensywność", 0x1086, 100, 150, unit=PCT, icon="mdi:weather-windy"),
    NumberDef("airing_contamination", "WIETRZENIE (zanieczyszczenia) - intensywność", 0x1087, 100, 150, unit=PCT, icon="mdi:air-purifier"),
    NumberDef("empty_house_rate", "PUSTY DOM - intensywność", 0x1088, 10, 50, unit=PCT, icon="mdi:home-export-outline"),
    NumberDef("airing_rooms_time", "WIETRZENIE (pokoje) - czas", 0x1089, 1, 45, unit="min", icon="mdi:timer"),
    NumberDef("airing_bell_time", "WIETRZENIE (przeł. dzwonkowy) - czas", 0x108A, 1, 45, unit="min", icon="mdi:timer"),
    NumberDef("airing_on_delay", "WIETRZENIE (przeł. ON/OFF) - opóźnienie załączenia", 0x108B, 0, 20, unit="min", icon="mdi:timer-sand"),
    NumberDef("airing_off_delay", "WIETRZENIE (przeł. ON/OFF) - opóźnienie wyłączenia", 0x108C, 0, 20, unit="min", icon="mdi:timer-sand"),
    NumberDef("fireplace_time", "KOMINEK - czas", 0x108D, 1, 10, unit="min", icon="mdi:timer"),
    NumberDef("airing_switch_rate", "WIETRZENIE (przełącznik) - intensywność", 0x108E, 100, 150, unit=PCT, icon="mdi:weather-windy"),
    NumberDef("open_window_rate", "OTWARTE OKNA - intensywność wywiewu (101 = z trybu)", 0x108F, 10, 101, unit=PCT, icon="mdi:window-open"),
    NumberDef("gwc_min_temp", "GWC - dolny próg temperatury", 0x10A1, 0, 10, 0.5, 0.5, TEMP, icon="mdi:earth"),
    NumberDef("gwc_max_temp", "GWC - górny próg temperatury", 0x10A2, 15, 40, 0.5, 0.5, TEMP, icon="mdi:earth"),
    NumberDef("gwc_regen_period", "GWC - czas regeneracji", 0x10A8, 4, 8, unit="h", icon="mdi:timer"),
    NumberDef("gwc_delta_t", "GWC - różnica temperatur regeneracji", 0x10AA, 0, 5, 0.5, 0.5, TEMP, icon="mdi:thermometer-lines"),
    NumberDef("bypass_min_temp", "Bypass - min. temperatura zewnętrzna", 0x10E1, 5, 20, 0.5, 0.5, TEMP, icon="mdi:valve"),
    NumberDef("bypass_freeheating_temp", "Bypass - temperatura freeheating", 0x10E2, 15, 30, 0.5, 0.5, TEMP, icon="mdi:valve"),
    NumberDef("bypass_freecooling_temp", "Bypass - temperatura freecooling", 0x10E3, 15, 30, 0.5, 0.5, TEMP, icon="mdi:valve"),
    NumberDef("bypass_coef1", "Bypass - różnicowanie strumieni (tryb 2)", 0x10EC, 10, 100, unit=PCT, icon="mdi:valve"),
    NumberDef("bypass_coef2", "Bypass - intensywność nawiewu (151 = z trybu)", 0x10ED, 10, 151, unit=PCT, icon="mdi:valve"),
]

SELECTS: list[SelectDef] = [
    SelectDef("bypass_user_mode", "Bypass - tryb pracy", 0x10EB, {1: "tryb 1 - przepustnica", 2: "tryb 2 - przepustnica + różnicowanie", 3: "tryb 3 - przepustnica + wył. wywiewu"}, "mdi:valve"),
    SelectDef("gwc_regen", "GWC - regeneracja", 0x10A6, {0: "brak", 1: "dobowa", 2: "temperaturowa"}, "mdi:earth"),
    SelectDef("filter_check_day", "Kontrola filtrów - dzień", 0x1094, dict(enumerate(DAYS)), "mdi:calendar"),
]

SWITCHES: list[SwitchDef] = [
    SwitchDef("gwc_enabled", "GWC dozwolony", 0x10A0, on_value=0, off_value=1, icon="mdi:earth"),
]

TIMES: list[TimeDef] = [
    TimeDef("manual_airing_time", "Wietrzenie w trybie manualnym - start", 0x107B, disabled_raw=0x2400, icon="mdi:weather-windy"),
    TimeDef("filter_check_time", "Kontrola filtrów - godzina", 0x1095, icon="mdi:clock-outline"),
    TimeDef("gwc_regen_winter_start", "GWC - regeneracja zimą start", 0x10AB, icon="mdi:earth"),
    TimeDef("gwc_regen_winter_stop", "GWC - regeneracja zimą koniec", 0x10AC, icon="mdi:earth"),
    TimeDef("gwc_regen_summer_start", "GWC - regeneracja latem start", 0x10AD, icon="mdi:earth"),
    TimeDef("gwc_regen_summer_stop", "GWC - regeneracja latem koniec", 0x10AE, icon="mdi:earth"),
]

# --- weekly schedule ---
# start times [GGMM bcd]: summer 0x0010.., winter 0x002C.. (day*4 + segment)
# settings [AATT]: summer 0x0048.., winter 0x0064.. (AA = intensity %, TT = 2 x supply temp °C)
# airing start [GGMM bcd]: summer 0x0080 + day*4, winter 0x009C + day*4
SEGMENT_OFF = 0xA200
AIRING_OFF = 0x2400
_SEASONS = [("summer", "lato", 0x0010, 0x0048, 0x0080), ("winter", "zima", 0x002C, 0x0064, 0x009C)]

for _skey, _sname, _start, _settings, _airing in _SEASONS:
    for _d, (_dkey, _dname) in enumerate(zip(DAY_KEYS, DAYS)):
        for _seg in range(4):
            _off = _d * 4 + _seg
            _base = f"schedule_{_skey}_{_dkey}_{_seg + 1}"
            _label = f"Harmonogram {_sname} {_dname} {_seg + 1}"
            TIMES.append(TimeDef(f"{_base}_start", f"{_label} - start", _start + _off, SEGMENT_OFF, "mdi:calendar-clock"))
            NUMBERS.append(NumberDef(f"{_base}_rate", f"{_label} - intensywność", _settings + _off, 10, 100, unit=PCT, byte="hi", icon="mdi:fan"))
            NUMBERS.append(NumberDef(f"{_base}_temp", f"{_label} - temperatura", _settings + _off, 10, 45, 0.5, 0.5, TEMP, byte="lo", icon="mdi:thermometer"))
        TIMES.append(TimeDef(f"airing_{_skey}_{_dkey}", f"Wietrzenie {_sname} {_dname} - start", _airing + _d * 4, AIRING_OFF, "mdi:weather-windy"))
