#!/usr/bin/env python3
"""Audit the v2 ESP32 pin map (02-firmware/v2/include/pins_v2.h).

Checks the DOIT ESP32 DevKit V1 (30-pin, WROOM-32) rules that are easy to get wrong:
strapping pins, input-only pins, flash pins, boot-time glitches on power controls, ADC1 for analog inputs, UART0,
duplicates, and that the CC1101 / I2C / buzzer pins still match the v1 panel (02-firmware/bringup/include/pins.h).
It also checks the carrier PCB's netlist (01-hardware/v2/carrier/carrier_design.py): every pin reaches its part
(directly or through its one series resistor) and the nc / USB pins stay unconnected (R10); each SOT-23 shunt
reference is drawn with its own datasheet's pinout (R11); the OVP latch can only be set by a 431 that is
really regulating, and then holds (R12); every transistor, regulator, IC and the CC1101 module is drawn with
the pin numbers of its own datasheet (R13); the CC1101 socket's pins are where EBYTE's drawing puts them (R14);
and the power stage keeps its margins against the parts' absolute maximum ratings and the Pi 4's (R15).

    python 01-hardware/v2/check_pinmap.py             # audit; exit code 1 if any rule fails
    python 01-hardware/v2/check_pinmap.py --selftest  # the rules must catch the pin errors of the earlier v2 drafts
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
V2_PINS = ROOT / "02-firmware" / "v2" / "include" / "pins_v2.h"
V1_PINS = ROOT / "02-firmware" / "bringup" / "include" / "pins.h"

DEVKIT_30PIN = {36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13, 23, 22, 1, 3, 21, 19, 18, 5, 17, 16, 4, 2, 15}
FLASH_PINS = set(range(6, 12))
INPUT_ONLY = {34, 35, 36, 39}            # no output driver, no internal pull resistors
ADC1 = {32, 33, 34, 35, 36, 39}          # ADC2 can't be read while Wi-Fi runs
STRAPPING = {0, 2, 5, 12, 15}
BOOT_ACTIVITY = {1, 3, 5, 14, 15}        # drive a signal or PWM during boot
SHARED_WITH_V1 = ("PIN_SPI_SCK", "PIN_SPI_MISO", "PIN_SPI_MOSI", "PIN_CC_CS", "PIN_CC_GDO0", "PIN_CC_GDO2",
                  "PIN_I2C_SDA", "PIN_I2C_SCL", "PIN_BUZZER")
DIRECTIONS = {"in", "out", "analog", "io", "usb", "nc"}
PIN_LINE = re.compile(r"^\s*constexpr\s+int\s+(PIN_\w+)\s*=\s*(\d+)\s*;\s*(?://\s*(?:\[([^\]]*)\])?\s*(.*))?$")


def parse(text):
    pins = []
    for number, line in enumerate(text.splitlines(), 1):
        m = PIN_LINE.match(line)
        if not m:
            continue
        tags = [t.strip() for t in m.group(3).split(",")] if m.group(3) else []
        pins.append(dict(name=m.group(1), gpio=int(m.group(2)), dir=tags[0] if tags else None, flags=set(tags[1:]),
                         note=(m.group(4) or "").strip(), line=number))
    return pins


def audit(pins, v1=None):
    """Returns (errors, warnings), each a list of (rule, message)."""
    errors, warnings = [], []
    users = {}
    for p in pins:
        users.setdefault(p["gpio"], []).append(p["name"])
    for gpio, names in sorted(users.items()):
        if len(names) > 1:
            errors.append(("R1 duplicate", f"GPIO{gpio} is used by {', '.join(names)}"))

    for p in pins:
        g, name, d, flags = p["gpio"], p["name"], p["dir"], p["flags"]
        if d not in DIRECTIONS:
            errors.append(("R0 tag", f"{name}: missing or unknown direction tag [{d}]"))
        if g in FLASH_PINS:
            errors.append(("R2 flash", f"{name}: GPIO{g} is wired to the module's SPI flash"))
        elif g not in DEVKIT_30PIN:
            errors.append(("R2 devkit", f"{name}: GPIO{g} is not broken out on the 30-pin DOIT DevKit V1"))
        if g in INPUT_ONLY and d not in ("in", "analog"):
            errors.append(("R3 input-only", f"{name}: GPIO{g} is input-only but tagged [{d}]"))
        if g == 12 and d != "nc":
            errors.append(("R4 GPIO12", f"{name}: GPIO12 selects the flash voltage at reset; leave it unconnected"))
        if g == 2 and d != "nc" and ("bootlow" not in flags or "idlehigh" in flags):
            errors.append(("R5 GPIO2", f"{name}: GPIO2 must be low or floating at reset, or serial flashing fails"))
        if "power" in flags and (g in BOOT_ACTIVITY or g in STRAPPING):
            errors.append(("R6 power glitch", f"{name}: power control on GPIO{g}, which toggles or straps at boot"))
        if "power" in flags and not flags & {"pullup", "pulldown"}:
            errors.append(("R6 power default", f"{name}: power control needs an external pull resistor so its state "
                                               "is defined while the ESP32 resets or is being flashed"))
        if d == "analog" and g not in ADC1:
            errors.append(("R7 ADC1", f"{name}: GPIO{g} is not on ADC1 (ADC2 is unusable while Wi-Fi runs)"))
        if g in (1, 3) and d != "usb":
            errors.append(("R8 UART0", f"{name}: GPIO{g} is UART0 to the DevKit's USB bridge (log, flashing)"))
        if g in (36, 39) and d == "in" and "poll" not in flags:
            warnings.append(("W1 errata 3.11", f"{name}: GPIO{g} is pulled low for ~80 ns when the ADC or Wi-Fi "
                                               "powers up; poll it instead of using an interrupt"))
        if g in INPUT_ONLY and d == "in" and "v1" not in flags and "pullup" not in flags:
            warnings.append(("W2 no pull", f"{name}: GPIO{g} has no internal pull resistor; fine only if the source "
                                           "drives both levels"))

    if v1 is not None:
        v1_by_name = {p["name"]: p["gpio"] for p in v1}
        v2_by_name = {p["name"]: p for p in pins}
        for name in SHARED_WITH_V1:
            if name not in v2_by_name:
                errors.append(("R9 v1 match", f"{name} is missing from the v2 map"))
            elif name in v1_by_name and v2_by_name[name]["gpio"] != v1_by_name[name]:
                errors.append(("R9 v1 match", f"{name}: v2 GPIO{v2_by_name[name]['gpio']} but v1 GPIO{v1_by_name[name]} "
                                              "(the CC1101 driver and decoder are reused unchanged)"))
    return errors, warnings


# The two pin maps proposed earlier in this project's v2 plan (system_plan.json history), reduced to the lines
# that were wrong. The audit must flag each one; --selftest proves it.
EARLIER_DRAFTS = {
    "draft 1: left blinker on IO35": ("R1 duplicate", """
