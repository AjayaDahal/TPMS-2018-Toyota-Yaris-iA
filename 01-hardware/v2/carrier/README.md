# v2 carrier PCB, rev A

100 × 100 mm, 2 layers, 1.6 mm, 1 oz copper both sides, lead-free HASL, tented vias. It carries the ESP32 DevKit and the CC1101 module on sockets, and powers the Raspberry Pi 4, the TS-7 display and itself from the car's 12 V ACC. It also senses both blinkers and drives the door LEDs, the piezo (J4 "BUZ": the piezo sits inside the dash unit, and J4's button pins 1–2 stay free), the lid fan, the Pi link (UART, plus I2C the Pi switches on) and the GPS port. It sits behind the Pi in the [printed enclosure](../../enclosure/README.md), parts facing the lid. Its back, the side facing the Pi, carries the signature: the [AjayaDesign](https://ajayadesign.com/) logo over "Designed by Ajaya Dahal for his Basanti 2018, Toyota Yaris iA".

Everything here is generated. Don't edit the KiCad files by hand: change the Python and rebuild.

| File | What |
|---|---|
| [carrier_design.py](carrier_design.py) | The circuit: every part, net, value, LCSC number, DNP and hand-solder flag |
| [carrier_layout.py](carrier_layout.py) | Placement, enclosure keep-outs, the high-current straps, and where the signature sits |
| [build_carrier.py](build_carrier.py) | Generator: schematic → ERC → board → placement checks → straps and GND fan-out → Freerouting (plus a repair pass) → pours → DRC with schematic parity → Gerbers, BOM, CPL, PDFs |
| [make_signature_art.py](make_signature_art.py) → `signature_art.json` | The signature's artwork, as filled polygons: the mark from the website's favicon, and the words in JetBrains Mono Bold, the website's typeface (SIL Open Font License; downloaded once). It checks every stroke and gap is at least 0.18 mm, for JLCPCB's 0.153 mm silkscreen minimum. To change the words, edit them there, run it with plain Python (fontTools, shapely), then rebuild: the copper doesn't change |
| [ovp_latch_model.py](ovp_latch_model.py) | A DC model of the overvoltage latch, from the values in `carrier_design.py`: the current that sets it, whether a trip opens Q102, and from which battery voltage it holds ([PCB-44](../../../05-Audit-Subsystems/11-carrier-pcb.md)). Plain Python with numpy |
| [buck_recovery_model.py](buck_recovery_model.py) | A cycle-by-cycle model of a 5 V rail recovering from a supply dip or an overload, from the values in `carrier_design.py`: how close the overshoot comes to the latch's window ([PCB-46](../../../05-Audit-Subsystems/11-carrier-pcb.md)). Plain Python |
| [carrier_variants.py](carrier_variants.py) | Assembly variants: the same board with documented blocks left off (`lite`, `minimal`), each checked against the netlist. Writes their BOM, CPL and lists to `03-manufacturing/v2_carrier/variants/`; the build runs it, and it runs alone with plain Python. See [A lighter assembly](#a-lighter-assembly-same-board) |
| [check_jlc_parts.py](check_jlc_parts.py) | Asks JLCPCB's parts search about every LCSC number in the BOM: still the same part, the library class the BOM says, in stock, not a Standard-PCBA-only part. Run it on the day you order (needs internet) |
| `tpms_v2_carrier_route.ses` / `.json` | The route of record and the board fingerprint it belongs to |
| [docs/](docs/) | Schematic PDF, 1:1 assembly drawing, copper plots, renders |
| [03-manufacturing/v2_carrier/](../../../03-manufacturing/v2_carrier/) | **What you upload:** Gerber zip, JLCPCB BOM and CPL, and the hand-solder and DNP list |

Rebuild (KiCad 10, Java 21+, Freerouting 2.5), with the Python that ships with KiCad:

```powershell
& "$env:LOCALAPPDATA\Programs\KiCad10\bin\python.exe" build_carrier.py
```

```sh
flatpak run --filesystem=home --command=python3 org.kicad.KiCad build_carrier.py   # Linux, KiCad from Flathub
```

The route of record is committed: `tpms_v2_carrier_route.ses` (the Freerouting session) and `tpms_v2_carrier_route.json` (the fingerprint of the board it belongs to: parts, pads, nets, straps, rules). A rebuild of the same board reuses it, even on a fresh clone, so changing values, text or docs never changes the copper (`--reroute` forces a new route). Freerouting isn't deterministic and often leaves a few connections behind in the crowded spots. So each attempt gets a repair pass on the routed board, and the build runs up to four attempts (`--attempts`) until one leaves nothing unconnected by KiCad's count; one attempt takes 10–25 minutes. The DRC at the end is the gate: the build exits with code 2 and "do NOT order yet" if anything is unconnected. Then check the pin map, every part's pinout against its datasheet, the CC1101 socket, the OVP latch and the power stage's margins against the netlist: `python ..\check_pinmap.py` (`--margins` prints the numbers).

**A small netlist change doesn't need a new route.** A changed pin or net changes the fingerprint, and a plain rebuild would route the whole board again. Instead:

```sh
cp tpms_v2_carrier_route.ses /tmp/old.ses
... build_carrier.py --route-from /tmp/old.ses --eco
```

`--eco` imports the old session, drops only its tracks and vias that now touch a pad of another net (and what that leaves dangling), has Freerouting route those nets around the rest of the copper, and takes only those nets from its result. Every other track and via stays where it was, and the adapted session becomes the route of record. It stops with an error if a connection can't be completed. This is how the CJ431 pin swap was fixed ([PCB-43](../../../05-Audit-Subsystems/11-carrier-pcb.md)).

## The circuit in one screen

| Block | Parts | Notes |
|---|---|---|
| 12 V in (J1) | 4 A NANO2 fuse → SMCJ22CA TVS → SUD50P06-15 P-FET (−60 V, reverse battery) → back-to-back SUD50P06-15 OVP disconnect (Q102, latched off by U102/U103 CJ431 + Q103–Q105 until the next key cycle) → π filter (6.8 µH, 3 × 10 µF, 47 µF electrolytic for damping) → 10 mΩ shunt | INA226 at 0x40 measures the 12 V input voltage and the current to both bucks and the piezo; SMCJ22CA clamps ≤ 35.5 V (< 40 V abs max) |
| 5V_PI (J5) | TPS54560B, 441 kHz, 6.8 µH, SS56C (5 A / 60 V), 5 × 47 µF (C206–C210) → 5.17 V, 5 A at room temperature (about 3.5–4 A continuous in a hot box: [PCB-49](../../../05-Audit-Subsystems/11-carrier-pcb.md)) | 10 mΩ shunt + INA226 at 0x41; R203 feedback tapped post-shunt (`5V_PI`) to cancel R211 drop; SMBJ6.0CA clamp + CJ431/AO3400A latching OVP (~5.83 V, 5.63–6.02 V worst case); EN start delay ~1.3 s; `PI_INHIBIT` (GPIO26) can only hold it off; rail-up divider to GPIO15 |
| 5V_ESP | TPS54560B, 485 kHz, 5 × 47 µF (C306–C310) → 5.17 V, 1 A | SMBJ6.0CA + CJ431/AO3400A latching OVP (~5.83 V, 5.63–6.02 V worst case); SS14 into the DevKit's VIN (a USB-powered DevKit can't back-feed the board); XC6206 → 3V3 for the I2C chips; ferrite → 3V3_RF for the CC1101 |
| Inputs | 3 × ICPL-356-50C SOP-4 optos (CTR 200–400 %, 80 V): left and right blinker, AUX (J1 pin 3) | 2 × 1.2 kΩ + indicator LED per input; each lamp return has its own pin |
| Outputs | 2 × AO3400A door LEDs (PWM), HL2310A piezo (12 V from after the shunt, through a 0.5 A PTC), AO3400A fan (on by default) | Piezo FET rated well above F601's 1 A trip threshold |
| Monitors | TMP75 (0x48) board temperature, beside the Pi buck; TCA9534 (0x20) expander: AUX in, fan, the Pi's I2C-enable line (input), 5 spare pins | — |
| Pi link (J6) | XH-6 header; UART: Pi UART0 ↔ ESP32 UART2 through 1 kΩ / 4.7 kΩ. I2C: the Pi's I2C6 (GPIO22/23) onto the carrier bus through two 2N7002 switches (Q901/Q902) | Only the Pi's GPIO18 turns the switches on, and it also powers their Pi-side pull-ups (R911/R912): off, halted or booting, the Pi can't touch the ESP32's bus. See [Connecting the Pi](#connecting-the-pi) |
| Ports | J2/J3 doors (GH-4), J4 piezo (`BUZ`, XH-4), J6 Pi link (`PI`, XH-6), J7 GPS (GH-6); J8 fan | J4/J6 are keyed 2.50 mm JST-XH, so neither fits GH-4/GH-6; GPS is optional on the standard 6-pin Pixhawk pinout |

Every ESP32 signal passes a series resistor next to its DevKit pin. It limits fault current, and it's a cut point for rework.

## Order it at JLCPCB

1. **PCB:** upload `tpms_v2_carrier_gerbers_jlcpcb.zip`. Choose:
   - layers 2, 100 × 100 mm, 1.6 mm, quantity 5. The outline's outer edge is exactly 100.0 × 100.0 mm: its centre line is inset by half the 0.1 mm line, because a size check that counts the line would read 100.1 and leave the 100 × 100 price tier. If the quote shows anything over 100 × 100, stop: the zip is an old one;
   - lead-free HASL (or ENIG if you prefer), copper weight 1 oz on both sides;
   - via covering: "Tented" (default on 2 layers; all vias are ≥ 0.60 / 0.30 mm, so zero small-hole or POFV fee; each TPS54560B PowerPAD has 4 tented thermal vias leaving the center paste area open);
   - **Confirm production file: Yes** (free). Economic PCBA needs 2–3 tooling holes (Ø 1.152 mm, unplated); this board has none, so JLCPCB adds its own ([PCB-47](../../../05-Audit-Subsystems/11-carrier-pcb.md)). In the production file they send, the holes must sit in ground pour and on no track; there is room near every corner, for example at (10.25, 5.25), (90.25, 5.25), (7.75, 90.25) and (95.25, 90.25) mm from the top-left corner, parts side up;
   - everything else at JLCPCB's defaults: green mask, white silk, no gold fingers, castellated holes or impedance control. An option that adds a fee means something was mis-detected: this board needs none. The silkscreen prints on both sides at no extra cost; the back's is the signature.

   The order number prints where the silkscreen says `JLCJLCJLCJLC` (top left), so choose "Specify a location".
2. **Assembly:** PCB Assembly on:
   - **Economic**, top side only, quantity **2**;
   - upload `tpms_v2_carrier_bom_jlcpcb.csv` and `tpms_v2_carrier_cpl_jlcpcb.csv`: the full board. Or, for the lighter assembly, the pair in `variants/lite/` ([below](#a-lighter-assembly-same-board)). Always a BOM and a CPL from the same folder.

   Every line (**58 BOM lines** and **195 placements**: 47 basic + 5 preferred + 6 extended) should match its LCSC part, with **no line marked unmatched or "not placed"**. The 9 hand-soldered SMD parts (8 power parts including Q102 plus the TMP75), the 7 THT connectors, and the DNP rework options are in `tpms_v2_carrier_hand_solder_and_dnp.csv`.
3. **Placement preview:** check every polarized part before you confirm:
   - the diodes: SS56C at D201/D301, SS14 at D304, the 1N4148Ws; the SMCJ22CA at D101 and SMBJ6.0CA at D203/D302 are bidirectional, so either way is fine;
   - the LEDs: D102, D204, D303, D305, D501, D503, D505. JLCPCB marks the cathode `−` and the anode `+`; the `−` must sit on the silkscreen's cathode side (the yellow D303/D501/D503 were 180° off before [PCB-30](../../../05-Audit-Subsystems/11-carrier-pcb.md));
   - pin 1 of every IC: U101, U102, U103, U201, U202, U301, U302, U501–U503, U802 (U801 is hand-soldered);
   - the three inductors L101, L201, L301 are unpolarized;
   - the three JST-GH connectors J2, J3 and J7: mouths toward the bottom edge of the board ([PCB-55](../../../05-Audit-Subsystems/11-carrier-pcb.md)).

   The CPL rotations are fitted to JLCPCB's own footprints by the build, and it reports the worst fit (0.30 mm), but the preview is the last check.
4. **Price & shipping threshold (why the hybrid split exists):** JLCPCB's **Global Standard Direct Line** shipping (cheap, ~$5–$10) requires the **merchandise total to stay under $59.00**. Putting all SMD parts on PCBA pushed the merchandise total above $76, which disabled Global Standard Direct Line and forced **UPS Express Saver (DDP)** ($59.99 shipping + $26.64 duties + $4.44 disbursement = **$167.17 total**). Moving 9 large or easy SMD parts (8 two/three-pad power parts and the SOIC-8 TMP75) to hand-solder keeps JLCPCB merchandise around **~$55 (< $59.00)**, keeping all 195 fine-pitch, PowerPAD, inductor and 0603 parts on machine assembly while unlocking Global Standard Direct Line and saving **~$80–$90** overall: see [Cost](#cost). **The quote is the real number: if it reads ≥ $59.00, stop and don't pay the UPS price** (the `lite` pair is about $10 cheaper).
5. **On the day you order,** run `python check_jlc_parts.py` (`--variant lite` for the lighter BOM): it asks JLCPCB about every part's stock, its library class, and whether Economic assembly still takes it. The three inductors (`C408485`) are JLCPCB-only stock and it is falling: 944 on 2026-12-03, 738 a day later ([PCB-48](../../../05-Audit-Subsystems/11-carrier-pcb.md)). If they are gone, replace all three in JLCPCB's BOM page with `C408487` (MWSA1004S-100MT, 10 µH, the same series and footprint; checked for this board), not with anything else.

## A lighter assembly (same board)

Rev A carries more than the unit needs today: two current monitors, an I/O expander, a spare opto input and an I2C link to the Pi that no firmware reads yet ([page 18](../../../05-Audit-Subsystems/18-carrier-order-readiness-2026-12-04.md) has the block-by-block judgement). They can be left off without touching the board: same Gerber zip, same copper, a shorter BOM and CPL. [carrier_variants.py](carrier_variants.py) defines the blocks, proves from the netlist that the rest still works (nothing fitted is left floating, every supply path is complete, every ESP32 pin still reaches its circuit) and writes the files; `run_checks.py` re-runs it.

| | Full (default) | `lite` | `minimal` |
|---|---|---|---|
| Upload | `tpms_v2_carrier_bom_jlcpcb.csv` + `..._cpl_jlcpcb.csv` | the pair in [variants/lite/](../../../03-manufacturing/v2_carrier/variants/lite/README.md) | the pair in [variants/minimal/](../../../03-manufacturing/v2_carrier/variants/minimal/README.md) |
| Left off | nothing | both INA226 monitors, the TCA9534 expander, the AUX input, the Pi's I2C switch | `lite`, plus the overvoltage latch, the GPS port and the TMP75 |
| Parts JLCPCB places | all of them | 169 | 141 |
| Fee-bearing extended parts | TPS54560B, inductor, INA226, TCA9534, GH-4, GH-6 | TPS54560B, inductor, GH-4, GH-6 | TPS54560B, inductor, GH-4 |
| JLCPCB merchandise, estimated from its prices of 2026-12-04 | ~$55 | ~$44 | ~$40 |
| You lose | — | current telemetry, fan on/off from the ESP32 (it runs whenever ACC is on), the spare AUX input, the Pi on the I2C bus | also the Pi's only protection against a 5 V regulator that fails high, the GPS speed fallback and the hot-start hold |
| What must be fitted in their place | — | nothing: the shunts R104 and R211 stay (they carry the current) | nothing: Q102 with R108 / R109 stays and is simply always on |

`lite` is the recommended order: it keeps every protection and every function the firmware uses, and it leaves about $14 of room under the $59.00 shipping threshold instead of $4. `minimal` is there for the record and for the bench: if the latch misbehaves on a built board, lifting `U102` and `U103` gives the same circuit. The blocks can also be chosen one by one (`python carrier_variants.py --list`). The full board's files stay the default and are never changed by a variant.

## Hand soldering

JLCPCB machine-reflows all 195 hard/tiny SMD parts (both PowerPAD bucks, all three 10×10 mm inductors, both 0.5 mm INA226s, TCA9534, all 3 JST-GH sockets, the OVP latch/dump ICs and FETs, 0603s, LEDs, diodes, and SOT-23s). After the boards arrive, you hand-solder **9 SMD parts** (8 chunky 2/3-pad power parts including Q102 and one 1.27 mm-pitch SOIC-8, ~12 min with a regular chisel-tip iron) and **7 through-hole connectors** (full list with LCSC numbers in `tpms_v2_carrier_hand_solder_and_dnp.csv`).

**Why the inductors stay on PCBA and the TMP75 moved to hand-solder (pre-order audit, [PCB-28](../../../05-Audit-Subsystems/11-carrier-pcb.md)):** the footprint was drawn for Sunlord `MWSA1004S-6R8MT` (LCSC `C408485`), and that part is *JLCPCB-assembly stock only*: LCSC doesn't sell it loose, and the "equivalents" on other sites were never checked against this footprint, saturation current or DCR. A wrong inductor there would kill both bucks. So JLCPCB places the exact part, and the TMP75 (which costs about the same fee) comes off instead: it is a plain SOIC-8, stocked at LCSC, and the board works fully without it (the firmware doesn't read it yet; it is only a temperature monitor).

Order the 9 SMD parts from **LCSC** — every one is the exact part the footprint was made for (~$6–$7 of parts for 2 boards plus LCSC shipping). Don't substitute. Fit them first while the board lies flat: smallest first (`F601`, `F901`, `R104`, `R211`, `F101`), then `U801`, `Q101`, `Q102` and `C104`, then the 7 THT connectors. The board won't power up without `F101`, `Q101`, `Q102`, `R104` (12 V in) and `R211` (Pi 5 V).

| Ref | Part | Buy (qty for 2 boards) |
|---|---|---|
| A1 | 2 × 1×15 female headers, 2.54 mm, standard 8.5 mm tall | Lab inventory. Footprint has both DevKit widths (`0.9` / `1.0`). **Measure your DevKit first** and solder the matching row |
| A2 | 2×4 female header, 2.54 mm (or two 1×4 strips side by side) | Lab inventory. SMA end toward top edge (`CC1101: SMA END`) |
| J1 | 4-pole screw terminal, 5.08 mm: or 2 blue 2-pole blocks, slid together | Lab inventory. Wire entries toward board edge |
| J4 | 4-pin JST-XH vertical header, 2.50 mm (`B4B-XH-A`) | Lab XH kit (`PCB-33`: keyed distinct from `J2`/`J3` GH-4) |
| J5 | 6-pole screw terminal, 5.08 mm: or 3 blue 2-pole blocks | Lab inventory. Wire entries toward board edge |
| J6 | 6-pin JST-XH vertical header, 2.50 mm (`B6B-XH-A`) | Lab XH kit (`PCB-33`: keyed distinct from `J7` GH-6) |
| J8 | 1×2 right-angle pin header, 2.54 mm | Lab inventory. Lid fan |
| C104 | 47 µF / 50 V electrolytic, 6.3×7.7 SMD | LCSC `C970679` (DMBJ `RVT1H470M0607`), qty 2 (LCSC minimum may be 20 — still under $2), `+` toward `12V_PROT`. Its `−` pad has GND thermal spokes |
| F101 | 4 A 2410 NANO2 fast SMD fuse | LCSC `C27515` (Littelfuse `0451004.MRL`), qty 2 |
| F601, F901 | 0.5 A / 60 V 1812 PTC polyfuse | LCSC `C70113` (TECHFUSE `mSMD050-60V`), qty 4 |
| Q101, Q102 | −60 V P-MOSFET TO-252 DPAK, ≤ 25 mΩ | LCSC `C7503186` (UMW `SUD50P06-15`), qty 4 (`Q101` reverse battery, `Q102` back-to-back OVP disconnect). Never a high-Rds(on) part like `FQD11P06` |
| R104, R211 | 10 mΩ 1 % 2 W 2512 current shunt | LCSC `C192580` (TA-I Tech `RLM25FEER010`), qty 4 |
| U801 | TMP75AIDR temperature sensor, SOIC-8 | LCSC `C30389`, qty 2. Pin 1 dot to the silkscreen dot. Optional: leave it off and the board still runs |

Add 1–2 spares of each small part; a dropped 1812 or 2512 is common. Add one spare `F101` and one `SMCJ22CA` (LCSC `C41411759`, the TVS at D101) too: a load dump or a 24 V jump start costs those two parts and nothing else ([PCB-51](../../../05-Audit-Subsystems/11-carrier-pcb.md)). All through-hole ground pins, `C104`'s `−` pad and `U801`'s GND pins connect to the L1/L2 GND pours through thermal reliefs, and the other power parts sit on small local pours, so everything solders cleanly on this 2-layer HASL board with a standard 60–80 W chisel tip and flux. The Economic PCBA stencil also pastes the hand-solder pads, so they arrive tinned.

## Connectors from your lab

Every connector on the board mates with something in the lab inventory.

| On the board | Footprint | From your lab | Notes |
|---|---|---|---|
| J1 (12 V in) | 4-pole 5.08 mm screw terminal, 1.3 mm holes | 2 blue 2-pole screw blocks, slid together | 5.0 or 5.08 mm pitch both fit (0.3 mm play a hole). Wire entries toward the board edge |
| J5 (5 V out) | 6-pole, the same | 3 blue 2-pole blocks | So 5 blocks a board, 10 for two |
| J2, J3 (doors) | JST-GH 4-pin, assembled by JLCPCB | 2 × 4-pin elechawk GH1.25 → Dupont pigtails (20 cm, pre-crimped) | Label Left vs Right (`PCB-33`): the door cable joins the pigtail with solder and heat-shrink |
| J4 (piezo) | JST-XH 4-pin vertical (`B4B-XH-A`), 2.50 mm | Lab JST-XH 4-pin header + housing + contacts | Crimped with PR-3254; keyed distinct from `J2`/`J3` GH-4 (`PCB-33`) |
| J6 (Pi link) | JST-XH 6-pin vertical (`B6B-XH-A`), 2.50 mm | Lab JST-XH 6-pin header + housing + contacts | Keyed distinct from `J7` GH-6 (`PCB-33`); crimp directly onto the 6 peeled Pi ribbon wires with PR-3254. See [Connecting the Pi](#connecting-the-pi) |
| J7 (GPS) | JST-GH 6-pin, Pixhawk pinout | The GPS's own GH cable if it has one, or a 6-pin pigtail | Pins: 1 5 V, 2 TX (to the GPS's RX), 3 RX (from its TX), 4 SCL, 5 SDA, 6 GND. Check the GPS cable against this first; R907/R908 swap TX and RX |
| J8 (fan) | 1×2 2.54 mm right-angle male header | A right-angle strip from the Dupont kit, or a straight one bent 90° | The fan's Dupont plug fits it |
| A1 (DevKit) | 2 × 1×15 female 2.54 mm | Female header strips | Standard 8.5 mm tall: the enclosure allows 16 mm over the board for socket plus DevKit. Cutting a strip costs one position a cut, so plan ~1.5 × 1×40 strips a board |
| A2 (CC1101) | 2×4 female 2.54 mm | A 2×4 socket or two 1×4 strips side by side | — |
| J9–J14 (DNP) | 2.54 mm headers | Male strips, only if you ever need them (`J9` I2C + expander, `J10` alt CC1101, `J11` ext 12 V, `J12` ext 5 V ESP, `J13` `SAFE PWR`, `J14` `SAFE PI`) | — |

The Preciva PR-3254 crimps Dupont and JST-XH (2.50 mm) contacts on `J4` and `J6`, while the pre-crimped GH1.25 pigtails cover `J2`, `J3` and `J7` (no GH crimper needed). **Count before you order:** 2 × 4-pin and 0–1 × 6-pin GH pigtails a unit, `B4B-XH-A` + `B6B-XH-A` headers/housings/contacts from the XH kit, 5 two-pole screw blocks a board, and the female strips.

## Connecting the Pi

J6 (XH-6, silkscreen `PI`) is the whole Pi ↔ ESP32 link. At the Pi it uses your 40-pin GPIO ribbon cable: its IDC plug stands ~12.5 mm on the header, where straight Dupont plugs (~22 mm) would hit this board.

| J6 pin | Signal | Pi header pin | Pi GPIO | On the carrier |
|---|---|---|---|---|
| 1 | GND | 6 | — | GND |
| 2 | Pi TX | 8 | GPIO14, UART0 TXD | R901 1 kΩ → ESP32 IO16 (UART2 RX); test pad TP15 |
| 3 | Pi RX | 10 | GPIO15, UART0 RXD | R902 4.7 kΩ ← ESP32 IO17 (UART2 TX); test pad TP16 |
| 4 | I2C enable | 12 | GPIO18 | Gates of Q901/Q902, the Pi-side pull-ups R911/R912, and expander P2 through R903 (the ESP32 reads it) |
| 5 | SDA | 15 | GPIO22, I2C6 SDA | Q901 → I2C_SDA |
| 6 | SCL | 16 | GPIO23, I2C6 SCL | Q902 → I2C_SCL |

**Wiring it:**

1. Push the ribbon's IDC onto the Pi's GPIO header with the red stripe (conductor 1) on pin 1, the header's end away from the USB ports. Conductor n is then pin n.
2. Cut the ribbon ~10 cm from that plug and peel off conductors 6, 8, 10, 12, 15 and 16. Trim the other 34 back a few millimetres and seal their cut edge with heat-shrink or tape: pins 2 and 4 are the Pi's 5 V. Strip 3 mm of each of the six.
3. Crimp JST-XH female contacts onto the 6 peeled ribbon conductors with PR-3254 (fold the stripped 28 AWG conductor double if needed for a solid grip) and snap them into the 6-pin XH housing matching the table above.
4. Before power, and before the IDC goes on the Pi, plug the XH housing into J6 and ring each pin from its IDC hole (a male Dupont pin in the hole makes a probe point) to the board: GND, TP15, TP16, R903, Q901, Q902. Check that the 5 V holes (2, 4) reach nothing.

**Pi set-up**, in `config.txt`, with no `console=serial0,...` in `cmdline.txt`:

```
enable_uart=1
dtoverlay=disable-bt     # the PL011 UART on GPIO14/15 carries the ESP32 link
dtoverlay=i2c6           # I2C6 on GPIO22/23 (pins 15/16): /dev/i2c-6
gpio=18=op,dl            # GPIO18 low from power-on: the Pi stays off the carrier's I2C bus
```

**The I2C bus has one master at a time.** The ESP32 owns it: it polls the INA226s, the TMP75 and the expander all the time, and the Pi's I2C controller can't arbitrate with a second master. So the Pi raises GPIO18 only when the ESP32 isn't using the bus:

- **On the bench, or to rescue a dead ESP32:** DevKit out of its socket (or its EN button held down), then on the Pi `pinctrl set 18 op dh` and `i2cdetect -y 6` lists 0x20, 0x40, 0x41 and 0x48 (and the GPS compass if R909/R910 are fitted). `pinctrl set 18 op dl` when you're done.
- **With the ESP32 running:** only after a hand-over on the UART (a `$I2C` request and grant, reserved in the [protocol](../../../02-firmware/v2/README.md), not written yet). Until then the Pi gets the readings from the ESP32's status lines.

Why I2C6 and not the usual I2C1 (pins 3/5): I2C1 has fixed 1.8 kΩ pull-ups, and GPIO3 low wakes a halted Pi 4. A FET switch lets the carrier's lows through its body diode even when it's off, so the ESP32's polling after shutdown would have booted the Pi again ([LNK-09](../../../05-Audit-Subsystems/07-esp32-pi-link.md)).

**Other links between the two, now and later:**

- **USB:** with the lid off, a 90° micro-USB lead from the DevKit to a free Pi USB port lets the Pi flash the ESP32 (`esptool`, with automatic reset), read its log and reset it. The Wi-Fi OTA service mode is the other way in.
- **SPI isn't possible.** Every usable GPIO of the 30-pin DevKit is taken (GPIO12 must stay open), so there are no pins for an SPI slave. Its SPI bus belongs to the CC1101, and a bus can't have two masters.
- **Room to grow:** I2C devices on J9 (DNP 2×5: 3V3, GND, I2C, the expander's P3–P7 and its interrupt) are reachable from both the ESP32 and the Pi. The rest of the Pi's header (I2C1, SPI0, UART2–5) stays free on the ribbon for Pi-only add-ons.

## First power-up (bench, before the car)

Use a bench supply with a current limit, the DevKit and the CC1101 out of their sockets, and nothing on J5.

1. Look over the INA226s (U101, U202, 0.5 mm pitch) and the TCA9534 (U802) for bridges. With the power off, measure:
   - J1 + to − (more than 10 kΩ), TP4 (5V_PI) to GND and TP6 (3V3) to GND (both more than 100 Ω);
   - **TP3 to TP4: under 1 Ω.** That is R211, which you soldered. The Pi buck's feedback senses after it ([PCB-32](../../../05-Audit-Subsystems/11-carrier-pcb.md)), so with R211 open or cold the buck sees 0 V and drives `5V_PI_RAW` and its 10 V capacitors to the input voltage ([PCB-45](../../../05-Audit-Subsystems/11-carrier-pcb.md)). The Pi is not on that node, but don't power the board until this reads right.
2. 12.0 V, limit **0.25 A**. D102 (green, 12 V) lights. TP1 and TP2 read ~12 V. After ~1.3 s TP3/TP4 read **5.10–5.22 V** unloaded (nominal **5.17 V**), TP5 (5V_ESP) 5.17 V, TP6 and TP7 3.30 V. With no load the input current stays under ~50 mA. If D102 lights and TP1 reads 12 V but **TP2 and every rail stay at 0 V**, the OVP latch has set: see the rework table. Rails that come up here, and a latch that fires in step 3, are together the proof that the CJ431s' pins are the right way round on the real parts ([PCB-43](../../../05-Audit-Subsystems/11-carrier-pcb.md)). Across `R110` you should measure under 0.1 V (the two CJ431s' bias current; the latch needs ~0.55 V).
3. Reverse polarity, limit 0.1 A: no current, nothing lights. Also verify the latching OVP trip (`PCB-31`) on a current-limited bench supply before vehicle install, as in [PCB-P16](../../../05-Audit-Subsystems/11-carrier-pcb.md): with 12 V on J1 and `EN_PI` tied to GND on `J13`, ramp a separate channel limited to 100 mA up from 5.0 V on `TP4` (`5V_PI`). The latch must fire between **5.63 and 6.02 V** (typically 5.80–5.86 V): Q102 opens, TP2 falls to 0 V, and the input draw stays under 10 mA (the latch's hold current) until 12 V is power-cycled. Repeat on `TP5` (`5V_ESP`) with `EN_ESP` tied low.

   Then two tests that the latch stays quiet when nothing is wrong ([PCB-46](../../../05-Audit-Subsystems/11-carrier-pcb.md)), with both bucks running and 1–2 A on J5. (a) A supply dip: feed J1 from the 12 V supply through one Schottky diode and from a 5 V supply through another, and interrupt the 12 V for a moment with a switch or by pulling its lead, ten times; the board sees 12 V → ~4.7 V → 12 V. (b) A sudden load: plug a discharged 470 µF capacitor onto a free J5 pair, ten times. `TP2` must stay at 12 V and both rails must come back by themselves. If the latch sets in either test, don't change its threshold (above it is the Pi's 6.0 V limit, below it the regulator's own overvoltage comparator): lift `U102` and `U103`, and read [page 18](../../../05-Audit-Subsystems/18-carrier-order-readiness-2026-12-04.md) on running without it.
4. Insert the DevKit (antenna end at the `ESP32 ANTENNA END` mark) and flash the firmware. Run an I2C scan: 0x20, 0x40, 0x41, 0x48.
5. Load J5 (an electronic load or power resistors): 1 A, then 3 A, then 5 A for a minute each, with the supply's limit at 3 A. Pass: ≥ 5.05 V at J5 at 5 A (R203 senses after R211) and ≥ 4.95 V at the Pi's GPIO 5 V pin at full load, and U201, D201 and L201 below 85 °C after 10 minutes at 3 A. `TP2` must stay steady and the latch off at every load ([PCB-52](../../../05-Audit-Subsystems/11-carrier-pcb.md)). 5 A is a room-temperature figure: by estimate the buck and its diode reach ~140 °C inside at 5 A on the bench, and in a 65 °C box they are at their limit near 4 A ([PCB-49](../../../05-Audit-Subsystems/11-carrier-pcb.md)). The Pi and the display draw 2.4 A, 3.9 A at peaks.
6. `PI_INHIBIT` high: 5V_PI goes off within milliseconds and comes back ~1.3 s after release.
7. 12 V on J2 pins 1–2: D501 lights and TP12 (BLINK_L_OC) goes low; the same on J3 for the right side. Then the LEDs, piezo and fan from the firmware's test mode.
8. Insert the CC1101 and run bench test B6 (the noise floor with the Pi and the cameras on).
9. The Pi link ([Connecting the Pi](#connecting-the-pi)), with the Pi on J5 and the DevKit out: `pinctrl set 18 op dh` and `i2cdetect -y 6` list 0x20, 0x40, 0x41, 0x48; then `pinctrl set 18 op dl`. With the DevKit back in and its firmware running, `$ESP` status lines arrive on the Pi's `/dev/serial0` at 115200 Bd.

## Fixing it in house

Rev A is built to be reworked, not reordered:

| If… | …do this |
|---|---|
| The Pi buck misbehaves | Remove R201 and R202 (two 1206 0 Ω links) **and** remove R211 and check `D201` / `5V_PI` is not shorted before feeding an external 5 V / 5 A module (`PCB-39`). Then wire the module from J11 (12 V + GND, fit a 2×2 header) to J5's 5 V and GND terminals |
| The ESP32 buck misbehaves | Remove R301 and R309 (`PCB-39`: isolates a shorted `D301` through `L301` before external feed) and wire a 5 V module from J11 to the load side of R309 — **or** drop a 2.54 mm jumper cap across `J13` pins 2–3 (`5V_ESP` ↔ `5V_PI`) to run the ESP rail off the 5 A Pi buck |
| You want to probe/override power rails or buck enables on the bench | Fit a 1×6 2.54 mm header on `J13` (`SAFE PWR`, top edge): `1 GND · 2 5V_ESP · 3 5V_PI · 4 3V3 · 5 EN_PI · 6 EN_ESP` (jumper pin 5 to pin 1 to hold the Pi buck off during testing) |
| You want a 2.54 mm Pi UART / I2C-enable tap (bypassing `J6`) | Fit a 1×4 2.54 mm header on `J14` (`SAFE PI`, top edge): `1 GND · 2 PI_TXD · 3 PI_RXD · 4 PI_AUX_C` (connect a USB-UART adapter, logic analyzer, or Dupont jumper wires directly) |
| A rail needs trimming | Top feedback resistor R203 (Pi, senses `5V_PI`) or R303 (ESP), 0603: 82 kΩ → 5.17 V, 80.6 kΩ → 5.10 V, 78.7 kΩ → 5.00 V |
| The AM radio buzzes | The 441/485 kHz harmonics land in the AM band. Verify TPS54560B minimum on-time (~135 ns) and thermal budget at your highest `12V_BUS` voltage first (`PCB-40`): an intermediate shift (e.g. RT ~75 kΩ ≈ 1.3 MHz, still below AM/FM-IF or above 530–1700 kHz only with verified dropout margins; **43 kΩ** / 2.2 MHz exceeds the 135 ns minimum on-time above ~19 V) |
| The Pi starts too early or too late | C213 (EN delay); remove Q201 to disable `PI_INHIBIT` |
| 12 V is present (D102 lit, TP1) but TP2 and both rails stay at 0 V: the OVP latch sets at power-up | With 12 V off, check that `R110` reads 330 Ω. To find the rail, lift `U102` (Pi) or `U103` (ESP): the board then runs with that rail unsupervised, **on the bench only**. A latch that sets with healthy rails (5.10–5.22 V) is a fault to fix, not to bypass |
| The latch sets after a supply dip, or when a load is plugged onto J5 (D102 lit, TP2 and both rails at 0 V until the next power cycle) | The regulator's overshoot reached the latch's window ([PCB-46](../../../05-Audit-Subsystems/11-carrier-pcb.md)). If the bench shows it more than once, lift `U102` and `U103`: the board then runs without the overvoltage latch (the `ovp_latch` block of `carrier_variants.py`). If it sets at high load only, try `C109` 47 pF → 1 nF first ([PCB-52](../../../05-Audit-Subsystems/11-carrier-pcb.md)) |
| D102 stays dark and nothing powers after a jump start or a battery disconnect | `F101` is open and `D101` (the TVS) is likely shorted: replace both ([PCB-51](../../../05-Audit-Subsystems/11-carrier-pcb.md)) |
| Q101 or Q102 (P-MOSFETs) dies open | Verify no downstream short (`U102`/`U103` OVP clear), then replace or bridge the failed FET's tab to pin 3 carefully only for bench diagnostics |
| You want to measure a bucks' input current with a meter | Lift R104 (the 12 V shunt) and put the meter across its pads |
| A GPIO is wrong or damaged | Lift its series resistor beside the DevKit pin and wire the signal to another pin; five spare expander pins (P3–P7) and I2C are on J9 (fit a 2×5 header) |
| The GPS has TX and RX swapped | Move R905/R906 to R907/R908 |
| The GPS has a compass | Fit R909/R910 (0 Ω) to join it to the I2C bus |
| The Pi's I2C link upsets the ESP32's bus | Remove Q901 and Q902: the Pi is off the bus for good, and the UART is untouched |
| The CC1101 module has another pinout | Leave A2 empty, fit J10 (1×8) and wire the module to it |
| A blinker should use board ground | Fit R505 (left) or R510 (right), 0 Ω. For an isolated AUX input, remove R515 |
| The fan must always run | Remove R612: R611 then holds it on |
| More capacitance | Empty input cap pads: C204/C304 (1206). Output banks C206–C210 and C306–C310 are all populated (5 × 47 µF per rail) |
| The XC6206 (3V3) fails | Remove R311 and fit R312 (0 Ω): the DevKit's own 3.3 V then feeds the I2C chips and the radio |
| Something draws too much | Read the INA226s (0x40: 12 V in, 0x41: Pi 5 V) and the TMP75; probe the test pads |

There are 23 signal and rail test pads plus 2 GND pads, all on the parts side and clear of the `A1`/`A2` sockets.

## Cost

An estimate for 5 boards with 2 assembled, from JLCPCB's live part prices with their attrition and minimum quantities. JLCPCB's quote at checkout is the real number.

| Item | Estimate |
|---|---|
| 5 bare boards: 2 layers, 100 × 100 mm, 1.6 mm, 1 oz, lead-free HASL, tented vias | $2 (standard JLCPCB 2-layer price) |
| Economic PCBA: setup fee and stencil | ~$9.70 ($8.18 + $1.53) |
| Extended-part fees: **6 extended lines** × ~$3.07 (5 lines moved to Preferred at $0; 8 chunky 2/3-pad SMD power parts and the TMP75 moved to hand-solder to stay under $59) | ~$18.40 |
| Parts for 2 boards: 6 extended + 5 preferred + 47 basic (58 BOM lines), with JLCPCB's attrition and minimum quantities | ~$23–$24 |
| Placement: 195 placements and ~500 solder joints a board at ~$0.0016 a joint | ~$1.60 |
| **JLCPCB merchandise subtotal (must stay < $59.00 for Global Standard Direct Line)** | **~$55** (< $59.00; ~$47–$52 w/ monthly SMT coupon) |
| Shipping: Global Standard Direct Line (unlocked below $59.00) | ~$5–$10 (vs. $59.99 UPS Express + $26.64 duties + $4.44 fee above $59) |

**Why not have JLCPCB place the last 9 SMD parts?** Their extended lines add ~$20–$24 to the JLCPCB merchandise total (pushing above $76), crossing JLCPCB's **$59.00 Global Standard Direct Line ceiling** and forcing UPS Express DDP ($167.17 checkout total). Buying those 9 parts from LCSC (~$6–$7 + shipping) keeps the all-in cost well under **$95** instead of **$167**, while JLCPCB still places all 195 tiny, fine-pitch, PowerPAD and inductor parts. The 7 THT connectors come from your lab inventory. The three spare bare boards cost nothing extra.
