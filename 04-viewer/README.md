# 04 — Interactive 3-D Viewer & Renders (2018 Yaris iA · TPMS + Dual-Camera BSM)

Three.js r160 engineering viewer on the shared **Viewer Standard v1** kit: the same header, tabs, part inspector and keyboard shortcuts as the other project viewers. The rule is `Mach-X/08-viewer/VIEWER_STANDARD.md` in the Mach-X repository (a sibling of this one); `viewer/kit/` is a byte-identical copy of its kit and is never edited here. The viewer needs no internet, but it must be served by `serve_viewer.py`: browsers block module scripts on `file://` pages.

## Scenes

The **Model** tab starts with the scene switch. The standard controls below it (camera view, colour mode, explode, section cut, part labels, X-ray, turntable, all parts visible, reset view) act on the scene on stage; a control that means nothing there is greyed out. Under them are the scene's own controls.

1. **Car & wiring:** a dimensioned Mazda2 DJ sedan (Yaris iA) shell with:
   - the two mount options for the display + Pi 4 enclosure: A in the console pocket, B on the dash top;
   - the mirror cameras in their printed pods, with their view cones (drawn from the real lens position) and blind-spot zones;
   - amber LEDs in printed pods on the door sails, the piezo inside the dash unit (its beep ring in front of the right slots), the twin USB wing with both car USB sockets, and colour-coded harnesses through the door boots;
   - the GPS on the dash top and the optional OBD-II Bluetooth dongle (dashed link to the enclosure), the two speed sources.

   The dash unit (with the piezo and the USB wing), the camera pods and the LED pods are the real printed parts from `01-hardware/enclosure/stl/`. A live simulator runs passing cars and motorcycles, the blinkers, the speed gate and the firmware's beep rules (a danger episode beeps at once and after 3 s, then the LED alone from 4 s; a new signal re-arms it), with a picture-in-picture of the touch-screen HUD. Explode lifts the body shell off and pulls the installed parts out; two section cuts (centreline, across the cabin); X-ray fades the cockpit, seats and wheels; the colour mode "By system" paints every part in its harness system's colour.
2. **Carrier PCB (2 layers):**
   - the carrier's JLCPCB 2-layer stackup (explodable L1–L2), each layer textured with the real copper of the generated board ([01-hardware/v2/carrier](../01-hardware/v2/carrier/README.md));
   - its functional blocks (DevKit, CC1101, the two bucks, the 12 V protection, the connectors) at their positions in the layout, and the enclosure keep-outs (fan zone, antenna plug and lead) drawn from `enclosure_report.json`;
   - the printed enclosure (bezel, housing, lid, display, Pi and PCB dummies) loaded from `01-hardware/enclosure/stl/`: switch "Printed enclosure + display + Pi". Hide it to click through to the board.
