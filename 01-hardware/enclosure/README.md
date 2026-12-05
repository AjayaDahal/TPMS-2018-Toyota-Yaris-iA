# v2 enclosure (3-D printed)

One printed unit holds:
- the **SunFounder TS-7 7" HDMI touch display** (1024 × 600 IPS, the one in the inventory);
- the **Raspberry Pi 4** on four posts behind it;
- the **100 × 100 mm carrier PCB** behind the Pi.

The **12 V piezo** sits inside the unit, behind the intake slots right of the screen, and every beep stops by itself, so v2 has no physical button. Both **USB passthroughs from v1** move into one printed **twin USB wing** on the unit's right edge, in v1's Ø25.8 mm cut with 23.8 mm double-D flats (from your caliper photos: 25.16 mm thread, 23.28 mm across the flats). The rotary encoder, the menu buttons, the 2.7" OLED and the four tyre LEDs from the v1 panel aren't used in v2: the touch screen does menus, settings, TPMS pairing, camera calibration and mute.

Outside the dash unit, [`make_mounts.py`](make_mounts.py) makes a **camera pod** for under each door mirror and an aimed **LED pod** for each inner door sail: see [Mirror cameras and door LEDs](#mirror-cameras-and-door-leds). The viewer shows every printed part assembled, exploded and on the print bed: the **Printed parts** scene of its Model tab ([04-viewer](../../04-viewer/README.md)).

```
python 01-hardware/enclosure/make_enclosure.py                                     # STLs + report + 92 checks
python 01-hardware/enclosure/make_enclosure.py --set MOD_H=124.6 HDMI_Y=23.5       # your measurements
python 01-hardware/enclosure/make_enclosure.py --set HDMI_PLUG=18,17.3,5           # tuples as comma lists
python 01-hardware/scripts/make_v2_fit_template.py                                 # then redraw the 1:1 template
```

Needs `pip install manifold3d numpy`. It reads the carrier PCB as it is (`../v2/carrier/carrier_layout.py` and `tpms_v2_carrier.kicad_pcb`) and writes:

- `stl/print_ts7_gauge.stl`: a 45-minute go / no-go gauge for the display. **Print it first** (see [Material and print settings](#material-and-print-settings)).
- `stl/print_*.stl`: the four parts (bezel, housing, lid, USB wing) in print orientation, flat face on the bed, no supports.
- `stl/asm_*.stl`: the assembly with dummies of the display, its plugs, the Pi, the PCB, the fan, the piezo, the USB passthrough and the wing's screws, used by the [viewer](../../04-viewer/README.md).
- [enclosure_report.json](enclosure_report.json): dimensions, Z levels, PCB keep-outs, hardware, the piezo and the USB passthrough, the air path, every opening into the box, the front-view outlines the [fit template](../docs/v2_fit_template_1to1.pdf) draws, and every check.

The script exits with an error if a check fails (a measurement that doesn't fit ends the run: that is the point). The checks cover:

- every part is a closed solid, and its STL closes up when vertices are joined by position (what a slicer sees); it fits the Kobra S1's 250 × 250 mm bed with a 10 mm brim, and asks for no bridge or overhang longer than 20 mm (measured on the mesh in print orientation);
- no clash between any part and the display, its HDMI and micro-USB plugs and their leads, the Pi (with its jacks, its plugs and its SD card on its way out), the PCB, its part-height budget, the fan and its screws, the antenna plug and its lead, the bezel screw heads, the piezo, the USB passthrough with its cable, or the wing's screws;
- the display hangs on four bosses that touch only its ears;
- the bezel's lip covers the glass edge but clears the active area;
- the plugs fit inside the bezel;
- the PCB posts are on 92 × 92 mm, the Pi posts on 58 × 49 mm, and the Pi-to-PCB air gap holds;
- the Pi's three jacks pass through the wall, each in its own opening, as [Raspberry Pi's drawing](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf) places them; the micro-HDMI adapter and the USB-C plug fit side by side; the micro-SD card comes out through its slot;
- no open hole into the box is wider than 5.6 mm (a child's finger, IEC 61032 probe 19): every opening is listed with its size;
- the box, its ears, the 90° USB plugs, the display leads, the antenna lead and both USB passthrough cables fit the console opening;
- the plate's cable slot opens into the pocket;
- the bezel stays below the HVAC panel;
- the piezo sits behind at least three intake slots with an air gap;
- both USB passthroughs use the v1 cut (with the measured double-D flats), their two 36 mm nuts spin on the bench and clear the trim when tightened, both plugs pass every opening one after the other (plug #2 alongside cable #1), the wing fits the trim beside the bezel and its 3 screws bite;
- every heat-set insert has its 1.6 mm of wall; the fan's screw heads stay clear of the PCB parts; no edge toward the cabin is sharp;
- the air path (intake, grille, exhaust) and how much air can slip from the pocket back into the box;
- the antenna lead runs straight from the CC1101 module's SMA jack, placed from [EBYTE's drawing](https://www.cdebyte.com/Uploadfiles/Picture/2024-11-20/20241120175756205.jpg), through its notch in the wall: no bend inside the box;
- **the carrier PCB as laid out and routed:** outline, holes, fan zone and lid cable exit agree with `carrier_layout.py`, nothing on the routed board reaches the fan's screw heads or the antenna plug and its lead, and the fan can draw air over the parts below it;
- the gauge is the bezel's cavity.

> **Measure the display first.** SunFounder publishes no drawing (its [parameter table](https://docs.sunfounder.com/projects/ts-7/en/latest/parameters.html) gives only 165.30 × 121.00 × 7.75 mm and the active area). Four of its product photos give a board about **124.4 mm** tall over the ears, which is what the defaults use. The ear holes, socket positions and the height of the parts on the back are taken from photos. Lay the display on page 1 of the [fit template](../docs/v2_fit_template_1to1.pdf), measure the values in [Measure first](#measure-first-then---set), regenerate, print the gauge and seat it on the display, then print the bezel.

## Result (default parameters)

| | |
|---|---|
| Overall | 205.6 × 129.0 × 70.3 mm (bezel front to lid), as tall as the console opening |
| In front of the trim | 21.8 mm (bezel front to the back of the plate, plus the 2 mm bumps). The official display's design stood 13 mm proud: check the shifter in P with the mock-up |
| Rear box | 112 × 124 mm (126 mm wide at the lid ears), 50.5 mm behind the plate |
| Console pocket (Option A) | needs **≥ 63 mm of clear depth** behind the trim: 50.5 mm of box, 2 mm of bumps, and 10 mm behind the lid where the harness turns and the fan blows (62.5 in all; the earlier 56 mm left 3 mm for both). It fits the 191 / 123 × 129 mm opening with 2.6 mm to spare at the tightest point |
| Screen | 8 mm left of centre (toward the driver): the HDMI and micro-USB plugs need the room on its right |
| Twin USB wing | 32.9 × 81.2 mm on the trim against the bezel's right edge (2 sockets, 39 mm pitch), its front 15.1 mm proud of the bezel's; the sockets end 40.9 mm right of the bezel |
| Plastic | ~242 cm³ solid (bezel 47, housing 140, lid 35, USB wing 20), plus ~63 cm³ for the mounts (camera pods 2 × 28, drill guide 3, LED pods 4) and 16 cm³ for the display gauge: ~321 cm³, under one 1 kg spool |
| Edges | Bezel and plate corners R3, a 1.2 mm chamfer round the bezel's and the wing's front faces, wing end corners R2.5: nothing toward the cabin is left sharp |

## Parts

| File | Print | What it does |
|---|---|---|
| `print_ts7_gauge.stl` | Floor down | **Print this first.** A 173.9 × 133.0 × 4.6 mm frame that is the bezel's cavity round the display's board: floor strips for the ears, a peg in each ear hole, notches where the two sockets and the LCD flex should be. Lay the display face down on a cloth and set the gauge on its back: it must drop on without force. Its outside is also the caliper reference for the ASA shrink setting |
| `print_bezel.stl` | Face down | Front frame. The display **hangs by its four corner ears on four bosses** in the bezel (M3 × 6 from behind), so its glass carries no load and sits 0.3 mm behind the lip. The lip covers only the outer 2 mm of the glass; the glass's own black border does the rest. Behind the frame, a cavity on each side of the screen: the left one and the lower right one have **intake slots**, 2.5 mm wide; the upper right one holds the plugs. Three fingers on the skin hold the **piezo** behind the lower right slots. A **notch** in the right side wall, open to the back and hidden by the USB wing, takes both passthrough cables (they are laid in, not threaded). Six Ø7.6 bosses take the plate's screws in heat-set inserts. Walls are only 2 mm top and bottom, so the frame is no taller than the opening |
| `print_housing.stl` | Plate (front) down | The **plate** behind the display, 0.4 mm clear of the parts on its back. It carries the bezel (6 × M3 × 8 from behind), three intake windows, and the **cable slot** (12.2 × 24 mm, rounded corners) where the display's leads and both car-USB cables go back into the pocket. Behind it, the **box**:<br>• the Pi on four posts and the PCB on four more (inserts in their ends);<br>• **three openings for the Pi's USB 2, USB 3 and Ethernet jacks**, 0.6 mm larger than each jack, with 2.2 mm and 2.5 mm of wall between them: the jacks' faces are flush with the wall's outside;<br>• a 16 × 5 mm slot above them where the display leads come in;<br>• a 14 × 4 mm **micro-SD slot** in the opposite wall;<br>• a 4.6 mm **notch** in the rim of that wall, where the antenna lead leaves;<br>• an AMPS 30 × 38 pattern with captive M4 nuts in the bottom wall;<br>• 2 mm bumps on the back of the plate. |
| `print_lid.stl` | Outside down | The 30 mm fan from the black Pi case sits under a finger-safe grille (1.4 mm bars, 2.5 mm gaps, 64 % open in front of the blades) and blows **out**. Its four screws go in from **inside**. Also a 22 × 8 mm cable exit (fit a split grommet), a locating rim, a small tongue that closes the antenna notch above the lead, and a 1 mm pocket in its inner face above the antenna plug |
| `print_usb_wing.stl` | Front face down | Holds **both USB passthroughs from v1** beside the bezel's right (passenger) edge, stacked vertically (39 mm pitch), sockets facing the passenger, in v1's **Ø25.8 × 23.8 mm double-D cuts** (measured 25.16 mm thread, 23.28 mm across flats). The rear double-D flat sits on top during printing so both holes bridge flat with no supports. Open at the back (VHB to the trim), with room for both 36 mm hex nuts to spin on the bench (or mount from behind with the nut outside). 3 × M3 × 8 from inside the bezel's right cavity into inserts in its top, centre and bottom bosses; an 8 mm rear channel lets the lower cable climb behind the centre screw post |

### Why it is built this way

- **Stack** (Z = 0 at the glass front, toward the lid):
  - the display's board back (−7.75);
  - its tallest back part (−14.05) and the plate (−14.45 to −17.45);
  - the Pi on 5 mm posts (board −22.45, tallest part −40.85) and a 3 mm air gap;
  - the PCB (−46.35 / −47.95) with its 16 mm part budget;
  - the lid (−67.95).

  The PCB's flat underside faces the Pi and its parts face the lid, so taking the lid off shows every connector.
- **The Pi** sits the usual way round turned upside down (a rotation, not a mirror): USB/Ethernet toward the driver's right, so its HDMI / USB-C edge is on top and the GPIO header at the bottom. The two micro-HDMI ports and the USB-C socket face up into free space, where the 90° plugs fit.
  - Its **jacks go through the wall**, as in every Pi case: three openings 0.6 mm larger than the USB 2, USB 3 and Ethernet jacks, placed from [Raspberry Pi's drawing](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf) (faces 3.0 mm past the board edge, flush with the wall's outside). The box stays closed round them: no finger, no coin, and the fan's warm air can't come straight back in. To fit the Pi, hold its jack end low, slide the jacks into the openings and lower the SD end onto the posts.
  - Its **micro-SD card** faces a 14 × 4 mm slot in the opposite wall, 19 mm away: tweezers pull it straight out and push a new one in. The lid, the harness and the carrier stay on.
- **Normal way up.** The TS-7 is IPS ("viewing direction: all", 170°), so unlike the official display it doesn't need to be turned over for contrast from above. No rotation in the Pi's settings; touch works out of the box (USB HID).
- **Display cables.** Both sockets are on the back of the display's board at its right edge, pointing right. The plugs sit in the bezel's right cavity:
  - **HDMI:** a straight HDMI-A flat-cable (FPC) adapter in the display, its flat cable folded up over the adapter;
  - **USB:** a 90° micro-USB plug, its lead leaving upward.

  Both rise to the plate's cable slot (12.2 × 24 mm, inside the opening's outline), pass into the pocket beside the box, and enter the box through the 16 × 5 mm slot above the USB jacks (the flat cable lying flat, the two 5 V wires and the piezo's pair beside it: bare ends only, nothing with a plug). There the flat cable ends in a straight micro-HDMI adapter in the Pi's **HDMI0** (next to USB-C), folded toward the slot. That adapter is 17.3 mm wide ([Adafruit 3556](https://www.adafruit.com/product/3556): 26.5 × 17.3 × 4.0 mm) and the USB-C socket is only 14.8 mm away: a USB-C plug wider than 12.3 mm touches it. Measure both; if they touch, use HDMI1 (`--set PI_HDMI_PORT=1`, and `HDMI-A-2` in any `video=` line).
- **Display power and touch on one split lead.** The TS-7 takes 5 V (0.48 A typical) and its touch data on the same micro-USB. Powered from a Pi USB port, the display plus two cameras would come close to the 1.2 A the Pi shares between all four ports ([DSP-03](../../05-Audit-Subsystems/09-display-and-ui.md)). So the lead splits behind the plate:
  - **5 V and GND** go to **J5's second pair** on the carrier (the 5V_PI rail);
  - **D+, D− and GND** go to a 90° USB-A plug in one of the Pi's blue USB 3.0 jacks, from outside the box.

  Cut the red (VBUS) wire on the Pi's leg: the two 5 V sources must not be joined. SunFounder asks for USB power before HDMI, and one rail powering both does exactly that.
- **Airflow.** Cabin air enters through the bezel's slots (755 mm², 2.5 mm wide), flows behind the display (cooling its scaler chip), through the plate's three windows (3355 mm²), past the Pi and round the PCB (2708 mm²), and leaves through the lid fan and its grille (249 mm² open in front of a 389 mm² blade ring).
  - The fan pulls from wherever it is easiest. The box's only other openings are the jack clearances, the display-lead slot and the micro-SD slot: 249 mm² together, a third of the intake (the first design's open USB window and lead slot were 867 mm², more than the intake itself, and in the pocket they fed the fan its own exhaust).
  - **Plug the plate's cable slot with a piece of foam** once the cables are through: it joins the pocket to the bezel's cavity, which is the intake.
  - Option A (box in the console pocket): the 2 mm bumps hold the plate off the trim, so the air leaves round the edge of the frame. Don't seal that gap or the pocket, and keep 10 mm free behind the lid.
  - Option B (dash top): the box is in free air.
  - The fan's underside is 7.5 mm above the board (a 10 mm fan) and 3.5 mm above the tallest part under it (the 3.8 mm inductor L301). A 7 or 8 mm fan gains that much.
- **Controls.** Touch does everything, mute included: there is no physical button. That's safe because no beep can nag:
  - a blind-spot episode beeps at once and again after 3 s, and is quiet from 4 s on while the door LED keeps flashing;
  - a TPMS warning beeps, reminds twice, then only the screen shows it;
  - a fault beeps once.

  While the Pi boots or after a crash, the ESP32 still warns on its own. The carrier's J4 keeps the button pins (IO4) if you ever want one.
- **Piezo inside.** A 23 mm 12 V active piezo hangs on three fingers on the bezel's skin, behind the lower right intake slots (5 slots, ~145 mm² in front of it), its face 2 mm off the skin: you hear it through the slots, and the cabin air still flows past it. Its two wires go up the right cavity and out through the plate's slot to J4 on the carrier. The fingers grip a **plain round can**: the common 3–24 V buzzers of this size have two mounting ears, which don't fit between three fingers. Buy one without ears, or cut the ears off flush.
- **Two USB passthroughs (from v1).** The display fills the console opening, so the passthroughs can't face the driver: their 25 mm bodies and 36 mm nuts have no room behind the bezel. Both sit stacked vertically (39 mm pitch) in one printed **twin wing** on the bezel's right (passenger) edge, facing the passenger, their bodies lying along the trim. The double-D cuts (Ø25.8 × 23.8 mm, from your caliper photos: 25.16 mm thread, 23.28 mm across flats; set `PASS_FLAT_W=0` for plain round) keep the USB-A slots horizontal and stop either socket twisting when you plug a cable in. Their cables:
  1. the lower cable climbs behind the centre screw post inside the wing's 8 mm rear channel;
  2. both lie in one 25 mm notch in the bezel's side wall, open to the back (hidden by the wing, closed by the plate);
  3. cross the right cavity above the display's plugs;
  4. drop through the plate's 12.2 × 24 mm cable slot into the pocket (the car's USB port + the second USB port or a flush 12 V USB charger).

  The 36 mm hex nut sets the wing's depth (15.1 mm proud of the bezel so the nut can spin freely on the bench, or mount from behind with the nut outside). Measure the remaining passthrough dimensions (below) and regenerate.
- **Fingers.** The boards stay out of reach, and the generator lists every opening to prove it: 2.5 mm slots in the bezel and the fan grille, 0.6 mm round the Pi's jacks, a 5 mm display-lead slot, a 4 mm micro-SD slot. The lid's cable exit needs its split grommet, the antenna notch is closed by the lid's tongue and the lead, and unused AMPS holes need a strip of tape. The plate's windows are behind the display.
- **Antenna lead.** The CC1101 module stands on its socket with its SMA jack pointing along the board: [EBYTE's drawing](https://www.cdebyte.com/Uploadfiles/Picture/2024-11-20/20241120175756205.jpg) puts the jack's tip 37.6 mm from the module's far end, which is 46.0 mm below the board's top edge and 25.2 mm from the wall. The first design put an SMA bulkhead in that wall, 11.5 mm in front of the jack's tip, with a 10 cm RG316 pigtail between the two. A straight SMA plug is 22 mm long ([Pasternack PE4003](https://www.pasternack.com/images/ProductPDF/PE4003.pdf)) and RG316 must not be bent tighter than 13 mm ([L-com](https://www.l-com.com/Images/Downloadables/2D/RG316.pdf); [Belden](https://catalog.belden.com/techdata/EN/83284_techdata.pdf) asks for 25 mm): the plug's own body crossed the bulkhead's axis, and the pigtail had nowhere to go. Now there is no bulkhead and no pigtail:
  - the antenna lead itself (RG316, 30 cm or longer) has a **right-angle SMA plug** ([PE4009](https://www.pasternack.com/images/ProductPDF/PE4009.pdf): 15.5 mm along the jack, the cable arm 15 mm long) and goes on the module's jack with its arm toward the wall;
  - from the arm's ferrule the cable runs 10 mm straight to a 4.6 mm notch in the wall's rim, 11.6 mm above the board. It is laid in with the lid off; the lid's tongue closes the notch above it;
  - how high the module's jack sits depends on its socket, and EBYTE does not dimension it: the notch, the tongue and a 1 mm pocket in the lid above the plug take a jack 1 mm higher or lower than drawn (`ANT_FLOAT`);
  - a small cable tie pulled tight round the lead just inside the wall, and one just outside, stop it there: a pull on the antenna lead ends at the wall, not at the module's socket;
  - outside, the lead needs 15 mm beside the box to turn (the generator checks that against the console opening).

  The notch follows the plug: measure yours (`ANT_PLUG`, `ANT_NUT_ON`, `ANT_JACK_H`) before printing the housing.
- **Threads.** A car cabin reaches 70–85 °C and ASA relaxes round a screw cut into it, so every screw that is opened for service or carries a load sits in an **M3 × 5.7 heat-set brass insert**: the six bezel bosses, the four lid ears, the four PCB posts and the wing's three bosses (17 in all; hole Ø4.0, at least 1.6 mm of wall, [CNC Kitchen's guideline](https://cdn.shopify.com/s/files/1/0654/4821/4767/files/Poster_Dimensions-Guidlines.pdf)). The wing's holes lie across the layers, where a self-tapped thread would wedge the layers apart. Only the display's ear screws and the Pi's M2.5 cut their own thread (fitted once, along the layers' stacking). `--set USE_INSERTS=0` gives the old pilots.
- **Edges.** The bezel and the plate have R3 corners, the bezel's and the wing's front faces a 1.2 mm chamfer, the wing's end R2.5 corners. The wing stands 37 mm proud of the trim on the passenger's side: check the knee room in the mock-up anyway.
- **Strain relief.** Two nylon P-clips under the port-side lid screws: one holds the camera and touch leads behind their USB plugs (a USB-A plug has no latch), the other the harness after the lid's grommet.

## Measure first (then `--set`)

Measure with calipers, front view (glass toward you), from the centre of the display's board.

| Parameter | Default | Measure |
|---|---|---|
| `MOD_H` | 124.4 | Board height over the ears. SunFounder lists 121.0; its photos say 124.1–124.8. The bezel and the opening allow up to ~124.9 |
| `MAIN_H`, `EAR_W` | 106.4, 7.6 | Board height between the ears; width of one ear |
| `HOLE_IN_X`, `HOLE_IN_Y` | 4.0, 5.0 | Ear-hole centre from the board's side edge and from its top/bottom edge (holes 157.3 × 114.4 apart). **Check against the fit template: the bosses must match within ~0.3 mm** |
| `GLASS_DY` | −0.5 | Glass centre above (+) or below (−) the board centre |
| `BACK_H` | 6.3 | Tallest part on the back of the board (the HDMI socket). Moves the plate and everything behind it |
| `HDMI_Y`, `USB_Y` | 25.0, 4.0 | Socket centres above the board centre (right edge, seen from the front) |
| `HDMI_PLUG` | 20, 22, 6 | Your straight HDMI-A FPC adapter: length past the socket face, width, thickness |
| `USB_PLUG` | 11, 12, 7 | Your 90° micro-USB plug: the same three |
| `LCD_FPC_X` | −16.5, 13.5 | Where the LCD's flex wraps round the bottom edge |
| `PI_TOP_H` | 17.0 | Tallest part above the Pi's board (its USB jacks: 16.0 on Raspberry Pi's drawing). The Pi link plugs onto the GPIO with your 40-pin ribbon's IDC (~12.5 mm, the ribbon folded flat toward the box bottom); straight Dupont plugs stand ~22 mm and don't fit |
| `PI_HDMI_PLUG` | 22, 17.3, 4 | Your straight micro-HDMI FPC adapter: how far it stands past the Pi's board edge, width, thickness (Adafruit 3556: 26.5 × 17.3 × 4.0 mm overall) |
| `PI_USBC_PLUG` | 13, 12, 10 | Your 90° USB-C plug: past the board edge, **width**, depth toward the lid. Width + adapter width must stay under 29.6 mm (2 × the 14.8 mm between the ports), or use `PI_HDMI_PORT=1` |
| `BUZ_D`, `BUZ_H` | 23.2, 12 | The 12 V active piezo you buy: diameter, height without its leads. A plain round can, no mounting ears |
| `PASS_THREAD_D`, `PASS_HOLE_D` | 25.16, 25.8 | Thread Ø (measured from your caliper photos); the v1 cut. Keep 0.3–0.7 mm between them |
| `PASS_FLAT_D`, `PASS_FLAT_W` | 23.28, 23.8 | Across the two double-D flats (measured from your caliper photos); the double-D cut (`0` for plain round) |
| `PASS_COLLAR` | 28.2, 3 | **USB passthrough:** collar / flange diameter and thickness (or confirm rear-mounted with front nut) |
| `PASS_FRONT` | 24.2, 8 | The socket body in front of the panel: diameter; how far it stands out in all |
| `PASS_REAR_L` | 22.4 | Thread + body behind the panel, up to where the cable leaves |
| `PASS_NUT` | 36, 5 | The nut: across corners, thickness |
| `PASS_CABLE_D`, `PASS_PLUG` | 5.5; 16.5, 8.5 | The cable; the male plug's moulding (width, thickness). Every opening passes plug #2 alongside cable #1 |
| `PASS_YS` | 42.7, 3.7 | Upper and lower socket centres above the bezel's centre line (39 mm pitch) |
| `TRIM_RIGHT` | 36, 86 | Flat, free trim right of the bezel's edge where the twin wing lands: width, height. Nothing (vent, glovebox, a knee) within ~45 mm in front of it |
| Pocket | ≥ 63 mm | Clear depth behind the trim where the box goes (Option A): 62.5 mm with `BEHIND_LID=10`, the room the harness needs to turn and the fan to blow. Also where the car's USB / 12 V strip is: it sits behind the panel, ~34 mm below the top of the opening (v1 `panel_config.py`), right in front of the box: the passthrough's plug goes into the car's USB port there |
| `ANT_PLUG` | 15.5, 12, 15, 9.3 | The antenna lead's **right-angle SMA plug**: its length along the jack; from the front face of its nut to the cable's axis; from the jack's axis to the end of the crimp ferrule; across the corners of its hex. Defaults: Pasternack PE4009 |
| `ANT_NUT_ON`, `ANT_JACK_H` | 5.0, 11.6 | With the plug screwed onto the CC1101 module: how far the nut's front face sits behind the tip of the module's jack; the jack's centre above the carrier, with the module in its socket. The notch moves with both |
| `ANT_FLOAT` | 1.0 | How much higher or lower than `ANT_JACK_H` the jack may sit: 1 mm while the height is a guess. Once you have measured it, set 0.3; the generator fails if the plug would then touch the lid (17.5 mm above the board, 18.5 in its pocket) or the parts below it |
| `FAN`, `FAN_T`, `FAN_HOLE` | 30, 10, 24 | Your fan's size, **thickness** (Pi-case fans are 7, 8 or 10 mm: [Adafruit's](https://www.adafruit.com/product/3368) is 30 × 30 × 8) and hole spacing. The generator picks the screw length from it |

## Material and print settings

- **ASA** (best: UV-stable, heat-deflection ~93–103 °C) or **ABS**, on your **Anycubic Kobra S1**: it is enclosed, its bed reaches 120 °C and Anycubic lists ASA and ABS for it ([specifications](https://store.anycubic.com/products/kobra-s1-combo)). Not on the open Kobra X. **PETG** only for the test fit: its 68–78 °C is about the cabin air of a car parked all day in a hot climate, and the bezel carries the display ([audit ENC-04](../../05-Audit-Subsystems/10-enclosure-and-thermal.md)).
- **Never PLA:** it softens at ~55–60 °C; a parked car's cabin air reaches 52–76 °C and the dash top ~85 °C.
- No ASA to hand? Order the parts in **MJF PA12** (e.g. JLC3DP) with the PCB.
- 0.2 mm layers, 4 perimeters (the bezel's top and bottom walls are 2 mm: 4–5 perimeters, no infill), 30–40 % gyroid, no supports: the longest bridge is 17 mm (the Ethernet opening), and the generator fails above 20 mm.
- **Brim 10 mm** on every part (the generator checks the bed with it: the bezel and the housing are 205.6 × 129 mm, 225.6 × 149 mm with the brim, on a 250 × 250 mm bed). The housing's plate is a 3 mm sheet as large as the bed allows, and ASA lifts such a sheet at its corners: bed 100–110 °C, door and lid closed, chamber warmed for 10 minutes before the first layer, part fan off for the first layers and low after, and let it cool in the closed printer.
- **Shrink.** ASA shrinks about half a percent (0.4–0.7 % is usual), which is 0.8 mm over the display's 157.3 mm of ear holes, and the bosses must match them within 0.3 mm. So print **`print_ts7_gauge.stl` first** (16 cm³; an estimate: about 45 minutes), in the same ASA with the same settings:
  1. Caliper its outside. It must measure **173.9 × 133.0 mm** within 0.2 mm. If it is short, raise the filament's *shrinkage compensation (XY)* in the slicer by the same fraction and print it again.
  2. Lay the display face down on a cloth and set the gauge on its back, a peg in each ear hole. It must drop on without force and sit on all four ears. Where it doesn't, measure, `--set`, regenerate.
- Then print the **bezel** (thin, ~2 h) and hang the display in it before spending ~10 h on the housing.
- **Inserts.** 17 × M3 × 5.7 heat-set inserts (Ø4.6 outside, e.g. CNC Kitchen or ruthex RX-M3x5.7), plus 6 for the two camera pods. Soldering iron with an insert tip, set to about the temperature you print the ASA at; press each one flush and no further, and let it cool before touching. The holes are Ø4.0 × 6.7 mm deep.

## Hardware

| Joint | Parts |
|---|---|
| Inserts | 17 × M3 × 5.7 heat-set brass inserts (bezel 6, lid ears 4, PCB posts 4, wing 3) |
| Display → bezel | 4 × M3 × 6 pan or button head, from behind through the ears, self-tapped into 2.6 mm pilots: snug only (M3 × 8 would reach the front face) |
| Bezel → plate | 6 × M3 × 8 from the back of the plate into the bezel's inserts |
| Pi → posts | 4 × M2.5 × 6 into 2.2 mm pilots |
| Lid → box | 4 × M3 × 8 into the ears' inserts; M3 × 10 on the two port-side ears, each with a 6 mm nylon P-clip under its head |
| PCB → posts | 4 × M3 × 6 into the posts' inserts |
| Fan → lid | 4 × M3 × 16 **button head from inside** (heads under the fan), washers and plain nuts outside the lid, label facing out (blowing out). For a 7 mm fan: M3 × 12. **Never from outside:** an M3 × 16 driven from outside ends 4.0 mm above the board, on top of the carrier's 3.8 mm Pi-buck inductor L201, whose edge is right under one screw |
| AMPS mount | 4 × M4 nuts pressed into the bottom bosses + M4 × 10 (Fgruh kit). Fits a RAM-B-202U round base or a car bracket |
| Twin USB wing → bezel | 3 × M3 × 8 socket cap from inside the bezel's right cavity into the wing's inserts, before the display goes in; 3M VHB on the wing's back edges to the trim (see [VHB on car trim](#vhb-on-car-trim)) |
| Piezo | A dab of neutral-cure RTV on each of its three fingers |
| Antenna lead | Its right-angle SMA plug on the CC1101 module's jack (finger-tight, then a quarter turn with a 5/16 in or 8 mm spanner); a small cable tie round the lead on each side of the wall |
| Sealing | A piece of soft foam for the plate's cable slot; the split grommet for the lid's cable exit; tape over the AMPS holes if unused |
| Buy | **HDMI FPC kit:** a straight HDMI-A male adapter, a straight micro-HDMI male adapter and a 20 cm flat cable (the kit's 1 m HDMI to micro-HDMI cable is far too stiff for the box). **A 90° micro-USB lead** whose cable leaves along the plug's wide face ("left" or "right" angle, not up/down). Which of the two points upward depends on how the socket is mounted: check the display first, or buy both. Split it as described above. Also:<br>• a split rubber grommet for the cable exit;<br>• an **RG316 antenna lead, 30 cm or longer, with a right-angle SMA male plug** at one end and an SMA female jack at the other (the whip screws onto it). No bulkhead and no pigtail: the lead goes straight onto the CC1101 module. Two small cable ties;<br>• three 90° USB-A adapters or plugs (two cameras, touch);<br>• a 90° USB-C plug on the power pigtail, its moulding no wider than 12 mm (it sits 14.8 mm from the micro-HDMI adapter);<br>• two 6 mm nylon P-clips;<br>• silicone-insulated 18 AWG for J5 (it turns down through a 3.5 mm gap at the board's top edge: no insulated ferrules there).<br>The Pi link needs nothing new: your 40-pin GPIO ribbon cable, the elechawk GH-to-Dupont pigtails and the Dupont kit (see [Connecting the Pi](../v2/carrier/README.md#connecting-the-pi)). |

## Assembly

0. **Inserts:** set all 17 before anything else (bezel bosses, lid ears and PCB posts from the top, the wing's three from its face against the bezel).
1. **Pi:** hold its jack end low, slide the USB and Ethernet jacks into their three openings, lower the SD end onto the posts and screw it down (M2.5 × 6). Fit:
   - the micro-HDMI adapter in HDMI0 (the one next to USB-C);
   - the 90° USB-C pigtail;
   - the 40-pin ribbon's IDC on the GPIO header, red stripe (conductor 1) on pin 1; fold the ribbon flat over the plug toward the box bottom.
2. **Twin USB wing**, while the bezel is still empty:
   - On the bench, fit **both** USB passthroughs into the wing's double-D holes and tighten their hex nuts (leave two flats horizontal so they clear the trim; if your ALTW connectors are rear-mounted with a front nut, insert them from the open back and tighten the nuts from outside).
   - Lay the bezel face down on a soft cloth. Route the lower passthrough's cable up behind the wing's centre screw post, lay **both** cables into the notch in the bezel's side wall (nothing to thread: it is open to the back), and screw the wing onto the bezel with 3 × M3 × 8 from inside the right cavity.
3. **Piezo:** press it into the three fingers below the wing's bottom screw, face on the ledges, a dab of RTV on each finger; lay its two wires up the right cavity.
4. **Display:** put it face down into the bezel and screw it to the four bosses through its ears (4 × M3 × 6). Plug in the HDMI adapter (fold its flat cable up over the adapter) and the 90° micro-USB plug (lead upward), and lay both leads up the bezel's right cavity.
5. **Close the front:** thread **both** passthrough USB plugs through the plate's cable slot **first** (one after the other — plug #2 passes alongside cable #1 before the display's leads go in), then both display leads and the piezo's wires. Set the housing on the bezel and screw it on from behind (6 × M3 × 8). Push a piece of foam into what is left of the slot.
6. **Display leads:** behind the plate, feed the flat cable, the power leg and the piezo's pair into the box through the 16 × 5 mm slot above the USB jacks (bare ends: fit ferrules afterwards). Click the flat cable into the micro-HDMI adapter. Plug the lead's USB-A leg into a blue USB 3.0 jack from outside.
7. **PCB:** fit it on its posts, parts facing you. Connect:
   - the USB-C pigtail to J5 pair 1;
   - the display power leg to J5 pair 2;
   - the Pi link: the 6-pin GH pigtail into J6, joined in the space below the board to ribbon conductors 6, 8, 10, 12, 15, 16, with the ribbon's other cut ends sealed (pins 2 and 4 are 5 V) ([Connecting the Pi](../v2/carrier/README.md#connecting-the-pi));
   - the piezo's two wires to J4 ("BUZ": pin 3 +, pin 4 −; the button pins 1–2 stay free);
   - the antenna lead: screw its right-angle plug onto the CC1101's jack with the cable arm pointing at the wall, lay the lead into the notch in the wall's rim, and pull a small cable tie tight round it just inside the wall and another just outside (a turn of tape under each);
   - the fan to the PCB's 5 V header (J8), before the lid goes down: a Pi-case fan's lead is about 80 mm.
8. **Lid:** the fan is on it already, its four screws from inside (heads under the fan, nuts outside). Feed the harness (12 V, blinkers, LEDs, GPS) through the lid's cable exit with a grommet and plug it in. Close the lid (4 × M3 × 8; M3 × 10 with a P-clip on the two port-side ears: one clip for the harness, one for the camera and touch leads). Its small tongue drops into the antenna notch above the lead: check that the lead lies at the notch's bottom first.
9. **In the car:**
   - Plug both passthrough cables into the car's USB ports (or car USB + flush 12 V USB charger) in the pocket.
   - The camera USB plugs go into the Pi's black USB 2.0 jacks, with 90° adapters when the box sits in the pocket; clip their leads under the P-clip with a little slack.
   - VHB on the wing's back edges, then push the unit home so the wing lands flat on the trim.

**Service.** The micro-SD card comes out through the slot in the box's left wall (seen from the driver) with tweezers, once the unit is out of the pocket. The lid comes off with four screws; the harness stays plugged if its slack allows the lid to slide along it.

## Before trusting it in the car

- **Display on the bench:** Raspberry Pi OS (Bookworm) finds the TS-7 on HDMI-A-1 at 1024 × 600 by itself. If the screen stays black, add `video=HDMI-A-1:1024x600@60` to `cmdline.txt`. SunFounder documents no brightness control: try `ddcutil detect` (DDC/CI over HDMI). If it answers, the Pi can dim the backlight at night; if not, use a dark UI at night ([DSP-04](../../05-Audit-Subsystems/09-display-and-ui.md)).
- **Thermal test T1:** a sun-soaked car, the vision app running, 30 minutes. Pass = `vcgencmd measure_temp` below 80 °C and `vcgencmd get_throttled` = `0x0`. Tape a thermometer probe in front of the bezel's slots and one in the pocket behind the lid: if the intake reads more than a few degrees above the cabin, the box is breathing its own exhaust (check the foam in the plate's slot and the gap round the plate). If it fails:
  - lower the Pi's clock;
  - open the gap round the plate;
  - or move the PCB to its own vented box (the posts and the 92 × 92 pattern stay the same).
- **Holding it in the car.** Nothing printed holds the unit in the pocket: the wing's tape is not a restraint. Before driving with it, the box needs a bracket from its four AMPS M4 nuts to a console screw point, or a strap round the box to the pocket's floor, designed after the mock-up ([ENC-07](../../05-Audit-Subsystems/10-enclosure-and-thermal.md)). The unit weighs about 0.6 kg: in a 30 g stop that is ~180 N.
- **Mock-up first:** a foam block of the box size behind the template's bezel outline, 12 mm deeper than the box for the harness and the fan's air (112 × 124 × 63 mm in all; fit template, note 4), answers the pocket-depth and shifter-clearance questions for free. Tape a cardboard twin USB wing (33 × 81 mm) to the trim right of it: check the passenger side for a vent, the glovebox or a knee, and that you can plug cables into both sockets.
- **Piezo through the slots:** assembled, with the fan running, play the danger and TPMS patterns: both must be clearly heard over road noise with the windows up. If not, regenerate with `BUZ_GAP=1` (face 1 mm off the skin) or buy a louder (≥ 90 dB at 10 cm) part of the same size.

## Mirror cameras and door LEDs

[`make_mounts.py`](make_mounts.py) (same rules as `make_enclosure.py`) makes the printed parts that live outside the dash unit. In the viewer: Model tab → scene **Printed parts** → product **Mirror cameras** or **Door LEDs**, with the camera's view and each LED's aim drawn.

```
python 01-hardware/enclosure/make_mounts.py                                        # STLs + report + 29 checks
python 01-hardware/enclosure/make_mounts.py --set CAM_D=20.5 CAM_BODY_L=34 CAP_PITCH=6
```

It writes the `print_cam_*`, `print_led_*` and `asm_cam_*` / `asm_led_*` STLs and [mounts_report.json](mounts_report.json) (aims, sizes, the cap holes, where each part sits in the car, every check), and exits with an error if a check fails. The checks:

- every part is a closed solid with a watertight STL, fits the Kobra S1's 250 × 250 mm bed with its brim and prints without supports;
- the camera and its cable clear the pod; as mounted (cap slope included) it aims 39° outward of straight back and 10° down; nothing of the pod is in front of the lens;
- at least 2.7 mm of plastic round the bore and the cable channel; two M3 inserts for the cap screws in solid plastic; the set screw reaches the camera from its recess; the channel passes the USB plug and climbs at ≥ 45°; the pod hangs ≤ 45 mm below the cap;
- each LED clears its bore, aims at the driver's eyes within 1° and puts no direct light on the side window or the windscreen.

| File | Print | What it does |
|---|---|---|
| `print_cam_pod_left.stl`, `print_cam_pod_right.stl` | Cap face down | 45.7 × 50.3 × 33.2 mm, mirror images. Hangs under the mirror cap's outer half and sets the aim the audit worked out ([CAM-02](../../05-Audit-Subsystems/08-cameras-and-vision.md)): 39° outward of straight back, 10° down. The camera's body sits in a teardrop bore (it prints without support and drains rearward), its lip on the pod's rear face. That face is the pod's rearmost plane, so nothing of the pod can be in the picture. A headless M3 × 8 set screw (in an insert at the bottom of a Ø6.5 recess in the pod's side) and a bead of neutral-cure RTV hold the camera. The lead climbs a Ø18 mm channel at 60° into the cap: only the cable goes into the mirror. The flat side faces the car. Three M3 × 5.7 heat-set inserts per pod: it lives outside, in sun, rain and frost. **ASA only** |
| `print_cam_drill_guide.stl` | Flat | 1.6 mm template for the three holes in each cap: the arrow points rearward, the flat side faces the car. Flip it over for the left mirror |
| `print_led_pod_left.stl`, `print_led_pod_right.stl` | Base down | 20.7 × 18.1 × 14.2 and 15.4 × 16.9 × 13.6 mm. The 5 mm amber LED, aimed at the driver's eyes (left 46°, right 20° off the sail) and 3 mm deep: no direct light on the side window (no amber reflection next to the mirror at night) or the windscreen |

### Fitting a camera pod

1. Buy the camera only after the V4 bench test passes ([premortem](../../00-project-management/PREMORTEM_v2.md)). Measure it and regenerate (table below). Set the three inserts in each pod: two in the cap face, one through the recess in its side.
2. Take the mirror cap off, or look inside with a light, and mark the turn repeater and its wires before drilling ([VEH-06](../../05-Audit-Subsystems/12-vehicle-integration.md)). Practise on a spare cap.
   - **Hold the pod's flat top against the place it will go.** The pod's top is flat (46 × 50 mm); a mirror housing is curved. If you can slide more than a 1 mm feeler under any edge, the 1.1 mm VHB can't fill the gap: bed the pod in a 2–3 mm bead of neutral-cure RTV or polyurethane sealant instead and let the two screws do the holding. Measure the slope there too (`CAP_PITCH`, `CAP_ROLL`).
3. Tape the drill guide under the cap's outer half (arrow rearward, flat side toward the car, its rear edge on the cap's rear edge). Drill 2 × Ø3.4 mm and a pilot for the cable hole, then open that to **Ø21 mm** with a step drill. A spliced lead needs only ~Ø10 mm: regenerate with `PLUG_PASS_D=8`.
4. Feed the camera's plug in at the pod's lens face, up the channel and through the cap, then through the mirror's hinge with a service loop and into the door.
5. Push the camera in until its lip seats. Drive the M3 × 8 set screw (1.5 mm hex key, through the recess in the pod's side) until it just holds the camera, fill the recess with RTV (it faces the rain), then a bead of RTV round the lip.
6. 3M 5952 VHB on the pod's top face (see [VHB on car trim](#vhb-on-car-trim)); 2 × M3 × 12 pan head from inside the mirror into the pod's inserts. The screws hold the pod; the tape seals and damps. Seal the cap hole round the cable with RTV.
7. Check the picture with cones at the zone's four corners: a strip of the car's side stays at the inner edge (it tells the Pi the mirror hasn't been folded or knocked).

### Fitting an LED pod

- On the inner door sail (the triangular trim inside the door, under the mirror). Not on the A-pillar trim (curtain airbag) and not outside the mirror ([premortem C7](../../00-project-management/PREMORTEM_v2.md)).
- Clean the trim with IPA, then VHB (see [VHB on car trim](#vhb-on-car-trim): the sail is grained plastic in the sun). Drill a Ø4 mm hole through the trim under the pod for the two wires, after checking that no speaker or window regulator sits right behind it.
- Push the LED in from the back until its flange sits on the shoulder; a dab of RTV. The 24 AWG pair runs inside the door card to the door boot, with the camera lead.

### Measure (then `--set`)

| Parameter | Default | Measure |
|---|---|---|
| `CAM_D`, `CAM_LIP_D`, `CAM_LIP_T` | 19, 24, 3 | The camera's round body, its front lip, and how far lip and lens stand in front of the face |
| `CAM_BODY_L` | 30 | Back of the lip to the end of the cable's strain relief |
| `PLUG_PASS_D` | 18 | What the channel and the cap hole must pass: a moulded USB-A plug is ~16 × 8 mm. 8 if you splice the lead |
| `CAP_PITCH`, `CAP_ROLL` | 0, 0 | Slope of the cap's underside where the pod goes, in degrees (front edge up +, outer edge up +). The pod's top follows it; the aim stays 39° / 10° |
| `SAIL_YAW`, `SAIL_LEAN` | 25, 10 | The sail's face turned toward the rear from facing straight across the car, and its top leaning inward |
| `LED_L` | 8.6 | Your LED: dome tip to the back of its flange |
| `EYE`, `LED_AT_L`, `LED_AT_R` | viewer car model | Your eye point and the two LED spots in metres (x right, y forward, z up from the road), if the aim looks off |

Hardware for both sides: 6 × M3 × 5.7 heat-set inserts, 4 × M3 × 12 pan head, 2 × M3 × 8 set screws (headless), 3M 5952 VHB and its adhesion promoter, neutral-cure (oxime) RTV, 2 × 5 mm amber LEDs (T-1¾: Ø5.0 body, Ø5.9 flange, 8.6 mm long, as [Kingbright's WP7113](https://www.kingbrightusa.com/images/catalog/SPEC/WP7113SYD.pdf)).

### VHB on car trim

Three printed parts are stuck to the car: the twin USB wing (console trim, also screwed to the bezel), the LED pods (door sails, tape only) and the camera pods (mirror, also screwed). Nobody has checked what those surfaces are made of, so do it before trusting tape:

- Look at the back of the trim piece for its moulded material mark. `>ABS<` or `>PC+ABS<`: VHB bonds after an IPA wipe. `>PP<`, `>PP+EPDM<` or `>TPO<` (common for grained interior trim): acrylic foam tape lets go of it, sooner in heat. Use 3M's adhesion promoter for such plastics (Primer 94 or 4298UV) and read the tape's data sheet for its temperature limit.
- A grained surface gives the tape less to hold: press hard for 30 seconds and leave it 72 hours before loading it.
- Test first: stick a 25 mm square of the same tape on the back of the same trim, leave it in the sun-soaked car for a day and try to peel it.
- An LED pod that drops off hangs on its two wires at the driver's shoulder, and the pod has no screw (its base leaves 1.5 mm round the LED's bore). If the test square peels even with the promoter, bond the pod with a structural adhesive made for polyolefins instead of tape.

## PCB keep-outs for the layout (gate G7)

From `enclosure_report.json`.

| Rule | Value |
|---|---|
| Part height | ≤ 16 mm above the board. Connectors right-angle at the edges, so mated plugs stay under 16 mm |
| Pins under the board | ≤ 2.5 mm |
| Fan zone | 32 × 32 mm centred at (45, 46) mm from the top-left (parts side up): parts ≤ 6 mm |
| Fan screws | Within 4 mm of the four fan screws at (33, 34), (57, 34), (33, 58), (57, 58): parts ≤ 4.5 mm (the screw heads hang 5.85 mm above the board). On rev A the tallest part there is the inductor L201, 3.8 mm: checked by the generator against the routed board |
| Antenna plug and lead | From (73.1, 35.0) to (83.5, 51.5) mm under the plug, and from (78.3, 36.5) to (100, 41.5) mm under its arm and the lead: parts ≤ 5 mm (on rev A the tallest is 3 mm, checked against the routed board; the board's own low zone there allows 5 mm). The board also keeps a 14 × 12 mm strip free at its right edge for the SMA bulkhead of the first design: no longer needed |
| Corners | 10 × 10 mm round each mounting hole: no through-hole pins (posts and ribs underneath) |

The fit template ([v2_fit_template_1to1.pdf](../docs/v2_fit_template_1to1.pdf), page 2) draws these with the planned part zones.