constexpr int PIN_CC_GDO2 = 35;    // [in,v1]
constexpr int PIN_BLINK_L = 35;    // [in,pullup]
constexpr int PIN_BLINK_R = 39;    // [in,pullup]
"""),
    "draft 2: HS-CAN receive on IO2": ("R5 GPIO2", """
constexpr int PIN_CAN_RX = 2;      // [in,idlehigh]  SN65HVD230 R output idles high (recessive)
"""),
    "draft 2: power latch without a defined reset state": ("R6 power default", """
constexpr int PIN_PWR_LATCH = 27;  // [out,power]
"""),
    "Pi enable on a boot-glitching pin": ("R6 power glitch", """
constexpr int PIN_PI_EN = 14;      // [out,power,pulldown]
"""),
    "ACC sense on an ADC2 pin": ("R7 ADC1", """
constexpr int PIN_ACC_SENSE = 26;  // [analog]
"""),
    "LED on the flash-voltage strapping pin": ("R4 GPIO12", """
constexpr int PIN_LED_L = 12;      // [out]
"""),
}


def selftest():
    ok = True
    for label, (rule, text) in EARLIER_DRAFTS.items():
        errors, _ = audit(parse(text))
        caught = any(r == rule for r, _ in errors)
        print(f"  {'caught' if caught else 'MISSED'}  {label}  ->  {rule}")
        ok &= caught
    errors, _ = audit(parse(V2_PINS.read_text(encoding="utf-8")), parse(V1_PINS.read_text(encoding="utf-8")))
    print(f"  {'clean ' if not errors else 'ERRORS'}  current pins_v2.h")
    bad = check_carrier(parse(V2_PINS.read_text(encoding="utf-8")), _mutated_carrier())
    print(f"  {'caught' if bad else 'MISSED'}  carrier netlist with two GPIOs swapped")
    ok &= bool(bad)
    for label, rule, mutate in CARRIER_MUTATIONS:
        caught = any(r == rule for r, _ in check_carrier_design(_mutated_parts(mutate)))
        print(f"  {'caught' if caught else 'MISSED'}  {label}  ->  {rule}")
        ok &= caught
    for label, rule, mutate in SOCKET_MUTATIONS:
        caught = any(r == rule for r, _ in check_cc1101_socket(mutate(CC1101_SOCKET.read_text(encoding="utf-8"))))
        print(f"  {'caught' if caught else 'MISSED'}  {label}  ->  {rule}")
        ok &= caught
    design = check_carrier_design()
    print(f"  {'clean ' if not design else 'ERRORS'}  current carrier_design.py (R11-R15)")
    return ok and not errors and not design


# ---------------------------------------------------------------------- carrier netlist check
# Where each pin of pins_v2.h must end up on the carrier PCB (01-hardware/v2/carrier/carrier_design.py): the DevKit
# pin's net must reach this part pin directly or through one series resistor (the cut points).
CARRIER_ENDPOINTS = {
    "PIN_SPI_SCK": "A2.5", "PIN_SPI_MISO": "A2.7", "PIN_SPI_MOSI": "A2.6", "PIN_CC_CS": "A2.4",
    "PIN_CC_GDO0": "A2.3", "PIN_CC_GDO2": "A2.8", "PIN_I2C_SDA": "U802.15", "PIN_I2C_SCL": "U802.14",
    "PIN_BUZZER": "Q603.1", "PIN_LED_L": "Q601.1", "PIN_LED_R": "Q602.1", "PIN_BTN": "J4.1",
    "PIN_BLINK_L": "U501.4", "PIN_BLINK_R": "U502.4", "PIN_ACC_SENSE": "R518.2", "PIN_GPS_RX": "J7.3",
    "PIN_GPS_TX": "J7.2", "PIN_PI_UART_RX": "J6.2", "PIN_PI_UART_TX": "J6.3", "PIN_PI_INHIBIT": "Q201.1",
    "PIN_PI_PGOOD": "R214.2",
}
CARRIER_DIR = ROOT / "01-hardware" / "v2" / "carrier"


def _load_carrier():
    sys.path.insert(0, str(CARRIER_DIR))
    try:
        import carrier_design  # noqa: PLC0415
    finally:
        sys.path.pop(0)
    return carrier_design


def _mutated_carrier():
    import copy  # noqa: PLC0415
    cd = copy.deepcopy({"parts": _load_carrier().PARTS, "symbols": _load_carrier().CUSTOM_SYMBOLS})
    a1 = next(p for p in cd["parts"] if p["ref"] == "A1")
    a1["pins"]["8"], a1["pins"]["11"] = a1["pins"]["11"], a1["pins"]["8"]          # IO25 <-> IO14
    return cd


def check_carrier(pins, carrier=None):
    """Errors where the carrier's netlist does not wire a pins_v2.h pin to its function (or wires an nc pin)."""
    if carrier is None:
        cd = _load_carrier()
        carrier = {"parts": cd.PARTS, "symbols": cd.CUSTOM_SYMBOLS}
    parts = {p["ref"]: p for p in carrier["parts"]}
    spec = carrier["symbols"]["ESP32_DevKit_30pin"]
    gpio_pin = {}
    for entry in spec["left"] + spec["right"]:
        m = re.search(r"IO(\d+)", entry[1])
        if m:
            gpio_pin[int(m.group(1))] = entry[0]
    a1 = parts["A1"]["pins"]
    errors = []
    for p in pins:
        g, name = p["gpio"], p["name"]
        net = a1.get(gpio_pin.get(g, ""), None)
        if p["dir"] in ("nc", "usb") or name == "PIN_STATUS_LED":
            if net is not None:
                errors.append(f"{name}: GPIO{g} must stay unconnected on the carrier, but is on net {net}")
            continue
        target = CARRIER_ENDPOINTS.get(name)
        if target is None:
            errors.append(f"{name}: no expected carrier endpoint listed")
            continue
        ref, pin = target.split(".")
        tnet = parts[ref]["pins"][pin]
        reach = {net}
        for q in parts.values():                       # one series resistor (cut point)
            if q["sym"] == "Device:R" and net in q["pins"].values() and not q["dnp"]:
                reach |= set(q["pins"].values())
        if net is None or tnet not in reach:
            errors.append(f"{name}: GPIO{g} (DevKit pin {gpio_pin.get(g)}, net {net}) does not reach {target} "
                          f"(net {tnet})")
    return errors