3. **Printed parts:** every 3-D printed part, from the generated STL files ([01-hardware/enclosure](../01-hardware/enclosure/README.md)), to scale. Pick the **product** under the scene switch:
   - **Dash unit:** bezel, housing and lid round the display, the Pi 4 and the **real carrier PCB** (KiCad's 3-D model, `tpms_v2_carrier.glb`, every part clickable with its BOM line), the fan, the piezo behind the right slots, the **twin USB wing** with both v1 passthroughs, their cables and screws, and the console trim and pocket around it. Close-ups of the wing (front and behind) and of the piezo (it switches X-ray on);
   - **Mirror cameras:** both camera pods under their mirrors with the camera, the screws, the view and the aim; close-ups of each pod;
   - **Door LEDs** (laid out round the driver's eyes so the aims are true; one view from the eye point);
   - **Print beds:** every print file as it goes on the bed, in print order, on beds of the size in `enclosure_report.json` (`parameters.BED`). Bed 1 is the display gauge `print_ts7_gauge.stl`: **print it first** ([enclosure README](../01-hardware/enclosure/README.md#material-and-print-settings));
   - **All, to scale.**
4. **v1 PCB:** the KiCad STEP/STL assembly of the v1 panel, its BOM, Gerbers and KiCad ray-traced renders.

The **RF Bench** is not a 3-D scene: its tab swaps the stage for the live dashboard (USRP B205mini TX, ESP32 + CC1101 RX), and leaving the tab returns to the last scene. It needs `serve_viewer.py` for its `/api/rf` backend.

## Inspector tabs

| Tab | Content |
|---|---|
| Model | Scene, then the standard controls, then the scene's own: display mount, blinker / blind-spot simulator (speed, auto drive, night, sound, HUD PiP) and harness layers for the car; enclosure stack with its fit report, copper layers and the v1 → v2 pinout for the carrier PCB; product, what is shown with it and its card (sizes, holes, STL links) for the printed parts |
| Parts | What can be inspected in the scene on stage, with a text filter and filter pills: components and harness runs (car); blocks, copper layers, keep-outs and enclosure parts (carrier PCB); the product's parts and the carrier's components (printed parts); BOM rows and 3-D solids (v1). A click in the list, on a label or in the 3-D view opens the same card: source, location, mount, wiring, Isolate, Hide Part, Zoom to, downloads |
| Wiring | The car's specs, the harness table and per-rail power totals |
| BOM | The system BOM: use-from-inventory vs. buy |
| Checks | Generated gates (the enclosure and the mounts checks, counted from the two reports), the v2 order-gate verdict and all premortem items with status and group filters |
| Renders | The v1 renders, downloads and manufacturing files, v1 hardware and firmware |
| Checklist | Collect, buy, measure, bench tests, tools and the build steps; ticks are saved in the browser, per address (same port), and the tab shows the progress |
| RF Bench | The serial, USRP and TX controls of the RF bench |

Keyboard: the standard keys (press `?` in the viewer for the list; they are defined in VIEWER_STANDARD.md) plus `S` for the next scene. Links: `#tab=parts` opens a tab, `#scene=car`, `#scene=pcb6`, `#scene=parts` or `#scene=v1` a scene (both can be combined with `&`).

## Data, and what is not typed into the viewer

At start the viewer loads `viewer/manifest.json`, `viewer/system_plan.json` and the two generated reports `01-hardware/enclosure/enclosure_report.json` and `mounts_report.json`. If one does not load or lacks a field the viewer needs, it stops with a red box on the stage that names the file, the field and the command to run. A scene whose own files fail later (the printed parts' STLs, the v1 solids) shows a banner and can be tried again.

Every fact about the enclosure and the mounts in the part descriptions (screws and inserts, the openings for the Pi's jacks, the micro-SD slot, the antenna lead, pocket depth, bed size and brim, print order, keep-outs, check counts) is read from those two reports through `viewer/facts.js`, so a regenerated enclosure changes the texts with it. What is still typed into the scripts: the car's dimensions and the simulator's rules (`car_scene.js`), the carrier's block positions and electrical notes (`pcb6_scene.js`), slicer settings and acceptance criteria.

```bash
python3 04-viewer/make_viewer.py        # rebuild manifest + parts from the v1 KiCad STEP (only after a v1 change)
python3 04-viewer/sync_plan.py          # refresh the premortem / order gate / enclosure data in system_plan.json
python3 04-viewer/make_pcb_textures.py  # re-render the 2 copper layers after a carrier rebuild (KiCad 10)
python3 04-viewer/serve_viewer.py       # -> http://127.0.0.1:28776/viewer/
```

`serve_viewer.py` listens on 127.0.0.1 only, answers only requests addressed to localhost, and serves only the repository's own files (tracked, or new and not git-ignored), never ignored personal files or build output. A port that is already in use is an error, not a second server sharing it. Every response says `Cache-Control: no-cache`, so a reload always picks up regenerated STLs and edited scripts (the browser revalidates and gets a cheap 304 when nothing changed).

`sync_plan.py` reads [PREMORTEM_v2.md](../00-project-management/PREMORTEM_v2.md) and [enclosure_report.json](../01-hardware/enclosure/enclosure_report.json) and rewrites only the `premortem`, `order_gate` and `enclosure` keys of `viewer/system_plan.json`; the rest of that file is hand-edited. It is strict: a table row outside a table, a cell count that doesn't match the header, an unknown table header, status word or gate state, or a duplicate id stops it with the line number, and it prints the ids it added or removed.

Run it after changing either source. `python3 04-viewer/sync_plan.py --check` exits non-zero if `system_plan.json` is out of date.

- `viewer/`: `index.html`, `style.css` (project-only rules), `app.js` (the panel and the scenes' standard controls), `facts.js` (hardware facts from the two reports), `car_scene.js`, `pcb6_scene.js`, `products_scene.js` (printed parts), `rf_bench.js`, `kit/` (Viewer Standard v1 kit, a copy: do not edit), `system_plan.json`, `manifest.json`, `vendor/` (Three.js r160 + OrbitControls, STLLoader, GLTFLoader), `parts/`, `media/` (`media/pcb/L1–L2.png`: the carrier's copper, from `make_pcb_textures.py`)
- The printed-parts and the car scene read `01-hardware/enclosure/{enclosure,mounts}_report.json` and `stl/`, the carrier's `docs/tpms_v2_carrier.glb` (written by `build_carrier.py`) and its BOM / hand-solder lists in `03-manufacturing/v2_carrier/`; regenerate those and reload.
- `renders/`: KiCad front, back and isometric ray-traced renders of the v1 PCB
- Conformance test (from the Mach-X repository): `python3 Mach-X/08-viewer/viewer_standard.py test --only tpms`
