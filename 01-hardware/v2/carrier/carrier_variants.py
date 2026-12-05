#!/usr/bin/env python3
"""Assembly variants of the rev A carrier: the SAME board (same Gerber zip, same copper), fewer parts fitted.

    python carrier_variants.py              # check every block and variant, write the variant BOM / CPL / lists
    python carrier_variants.py --check      # the same checks; exit 1 if a file on disk is missing or out of date
    python carrier_variants.py --selftest   # the checks must catch a set of wrong depopulation lists
    python carrier_variants.py --list       # blocks, variants, counts

A variant only leaves parts off. No footprint, net, track or via changes, so there is no layout risk and the
route of record, the Gerber zip and the default (full) BOM and CPL are untouched. Plain Python: it reads the
circuit (carrier_design.py) and the default JLCPCB files that build_carrier.py wrote, and writes
03-manufacturing/v2_carrier/variants/<name>/ (BOM, CPL, hand-solder and DNP list, README). build_carrier.py
calls write_all() after it has written the default files, so the variants follow every rebuild.

What "the board still works" means here, and how each block and variant is checked against the netlist:
  1. no fitted transistor, IC or module pin is left on a net without a DC path (through fitted resistors,
     inductors, fuses, diodes, pass transistors and regulators) to ground, a supply or a connector: nothing
     floats that did not float on the full board;
  2. every supply path that the fitted parts need is still complete through low-resistance parts only (0 R
     links, shunts, fuses, inductors, the pass FETs with their gate bias, the regulators with their feedback);
  3. every ESP32 pin of 02-firmware/v2/include/pins_v2.h still reaches its circuit (check_pinmap.py rule R10),
     except the pins a block declares as given up;
  4. the variant CPL is the default CPL minus the rows of the parts left off, byte for byte, and the variant BOM
     lists exactly the remaining placements with the default LCSC numbers.
"""
import argparse
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..")))

import carrier_design as D  # noqa: E402
import check_pinmap  # noqa: E402

NAME = D.PROJECT
PROD = os.path.normpath(os.path.join(HERE, "..", "..", "..", "03-manufacturing", "v2_carrier"))
VARIANT_DIR = os.path.join(PROD, "variants")
AUDIT = "../../../../05-Audit-Subsystems/18-carrier-order-readiness-2026-12-04.md"

# ---------------------------------------------------------------------- blocks that may be left off
# refs: every part of the block. gives_up: pins_v2.h names whose circuit goes with the block. requires: blocks
# that must be left off with it. fit_instead: what must be on the board in its place. Each block is checked on its
# own (with the blocks it requires) and in every variant.
BLOCKS = {
    "monitors": dict(
        title="INA226 current / power monitors (12 V input 0x40, Pi rail 0x41)",
        refs=("U101", "R105", "R106", "C106", "C107", "U202", "R212", "R213", "C214", "C215"),
        gives_up=(),
        fit_instead="R104 and R211 stay fitted: they are the only path from the 12 V input to both bucks and from "
                    "the Pi buck to J5 (the same 10 mOhm shunts, or a 0 R 2512 link)",
        loses="12 V and Pi-rail current and voltage telemetry over I2C. The firmware does not read them yet; "
              "ACC voltage (GPIO32) and Pi rail-up (GPIO15) do not use them"),
    "expander": dict(
        title="TCA9534 I/O expander (0x20)",
        refs=("U802", "C802", "R803"),
        gives_up=(),
        fit_instead="nothing: R611 holds the fan on whenever 3V3 is up (R612 then hangs on an empty net)",
        loses="fan on/off from the ESP32 (the fan runs whenever ACC is on), the AUX input, reading the Pi's "
              "I2C-enable line, 5 spare pins on J9"),
    "aux_input": dict(
        title="AUX opto input (J1 pins 3-4)",
        refs=("R511", "R512", "D505", "U503", "D506", "R513", "C503", "R514", "R515"),
        gives_up=(), requires=("expander",),
        fit_instead="nothing: J1 pins 3-4 are then unconnected screw terminals. Only together with the expander: "
                    "with U802 fitted its P0 input would float",
        loses="the spare isolated 12 V sense input (no function assigned; it is read through the expander)"),
    "pi_i2c": dict(
        title="Pi I2C6 switch on J6 pins 4-6",
        refs=("Q901", "Q902", "R911", "R912"),
        gives_up=(),
        fit_instead="nothing: wire only J6 pins 1-3 (GND, TXD, RXD). R903 / R904 stay: a 101 k pull-down on pin 4",
        loses="the Pi reading the carrier's I2C bus (bench rescue, the unwritten $I2C hand-over). The UART link "
              "is untouched"),
    "ovp_latch": dict(
        title="Latching 5 V overvoltage disconnect and dump (CJ431 supervisors, latch, dump FETs)",
        refs=("R110", "C108", "R115", "R116", "R117", "Q103", "Q105", "R112", "R113", "C109", "Q104", "R114",
              "R118", "R119", "U102", "R217", "R218", "C216", "Q202", "U103", "R314", "R315", "C318", "Q302"),
        gives_up=(),
        fit_instead="Q102 with R108 / R109 stays fitted: it is then a second series P-FET that is always on. "
                    "D203 / D302 (SMBJ6.0CA) stay",
        loses="the only protection of the Pi, display and cameras against a 5 V regulator that fails high "
              "(shorted switch, open feedback, R211 open: PCB-31, PCB-45). The TVS and F101 then limit it to "
              "roughly 8-9 V for a few milliseconds, which a Pi 4 may not survive"),
    "gps": dict(
        title="GPS port J7 (GH-6)",
        refs=("J7", "F901", "C901", "R905", "R906"),
        gives_up=("PIN_GPS_RX", "PIN_GPS_TX"),
        fit_instead="nothing",
        loses="the GPS as the speed gate's fallback: without the OBD-II dongle's speed the buzzer stays quiet "
              "(the LEDs keep working)"),
    "board_temp": dict(
        title="TMP75 board temperature sensor (0x48, hand-soldered)",
        refs=("U801",),
        gives_up=(),
        fit_instead="nothing (C801 stays: a plain decoupling capacitor)",
        loses="the hot-car start hold (the sequencer then skips it: tempValid = false)"),
}