# ---------------------------------------------------------------------- carrier part pinouts and the OVP latch
# SOT-23 shunt references come in two mirror-image pinouts, and the part number decides, not the "431" in its name.
# pin -> function, from each part's own datasheet; and the same for the KiCad symbols the generator may use.
SHUNT_REF_PINOUT = {
    "CJ431": {"1": "REF", "2": "K", "3": "A"},      # JSCJ CJ431 / CD431 datasheet rev. 2.2 p. 1 (CD431 is the mirror)
}
SHUNT_REF_SYMBOLS = {
    "Reference_Voltage:TL431DBZ": {"1": "K", "2": "REF", "3": "A"},
    "Reference_Voltage:TL432DBZ": {"1": "REF", "2": "K", "3": "A"},
}
IKA_MIN_MAX = 1.0e-3      # A: a 431's cathode bias at the knee, datasheet maximum (0.45 mA typ.)
IKA_IDLE = 0.25e-3        # A: allowance for the second 431, idling below its knee (~45 uA typ.)
VBE_HOT, VBE_COLD = 0.45, 0.75      # V: a small PNP starts to conduct at 85 C / is fully on at -20 C
BUCK_START_V = 8.0        # V: both bucks' UVLO start threshold (R207/R208, R307/R308)


def _ohms(value):
    m = re.fullmatch(r"([\d.]+)([mkM]?)", value)
    if not m:
        raise ValueError(f"not a resistance: {value}")
    return float(m.group(1)) * {"": 1.0, "m": 1e-3, "k": 1e3, "M": 1e6}[m.group(2)]


def check_carrier_design(parts=None, symbols=None, socket=None):
    """(rule, message) for each shunt reference drawn with the wrong pinout, for an OVP latch that the 431s' own
    bias current could set or that could not hold (R11, R12), for any other part drawn with pin numbers that are
    not its datasheet's (R13), a CC1101 socket that is not EBYTE's (R14) and a power stage outside its margins
    (R15)."""
    if parts is None:
        parts = _load_carrier().PARTS
    if symbols is None:
        symbols = _load_carrier().CUSTOM_SYMBOLS
    by_ref = {p["ref"]: p for p in parts}
    errors = check_part_pinouts(parts, symbols) + check_cc1101_socket(socket) + check_power_margins(parts)
    for p in parts:
        want = SHUNT_REF_PINOUT.get(p["value"])
        if want is None:
            continue
        have = SHUNT_REF_SYMBOLS.get(p["sym"])
        if have != want:
            errors.append(("R11 pinout", f"{p['ref']} ({p['value']}) is drawn as {p['sym']}, but its datasheet says "
                                         + ", ".join(f"{n} {f}" for n, f in sorted(want.items()))))
            continue
        net = {f: p["pins"][n] for n, f in want.items()}
        divider = lambda n: any(q["sym"] == "Device:R" and not q["dnp"]
                                and set(q["pins"].values()) == {n, net["A"]} for q in parts)
        if not divider(net["REF"]) or divider(net["K"]):
            errors.append(("R11 pinout", f"{p['ref']}: REF (pin on {net['REF']}) must be on the divider to "
                                         f"{net['A']}, and the cathode (on {net['K']}) must not"))
    try:
        r110, r114, r115 = (_ohms(by_ref[r]["value"]) for r in ("R110", "R114", "R115"))
    except KeyError as e:
        return errors + [("R12 OVP latch", f"{e.args[0]} is missing")]
    fire = VBE_HOT / r110
    if fire < IKA_MIN_MAX + IKA_IDLE:
        errors.append(("R12 OVP latch", f"R110 = {r110:g} R: the latch fires at {fire * 1e3:.2f} mA, below the 431s' "
                                        f"own cathode bias ({(IKA_MIN_MAX + IKA_IDLE) * 1e3:.2f} mA worst case)"))
    if (BUCK_START_V - 2.0) * r110 / (r110 + r115) < VBE_COLD:
        errors.append(("R12 OVP latch", f"R110 / R115 = {r110:g} / {r115:g} R: a tripped 431 cannot pull "
                                        f"{VBE_COLD} V across R110 at {BUCK_START_V} V"))
    if (BUCK_START_V - VBE_COLD) / r114 < VBE_COLD / r110 + 0.1e-3:
        errors.append(("R12 OVP latch", f"R114 = {r114:g} R: the latch cannot hold {VBE_COLD} V across R110 at "
                                        f"{BUCK_START_V} V, where the bucks can restart"))
    return errors


