# 18 · Carrier PCB: ready to order? over-complicated? simpler? (2026-12-04)

An independent pre-order audit of the v2 carrier (rev A, 100 × 100 mm, 2 layers), asked three questions by its owner. The answers first, the evidence after. The findings are logged as `PCB-46` to `PCB-57` on [page 11](11-carrier-pcb.md#2026-12-04-independent-premortem-pcb-46-to-pcb-57).

## The three answers

**1. Is the PCB ready to order? ORDER.** Nothing found needs a change to the copper, the netlist, a value, the BOM or the CPL. The board was rebuilt from today's sources in a separate copy and is identical to the committed one, item by item; the Gerber zip is the one of 2026-12-03 (SHA-256 `e92be476d9fe7a621117ef0ca4b30b0b25656647cf3772c1d9d93281aa639fe4`). What is left is yours, and none of it is design work:

| # | Before you pay | Why |
|---|---|---|
| 1 | Choose the assembly: the full BOM + CPL pair, or the `lite` pair (recommended, [below](#3-can-we-simplify-it)). Always both files from the same folder | Same board either way |
| 2 | G7: print `docs/tpms_v2_carrier_assembly_1to1.pdf` at 100 % and set the real parts on it: the two socket strips for your DevKit's row spacing, the screw blocks, the XH headers, and the CC1101 module | Three footprints are our own drawings. The module is drawn 3.4 mm longer than EBYTE's drawing (`PCB-53`): the pins are right, measure the length |
| 3 | On the day: `python 01-hardware/v2/carrier/check_jlc_parts.py` | The three inductors (`C408485`, JLCPCB stock only) went from 944 to 738 in a day (`PCB-48`). If they are gone: `C408487` for all three |
| 4 | In the PCB form: "Confirm production file: Yes" | JLCPCB adds its own 2–3 tooling holes to an Economic PCBA board without them (`PCB-47`): see where |
| 5 | In the quote: 100 × 100 mm, 2 layers, every BOM line matched, merchandise under $59.00 | G8, as before |
| 6 | In the placement preview: every diode, LED and IC as the README lists them, and now the three JST-GH connectors, mouths to the bottom edge | `PCB-55` |
| 7 | In the LCSC order for the hand-solder parts: one spare `F101` and one spare `SMCJ22CA` | `PCB-51` |

After the boards arrive, before the car: the bring-up steps, with the two new latch tests (a supply dip, a capacitor plugged onto J5: `PCB-46`) and the load test with an eye on the latch and the temperatures (`PCB-49`, `PCB-52`).

**2. Is it simple, or did we over-complicate it? It is not simple, and one block is over-built in a way that can hurt.** Of the 195 parts JLCPCB places, about 143 do the job (two regulators, protection, inputs, outputs, radio, links). 26 are an overvoltage latch that no consumer car accessory has, that was wrong twice in review, and that can switch the whole unit off by itself. Another 26 are instrumentation and spare inputs that no firmware reads. The rest of the "extra" (test pads, 0 Ω links, six unfitted headers) is free and is what makes a first board repairable. [Block by block](#2-is-it-simple-or-over-complicated).

**3. Can we simplify? Yes, today, without touching the board: order the `lite` assembly.** Same Gerbers, 26 parts fewer (both current monitors, the I/O expander, the spare opto input, the Pi's I2C switch), about $44 instead of $55, checked against the netlist. It keeps every protection, the latch included, because fitted parts can be lifted later (`U102` and `U103`, two SOT-23s, switch the latch off) and unfitted ones can't be added. A reduced netlist or a bought converter module are worse trades now. [The three variants](#3-can-we-simplify-it).

## 1. Is it ready to order?

### 1a. Every automated check, before and after

Run on 2026-12-04 with KiCad 10.0.8 (flatpak), Freerouting 2.5 cached, g++ 13, Python 3.12.

| Check | Before any change | After |
|---|---|---|
| `05-Audit-Subsystems/run_checks.py` | 14 checks: 13 passed, 1 failed. The failure is outside the carrier: the mirror and LED mounts' STLs differed from a fresh build (`PCB-57`) | 16 checks (two new ones for the carrier): 15 passed, 1 failed when this page was written. Every carrier, firmware, pin-map, enclosure, viewer-sync and link check passes. The one failure is not a carrier file: the root README still quoted the enclosure's and the mounts' check counts from before the enclosure audit of the same day |
| v2 logic host tests (in `run_checks.py`) | 166 pass | 166 pass |
| `01-hardware/v2/check_pinmap.py` | 0 errors, 0 warnings: 25 pins, netlist matches, R11 and R12 | 0 errors, 0 warnings, now with R13 (every part's pinout), R14 (CC1101 socket) and R15 (power-stage margins) |
| `check_pinmap.py --selftest` | 11 wrong designs caught | 19 caught: the 11, a P-FET and a PNP drawn with another pin order, five wrong values, a mirrored CC1101 socket |
| `ovp_latch_model.py` | OK: sets at 1.43–2.09 mA, a trip opens `Q102` from 6 to 35.5 V, holds from 6 V (25 °C) / 7 V (−20 °C) | unchanged (the design's values are unchanged) |
| `build_carrier.py`, in a separate copy of the sources | ERC 0 / 0; 255 components, 140 nets; 50 of 50 straps; route of record reused (fingerprint `ca3e0dd304bf`); DRC 0 violations, 0 unconnected, 0 parity; 58 BOM lines, 195 placements, worst CPL fit 0.30 mm | the same, and it now writes the two assembly variants |
| ERC + DRC with schematic parity through `kicad-cli`, `--severity-all` | 0 / 0 / 0 | 0 / 0 / 0 |
| The same with the project's ignored checks switched on (9 board, 4 schematic) | only library-table notes and 4 footprint-filter notes (fuses, terminal blocks): nothing hidden | — |
| `carrier_variants.py` (new) | — | 7 blocks, 2 variants: OK; self-test catches 9 wrong depopulation lists |
| `check_jlc_parts.py` (new, needs internet) | — | 58 lines: every part found, classes as the BOM says, 6 extended, none typed as a Standard-PCBA-only part; one low-stock note (`C408485`: 738). The `lite` BOM: 55 lines, 4 extended |
| `buck_recovery_model.py` (new) | — | OK: a typical board recovers from a supply dip to 5.45 V (Pi rail at 2.4 A) and 5.58 V (ESP32 rail at 0.3 A) against a typical trip at 5.83 V; with the current limit at the top of its range or every tolerance high, 5.6–5.9 V against a lowest trip of 5.62 V (`PCB-46`) |

### 1b. The files you upload are the current ones

| Proof | Result |
|---|---|
| The whole generator run again on a copy of the sources, outside the repository (2 minutes; the committed route is reused because the board's fingerprint is unchanged) | BOM, CPL and hand-solder list: byte for byte the committed ones. Project file, rule file, route, symbol and footprint libraries: byte for byte. Schematic: identical except the title-block date |
| The rebuilt board against the committed board with pcbnew: every footprint (position, rotation, every pad's net), track, via, zone outline, the filled copper as a boolean difference, every drawing | 255 / 255 footprints, 2,267 tracks, 692 vias, 14 zones, 107 drawings identical; filled copper differs by 0.0000 mm² on both layers |
| The Gerber and drill files plotted again from the committed board and compared with `03-manufacturing/v2_carrier/gerbers/` | 14 files, 0 lines differ besides the creation dates |
| The zip unpacked | exactly those 14 files, byte for byte: 2 copper, 2 mask, 2 paste, 2 silkscreen, outline, job file, PTH and NPTH drill files, 2 drill maps. No inner layers |
| The outline | centre line from 50.05 to 149.95 mm with a 0.1 mm line: outer edge **100.0 × 100.0 mm**; the job file says 100.0 × 100.0, 2 layers, 1.6 mm, lead-free HASL |
| Drill files | PTH: 0.30 mm (vias), 0.50, 0.95, 1.00, 1.30 and 3.20 mm. NPTH: no hits (the board has no unplated hole) |
| BOM and CPL against the board | 195 designators in both, each fitted on the board, none DNP or hand-soldered; LCSC numbers equal the board's fields; every CPL position within 0.10 mm of its footprint's pad centre; rotations follow JLCPCB's usual offsets (0° passives and diodes, 180° SOT-23, 270° SOIC / TSSOP / PowerPAD) |

The last three rows are now a permanent check in `run_checks.py` ("v2 carrier fab files are the board's").

### 1c. The circuit against the datasheets

Every number below was recomputed from `carrier_design.py`; the limits are from the parts' own datasheets (links at the end). "R15" means `check_pinmap.py` now holds that inequality.

**12 V front end**

| Item | Datasheet | This board | Verdict |
|---|---|---|---|
| Fuse `F101`, Littelfuse 0451004 | 4 A very fast, 125 V, 16 mΩ, melting I²t 3.15 A²s; 200 % opens within 5 s | Load 1.4 A typical, 2.2 A at the Pi's 3.9 A peak, 2.9 A at 9 V. Inrush into `C101` ≈ 0.003 A²s; the rest of the capacitors charge as `Q102`'s gate comes up (~0.1 ms). ISO 7637-2 pulse 2a through the TVS ≈ 0.1 A²s | Right size |
| TVS `D101`, SMCJ22CA | stand-off 22 V, breakdown 24.4–26.9 V, 35.5 V at 42.3 A, 1.5 kW for 1 ms, 6.5 W continuous | Clamp below the INA226's 40 V, the CJ431's 36 V, the capacitors' 50 V and the bucks' 60 V (R15). Pulses 1, 2a, 3 fine | Fine for spikes; **sacrificial in a load dump or a 24 V jump start** (`PCB-51`) |
| Reverse battery `Q101`, UMW SUD50P06-15 | −60 V, gate ±20 V, threshold −1.1 to −2.5 V, < 20 mΩ at −4.5 V, pins G / D (tab) / S | Gate −4.95 V at 12 V, −3.7 V at 9 V, −14.6 V at the clamp (R15). Reversed: gate at 0, −12 V across it (−47.5 V in pulse 1) | Right; thin below 7 V, where nothing runs anyway |
| Disconnect `Q102` | the same part, source to source with `Q101`; avalanche 125 mJ | Opening it with `L101` carrying 15 A dumps 0.8 mJ into it | Right |
| Latch `Q103`–`Q105`, `U102`/`U103` | CJ431: reference 2.487–2.513 V, bias up to 1 mA at the knee, pins 1 REF / 2 K / 3 A | Sets at 1.4–2.1 mA through `R110` (above the 431s' 1.25 mA worst-case bias); trips at 5.62 / 5.83 / 6.02 V; holds from 6–7 V. Power-up: both references at 0 V, no current. Hot-plug: `C101` holds the edge to ~2 V/µs, which pushes about 12 µA through each PNP's 6 pF collector-base capacitance: 0.06 V across its 4.7 kΩ base resistor, against the 0.5 V it takes; `C108` covers faster edges. Load dump: the trigger node follows the supply | Re-derived independently: as designed. **Its window is boxed in** (`PCB-46`) |
| π filter | `L101` 6.8 µH, 12 A saturation, 25 mΩ; electrolytic tan δ ≤ 0.14 | Resonance ~10 kHz, 0.42 Ω; peak ~1 Ω with the electrolytic's ESR at 1–2 Ω (not in its datasheet), against the bucks' −4.8 Ω at 12 V / 30 W | Damped enough; weakest in deep cold at full load |

**Both bucks (TPS54560B)**

| Item | Datasheet | This board | Verdict |
|---|---|---|---|
| Output voltage | reference 0.792 / 0.800 / 0.808 V | 82 kΩ / 15 kΩ, 1 %: **5.04 / 5.17 / 5.31 V** (R15). Low side: at the Pi after 0.05 Ω of lead at 3 A, ≥ 4.88 V, above USB's 4.75 V and the Pi's warning at 4.63 V ± 5 %. High side: 5.17 V typical is inside USB's 5.25 V; the 5.31 V corner (every tolerance high, no load) is 0.06 V over it, and inside what Raspberry Pi's own supply for the Pi 4 delivers (5.1 V with ± 5 % load regulation: up to 5.36 V). The Pi's absolute maximum is 6.0 V | Right |
| Frequency | f = 92417 / RT^0.991; 200 kΩ → 450 / 500 / 550 kHz | 220 kΩ → 441 kHz, 200 kΩ → 485 kHz, each ± 10 % | Right (their difference is not a fixed 44 kHz: `PCB-56`) |
| Inductor | ripple > 150 mA; saturation above the 6.3–9.5 A current limit | 1.1 A ripple at 14.4 V, 5.55 A peak at 5 A; 12 A saturation, 8.5 A rated | Right |
| Diode SS56C | 60 V, 5 A, 0.68 V at 5 A, 45 K/W | 60 V against a 35.5 V clamp; 0.75 W at 2.4 A, 1.35 W at 3.9 A | Right; hot at 5 A (`PCB-49`) |
| Compensation | TI's 5 V / 5 A example: 16.9 kΩ, 4.7 nF, 47 pF with 87 µF | 18 kΩ, 4.7 nF, 47 pF with ~89 µF: crossover ~30 kHz by TI's formula (under a tenth of the switching frequency), zero 1.9 kHz, pole 188 kHz | Right (the schematic's note says 21 kHz) |
| Enable | threshold 1.1–1.3 V, 1.2 µA + 3.4 µA; pin maximum 8.4 V | 1 MΩ / 150 kΩ: start 7.2 / 8.0 / 8.8 V, stop 4.6 V; 5.2 V on the pin at the clamp (R15) | Right. `C213` also holds EN up through short dips (`PCB-50`) |
| Soft start, BOOT, minimum on-time, input capacitors | 1024 cycles; 0.1 µF ≥ 10 V; 135 ns; ≥ 3 µF effective | 2.3 ms; 100 nF 50 V X7R; 300 ns at the clamp; 2 × 10 µF 50 V a buck | Right |
| Light load | pulse skipping below ~25 mA; discontinuous below half the ripple | The ESP32 buck (0.3 A) runs discontinuous most of the time | Fine |
| Its own overvoltage comparator | 109 % of the reference | 5.64 V on this rail: inside the latch's window. A modelled recovery from a dip or an overload peaks at 5.45–5.59 V on a typical board, 5.6–5.9 V at the tolerance corners (`PCB-46`) | A fact to design the bench test around |
| Heat | 92 mΩ switch (190 mΩ max), 42 K/W on the standard 4-layer test board | Estimate on this 2-layer board: fine at the real 2.4–3 A, at the limit near 4 A in a 65 °C box (`PCB-49`) | Bench |

**Everything else**

| Block | Checked | Verdict |
|---|---|---|
| 3.3 V regulator XC6206P332 | pins 1 VSS / 2 VOUT / 3 VIN; 200 mA, 6 V input. Input 5.04–5.31 V; load ~25 mA (CC1101 17 mA receiving), 47 mW | Right |
| INA226 × 2 | pins and addresses (A1 A0 = 00 → 0x40, 01 → 0x41); inputs and VBUS 40 V maximum against the 35.5 V clamp; 10 mΩ × 5 A = 50 mV of 81.92 mV; 10 Ω filters; sense lines strapped from the shunt pads themselves | Right |
| Optos ICPL-356-50C | pins 1 A / 2 K / 3 E / 4 C; CTR 200–400 % at 5 mA; 80 V. 2.4 kΩ + indicator LED: 2.4 / 3.9 / 5.3 mA at 9 / 12.6 / 16 V; a 10 kΩ pull-up needs 0.33 mA, ≥ 3× margin with the CTR derated to 50 %. Reverse diode; 62 mA for 2 ms in ISO pulse 1. Lamp out: the input reads lit above ~4 V and adds 5 mA to the circuit (too little to matter to a bulb-out detector) | Right |
| MOSFET outputs | AO3400A (door LEDs 13.5 mA through 2 × 470 Ω, 22 mA into a short; fan) and HL2310A (piezo): thresholds ≤ 1.45 V and ≤ 2.0 V against a 3.3 V drive; 100 kΩ pull-downs; flyback diodes on the piezo and the fan | Right |
| I2C | 4.7 kΩ to 3V3; 0x20, 0x40, 0x41, 0x48, no clash; the INA226's SCL limit (its supply + 0.3 V) is met because pull-ups and supply share a rail; the Pi-side 2N7002s' body diodes face the carrier bus and their gates are the Pi's GPIO18 | Right. Five expander inputs float (`PCB-54`) |
| ESP32 DevKit V1, 30 pins | GPIO0 not on the header; GPIO2 and GPIO12 open; GPIO5 is the CC1101's chip select (pulled up at reset); GPIO15 reads the rail-up divider (low at boot only mutes the ROM log); 34 / 35 / 36 / 39 are inputs with external drive or pull-ups; the only analog input is on ADC1 (GPIO32); GPIO14's boot burst only flickers the right LED; `PI_INHIBIT` on GPIO26 has a pull-down and no boot activity; UART0 untouched | Right. The pin order has no manufacturer drawing: compare the DevKit's silkscreen with the carrier's at G7 |
| CC1101 module | EBYTE's table and drawing: 1 GND, 2 VCC (1.8–3.6 V), 3 GDO0, 4 CSN, 5 SCK, 6 MOSI, 7 MISO, 8 GDO2; supplied from 3V3 through a ferrite; the socket's rows are the right way round for a module plugged in component side up | Right (R13, R14) |
| Connectors | J7: the 6-pin Pixhawk GPS order (5 V, TX, RX, SCL, SDA, GND); J6 as the README's table; J5 three 5 V / GND pairs; J2 / J3 pre-crimped GH pigtails; XH headers keyed apart from GH | Right |
| Test pads | 23 signal and rail pads + 2 ground pads, all on the parts side, none under a module | Right |

### 1d. The layout, measured on the board file

| Measured | Result |
|---|---|
| The 5 A path (`SW_PI` → `L201` → `R211` → `J5`) | 2.0 mm straps (1.0 mm for 4.9 mm at the IC's switch pin) under 134 and 378 mm² pours, top layer only, no via |
| The 12 V path (≤ 3.3 A) | 1.5–2.0 mm straps (0.8 mm for the last 3.4 mm into each IC) under 50–129 mm² pours, top layer only, no via |
| Hot loops | 59 mm² and 38 mm round on each buck: input capacitor 3.4 mm from VIN, diode 4.9 mm from the switch pin, the two ground ends 14.5 mm apart, joined through the bottom layer (2–3 vias each). Larger than TI's layout; a 60 V part on a 12 V bus has the headroom |
| Ground under the bucks and the radio | Bottom-layer fill 80 % (Pi buck), 83 % (ESP32 buck), 62 % under the CC1101 module; signal tracks cross all three (`PCB-52`). Nothing runs under `L201`; a 12V_RP track runs under `L301` (a shielded part) |
| Thermal vias | 4 × 0.60 / 0.30 mm in each PowerPAD, none under a paste aperture; 7–8 ground vias within 6 mm of each IC |
| Clearance at 12 V nodes | ≥ 0.151 mm to any other net, all under solder mask (IPC-2221's usual figure for coated outer conductors up to 50 V is 0.13 mm; quoted from memory, the standard was not fetched) |
| Part spacing | pads of different parts ≥ 0.60 mm apart; JLCPCB's minimum table asks 0.18–0.5 mm |
| Courtyards, heights, keep-outs | the generator's checks: 0 problems; DRC's courtyard check: 0. Nothing over 16 mm; nothing over 6 mm in the fan zone |
| Polarity and pin-1 marks | every footprint keeps its silkscreen mark; the board carries no reference designators (they are on the 1:1 drawing). The hand-soldered parts can't be confused: each footprint shape belongs to one part number |
| Fiducials, rails, tooling | none on the board. JLCPCB asks for rails and fiducials on Standard PCBA only; tooling holes it adds itself (`PCB-47`) |
| Edges and mounting holes | fitted SMD pads ≥ 1.95 mm from the edge except the three GH connectors' anchor pads (0.70 mm, by design); copper ≥ 0.35 mm (DRC). Nearest part to an M3 hole: 6.7 mm from its centre |

### 1e. Manufacturing data

- **All 64 LCSC numbers** (58 BOM lines, 6 hand-solder parts) were asked from JLCPCB's parts search on 2026-12-04, and from LCSC's product data for the brand, the package and the datasheet. Each is the part and the package the footprint was drawn for. Classes: 47 basic, 5 preferred, 6 extended, as the BOM says. **Economic PCBA:** every one carries the catalogue's ordinary part type (0); the parts JLCPCB assembles in Standard PCBA only, such as its ESP32 modules, carry 2. JLCPCB doesn't document that field, so the quote page stays the proof (G8). The 13 semiconductors' pinouts were then read in the datasheets themselves, not on the distributor's page (R13).
- **Stock:** everything above 5,000 except the inductor `C408485`: 738 and falling (`PCB-48`). The six hand-solder parts are in LCSC retail stock (6,800 to 250,000).
- **Hand-solder list:** complete (9 SMD + 7 through-hole = the 16 parts flagged in the design) and realistic: no two different parts share a footprint shape, the ground pads of `C104` and `U801` have thermal spokes, and the rest sit on small pours.
- **Could not be checked:** JLCPCB's and LCSC's web pages need a browser session, so the same data came from their search interfaces. Whether JLCPCB's stencil pastes the unpopulated hand-solder pads (the README says so) is unconfirmed; with HASL the pads are tinned either way. Prices are JLCPCB's list prices of the day, not a quote.

### 1f. What this audit changed

Nothing in the design or its fab files. Added: rules R13–R15 and eight self-test cases in `check_pinmap.py`; two checks in `run_checks.py`; `carrier_variants.py` with the `lite` and `minimal` files; `check_jlc_parts.py`; `buck_recovery_model.py`; the order and bring-up steps in the carrier README; gate G1, G3, G7, G8 and bench test B3b in the premortem; a firmware rule in `pins_v2.h`.

## 2. Is it simple, or over-complicated?

Counts are parts in the netlist; "placed" are the ones JLCPCB assembles.

| Block | Parts (placed) | What it is for | In a consumer car accessory? | If deleted | Its own risk |
|---|---|---|---|---|---|
| 12 V entry: fuse, TVS, reverse-battery FET | 7 (4) | Shorts, wiring spikes, a reversed battery | Yes (usually a diode instead of the FET) | The first spike or reversal kills the board | Low. The TVS and fuse are sacrificial in a load dump (`PCB-51`) |
| **Overvoltage disconnect: `Q102`, latch, two supervisors, two dump FETs** | **27 (26)** | The Pi, display and cameras survive a 5 V regulator that fails high | **No.** Chargers and dashcams have nothing like it | That protection. The TVS and fuse then limit a failed regulator to ~8–9 V for a few ms, which a Pi 4 (6.0 V maximum) may not survive | **The highest on the board.** A false trip switches everything off until the next key cycle. Wrong twice in review (`PCB-43`, `PCB-44`); its window can't be moved (`PCB-46`); it sits beside the Pi buck's hot loop (`PCB-52`) |
| 5 V clamps (2 × SMBJ6.0CA) | 2 (2) | Fast spikes on the rails | Sometimes | Little | None to speak of |
| π filter | 5 (4) | Keeps switching noise off the car's wiring (AM radio) | Yes, usually smaller | More conducted noise | Low |
| 12 V current monitor (INA226) | 6 (5) | Telemetry | No | Nothing the firmware uses | Its 40 V limit is why the TVS is a 22 V part; a 0.5 mm-pitch IC on 12 V |
| Pi buck, 5.17 V | 23 (22) | The main job | Yes: it is the charger | — | Heat near 4 A in a hot box (`PCB-49`) |
| Pi start delay, inhibit, rail-up sense | 7 (7) | The Pi doesn't boot into a crank; an ESP32 reset can't cut a running Pi | No (a dashcam just boots) | The Pi can brown out while cranking if the feed is alive | Low (`PCB-50`) |
| Pi rail monitor (INA226) | 6 (5) | Telemetry | No | Nothing the firmware uses | Puts the hand-soldered shunt `R211` inside the feedback path (`PCB-45`) |
| ESP32 buck, 5.17 V | 24 (23) | A second rail, so the TPMS side runs while the Pi is held off, and the Pi's load steps stay off the radio's supply | No: one rail | With one rail the ESP32 could not hold the Pi off without cutting its own supply | Low: a copy of the Pi stage. A 5 A part on a rail that draws 0.3 A, but it shares both BOM lines, so it costs about $3 |
| DevKit feed, 3.3 V regulator, radio supply filter | 11 (10) | The CC1101 and the logic need 3.3 V | Yes | — | Low |
| Four rail LEDs | 8 (8) | Bring-up at a glance | One, perhaps | Nothing | None |
| ESP32 DevKit on sockets, 8 series resistors | 9 (8) | The controller; each resistor is a cut point and limits back-feed | A soldered module | Harder rework | Sockets and vibration: a dab of RTV |
| CC1101 socket | 2 (0) | The radio | — | — | — |
| Two blinker inputs (optos) | 18 (16) | The feature. Isolated from the lamp wiring | A divider and a clamp | With a divider: no immunity to ground offsets in the door | Low |
| AUX input (third opto) | 9 (9) | A spare | No | Nothing | None |
| Button input, ACC voltage sense | 8 (8) | ACC sense feeds the Pi sequencing; the button is a spare | Partly | The crank hold | None |
| Door LED drivers and ports | 12 (12) | The feature | Yes | — | Low |
| Piezo driver and port | 6 (4) | The feature | Yes | — | A dead short can take `F101` before the PTC (`PCB-51`) |
| Fan driver and header | 5 (4) | Cooling | Yes | — | None |
| I2C pull-ups, TMP75, TCA9534 expander | 8 (6) | Board temperature for the hot-start hold; the expander exists because the DevKit ran out of pins (fan, AUX, the Pi's I2C-enable line) | No | Fan always on; no hot-start hold | Five floating inputs (`PCB-54`) |
| Pi link: UART | 3 (2) | The link the system uses | — | — | None |
| Pi link: I2C switch | 6 (6) | The Pi on the carrier's I2C bus, for a hand-over protocol that isn't written | No | Nothing | None (off by default) |
| GPS port | 9 (4) | The speed gate's fallback when the OBD-II dongle is silent | — | The fallback | None |
| Six unfitted headers, 23 + 2 test pads, 4 mounting holes | 33 (0) | Rework and probing | No | A first board you can't repair | None: they cost nothing |

**Totals.** 255 parts in the netlist: 195 placed by JLCPCB on 58 BOM lines (47 basic, 5 preferred, 6 extended), 16 hand-soldered (9 SMD, 7 through-hole), 15 unfitted rework options, 29 pads and holes. 12 ICs of 7 kinds (2 × TPS54560B, 2 × INA226, 2 × CJ431, 3 optos, XC6206, TMP75, TCA9534), 14 transistors of 6 kinds, 20 diodes and LEDs, 8 fitted connectors.

**Where the gold-plating is, plainly:**

- **The latching overvoltage disconnect, on top of the TVS clamps.** It is the only thing between a failed regulator and about $150 of Pi, display and cameras, so it is not silly. But it is 27 parts guarding against a failure a 60 V regulator on a clamped 12 V bus very rarely has, it has already been wrong twice, and its failure mode is the whole unit off. Its trip window is boxed in between the regulator's own overvoltage comparator and the Pi's maximum, so it can't be made more forgiving. This is the block to watch on the bench and the first to drop if it misbehaves.
- **Two INA226 current monitors.** Nothing reads them. One forces the lower-voltage TVS; the other is the reason a hand-soldered shunt sits in the Pi buck's feedback path.
- **The TCA9534 expander** exists to add three signals, of which only the fan matters, and "fan on whenever ACC is on" does that with a resistor. **The TMP75** is honest: one optional part for one firmware feature.
- **The AUX input and the Pi's I2C switch** serve no written code.
- **The second TPS54560B** is oversized for a 1 A rail but is not where the complexity is: it is a copy of a stage that has to exist anyway, and the separate rail is what lets the ESP32 hold the Pi off. Keep it.
- **Firmware features nothing reads yet:** both INA226s, the AUX input, the expander's spare pins and J9, the `$I2C` hand-over and the Pi's I2C6, the GPS compass link, the button input. The TMP75 and the fan are planned, not written.
- **Not gold-plating:** the test pads, 0 Ω links, unfitted headers and series resistors. On a first board they are the cheapest insurance there is.

## 3. Can we simplify it?

Three ways, compared with rev A as it stands. JLCPCB figures are estimates from its list prices of 2026-12-04 for 5 boards with 2 assembled (the same method reproduces the README's ~$55 for the full board).

| | Rev A, full | (i) Same board, `lite` assembly | (i) Same board, `minimal` assembly | (ii) Rev B-lite: a reduced netlist, same outline and connectors | (iii) A bought 12 V → 5 V converter + a small signal board |
|---|---|---|---|---|---|
| What goes | — | Both INA226s and their filters, the expander, the AUX input, the Pi's I2C switch: 26 parts | `lite`, plus the latch, both supervisors and dump FETs, the GPS port, the TMP75: 56 parts | The same as `minimal`, and also `Q102`, both shunts, the unused footprints and their copper. The fan moves to GPIO4 (the unused button pin) | Both bucks, the whole 12 V front end, the latch, the monitors. The ESP32, CC1101, two optos, four MOSFETs and the connectors go on a protoboard or a new small PCB |
| Parts JLCPCB places | all | 169 | 141 | about 139 | 0 on a protoboard; about 60 on a new board |
| Extended-fee parts | 6 | 4 | 3 | 3–4 | 2–3 |
| JLCPCB merchandise | ~$55 | ~$44 | ~$40 | ~$39 | $12–30 for one or two converters (typical shop prices, not quoted), plus a board or a protoboard |
| Hand soldering | 9 SMD + 7 THT | the same (the TMP75 optional) | 7 SMD + 7 THT | 4 SMD + 7 THT | about 60 joints by hand on a protoboard |
| Protection lost | — | none | the Pi's protection against a regulator failing high | the same as `minimal` | whatever the bought module doesn't have; the fuse and reverse protection must be re-made |
| Features lost | — | current telemetry, fan on/off from the ESP32, the spare input, the Pi on the I2C bus | also the GPS speed fallback and the hot-start hold | the same as `minimal` (the fan stays controllable) | the ESP32 holding the Pi off during a crank, rail-up sense, one tidy unit |
| Risk | the bench items on the order gate | the same; fewer parts on the board | the same, minus the latch's false trips, plus an unprotected Pi | a new route (10–25 minutes an attempt) and a new audit of new copper: new unknowns for no function gained | an unknown converter next to a 315 MHz receiver and an AM radio; many cheap ones give 5.0 V, which is why the Pololu was dropped (C4); hand wiring in a vibrating car |
| Effort to get there | none | none: upload the other BOM and CPL | none: the files exist | days: netlist, route, checks, audit | an evening or two, plus finding a converter that is quiet and gives 5.1–5.2 V |
| Layout risk | — | zero | zero | all of it | n/a |

**(i) is prepared and checked.** [carrier_variants.py](../01-hardware/v2/carrier/carrier_variants.py) names seven blocks that may be left off and checks each of them, and both variants, against the netlist: no fitted transistor, IC or module pin is left without a DC path that had one on the full board; every supply path the fitted parts need is complete through low-resistance parts only; every ESP32 pin of `pins_v2.h` still reaches its circuit (the GPS block gives up its two pins, and says so); the variant's CPL is the default CPL minus rows, byte for byte. Its self-test proves the checks bite: leaving off `R211`, `R104`, `R109`, `R611`, `R203` or `R311`, keeping the dump FETs without their gate resistors, dropping the GPS resistors without saying so, or the AUX input without the expander are all caught. The files are in [variants/lite](../03-manufacturing/v2_carrier/variants/lite/README.md) and [variants/minimal](../03-manufacturing/v2_carrier/variants/minimal/README.md); the default files are untouched and stay the default.

| Block | References left off | Fit in their place | The board still works because |
|---|---|---|---|
| `monitors` | U101, R105, R106, C106, C107, U202, R212, R213, C214, C215 | Nothing new: the shunts `R104` and `R211` stay (the same 10 mΩ parts, or a 0 Ω 2512) | The shunts are the current path; the INA226s only tapped them. The Pi buck's feedback reaches `5V_PI` through copper, not through `R213` |
| `expander` | U802, C802, R803 | Nothing | `R611` holds the fan's gate at 3.3 V: the fan runs whenever the rail is up |
| `aux_input` (only with `expander`) | R511, R512, D505, U503, D506, R513, C503, R514, R515 | Nothing | J1 pins 3–4 become unconnected terminals |
| `pi_i2c` | Q901, Q902, R911, R912 | Nothing | J6 pins 5–6 end at open pads; the UART on pins 1–3 is separate. `R903` / `R904` stay as a pull-down on pin 4 |
| `ovp_latch` | R110, C108, R115, R116, R117, Q103, Q105, R112, R113, C109, Q104, R114, R118, R119, U102, R217, R218, C216, Q202, U103, R314, R315, C318, Q302 | Nothing: `Q102` stays with `R108` / `R109` | `Q102`'s gate keeps its divider and nothing can pull it up any more: it is a second series FET that is always on. No dump FET is left with a floating gate |
| `gps` | J7, F901, C901, R905, R906 | Nothing | GPIO27 and GPIO33 end at the DevKit socket |
| `board_temp` | U801 | Nothing | The sequencer skips the hot hold when no sensor answers |

**(ii) on paper.** Rev B-lite keeps the outline, the four M3 holes, every connector position and the two-buck power path, and drops what `minimal` leaves unfitted, with its copper. A new board would also be the place to: give both P-FET gates a 15 V zener and a single resistor (full gate drive from 6 V up, no divider to stress at the clamp); choose the TVS for the car's own load-dump clamp once no 40 V part hangs on the bus; sense the Pi buck's feedback at its output again (no shunt in the loop); add tooling holes and more thermal vias; put anything that latches away from the hot loop. None of that is needed for rev A to work, and every one of them is new copper to audit.

**(iii) on paper.** The honest consumer answer is a hardwire kit or a car USB-C supply for the Pi and a second small one for the ESP32 side. Rev A already contains this as a fallback: `J11` hands the protected 12 V to an outside module and `J5` / `J12` take its 5 V back, with the on-board bucks' 0 Ω links removed.

**Recommendation: (i), the `lite` assembly on the rev A board, with the latch fitted and a rule for the bench.** Why:

- It removes what nothing uses, and nothing that protects. Two of the six extended-part fees go, the merchandise drops to about $44, and the margin under the $59.00 shipping threshold grows from about $4 to about $14, which also takes the sting out of a price moving at checkout (`PCB-P12`).
- It costs no layout risk and no time: the Gerbers are the audited ones.
- The latch stays because the decision is not symmetric. Fitted, it can be switched off in ten minutes by lifting `U102` and `U103`; unfitted, getting it back means 24 small parts by hand. So decide it with evidence: if it passes its bench tests (trip window, no trip on a supply dip, a plugged-in capacitor or a load release, quiet at full load), keep it. If it sets once with healthy rails, don't tune it: lift the two parts and run the `minimal` circuit.
- (ii) spends days and a fresh route to reach what (i) reaches today, and (iii) trades a regulator whose every number is known for one whose noise and voltage are not, next to a 315 MHz receiver.

Rev B-lite becomes the right move only if a respin is needed anyway, after rev A has been on the bench.

## What could not be checked here

- Nothing was built: every thermal figure is an estimate (55 K/W for the buck IC on this board and 45 K/W for the diode are assumptions), and so is the overshoot after an overload or a supply dip. The model takes the pessimistic reading of the TPS54560B datasheet: its overview says an overload resets the soft-start timer, which would remove the overshoot, but not what counts as an overload.
- ISO 7637-2 and ISO 16750-2 were not read (they are not free): the pulse figures are the commonly quoted ones.
- The Sunlord MWSA1004S inductor has no datasheet at LCSC: its 12 A / 8.5 A / 25 mΩ are JLCPCB's listing; the footprint is KiCad's for that series.
- The 47 µF / 10 V 1206 capacitors' loss of capacitance at 5.17 V (about 62 %, leaving ~89 µF of 235 µF) is the project's figure, not read from Samsung's curve; TI's example keeps 62 % of three 47 µF parts. With 70 µF instead of 89 µF the loop still crosses over under a tenth of the switching frequency.
- The electrolytic's ESR at 10 kHz is not in its datasheet.
- The DOIT DevKit V1 has no manufacturer drawing; your board's silkscreen and row spacing are the reference (G7).
- Your own CC1101 module, DevKit, GPS cable and pigtails were not seen.

## Sources

Read on 2026-12-04. Datasheets: [TPS54560B](https://www.ti.com/lit/ds/symlink/tps54560b.pdf) · [INA226](https://www.ti.com/lit/ds/symlink/ina226.pdf) · [TMP75](https://www.ti.com/lit/ds/symlink/tmp75.pdf) · [TCA9534](https://www.ti.com/lit/ds/symlink/tca9534.pdf) · [XC6206](https://product.torexsemi.com/system/files/series/xc6206.pdf) · [AO3400A](https://www.aosmd.com/res/datasheets/AO3400A.pdf) · [CJ431](https://datasheet.lcsc.com/datasheet/pdf/dca1b312f3e4467c9202db2f691d7926.pdf?productCode=C3113) · [UMW SUD50P06-15](https://datasheet.lcsc.com/datasheet/pdf/ad143a44795b6b807116051625f44df7.pdf?productCode=C7503186) · [SMCJ22CA](https://datasheet.lcsc.com/datasheet/pdf/63434cf44d11833c6d7a145dda2ad39c.pdf?productCode=C41411759) · [SMBJ6.0CA](https://datasheet.lcsc.com/datasheet/pdf/43437000557a07651fec9de49be51725.pdf?productCode=C2925451) · [SS56C](https://datasheet.lcsc.com/datasheet/pdf/6e5ce23cd9ddeee65478ea878926b4ac.pdf?productCode=C18199187) · [HL2310A](https://datasheet.lcsc.com/datasheet/pdf/eca34b7540b34f6806549376e81030dc.pdf?productCode=C7420347) · [2N7002](https://datasheet.lcsc.com/datasheet/pdf/a141b8bd86b14475955ac8c4d3eea0a8.pdf?productCode=C8545) · [MMBT5401](https://datasheet.lcsc.com/datasheet/pdf/553ad12786934f14af6e8e5497602bb3.pdf?productCode=C8326) · [MMBT5551](https://datasheet.lcsc.com/datasheet/pdf/fbe794687e874b67878cb4333bd9a287.pdf?productCode=C2145) · [ICPL-356](https://datasheet.lcsc.com/datasheet/pdf/7e8d18a55c67207935bddedf8d24455f.pdf?productCode=C42432283) · [Littelfuse 451 fuse](https://datasheet.lcsc.com/datasheet/pdf/00c9748756ca418792b5b22a2bd74996.pdf?productCode=C27515) · [mSMD050-60V](https://datasheet.lcsc.com/datasheet/pdf/e1487bc6c2f1d36a5880d4066745cc77.pdf?productCode=C70113) · [DMBJ RVT electrolytic](https://datasheet.lcsc.com/datasheet/pdf/f0a865b841864fb1f67292a6eb3bf84a.pdf?productCode=C970679) · [Raspberry Pi 4 Model B](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-datasheet.pdf) · [Raspberry Pi 15 W USB-C supply](https://datasheets.raspberrypi.com/power-supply/15w-usb-c-power-supply-product-brief.pdf).

Drawings and rules: [EBYTE E07-M1101D-SMA pins](https://www.cdebyte.com/products/E07-M1101D-SMA/2) and [its drawing](https://www.cdebyte.com/Uploadfiles/Picture/2024-11-20/20241120175756205.jpg) · JLCPCB: [tooling holes](https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order), [edge rails and fiducials](https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order), [minimum spacing of SMD parts](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components).