# name -> (blocks, one line for the README). "lite" leaves off what nothing reads; "minimal" also the latch,
# the GPS port and the temperature sensor.
VARIANTS = {
    "lite": (("monitors", "expander", "aux_input", "pi_i2c"),
             "Instrumentation and spare inputs off; all protection and every function the firmware uses stay"),
    "minimal": (("monitors", "expander", "aux_input", "pi_i2c", "ovp_latch", "gps", "board_temp"),
                "The least that still receives TPMS, senses the blinkers, drives LEDs / piezo / fan and powers "
                "the Pi. No overvoltage latch: read what that costs first"),
}

# ---------------------------------------------------------------------- netlist model
TWO_PIN_DC = {"Device:R", "Device:L", "Device:FerriteBead", "Device:Fuse", "Device:Polyfuse", "Device:D",
              "Device:D_Schottky", "Device:LED"}                    # a DC path between pins 1 and 2 (bias)
NOT_DC = {"Device:C", "Device:C_Polarized", "Device:D_TVS", "Connector:TestPoint", "Mechanical:MountingHole_Pad"}
ROOT_PREFIX = ("J", "A")                                            # connectors and the two modules drive nets
# Low-resistance parts a supply current may pass: (ref or symbol test, pins, parts that must be fitted for it to
# conduct). Resistors count only as 0 R links and 10 mOhm shunts.
SUPPLY_SYMS = {"Device:L", "Device:FerriteBead", "Device:Fuse", "Device:Polyfuse"}
SUPPLY_VALUES = {"0", "10m"}
PASS = {
    "Q101": (("2", "3"), ("R102",)),                               # reverse-battery P-FET: gate pulled down by R102
    "Q102": (("2", "3"), ("R109",)),                               # series P-FET: gate pulled down by R109
    "D304": (("2", "1"), ()),                                      # 5V_ESP -> DevKit VIN
    "U201": (("2", "8"), ("C205", "D201", "L201", "R203", "R204", "R205", "C211", "R206", "R207", "R208",
                          "C201", "C202", "C206", "C207", "C208", "C209")),
    "U301": (("2", "8"), ("C305", "D301", "L301", "R303", "R304", "R305", "C311", "R306", "R307", "R308",
                          "C301", "C302", "C306", "C307", "C308", "C309")),
    "U302": (("3", "2"), ("C315", "C316")),
}
# (what, from pin, to pin, block that may take it away or None)
SUPPLY_PATHS = [
    ("12 V input to the Pi buck", "J1.1", "U201.2", None),
    ("12 V input to the ESP32 buck", "J1.1", "U301.2", None),
    ("Pi buck to J5 pin 1", "U201.8", "J5.1", None),
    ("Pi buck to J5 pin 3", "U201.8", "J5.3", None),
    ("Pi buck to J5 pin 5", "U201.8", "J5.5", None),
    ("ESP32 buck to the DevKit's VIN", "U301.8", "A1.15", None),
    ("ESP32 buck to the 3.3 V regulator", "U301.8", "U302.3", None),
    ("ESP32 buck to the fan header", "U301.8", "J8.1", None),
    ("3.3 V regulator to the CC1101", "U302.2", "A2.2", None),
    ("3.3 V regulator to the I2C pull-ups", "U302.2", "R801.1", None),
    ("12 V bus to the piezo", "J1.1", "J4.3", None),
    ("ESP32 buck to the GPS port", "U301.8", "J7.1", "gps"),
]
# Pins that must sit on a net with a DC path: every pin of these part families
ACTIVE_PREFIX = ("Q", "U", "A")
# check_pinmap.py ends the I2C pins at the expander. With it left off the bus is still there (pull-ups, the
# TMP75 if fitted, J9): the pins must then reach their pull-up resistors.
BUS_ENDPOINTS = {"PIN_I2C_SDA": "R801.2", "PIN_I2C_SCL": "R802.2"}