# ---------------------------------------------------------------------- R13: every part's pinout
# pad -> function, read from each part's own datasheet on 2026-12-04 (independent premortem, PCB-46). The symbol
# a part is drawn with must number its pins the same way: ERC, DRC and parity compare the design with itself and
# pass a wrong symbol (PCB-43). Value in carrier_design.py -> (pinout, source).
PART_PINOUT = {
    "AO3400A": ({"1": "G", "2": "S", "3": "D"},
                "AOS AO3400A rev. 3, p. 1 (SOT23 top view): https://www.aosmd.com/res/datasheets/AO3400A.pdf"),
    "2N7002": ({"1": "G", "2": "S", "3": "D"},
               "JSCJ 2N7002 (J, Sep. 2016) p. 1, LCSC C8545: "
               "https://datasheet.lcsc.com/datasheet/pdf/a141b8bd86b14475955ac8c4d3eea0a8.pdf"),
    "HL2310A": ({"1": "G", "2": "S", "3": "D"},
                "Hongjiacheng HL2310A rev. 2.1 p. 1, LCSC C7420347: "
                "https://datasheet.lcsc.com/datasheet/pdf/eca34b7540b34f6806549376e81030dc.pdf"),
    "MMBT5401": ({"1": "B", "2": "E", "3": "C"},
                 "JSCJ MMBT5401 (C, Nov. 2012) p. 1, LCSC C8326: "
                 "https://datasheet.lcsc.com/datasheet/pdf/553ad12786934f14af6e8e5497602bb3.pdf"),
    "MMBT5551": ({"1": "B", "2": "E", "3": "C"},
                 "JSCJ MMBT5551 (C, Mar. 2013) p. 1, LCSC C2145: "
                 "https://datasheet.lcsc.com/datasheet/pdf/fbe794687e874b67878cb4333bd9a287.pdf"),
    "SUD50P06-15": ({"1": "G", "2": "D", "3": "S"},
                    "UMW SUD50P06-15 (Nov. 2024) p. 1, tab = drain, LCSC C7503186: "
                    "https://datasheet.lcsc.com/datasheet/pdf/ad143a44795b6b807116051625f44df7.pdf"),
    "XC6206P332MR": ({"1": "VSS", "2": "VOUT", "3": "VIN"},
                     "Torex XC6206 p. 2 (SOT-23): https://product.torexsemi.com/system/files/series/xc6206.pdf"),
    "ICPL-356-50C": ({"1": "A", "2": "K", "3": "E", "4": "C"},
                     "Isomicron ICPL-356 V01 (2023-07-23) p. 3, LCSC C42432283: "
                     "https://datasheet.lcsc.com/datasheet/pdf/7e8d18a55c67207935bddedf8d24455f.pdf"),
    "INA226": ({"1": "A1", "2": "A0", "3": "ALERT", "4": "SDA", "5": "SCL", "6": "VS", "7": "GND", "8": "VBUS",
                "9": "IN-", "10": "IN+"},
               "TI INA226 SBOS547C table 4-1 (DGS): https://www.ti.com/lit/ds/symlink/ina226.pdf"),
    "TMP75": ({"1": "SDA", "2": "SCL", "3": "ALERT", "4": "GND", "5": "A2", "6": "A1", "7": "A0", "8": "V+"},
              "TI TMP75 SBOS288M table 5-1 (D): https://www.ti.com/lit/ds/symlink/tmp75.pdf"),
    "TCA9534": ({"1": "A0", "2": "A1", "3": "A2", "4": "P0", "5": "P1", "6": "P2", "7": "P3", "8": "GND",
                 "9": "P4", "10": "P5", "11": "P6", "12": "P7", "13": "INT", "14": "SCL", "15": "SDA", "16": "VCC"},
                "TI TCA9534 pin functions (PW): https://www.ti.com/lit/ds/symlink/tca9534.pdf"),
    "TPS54560B": ({"1": "BOOT", "2": "VIN", "3": "EN", "4": "RT/CLK", "5": "FB", "6": "COMP", "7": "GND",
                   "8": "SW", "9": "PAD"},
                  "TI TPS54560B SLVSF00 p. 3 (DDA): https://www.ti.com/lit/ds/symlink/tps54560b.pdf"),
    "CC1101_315MHz": ({"1": "GND", "2": "VCC", "3": "GDO0", "4": "CSN", "5": "SCK", "6": "MOSI", "7": "MISO",
                       "8": "GDO2"},
                      "EBYTE E07-M1101D-SMA pin table: https://www.cdebyte.com/products/E07-M1101D-SMA/2"),
}
# What the KiCad library symbols the generator uses call their pins (the name says it: G-S-D, B-E-C)
LIB_SYMBOL_PINS = {
    "Transistor_FET:Q_NMOS_GSD": {"1": "G", "2": "S", "3": "D"},
    "Transistor_FET:Q_PMOS_GDS": {"1": "G", "2": "D", "3": "S"},
    "Transistor_BJT:Q_PNP_BEC": {"1": "B", "2": "E", "3": "C"},
    "Transistor_BJT:Q_NPN_BEC": {"1": "B", "2": "E", "3": "C"},
}
PIN_ALIASES = {"PH": "SW", "EP": "PAD", "GND/VSS": "VSS", "MISO/GDO1": "MISO", "INT": "INT"}


