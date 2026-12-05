# 12 · Vehicle integration

**Scope:** everything that touches the car:
- the 12 V fuse tap and ground;
- the blinker taps;
- the routes through the doors, kick panels and console;
- drilling the mirror caps;
- the LED and GPS locations, and the USB wing beside the console opening (the car's own USB port, extended by the v1 passthrough);
- the OBD-II dongle;
- the airbag keep-outs;
- reversibility.

The electrical design behind each input is in [power](01-power-and-protection.md), [blinker](03-blinker-sensing.md) and [speed](04-speed-sources.md).

**Maturity:** planned route by route in the [harness data](../04-viewer/viewer/system_plan.json) and the build steps; nothing is installed, and the car's wiring diagram hasn't been checked against any tap. An independent premortem on 2026-12-04 went through the printed camera and LED pods and how they are fixed to the car: [its findings](#2026-12-04-independent-premortem).

**Verdict: Watch.** The routes respect the car: no A-pillar, no roof rail, no SRS harness, one fused tap. They also follow the factory harness through the door boots. What remains are facts only the car can give:
- what the ACC line does while cranking;
- which wire is the mirror repeater feed;
- whether a USB plug passes the mirror base and the door boot;
- where the mirror cap can be drilled.

## What was verified

| Check | Evidence | Result |
|---|---|---|
| Curtain airbags | Owner's manual and the facts review: front, side and **curtain** airbags; curtains deploy along the roof rail and over the A- and B-pillars | Present, so no cable or LED in the A-pillar trim or along the roof rail |
| Routes avoid airbag zones | All 12 harness routes read: cameras and LEDs go mirror → door harness → door boot → kick panel; GPS lead behind the instrument panel, "not through the A-pillar trim"; the pod not on the steering column or knee bolster; "never splice into the yellow SRS harness" (M9) | OK |
| Blinker source | Mirror LED turn-signal repeaters are standard on MY2017/2018 (Toyota specs), so each door has a turn feed on the camera's path. Rear turn lamps are separate amber WY21W bulbs, a fallback with no brake circuit mixed in ([BLK-05](03-blinker-sensing.md)) | OK (wire colour unknown: G9) |
| Added load on the lamp circuit | ~6 mA per opto input (3.5 mA at 9 V), adding load rather than removing it, so it can't cause fast flashing (I4) | OK |
| 12 V load on the tap | 1.1 A typical, 2.0 A peak at 12 V, 2.7 A peak at 9 V (doc 01) through a 5 A Add-A-Circuit | OK for any ≥ 10 A ACC slot |
| OBD-II | ISO 15765-4 CAN at 500 kbit/s; 11- or 29-bit identifiers not published, so the client asks for automatic search with CAN 11/500 as the default (`ATSPA6`). PID 0x0D for speed; no turn-signal data in standard OBD-II (O1) | OK (`ATSPA6` fixed by the audit, [SPD](04-speed-sources.md)) |
| Key fob | The car's receiver also uses 315 MHz; everything here is off without ACC, so nothing runs while you use the fob (I5) | OK |

## Findings

| # | Severity | Finding | Fix | Status |
|---|---|---|---|---|
| VEH-01 | Medium | **The ACC line during cranking isn't documented,** nor is the charging voltage the engine computer holds. The power-up logic assumes ACC may dip during START and treats ≥ 13.0 V as "engine running" ([PWR-04](01-power-and-protection.md), [PI-02](06-raspberry-pi.md)) | Meter the chosen fuse slot in ACC, ON and START, and log the running voltage at idle with the headlights and the blower on ([P7](../00-project-management/PREMORTEM_v2.md#power-and-wiring)) | Open (you) |
| VEH-02 | Medium | **The tap can be on the wrong side of its fuse.** An Add-A-Circuit fitted backwards is fed through the original fuse, so the original circuit's fuse carries our 2–2.7 A too ([PWR-P4](01-power-and-protection.md)). A slot that is hot in OFF drains the battery | Choose a slot rated ≥ 10 A that is hot only in ACC and ON; not SRS, engine, lighting or anything safety-related. Find the slot's hot terminal with the meter (fuse removed) and fit the tap so that terminal feeds both fuses, with the 5 A fuse in the tap's new-circuit position. Ground on a body stud with a ring terminal, not on a trim screw | Open (you) |
| VEH-03 | Info | **Airbag keep-outs** (curtains, the knee area, the passenger airbag door) | Already in every route; Option B on the dash top must also stay clear of the passenger airbag door ([SAF](16-safety-and-legal.md)) | OK (design) |
| VEH-04 | Medium | **The door is a wet, moving space.** A cable that sags into the glass channel, the window regulator or the lock rods is cut or jams the window; water runs down the inside of the outer skin | Follow and tie to the factory harness on the inner (dry) side, above the window's travel; reseal the vapour barrier with butyl (M7); cycle the window, the door and the mirror 50 times after the install (M8, now naming the glass and the regulator) | Fixed (procedure) + you |
| VEH-05 | Medium | **The USB plug may not pass the mirror base or the door boot.** A USB-A overmould is ~16 × 8 mm; the factory openings are sized for the mirror's own small connector | Feed a pull wire first, plug end inward. If it doesn't pass, splice the cable inside the car with the pairs kept twisted and the shield continuous, then a 30-minute drive with no USB resets in `dmesg` ([CAM-08](08-cameras-and-vision.md)) | Open (install) |
| VEH-06 | Medium | **Drilling the mirror cap can hit the turn repeater, its wires, or the mirror motor and heater wiring.** A damaged repeater is a lighting defect, not just our problem | Take the cap off (or look inside with a light) and mark the repeater, its wires and the clips before drilling; practise on a spare cap; step drill (M6); then check the repeater flashes | Open (install) |
| VEH-07 | Medium | **The repeater feed's wire colour isn't known.** The wrong wire (heater, puddle lamp, fold motor) reads as a stuck lamp or nothing | G9: wiring diagram, then a meter at the mirror connector: 12 V flashing with that side's signal and with the hazards, 0 V otherwise. Solder and heat-shrink, not T-taps (BLK-P4). The firmware reports a stuck input as a fault (I7) | Open (G9) |
| VEH-08 | Medium | **The OBD dongle is powered all the time** from pin 16, can drain the battery while parked, and anyone in range with the default PIN can send CAN frames (O4, O5) | Measure its parked current (B8); unplug it for long parking, or choose one that sleeps below ~5 mA or needs a button to pair ([SPD-04, SPD-06](04-speed-sources.md)) | Open (B8) |
| VEH-09 | Low | **Trim clips break when panels come off** (kick panels, the console side trim, the door card) | Trim tools; buy a bag of the car's clips before starting; photograph each panel's clip positions | Open (you) |
| VEH-10 | Low | **Reversibility.** The fuse tap, the plugs and the AMPS mount come out cleanly; the mirror-cap holes and the soldered taps don't | Splice into the repeater feed with a solder joint that can be cut and re-insulated later; keep the original caps if you buy spares to drill | Accepted |

## Premortem: the install failed. Why?

| # | How it fails | Likely | Impact | Prevention / detection | Status |
|---|---|---|---|---|---|
| VEH-P1 | The tap's circuit drops in START; the Pi browns out on every start | Medium | SD-card risk, slow start | VEH-01; the Pi is held off until the engine runs (read-only root) | Open (you) |
| VEH-P2 | A camera cable is cut by the window regulator a month later | Medium | One side blind (shown as a camera fault) | VEH-04; the 50-cycle test | Open (install) |
| VEH-P3 | The drill takes out the repeater LED's wire | Medium | A turn signal out (a defect) plus rework | VEH-06 | Open (install) |
| VEH-P4 | The tap is on the heater wire: the side reads lit whenever the heater is on | Low | A fault for that side | VEH-07; I7 reports it | Open (G9) |
| VEH-P5 | A two-week trip ends with a flat battery | Medium | Car won't start | VEH-08 | Open (B8) |
| VEH-P6 | A cable or a box ends up in an airbag's path | Low | Injury | VEH-03 and the routes; check before closing every panel | Fixed (design) + you |
| VEH-P7 | Water follows the camera cable into the door connector | Low | Corrosion, a dead tap | Drip loops below every entry (M7), tap on the dry side | Fixed (procedure) |

## 2026-12-04 independent premortem

**Scope of this pass:** the printed parts that touch the car: the camera pods under the mirrors, the LED pods on the door sails ([make_mounts.py](../01-hardware/enclosure/make_mounts.py), now 29 checks, was 28) and how the dash unit is held and wired ([page 10](10-enclosure-and-thermal.md#2026-12-04-independent-premortem) has the unit itself). Nothing is printed or installed, so every fix is in the generator and the README; no rework is needed.

| # | Severity | Finding | Evidence | Status |
|---|---|---|---|---|
| VEH-11 | Medium | **The camera's set screw could not be fitted as written.** The report offered "M3 × 6 set screw (or M3 × 8 with a dab of RTV under its head)", but the pod's wall along that screw is 11.25 mm: a headed M3 × 8 stops 3.5 mm short of the camera, and a set screw had to cut 11 mm of thread across the layers | Pod solid along the screw's axis: 20.95 mm from the bore's axis, bore radius 9.7 mm | **FIXED** in `make_mounts.py`: a Ø6.5 recess down to an M3 × 5.7 insert, a 1 mm neck that stops the insert, a headless M3 × 8; new check "set screw reaches the camera from its recess" |
| VEH-12 | Medium | **The pod hung under the mirror on two screws cut into ASA**, outside the car: sun, frost, rain, vibration | `PILOT_D=2.6`, 10 mm deep | **FIXED**: two M3 × 5.7 heat-set inserts at the cap face in Ø7.2 of solid plastic, 42.4 mm apart ([CNC Kitchen guideline](https://cdn.shopify.com/s/files/1/0654/4821/4767/files/Poster_Dimensions-Guidlines.pdf)); the README says ASA only |
| VEH-13 | Low | **Blind holes ended in a flat roof** (the pod prints cap face down): 10.7 mm² per pod against a 15 mm² limit, 25.1 mm² with insert holes | Check "prints without supports" | **FIXED**: the holes end in a 45° cone: 0.2 mm² |
| VEH-14 | Medium | **Tape on plastics nobody has identified.** The LED pods hold on the door sails by VHB alone, on grained trim in the sun; the USB wing and the camera pods also use it. Acrylic foam tape lets go of polypropylene-type trim without an adhesion promoter | No material mark read; no data sheet reached for the tape (unverified) | **OWNER ACTION:** read the moulded mark on the back of each trim piece (`>ABS<`, `>PP<` …), use 3M's promoter on PP / TPO, and do the peel test in a hot car ([README, VHB on car trim](../01-hardware/enclosure/README.md#vhb-on-car-trim)) |
| VEH-15 | Medium | **The pod's top is a flat 46 × 50 mm face; a mirror housing is curved.** Only its slope is a parameter (`CAP_PITCH`, `CAP_ROLL`); 1.1 mm of tape cannot fill a larger gap | Never measured on the car | **OWNER ACTION:** hold the pod (or the drill guide) in place and try a 1 mm feeler under its edges; above that, bed it in sealant and let the two screws hold it |
| VEH-16 | Low | **The LED's flange was drawn Ø5.8; Kingbright draws Ø5.9 ± 0.25** | [WP7113 drawing](https://www.kingbrightusa.com/images/catalog/SPEC/WP7113SYD.pdf): body Ø5.0, flange Ø5.9 × 1.0, 8.6 mm long | **FIXED**: `LED_FLANGE_D=5.9` (counterbore Ø6.2); length and body were right |
| VEH-17 | Low | **The mounts were checked against a 220 × 220 bed** | `BED` | **FIXED**: the Kobra S1's 250 × 250 mm bed with a brim |
| VEH-18 | Medium | **Holding and wiring the dash unit.** Nothing restrains it yet (ENC-07); the pocket must be 62.5 mm deep, not 55.5 (ENC-22); the camera leads and the harness had no anchor (ENC-08) | Page 10 | Depth and strain relief: **FIXED** (generator, hardware list). **OWNER ACTION (after G5):** the bracket from the AMPS nuts or a strap |
| VEH-19 | Info | **The camera is not bought.** Its body, lip, length and plug (`CAM_*`, `PLUG_PASS_D`) are placeholders until it passes V4; the Ø21 mm cap hole is for a moulded USB-A plug | — | **OWNER ACTION (V4):** measure the camera, regenerate, then print |

## Before you move on

- G9: find and meter the repeater feed on both sides before buying connectors for it.
- Meter the fuse slot in ACC, ON and START (VEH-01, VEH-02).
- Do the door routing with the window fully down and up, and run the 50-cycle test.
- Before any tape goes on: read the material mark on the back of the door sails and the console trim, and peel-test a square of the tape in a hot car (VEH-14).
- Before drilling a mirror cap: hold the pod's flat top where it will go and try a 1 mm feeler under its edges (VEH-15); measure the camera once it has passed V4 and regenerate the pods (VEH-19).