def fitted_parts(off=()):
    off = set(off)
    return [p for p in D.PARTS if not p["dnp"] and p["ref"] not in off]


def _nets(parts):
    nets = {}
    for p in parts:
        for num, net in p["pins"].items():
            if net is not None:
                nets.setdefault(net, []).append((p["ref"], num))
    return nets


def _union(pairs, nodes):
    parent = {n: n for n in nodes}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in pairs:
        if a in parent and b in parent:
            parent[find(a)] = find(b)
    return find


def floating_pins(off=()):
    """'REF.PIN (net)' of every fitted transistor / IC / module pin whose net has no DC path to ground, a supply
    or a connector through the fitted parts."""
    parts = fitted_parts(off)
    refs = {p["ref"] for p in parts}
    nets = _nets(parts)
    pairs = []
    for p in parts:
        if p["sym"] in TWO_PIN_DC:
            pairs.append((p["pins"]["1"], p["pins"]["2"]))
        elif p["ref"] in PASS and all(r in refs for r in PASS[p["ref"]][1]):
            a, b = PASS[p["ref"]][0]
            pairs.append((p["pins"][a], p["pins"][b]))
    find = _union(pairs, list(nets))
    anchored = {find("GND")} if "GND" in nets else set()
    for net, pins in nets.items():
        if any(ref.startswith(ROOT_PREFIX) for ref, _ in pins):
            anchored.add(find(net))
    out = set()
    for p in parts:
        if not p["ref"].startswith(ACTIVE_PREFIX):
            continue
        for num, net in p["pins"].items():
            if net is not None and find(net) not in anchored:
                out.add(f"{p['ref']}.{num} ({net})")
    return out


def dangling_passives(off=()):
    """Fitted two-pin parts with an end on a net that nothing else fitted touches: harmless, listed for the README."""
    parts = fitted_parts(off)
    nets = _nets(parts)
    return sorted(f"{p['ref']} ({net})" for p in parts if len(p["pins"]) == 2 and not p["ref"].startswith(("TP", "J"))
                  for net in p["pins"].values() if net is not None and len(nets[net]) == 1)