def _symbol_pins(sym, symbols):
    """number -> function of a symbol the generator may draw a part with, or None if it is not in the tables."""
    if sym in LIB_SYMBOL_PINS:
        return LIB_SYMBOL_PINS[sym]
    lib, _, name = sym.partition(":")
    spec = symbols.get(name) if lib == "TPMS2" else None
    if spec is None:
        return None
    out = {}
    for entry in spec["left"] + spec["right"]:
        if entry:
            fn = entry[1].replace("~{", "").replace("}", "")
            out[entry[0]] = PIN_ALIASES.get(fn, fn)
    return out


def check_part_pinouts(parts, symbols):
    errors = []
    for p in parts:
        if p["value"] not in PART_PINOUT:
            continue
        want, source = PART_PINOUT[p["value"]]
        have = _symbol_pins(p["sym"], symbols)
        if p["value"] == "XC6206P332MR" and have:
            have = {n: ("VSS" if f == "GND" else f) for n, f in have.items()}
        if have != want:
            diff = "symbol not in the pin tables" if have is None else ", ".join(
                f"pin {n}: drawn {have.get(n)}, datasheet {want.get(n)}"
                for n in sorted(set(want) | set(have), key=lambda n: int(n)) if have.get(n) != want.get(n))
            errors.append(("R13 pinout", f"{p['ref']} ({p['value']}) is drawn as {p['sym']}: {diff} ({source})"))
    drawn = {p["value"] for p in parts}
    for value in sorted(set(PART_PINOUT) - drawn):
        errors.append(("R13 pinout", f"{value} is in the pinout table but not on the board: update the table"))
    return errors


# ---------------------------------------------------------------------- R14: the CC1101 module's socket
# EBYTE's drawing of the E07-M1101D-SMA (https://www.cdebyte.com/Uploadfiles/Picture/2024-11-20/20241120175756205.jpg,
# on https://www.cdebyte.com/products/E07-M1101D-SMA/2): seen from the component side, with the header at the top,
# the row at the board's edge reads 7 5 3 1 from left to right and the row below it 8 6 4 2; pitch 2.54 mm, the
# first row 1.60 mm from the edge, the outer columns 3.70 mm from the sides of the 15.0 mm wide board. The module
# plugs into the carrier component side up with its SMA toward -y, i.e. that view turned by 180 degrees: seen from
# the carrier's parts side the edge row (larger y) reads 1 3 5 7 from left to right, the inner row 2 4 6 8.
CC1101_SOCKET = CARRIER_DIR / "lib" / "TPMS2.pretty" / "CC1101_2x4_Socket.kicad_mod"
CC1101_PADS = {str(2 * k + 1): (2.54 * k, 0.0) for k in range(4)}
CC1101_PADS.update({str(2 * k + 2): (2.54 * k, -2.54) for k in range(4)})


def check_cc1101_socket(text=None):
    if text is None:
        if not CC1101_SOCKET.exists():
            return [("R14 CC1101 socket", f"{CC1101_SOCKET.name} not found: run build_carrier.py")]
        text = CC1101_SOCKET.read_text(encoding="utf-8")
    pads = {m.group(1): (float(m.group(2)), float(m.group(3)))
            for m in re.finditer(r'\(pad\s+"(\d+)"\s+thru_hole\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)', text)}
    errors = []
    for num, (x, y) in sorted(CC1101_PADS.items()):
        if num not in pads or abs(pads[num][0] - x) > 0.01 or abs(pads[num][1] - y) > 0.01:
            errors.append(("R14 CC1101 socket", f"pad {num} is at {pads.get(num)}, EBYTE's drawing puts it at "
                                                f"({x:g}, {y:g}) mm from pad 1"))
    if set(pads) - set(CC1101_PADS):
        errors.append(("R14 CC1101 socket", f"unexpected pads {sorted(set(pads) - set(CC1101_PADS))}"))
    return errors


# ---------------------------------------------------------------------- R15: power-stage margins
# Limits from the parts' own datasheets (read 2026-12-04); the board's values are recomputed from carrier_design.py.
TVS_CLAMP_V = 35.5            # SMCJ22CA: 35.5 V max. at 42.3 A, 10/1000 us; breakdown 24.4 V min. (Hongjiacheng SMCJ
TVS_BREAKDOWN_MIN_V = 24.4    #   table, LCSC C41411759)
PFET_VGS_MAX, PFET_VTH_MAX = 20.0, 2.5      # UMW SUD50P06-15: VGS +-20 V, VGS(th) -1.1 .. -2.5 V
NFET_VGS_MAX, NFET_VTH_MAX = 12.0, 1.45     # AO3400A: VGS +-12 V, VGS(th) 0.65 .. 1.45 V
BUCK_VREF = (0.792, 0.800, 0.808)           # TPS54560B SLVSF00 6.5: reference, -40 .. 150 C
BUCK_EN_V, BUCK_I1, BUCK_IHYS = (1.1, 1.2, 1.3), 1.2e-6, 3.4e-6     # enable threshold, pull-up and hysteresis currents
BUCK_EN_MAX_V, BUCK_VIN_MAX_V = 8.4, 60.0   # EN absolute maximum; VIN recommended maximum (65 V absolute)
BUCK_OVP = 1.09               # its own overvoltage comparator: 109 % of the reference (SLVSF00 7.3.12)
BUCK_TON_MIN = 135e-9         # minimum controllable on-time
INA226_MAX_V, INA226_FULL_SCALE_V = 40.0, 81.92e-3      # SBOS547C 5.1: IN+, IN-, VBUS; shunt full scale
CJ431_VREF = (2.487, 2.500, 2.513)          # JSCJ CJ431, 0.5 % rank (LCSC C3113 is listed +-0.5 %)
CJ431_DVREF_TEMP, CJ431_DVREF_DVKA = 0.017, (0.0010, 0.0027)   # V over -25 .. 85 C; V/V with cathode voltage
CJ431_IREF, CJ431_DIREF_TEMP, CJ431_VKA_MAX = (1.5e-6, 4.0e-6), 1.2e-6, 36.0
SMBJ6_BREAKDOWN_MIN_V = 6.67  # SMBJ6.0CA (Liown, LCSC C2925451)
PI4_VIN_ABS_MAX_V = 6.0       # Raspberry Pi 4 Model B datasheet rel. 1.1, table 2:
#                               https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-datasheet.pdf
PI4_UNDERVOLTAGE_V = 4.63     # the Pi's own low-voltage warning threshold (+-5 %)
RAIL_MIN_V, RAIL_MAX_V = 5.00, 5.35         # worst case allowed at J5. Low: leaves the cable 0.14 V at 4.63 V + 5 %.
#                               High: what Raspberry Pi's own supply for the Pi 4 may give (5.1 V, +-5 % load regulation):
#                               https://datasheets.raspberrypi.com/power-supply/15w-usb-c-power-supply-product-brief.pdf
COUT_DERATE = 0.38            # 47 uF / 10 V X5R 1206 at 5.17 V bias: about 38 % left (the project's figure, ~89 uF)
LOAD_RELEASE_A = 2.5          # PCB-P16's load-release step
LOOP_FCO_HZ = 21e3            # ... and its (conservative) loop crossover; TI's formula gives ~30 kHz for R205 = 18 k
TOL = 0.01                    # 1 % resistors


def _value(parts, ref):
    return _ohms(parts[ref]["value"])


def _farads(value):
    m = re.fullmatch(r"([\d.]+)([pnu])(?:/.*)?", value)
    return float(m.group(1)) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m.group(2)]


def power_numbers(parts):
    """The numbers rule R15 judges, from the design's values (also printed by --margins)."""
    by = {p["ref"]: p for p in parts}
    n = {}
    for rail, top, bot, rt, r1, r2, lref, couts in (
            ("PI", "R203", "R204", "R206", "R207", "R208", "L201", ("C206", "C207", "C208", "C209", "C210")),
            ("ESP", "R303", "R304", "R306", "R307", "R308", "L301", ("C306", "C307", "C308", "C309", "C310"))):
        k = _value(by, top) / _value(by, bot)
        n[f"vout_{rail}"] = (BUCK_VREF[0] * (1 + k * (1 - TOL) / (1 + TOL)), BUCK_VREF[1] * (1 + k),
                             BUCK_VREF[2] * (1 + k * (1 + TOL) / (1 - TOL)))
        n[f"fsw_{rail}"] = 92417.0 / (_value(by, rt) / 1e3) ** 0.991 * 1e3          # SLVSF00 equation 8
        a, b = _value(by, r1), _value(by, r2)
        n[f"uvlo_start_{rail}"] = tuple(v + a * (v / b - BUCK_I1) for v in BUCK_EN_V)
        n[f"uvlo_stop_{rail}"] = BUCK_EN_V[1] + a * (BUCK_EN_V[1] / b - BUCK_I1 - BUCK_IHYS)
        n[f"en_at_clamp_{rail}"] = (TVS_CLAMP_V / a + BUCK_I1 + BUCK_IHYS) / (1 / a + 1 / b)
        n[f"ton_at_clamp_{rail}"] = n[f"vout_{rail}"][1] / TVS_CLAMP_V / n[f"fsw_{rail}"]
        ind = float(by[lref]["value"].replace("uH", "")) * 1e-6
        cout = sum(_farads(by[c]["value"]) for c in couts) * COUT_DERATE
        vmax = n[f"vout_{rail}"][2]
        # the larger of the loop's answer (dI / 2 pi fco C, PCB-P16) and the inductor's energy, plus 20 mV ripple
        loop = LOAD_RELEASE_A / (2 * 3.141592653589793 * LOOP_FCO_HZ * cout)
        energy = (vmax ** 2 + ind * LOAD_RELEASE_A ** 2 / cout) ** 0.5 - vmax
        n[f"healthy_peak_{rail}"] = vmax + max(loop, energy) + 0.02
    for q, ra, rb in (("Q101", "R101", "R102"), ("Q102", "R108", "R109")):
        frac = _value(by, ra) / (_value(by, ra) + _value(by, rb))
        n[f"vgs_{q}"] = (9.0 * frac, 12.0 * frac, TVS_CLAMP_V * frac)                 # at 9 V, 12 V and the clamp
    frac = _value(by, "R119") / (_value(by, "R118") + _value(by, "R119"))
    n["dump_gate"] = (12.0 * frac, TVS_CLAMP_V * frac)
    for rail, top, bot in (("PI", "R217", "R218"), ("ESP", "R314", "R315")):
        rt_, rb_ = _value(by, top), _value(by, bot)
        typ = CJ431_VREF[1] * (1 + rt_ / rb_) + CJ431_IREF[0] * rt_ - CJ431_DVREF_DVKA[0] * 9.5 * (1 + rt_ / rb_)
        lo = ((CJ431_VREF[0] - CJ431_DVREF_TEMP - CJ431_DVREF_DVKA[1] * (14.4 - 2.5))
              * (1 + rt_ * (1 - TOL) / (rb_ * (1 + TOL))))
        hi = ((CJ431_VREF[2] + CJ431_DVREF_TEMP) * (1 + rt_ * (1 + TOL) / (rb_ * (1 - TOL)))
              + (CJ431_IREF[1] + CJ431_DIREF_TEMP) * rt_ * (1 + TOL))
        n[f"ovp_trip_{rail}"] = (lo, typ, hi)
    n["shunt_5A"] = 5.0 * _value(by, "R211")
    return n