def supply_problems(off=(), blocks=()):
    parts = fitted_parts(off)
    by_ref = {p["ref"]: p for p in parts}
    nets = _nets(parts)
    pairs = []
    for p in parts:
        if p["sym"] in SUPPLY_SYMS or (p["sym"] == "Device:R" and p["value"] in SUPPLY_VALUES):
            pairs.append((p["pins"]["1"], p["pins"]["2"]))
        elif p["ref"] in PASS and all(r in by_ref for r in PASS[p["ref"]][1]):
            a, b = PASS[p["ref"]][0]
            pairs.append((p["pins"][a], p["pins"][b]))
    find = _union(pairs, list(nets))
    problems = []
    for what, a, b, block in SUPPLY_PATHS:
        if block in blocks:
            continue
        (ra, pa), (rb, pb) = a.split("."), b.split(".")
        if ra not in by_ref or rb not in by_ref:
            problems.append(f"{what}: {ra if ra not in by_ref else rb} is not fitted")
            continue
        na, nb = by_ref[ra]["pins"][pa], by_ref[rb]["pins"][pb]
        if find(na) != find(nb):
            problems.append(f"{what}: no low-resistance path from {a} ({na}) to {b} ({nb})")
    for ref, (_, needs) in PASS.items():
        if ref in by_ref:
            missing = [r for r in needs if r not in by_ref]
            if missing:
                problems.append(f"{ref} is fitted without {', '.join(missing)}")
    return problems


def pinmap_problems(off=(), blocks=()):
    """Rule R10 of check_pinmap.py on the depopulated netlist; the pins a block gives up must be the only misses."""
    import copy  # noqa: PLC0415
    parts = copy.deepcopy(D.PARTS)
    gone = set(off)
    for p in parts:
        if p["ref"] in gone:
            p["dnp"] = True
            if p["sym"] != "Device:R":                              # an absent part's pins reach nothing
                p["pins"] = {k: None for k in p["pins"]}
    pins = check_pinmap.parse(check_pinmap.V2_PINS.read_text(encoding="utf-8"))
    saved = dict(check_pinmap.CARRIER_ENDPOINTS)
    try:
        for name, alt in BUS_ENDPOINTS.items():                     # a bus pin whose listed device is left off
            if check_pinmap.CARRIER_ENDPOINTS[name].split(".")[0] in gone:
                check_pinmap.CARRIER_ENDPOINTS[name] = alt
        errors = check_pinmap.check_carrier(pins, {"parts": parts, "symbols": D.CUSTOM_SYMBOLS})
    finally:
        check_pinmap.CARRIER_ENDPOINTS.clear()
        check_pinmap.CARRIER_ENDPOINTS.update(saved)
    allowed = {name for b in blocks for name in BLOCKS[b]["gives_up"]}
    missed = {e.split(":")[0] for e in errors}
    problems = [e for e in errors if e.split(":")[0] not in allowed]
    problems += [f"{name}: the block says it gives this pin up, but it still reaches its circuit"
                 for name in sorted(allowed - missed)]
    return problems


def refs_of(blocks):
    return [r for b in blocks for r in BLOCKS[b]["refs"]]


def check_blocks(blocks, baseline=None):
    """Problems with leaving these blocks off (an empty list = sound)."""
    by_ref = {p["ref"]: p for p in D.PARTS}
    problems = []
    seen = set()
    for b in blocks:
        for r in BLOCKS[b]["refs"]:
            if r not in by_ref:
                problems.append(f"{b}: {r} is not in carrier_design.py")
            elif by_ref[r]["dnp"]:
                problems.append(f"{b}: {r} is already DNP on the full board")
            if r in seen:
                problems.append(f"{r} is listed twice")
            seen.add(r)
    for b in blocks:
        for need in BLOCKS[b].get("requires", ()):
            if need not in blocks:
                problems.append(f"{b} can only be left off together with {need}")
    if problems:
        return problems
    off = refs_of(blocks)
    baseline = floating_pins() if baseline is None else baseline
    problems += [f"floats: {pin}" for pin in sorted(floating_pins(off) - baseline)]
    problems += supply_problems(off, blocks)
    problems += pinmap_problems(off, blocks)
    return problems


# ---------------------------------------------------------------------- JLCPCB files
def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    return rows[0], rows[1:]