def check_power_margins(parts):
    by = {p["ref"]: p for p in parts}
    try:
        n = power_numbers(parts)
    except (KeyError, ValueError, AttributeError) as e:
        return [("R15 margins", f"cannot recompute the power stage: {e!r}")]
    errors = []

    def need(ok, msg):
        if not ok:
            errors.append(("R15 margins", msg))

    need(by["D101"]["value"] == "SMCJ22CA", f"D101 is {by['D101']['value']}: the limits below are the SMCJ22CA's")
    need(TVS_CLAMP_V <= INA226_MAX_V and TVS_CLAMP_V <= BUCK_VIN_MAX_V and TVS_CLAMP_V <= CJ431_VKA_MAX,
         f"the TVS clamp ({TVS_CLAMP_V} V) is above an absolute maximum (INA226 {INA226_MAX_V} V, buck "
         f"{BUCK_VIN_MAX_V} V, CJ431 cathode {CJ431_VKA_MAX} V)")
    for rail in ("PI", "ESP"):
        lo, typ, hi = n[f"vout_{rail}"]
        need(RAIL_MIN_V <= lo and hi <= RAIL_MAX_V,
             f"5V_{rail} is {lo:.2f} / {typ:.2f} / {hi:.2f} V (min / nominal / max): outside {RAIL_MIN_V}-{RAIL_MAX_V} V")
        need(350e3 <= n[f"fsw_{rail}"] <= 550e3, f"5V_{rail} buck switches at {n[f'fsw_{rail}'] / 1e3:.0f} kHz")
        need(n[f"ton_at_clamp_{rail}"] >= 1.5 * BUCK_TON_MIN,
             f"5V_{rail} buck on-time at the {TVS_CLAMP_V} V clamp is {n[f'ton_at_clamp_{rail}'] * 1e9:.0f} ns: "
             f"under 1.5 x the {BUCK_TON_MIN * 1e9:.0f} ns minimum")
        start = n[f"uvlo_start_{rail}"]
        need(n[f"uvlo_stop_{rail}"] < start[0] and start[2] < 9.5,
             f"5V_{rail} buck starts at {start[0]:.1f}-{start[2]:.1f} V and stops at {n[f'uvlo_stop_{rail}']:.1f} V")
        need(n[f"en_at_clamp_{rail}"] < BUCK_EN_MAX_V,
             f"EN_{rail} reaches {n[f'en_at_clamp_{rail}']:.1f} V at the clamp: above its {BUCK_EN_MAX_V} V maximum")
        tlo, ttyp, thi = n[f"ovp_trip_{rail}"]
        peak = n[f"healthy_peak_{rail}"]
        need(tlo > peak, f"5V_{rail} latch can trip at {tlo:.2f} V, but a healthy rail peaks at {peak:.2f} V on a "
                         f"{LOAD_RELEASE_A} A load release (PCB-P16)")
        need(ttyp >= BUCK_OVP * typ + 0.1,
             f"5V_{rail} latch trips at {ttyp:.2f} V typ., within 0.1 V of the buck's own overvoltage comparator "
             f"({BUCK_OVP * typ:.2f} V = {BUCK_OVP:.0%}): the latch would fire on overshoots the regulator handles")
        need(thi < SMBJ6_BREAKDOWN_MIN_V,
             f"5V_{rail} latch may not trip until {thi:.2f} V, above the SMBJ6.0CA's {SMBJ6_BREAKDOWN_MIN_V} V "
             "minimum breakdown")
        if rail == "PI":
            need(ttyp <= PI4_VIN_ABS_MAX_V - 0.1 and thi <= PI4_VIN_ABS_MAX_V * 1.01,
                 f"5V_PI latch trips at {ttyp:.2f} V typ. / {thi:.2f} V worst case: the Pi 4's absolute maximum "
                 f"is {PI4_VIN_ABS_MAX_V} V")
    for q in ("Q101", "Q102"):
        v9, _v12, vclamp = n[f"vgs_{q}"]
        need(vclamp <= PFET_VGS_MAX, f"{q} gets {vclamp:.1f} V gate-source at the clamp: above its {PFET_VGS_MAX} V")
        need(v9 >= PFET_VTH_MAX + 1.0, f"{q} gets only {v9:.1f} V gate-source at 9 V: under its {PFET_VTH_MAX} V "
                                       "maximum threshold + 1 V")
    g12, gclamp = n["dump_gate"]
    need(gclamp <= NFET_VGS_MAX, f"the dump FETs' gates reach {gclamp:.1f} V at the clamp: above {NFET_VGS_MAX} V")
    need(g12 >= NFET_VTH_MAX + 0.5, f"the dump FETs' gates get only {g12:.2f} V at 12 V")
    need(n["shunt_5A"] <= INA226_FULL_SCALE_V, f"R211 drops {n['shunt_5A'] * 1e3:.0f} mV at 5 A: over the INA226's "
                                               f"{INA226_FULL_SCALE_V * 1e3:.2f} mV full scale")
    return errors