def _csv_text(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def variant_files(name):
    """{file name: text} for one variant, from the default files in 03-manufacturing/v2_carrier."""
    blocks, summary = VARIANTS[name]
    off = set(refs_of(blocks))
    by_ref = {p["ref"]: p for p in D.PARTS}
    block_of = {r: b for b in blocks for r in BLOCKS[b]["refs"]}
    base = os.path.join(PROD, NAME)
    head, rows = _read_csv(base + "_bom_jlcpcb.csv")
    i_ref, i_qty = head.index("Designator"), head.index("Qty")
    bom = []
    for row in rows:
        refs = [r for r in row[i_ref].split(",") if r not in off]
        if refs:
            row = list(row)
            row[i_ref], row[i_qty] = ",".join(refs), str(len(refs))
            bom.append(row)
    chead, crows = _read_csv(base + "_cpl_jlcpcb.csv")
    cpl = [row for row in crows if row[0] not in off]
    hhead, hrows = _read_csv(base + "_hand_solder_and_dnp.csv")
    hand = [row for row in hrows if row[0] not in off]
    hand += [[r, f"DNP {by_ref[r]['value']}", f"not fitted in the {name} variant ({block_of[r]})",
              by_ref[r]["desc"]] for r in sorted(off, key=_ref_key)]
    placed = [r for row in bom for r in row[i_ref].split(",")]
    want = {p["ref"] for p in fitted_parts(off) if p["lcsc"] and not p["hand"]}
    if set(placed) != want or len(placed) != len(set(placed)) or {row[0] for row in cpl} != want:
        raise SystemExit(f"{name}: the default BOM / CPL in {PROD} do not match carrier_design.py; "
                         "run build_carrier.py first")
    lib = [row[head.index("Library")] for row in bom]
    hand_refs = [p["ref"] for p in fitted_parts(off) if p["hand"]]
    counts = dict(placed=len(placed), lines=len(bom), basic=lib.count("basic"), preferred=lib.count("preferred"),
                  extended=lib.count("extended"), off=len(off),
                  hand_smd=sum(1 for r in hand_refs if not r.startswith(("J", "A"))),
                  hand_tht=sum(1 for r in hand_refs if r.startswith(("J", "A"))))
    pre = f"{NAME}_{name}"
    return {
        pre + "_bom_jlcpcb.csv": _csv_text(head, bom),
        pre + "_cpl_jlcpcb.csv": _csv_text(chead, cpl),
        pre + "_hand_solder_and_dnp.csv": _csv_text(hhead, hand),
        "README.md": _readme(name, blocks, summary, counts, off),
    }, counts


def _ref_key(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return m.group(1), int(m.group(2))


def _readme(name, blocks, summary, c, off):
    """Counts are worded so that run_checks.py's document-count check (which tracks the full board's numbers)
    does not read them as the full board's."""
    lines = [
        f"# Carrier rev A, `{name}` assembly variant",
        "",
        f"{summary}.",
        "",
        "Same board as the full build: upload the same Gerber zip "
        f"(`../../{NAME}_gerbers_jlcpcb.zip`), and **this folder's** BOM and CPL instead of the default pair. "
        "Never mix a BOM from one folder with a CPL from another. Generated by "
        "`01-hardware/v2/carrier/carrier_variants.py`; don't edit by hand.",
        "",
        "| | This variant |",
        "|---|---|",
        f"| Parts JLCPCB places | {c['placed']} |",
        f"| Lines in the BOM | {c['lines']}: {c['basic']} basic, {c['preferred']} preferred, "
        f"{c['extended']} with an extended-part fee |",
        f"| Left off, compared with the full board | {c['off']} parts |",
        f"| You hand-solder | {c['hand_smd']} SMD parts and {c['hand_tht']} through-hole connectors "
        f"(`{NAME}_{name}_hand_solder_and_dnp.csv`) |",
        "",
        "| Block left off | Parts | Fit instead | What you lose |",
        "|---|---|---|---|",
    ]
    for b in blocks:
        blk = BLOCKS[b]
        lines.append(f"| {blk['title']} | {', '.join(blk['refs'])} | {blk['fit_instead']} | {blk['loses']} |")
    dang = dangling_passives(off)
    lines += [
        "",
        "Checked against the netlist by `carrier_variants.py` (run by `05-Audit-Subsystems/run_checks.py`): no "
        "fitted transistor, IC or module pin floats that did not float on the full board, every supply path is "
        "complete, every ESP32 pin still reaches its circuit"
        + (" except " + ", ".join(sorted(n for b in blocks for n in BLOCKS[b]["gives_up"])) if any(
            BLOCKS[b]["gives_up"] for b in blocks) else "")
        + ", and the CPL rows are the default ones.",
        "",
        "Fitted parts left with one end on an empty net (harmless): " + (", ".join(dang) if dang else "none") + ".",
        "",
        f"Why, and what the full board has that this one doesn't: [audit page 18]({AUDIT}).",
        "",
    ]
    return "\n".join(lines)


def write_all(log=print, check=False):
    """Check every block and variant; write (or with check=True compare) the variant folders. Returns problems."""
    problems = []
    baseline = floating_pins()
    for b in BLOCKS:
        for msg in check_blocks((b,) + tuple(BLOCKS[b].get("requires", ())), baseline):
            problems.append(f"block {b}: {msg}")
    for name, (blocks, _) in VARIANTS.items():
        bad = [f"variant {name}: {msg}" for msg in check_blocks(blocks, baseline)]
        problems += bad
        if bad:
            continue
        files, c = variant_files(name)
        folder = os.path.join(VARIANT_DIR, name)
        for fn, text in files.items():
            path = os.path.join(folder, fn)
            if check:
                if not os.path.exists(path):
                    problems.append(f"variant {name}: {fn} is missing (run carrier_variants.py)")
                else:
                    with open(path, newline="", encoding="utf-8") as fh:
                        if fh.read() != text:
                            problems.append(f"variant {name}: {fn} is out of date (run carrier_variants.py)")
            else:
                os.makedirs(folder, exist_ok=True)
                with open(path, "w", newline="", encoding="utf-8") as fh:
                    fh.write(text)
        log(f"  variant {name}: {c['placed']} parts placed, {c['lines']} lines in the BOM ({c['basic']} basic, "
            f"{c['preferred']} preferred, {c['extended']} extended-fee), {c['off']} parts left off, "
            f"{c['hand_smd']} SMD + {c['hand_tht']} THT by hand" + ("" if check else f" -> {folder}"))
    return problems


# ---------------------------------------------------------------------- self-test
# Depopulation lists that must NOT pass, each with the check that has to catch it.
WRONG = (
    ("the Pi shunt R211 left off with the monitors", "monitors", ("R211",), "Pi buck to J5"),
    ("the 12 V shunt R104 left off with the monitors", "monitors", ("R104",), "12 V input to the Pi buck"),
    ("the dump FETs kept while their gate resistors go", "ovp_latch", (), "floats"),
    ("Q102's gate pull-down R109 left off with the latch", "ovp_latch", ("R109",), "12 V input to the Pi buck"),
    ("the fan pull-up R611 left off with the expander", "expander", ("R611",), "floats: Q604.1"),
    ("the Pi buck's feedback resistor R203 left off", "monitors", ("R203",), "U201 is fitted without R203"),
    ("the 3V3 link R311 left off", "expander", ("R311",), "3.3 V regulator to the CC1101"),
    ("the GPS series resistors gone but the block not declared", "expander", ("R905", "R906"), "PIN_GPS_"),
    ("the AUX input left off with the expander still fitted", "aux_input", (), "only be left off together"),
)


def selftest():
    ok = True
    baseline = floating_pins()
    for label, block, extra, expect in WRONG:
        refs = list(BLOCKS[block]["refs"]) + list(extra)
        if label.startswith("the dump FETs kept"):
            refs = [r for r in refs if r not in ("Q202", "Q302")]
        saved = BLOCKS[block]["refs"]
        BLOCKS[block]["refs"] = tuple(refs)
        try:
            found = check_blocks((block,), baseline)        # on its own: a block's requirements are not added
        finally:
            BLOCKS[block]["refs"] = saved
        caught = any(expect in msg for msg in found)
        print(f"  {'caught' if caught else 'MISSED'}  {label}  ->  {expect}")
        ok &= caught
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the files on disk instead of writing them")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        good = selftest()
        print("self-test passed" if good else "self-test FAILED")
        return 0 if good else 1
    if args.list:
        full = fitted_parts()
        print(f"full board: {sum(1 for p in full if p['lcsc'] and not p['hand'])} parts placed by JLCPCB, "
              f"{sum(1 for p in full if p['hand'])} by hand")
        for b, blk in BLOCKS.items():
            print(f"  block {b:11s} {len(blk['refs']):2d} parts  {blk['title']}")
        for name, (blocks, summary) in VARIANTS.items():
            print(f"  variant {name}: {' + '.join(blocks)}")
        return 0
    base = sorted(floating_pins())
    print(f"full board: pins without a DC path (the baseline): {', '.join(base) or 'none'}")
    problems = write_all(check=args.check)
    for msg in problems:
        print("PROBLEM: " + msg)
    print(f"{len(BLOCKS)} blocks and {len(VARIANTS)} variants checked: "
          + ("OK" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