def _mutated_parts(mutate):
    import copy  # noqa: PLC0415
    parts = copy.deepcopy(_load_carrier().PARTS)
    mutate({p["ref"]: p for p in parts})
    return parts


def _as_tl431dbz(parts):          # rev A as first released: TI's pinout under a JSCJ CJ431
    parts["U102"].update(sym="Reference_Voltage:TL431DBZ", pins={"1": "OVP_K", "2": "OVP_PI_REF", "3": "GND"})


def _swap_ref_and_cathode(parts):
    pins = parts["U103"]["pins"]
    pins["1"], pins["2"] = pins["2"], pins["1"]


CARRIER_MUTATIONS = (
    ("CJ431 drawn with TI's TL431DBZ pinout", "R11 pinout", _as_tl431dbz),
    ("CJ431 with REF and cathode nets swapped", "R11 pinout", _swap_ref_and_cathode),
    ("OVP latch pull-up R110 at 4.7 k", "R12 OVP latch", lambda parts: parts["R110"].update(value="4.7k")),
    ("OVP latch hold resistor R114 at 10 k", "R12 OVP latch", lambda parts: parts["R114"].update(value="10k")),
    ("P-MOSFET drawn gate-source-drain (an AO3401-style pinout)", "R13 pinout",
     lambda parts: parts["Q102"].update(sym="Transistor_FET:Q_NMOS_GSD")),
    ("latch PNP drawn with a symbol that is not in the pin tables", "R13 pinout",
     lambda parts: parts["Q103"].update(sym="Transistor_BJT:Q_PNP_BCE")),
    ("Pi buck feedback 100 k / 15 k (6.1 V)", "R15 margins", lambda parts: parts["R203"].update(value="100k")),
    ("Q101 gate divider 33 k / 4.7 k (31 V gate-source at the clamp)", "R15 margins",
     lambda parts: parts["R102"].update(value="4.7k")),
    ("OVP divider back at 22 k / 18 k (trips on a healthy rail, PCB-P16)", "R15 margins",
     lambda parts: (parts["R217"].update(value="22k"), parts["R218"].update(value="18k"))),
    ("OVP divider 10 k / 6.8 k (trips above the Pi 4's 6.0 V maximum)", "R15 margins",
     lambda parts: parts["R218"].update(value="6.8k")),
    ("dump FET gate divider 4.7 k / 4.7 k (17.8 V on a 12 V gate at the clamp)", "R15 margins",
     lambda parts: parts["R119"].update(value="4.7k")),
)
# R14 is checked on the footprint file: the same socket with its two rows exchanged must be caught
SOCKET_MUTATIONS = (
    ("CC1101 socket with its two pin rows exchanged (drawn from the pin side)", "R14 CC1101 socket",
     lambda text: text.replace("(at 0 -2.54)", "(at 0 @)").replace("(at 0 0)", "(at 0 -2.54)").replace("(at 0 @)", "(at 0 0)")),
)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--margins", action="store_true", help="print the power-stage numbers rule R15 judges")
    args = ap.parse_args()
    if args.selftest:
        good = selftest()
        print("self-test passed" if good else "self-test FAILED")
        return 0 if good else 1
    if args.margins:
        for key, val in power_numbers(_load_carrier().PARTS).items():
            shown = " / ".join(f"{v:.4g}" for v in val) if isinstance(val, tuple) else f"{val:.4g}"
            print(f"  {key:22s} {shown}")
        return 0

    pins = parse(V2_PINS.read_text(encoding="utf-8"))
    errors, warnings = audit(pins, parse(V1_PINS.read_text(encoding="utf-8")))
    print(f"{V2_PINS.relative_to(ROOT)}: {len(pins)} pins")
    print(f"{'GPIO':>4}  {'name':<20} {'tags':<26} note")
    for p in sorted(pins, key=lambda p: p["gpio"]):
        tags = ",".join([p["dir"] or "?"] + sorted(p["flags"]))
        print(f"{p['gpio']:>4}  {p['name']:<20} [{tags:<24}] {p['note']}")
    unused = sorted(DEVKIT_30PIN - {p["gpio"] for p in pins})
    print(f"unassigned DevKit GPIOs: {', '.join(map(str, unused)) if unused else 'none'}")
    for rule, msg in warnings:
        print(f"WARNING {rule}: {msg}")
    for rule, msg in errors:
        print(f"ERROR   {rule}: {msg}")
    carrier_errors = check_carrier(pins)
    for msg in carrier_errors:
        print(f"ERROR   R10 carrier: {msg}")
    print(f"carrier netlist (01-hardware/v2/carrier/carrier_design.py): "
          f"{'matches' if not carrier_errors else 'MISMATCH'}")
    errors += [("R10 carrier", m) for m in carrier_errors]
    design_errors = check_carrier_design()
    for rule, msg in design_errors:
        print(f"ERROR   {rule}: {msg}")
    print(f"carrier part pinouts, CC1101 socket, OVP latch and power-stage margins (R11-R15): "
          f"{'OK' if not design_errors else 'FAILED'}")
    errors += design_errors
    print(f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
