#!/usr/bin/env python3
"""3-D printed enclosure for the v2 build: the SunFounder TS-7 7" HDMI touch display, the Raspberry Pi 4 behind it
and the 100 x 100 mm carrier PCB in one unit. The 12 V piezo sits inside it (behind the bezel's right intake slots,
firing at the driver; the beeps mute themselves, so there is no button), and a printed wing on the bezel's right
side holds the panel-mount USB passthrough from the v1 panel (the same 25.8 mm cut), which gives back the car's own
USB port that the unit covers.

    python 01-hardware/enclosure/make_enclosure.py                       # STLs + report, runs every check
    python 01-hardware/enclosure/make_enclosure.py --set MOD_H=124.6 HDMI_Y=23.5 HDMI_PLUG=18,17.3,5

Writes stl/print_*.stl (print orientation, for the slicer), stl/asm_*.stl (assembly, used by the viewer) and
enclosure_report.json next to this file. Exits with status 1 if a check fails. print_ts7_gauge.stl is a 45-minute
go / no-go gauge for the display's outline, ear holes and sockets: print it first.

Bought parts are drawn from their makers' drawings where one exists (the source is next to each number):
the Raspberry Pi 4 (PI4 below), the heat-set inserts (INSERT), the HDMI flat-cable adapters, the CC1101 module and
its antenna lead (E07, ANT_PLUG), and the carrier PCB, whose outline, holes and keep-outs are read from
01-hardware/v2/carrier/carrier_layout.py and its .kicad_pcb.

Frame: X to the driver's right, Y up, Z toward the driver. Z = 0 is the front of the display glass, so
everything behind the glass has Z < 0. Millimetres. Requires: pip install manifold3d numpy

Display: SunFounder TS-7 (SKU CN0199). SunFounder's table: module 165.30 x 121.00 x 7.75 mm, active area
154.21 x 85.92 mm, 1024 x 600 IPS, HDMI video, micro-USB for touch and power (5 V, 480 mA typ.). SunFounder
publishes no drawing, and four of its product photos give a width/height ratio of 1.33: a board about 124.4 mm tall
over its mounting ears (like the common 7" HDMI board, 164.9 x 124.27 mm), not 121. The defaults follow the
photos; every value marked MEASURE must be checked with calipers before printing (README, "Measure first").
The display hangs by its four M3 ears on bosses in the bezel. Its HDMI and micro-USB sockets sit on the back of
its board at the right edge (seen from the front); the LCD flex wraps round the bottom edge.
"""
import argparse
import importlib.util
import json
import math
import pathlib
import re
import sys

import numpy as np
from manifold3d import CrossSection, Manifold, OpType

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import panel_config as CFG  # noqa: E402  console opening from the v1 paper fit

CARRIER_DIR = HERE.parent / "v2" / "carrier"      # the carrier PCB is given: its layout is read, never assumed

# Raspberry Pi 4 Model B, from the maker's mechanical drawing (vector PDF, measured to 0.01 mm):
# https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf
# Board frame: x from the SD-card end toward the USB/Ethernet end, y from the HDMI / USB-C edge toward the GPIO header.
PI4 = dict(
    board=(85.0, 56.0),
    holes=((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)),     # 58 x 49, Ø2.7 holes in Ø6 pads (M2.5)
    jack_over=3.0,                      # USB and Ethernet faces at x = 88.0: 3.0 mm past the board edge
    # jacks: y from, y to (front flanges included), height above the board (the drawing's Z values), where the body
    # starts in x
    jacks=dict(usb2=(1.65, 16.36, 16.0, 70.3), usb3=(19.75, 34.25, 16.0, 70.5), ethernet=(37.99, 53.51, 13.5, 66.65)),
    usb_c=(11.2, 1.25), hdmi0=(26.0, 1.45), hdmi1=(39.5, 1.45),     # port centre x, how far its shell passes the edge
    gpio_h=8.5,                         # 40-pin header above the board
    sd_y=28.0,                          # micro-SD slot centre, under the board at the x = 0 end
)
# The USB-C power plug has no drawing here (UNVERIFIED): PI_USBC_PLUG is a typical moulded 90° plug, measure yours.
# Straight HDMI flat-cable adapters (Adafruit's product pages give the overall size, plug included):
# HDMI-A 27.5 x 17.3 x 5.0 mm (https://www.adafruit.com/product/3548), micro-HDMI 26.5 x 17.3 x 4.0 mm
# (https://www.adafruit.com/product/3556).
# Heat-set inserts, CNC Kitchen "Dimensions & Design Guidelines" (M3 x 5.7: insert Ø4.6, hole Ø4.0, wall >= 1.6 mm,
# blind hole >= length + 1 mm): https://cdn.shopify.com/s/files/1/0654/4821/4767/files/Poster_Dimensions-Guidlines.pdf
# The same part as ruthex RX-M3x5.7 (maker's STEP: Ø4.6 x 5.7 mm).
# Owner's printer: Anycubic Kobra S1, enclosed, 250 x 250 x 250 mm, bed to 120 °C, prints ASA / ABS
# (https://store.anycubic.com/products/kobra-s1-combo).
# EBYTE E07-M1101D-SMA, the CC1101 module on the carrier's 2 x 4 socket (maker's drawing:
# https://www.cdebyte.com/Uploadfiles/Picture/2024-11-20/20241120175756205.jpg, product page
# https://www.cdebyte.com/products/E07-M1101D-SMA/2): board 15.0 x 28.0 x 1.2 mm, 37.6 mm long with its edge-mounted
# SMA jack, which stands 9.60 mm past the board's end on the board's centre line (7.50 mm from either side).
E07 = dict(length=37.6, sma=9.6)
# Its antenna lead is RG316: 2.5-2.6 mm outside. Least bend radius 13 mm (L-com,
# https://www.l-com.com/Images/Downloadables/2D/RG316.pdf); Belden asks for 25 mm at installation (83284,
# https://catalog.belden.com/techdata/EN/83284_techdata.pdf). SMA plugs for it, Pasternack's drawings: straight
# PE4003, 22.1 mm long, 8 mm hex (https://www.pasternack.com/images/ProductPDF/PE4003.pdf); right-angle PE4009,
# 15.5 mm along the jack, the cable arm 15.0 mm from the far side of its 8 mm body, ferrule 11.0 mm
# (https://www.pasternack.com/images/ProductPDF/PE4009.pdf).

# ------------------------------------------------------------------------------------------------- parameters
# MEASURE = check on your own parts (README "Measure first") and pass the value with --set before the final print.
P = dict(
    # SunFounder TS-7, front view, measured from the centre of its board
    MOD_W=165.3,            # board width (SunFounder)
    MOD_H=124.4,            # MEASURE: board height over the ears (SunFounder lists 121.0; its photos give 124.1-124.8)
    MAIN_H=106.4,           # MEASURE: board height between the ears
    EAR_W=7.6,              # MEASURE: width of each corner ear
    HOLE_IN_X=4.0,          # MEASURE: ear-hole centre from the board's left / right edge
    HOLE_IN_Y=5.0,          # MEASURE: ear-hole centre from the board's top / bottom edge
    HOLE_D=3.2,
    GW=164.9, GH=100.0,     # cover glass
    GLASS_DY=-0.5,          # MEASURE: glass centre above (+) or below (-) the board centre
    ACTIVE_W=154.21, ACTIVE_H=85.92,
    ACTIVE_DX=-1.2, ACTIVE_DY=3.2,   # active-area centre from the glass centre (estimated from photos)
    MODULE_T=7.75,          # glass front -> back of the board (SunFounder)
    BOARD_T=1.6,
    BACK_H=6.3,             # MEASURE: tallest part on the back of the board (the HDMI socket)
    BACK_CLR=0.4,
    HDMI_Y=25.0,            # MEASURE: HDMI socket centre above the board centre (right edge)
    USB_Y=4.0,              # MEASURE: micro-USB socket centre above the board centre (right edge)
    HDMI_SOCK=(13.0, 15.0, 6.3, 1.4),     # depth into the board, width, height, overhang past the board edge
    USB_SOCK=(5.5, 7.5, 2.8, 1.2),
    HDMI_PLUG=(20.0, 22.0, 6.0),          # MEASURE your straight HDMI-A FPC adapter: length past the socket, width, thickness
    USB_PLUG=(11.0, 12.0, 7.0),           # MEASURE your 90° micro-USB plug (cable leaving upward): same three
    LCD_FPC_X=(-16.5, 13.5),              # MEASURE: LCD flex at the bottom edge, from the board centre
    SCREEN_DX=-8.0,         # the display sits this far toward the driver, so the plugs fit on its right
    # Pi 4 on four posts behind the plate (its drawing: PI4 above)
    PI_POST_H=5.0,          # plate back -> underside of the Pi
    PI_BOARD_T=1.4,
    PI_TOP_H=17.0,          # tallest part above the Pi's board: USB 16.0 (drawing); the 40-pin ribbon's IDC ~12.5
    JACK_CLR=0.6,           # each USB / Ethernet jack shows through its own opening, this much larger all round
    PI_HDMI_PORT=0.0,       # 0 = HDMI0 (next to USB-C, the Pi's single-display port), 1 = HDMI1
    PI_HDMI_PLUG=(22.0, 17.3, 4.0),   # MEASURE your straight micro-HDMI FPC adapter: past the board edge, width, thick
    PI_USBC_PLUG=(13.0, 12.0, 10.0),  # MEASURE your 90° USB-C plug: past the board edge, width, depth toward the lid
    SD_SLOT=(14.0, 4.0),    # slot in the box wall facing the Pi's micro-SD card: tweezers pull the card through it
    # carrier PCB (components face the lid)
    PCB_W=100.0, PCB_T=1.6, PCB_HOLE_IN=4.0,
    PCB_PIN_H=2.5,          # through-hole pins under the board
    PCB_COMP_H=16.0,        # tallest part on the board (the DevKit and the CC1101 on their sockets, 15.5-15.8)
    PCB_EDGE=3.5,           # air gap between the board edge and the walls
    AIR_GAP=3.0,            # between the Pi's tallest part and the PCB's pins
    FAN_PCB_XY=(45.0, 46.0),  # fan centre over the PCB in fit-template coords (from the top-left, component side)
    FAN_ZONE_H=6.0,         # PCB parts under the fan must stay below this
    FAN_SCREW_ZONE=(8.0, 4.5),  # under each fan screw head: circle diameter, PCB parts must stay below this
    # Antenna lead: a right-angle SMA plug on the CC1101 module's jack, the RG316 straight out through a notch in
    # the wall. (The first design had an SMA bulkhead in that wall, 11.5 mm in front of the jack's tip and 25 mm
    # from its axis: no plug and no bend of the pigtail fits between the two.)
    ANT_PLUG=(15.5, 12.0, 15.0, 9.3),  # MEASURE (PE4009): length along the jack; nut's front face to the cable's
                            # axis; rigid reach of the cable arm from the jack's axis (spigot + ferrule); hex corners
    ANT_NUT_ON=5.0,         # MEASURE: how far the plug's nut sits over the jack's thread, behind the jack's tip
    ANT_JACK_H=11.6,        # MEASURE: the jack's axis above the carrier (8.5 mm socket + 2.5 mm header + half the
                            # module's 1.2 mm board; EBYTE does not dimension it, and sockets differ)
    ANT_FLOAT=1.0,          # the notch, the lid's tongue and the lid above the plug allow the axis this much either way
    ANT_LID_RELIEF=1.0,     # pocket in the lid's inner face above the plug (the lid is LID_T thick)
    ANT_UNDER=5.0,          # PCB parts under the plug and the lead must stay below this
    COAX_D=2.6,             # RG316
    COAX_BEND_R=13.0,       # its least bend radius (none is needed inside the box; this one is outside the wall)
    ANT_NOTCH_W=4.6,        # the notch in the wall's rim: the lead drops in, a cable tie round it does not follow
    # walls and fasteners
    BEZEL_W=205.6,          # overall width, centred on the console opening
    BEZEL_SIDE=3.0,         # side walls
    BEZEL_TB=2.0,           # top / bottom walls: thin, so the bezel is no taller than the console opening
    EDGE_R=3.0,             # corner radius of the bezel and the plate (seen from the front): nothing in the cabin
    EDGE_CH=1.2,            # is left sharp; 45° chamfer round the bezel's and the wing's front faces
    MOD_CLR=0.3,            # board outline -> bezel cavity
    LIP_T=2.0, LIP_GAP=0.3,
    LIP_COVER=2.0,          # the lip covers the outer 2 mm of the glass; the glass's own black border does the rest
    BOSS_D=7.0,             # the display's four bosses: they must stay on its ears (self-tapped M3 x 6)
    SCREW_BOSS_D=7.6,       # bezel bosses for the plate's screws, and the PCB posts: an insert needs >= 7.2 mm
    WALL=2.5, PLATE_T=3.0, LID_T=2.5, LID_GAP=1.5,
    BOX_TOP_GAP=4.0,        # box top below the bezel top (the console opening's top edge is just above it)
    BEHIND_LID=10.0,        # clear space the pocket must leave behind the lid: the harness turns there and the fan
                            # blows into it (3 mm, the old allowance, fits neither)
    CSLOT=(0.8, 12.2, 39.0, 24.0),  # display leads + both USB passthrough cables through the plate: gap from the
                                    # board edge, width, bottom Y, height (24 long: plug #2 passes cable #1)
    CSLOT_R=2.5,                    # its corner radius (the fit template draws it as a plain rectangle)
    SIDE_SLOT=(16.0, 5.0),          # display leads into the box: the HDMI flat cable (lying flat) and two 5 V wires,
                                    # height (Y) and depth (Z); 5 mm keeps fingers out
    SLOT_W=2.5,             # every vent slot: the boards must stay out of reach of fingers
    FINGER_MAX=5.6,         # no open hole into the box wider than this (IEC 61032 probe 19, a child's finger)
    USE_INSERTS=1.0,        # 1 = M3 heat-set inserts in the lid ears, the bezel's bosses, the PCB posts and the wing
                            # (ASA relaxes round self-tapped screws in a hot car); 0 = self-tapped pilots
    INSERT=(4.0, 5.7, 1.6),  # M3 x 5.7 insert: hole diameter, length, least wall round the hole (CNC Kitchen / ruthex)
    PILOT_D=2.6,            # M3 machine screw driven into plastic (ASA): the display's ears, and everywhere if no inserts
    PI_PILOT_D=2.2,         # M2.5 into plastic
    CLEAR_D=3.4,
    FAN=30.0, FAN_T=10.0, FAN_HOLE=24.0,   # MEASURE: the case fan's size, thickness (7, 8 or 10 mm) and hole pitch
    FAN_HUB=17.0,           # its hub (no air passes there)
    GRILLE_BAR=1.4,         # bars of the lid's grille, SLOT_W apart
    CABLE_SLOT=(22.0, 8.0),
    AMPS=(38.0, 30.0), AMPS_D=4.4, M4_NUT_AF=7.0, M4_NUT_T=3.4,
    # 12 V active piezo (3-24 V type), inside the unit: on the plate's front in the bezel's right cavity, below the
    # display's plugs, behind the intake slots there
    BUZ_D=23.2, BUZ_H=12.0,           # MEASURE: the piezo you buy (diameter, height without its leads)
    BUZ_RING=(1.2, 4.0),              # the 3 fingers on the bezel's skin that hold it: wall, how much of it they grip
    BUZ_GAP=2.0,                      # its face to the skin: air still flows to the slots, the sound goes out
    # Two panel-mount USB passthroughs from the v1 panel (ALTW USB 3.0 female socket, M25-class double-D thread,
    # cable to a male plug): both stacked vertically in one printed wing on the bezel's right side, sockets facing
    # right. The v1 Ø25.8 mm cut with 23.8 mm double-D flats (from your caliper photos: 25.16 mm thread, 23.28 mm
    # across the flats; set PASS_FLAT_W=0 for plain round). Both cables enter the bezel above the display's plugs and
    # drop through the plate's cable slot into the pocket (car USB port + second USB / flush 12 V charger).
    PASS_HOLE_D=CFG.USB_HOLE_DIAMETER,      # the v1 cut, for the measured 25.16 mm thread
    PASS_THREAD_D=CFG.USB_THREAD_DIAMETER,
    PASS_FLAT_D=23.28,                # measured (caliper photo): across the two double-D flats on the thread
    PASS_FLAT_W=23.8,                 # double-D cut across flats (23.28 + 0.52); 0 = plain round v1 cut
    PASS_COLLAR=(28.2, 3.0),          # MEASURE: collar / flange, diameter and thickness (the v1 model's)
    PASS_FRONT=(24.2, 8.0),           # MEASURE: the socket's body in front, diameter; how far it stands out in all
    PASS_REAR_L=22.4,                 # MEASURE: thread + body behind the panel, up to where the cable leaves
    PASS_NUT=(CFG.USB_NUT_DIAMETER, 5.0),   # MEASURE: nut across corners, thickness
    PASS_CABLE_D=5.5,                 # MEASURE: the cable
    PASS_PLUG=(16.5, 8.5),            # MEASURE: the male plug's moulding (every opening on the way passes both)
    PASS_YS=(42.7, 3.7),              # upper and lower socket centres above the bezel's centre line (39 mm pitch)
    WING_WALL=2.5,
    WING_SCREW=2.0,                   # wing screws: from the wall's inner face toward the axis
    TRIM_RIGHT=(36.0, 86.0),          # MEASURE: flat trim right of the bezel's edge, where the wing lands: wide, tall
    BED=(250.0, 250.0, 250.0),        # Anycubic Kobra S1 (enclosed, prints ASA)
    BRIM=10.0,                        # brim round every part: ASA lifts at the corners without one
    SEG=40,
)


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE",
                    help="override a parameter; tuples as comma lists, e.g. HDMI_PLUG=18,17.3,5")
    ap.add_argument("--out", default=str(HERE))
    a = ap.parse_args()
    for kv in a.set:
        k, v = kv.split("=", 1)
        if k not in P or not isinstance(P[k], (int, float, tuple)):
            sys.exit(f"unknown or non-numeric parameter {k}")
        if isinstance(P[k], tuple):
            vals = tuple(float(x) for x in v.split(","))
            if len(vals) != len(P[k]):
                sys.exit(f"{k} needs {len(P[k])} comma-separated values")
            P[k] = vals
        else:
            P[k] = float(v)
    return pathlib.Path(a.out)


# ------------------------------------------------------------------------------------------------- CSG helpers
def box(x0, x1, y0, y1, z0, z1):
    xa, xb, ya, yb, za, zb = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
    return Manifold.cube((xb - xa, yb - ya, zb - za)).translate((xa, ya, za))


def cyl_z(cx, cy, z0, z1, d, seg=None):
    za, zb = min(z0, z1), max(z0, z1)
    return Manifold.cylinder(zb - za, d / 2, d / 2, seg or P["SEG"]).translate((cx, cy, za))


def cyl_y(cx, cz, y0, y1, d, seg=None):
    ya, yb = min(y0, y1), max(y0, y1)
    return Manifold.cylinder(yb - ya, d / 2, d / 2, seg or P["SEG"]).rotate((-90, 0, 0)).translate((cx, ya, cz))


def cyl_x(cy, cz, x0, x1, d, seg=None):
    xa, xb = min(x0, x1), max(x0, x1)
    return Manifold.cylinder(xb - xa, d / 2, d / 2, seg or P["SEG"]).rotate((0, 90, 0)).translate((xa, cy, cz))


def hex_y(cx, cz, y0, y1, af):
    r = af / math.sqrt(3)
    pts = [(r * math.cos(math.radians(30 + 60 * i)), r * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    ya, yb = min(y0, y1), max(y0, y1)
    return CrossSection([pts]).extrude(yb - ya).rotate((-90, 0, 0)).translate((cx, ya, cz))


def hex_x(cy, cz, x0, x1, af):
    """Hex prism along X, flats level (Z extent = af, Y extent = across corners)."""
    r = af / math.sqrt(3)
    pts = [(r * math.cos(math.radians(30 + 60 * i)), r * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    xa, xb = min(x0, x1), max(x0, x1)
    return CrossSection([pts]).extrude(xb - xa).rotate((0, 90, 0)).translate((xa, cy, cz))


def teardrop_x(cy, cz, x0, x1, d, n=64):
    """Round hole along X for a wall printed upright: 45° flanks toward -Z (up on the bed) meeting a short flat
    at the circle's own radius, so it bridges cleanly and stays inside the outline a collar or nut covers."""
    r = d / 2
    k, t = r / math.sqrt(2), (math.sqrt(2) - 1) * r
    shape = CrossSection.circle(r, n) + CrossSection([[(0, -k), (k, -k), (r, -t), (r, t), (k, k), (0, k)]])
    xa, xb = min(x0, x1), max(x0, x1)
    return shape.extrude(xb - xa).rotate((0, 90, 0)).translate((xa, cy, cz))


def double_d_x(cy, cz, x0, x1, d, flat_w, n=64):
    """Double-D hole or shaft along X (circle Ød clipped to flat_w across Z). Prints front-face-down with the -Z
    flat on top (clean bridge) and keeps the USB-A slot horizontal. flat_w <= 0 falls back to teardrop_x."""
    if flat_w <= 0 or flat_w >= d:
        return teardrop_x(cy, cz, x0, x1, d, n)
    r, hw = d / 2, flat_w / 2
    clip = CrossSection([[(-hw, -r - 1), (hw, -r - 1), (hw, r + 1), (-hw, r + 1)]])
    shape = CrossSection.circle(r, n) ^ clip
    xa, xb = min(x0, x1), max(x0, x1)
    return shape.extrude(xb - xa).rotate((0, 90, 0)).translate((xa, cy, cz))


def rbox_z(x0, x1, y0, y1, z0, z1, r):
    """Box through Z with rounded vertical corners."""
    cs = CrossSection.batch_hull([CrossSection.circle(r, P["SEG"]).translate((x, y))
                                  for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r)])
    za, zb = min(z0, z1), max(z0, z1)
    return cs.extrude(zb - za).translate((0, 0, za))


def outline(x0, x1, y0, y1, radii, inset=0.0):
    """Convex outline of a box seen along Z, each corner with its own radius (order: x0y0, x1y0, x0y1, x1y1; 0 =
    square), moved inward by inset."""
    pts = []
    for (cx, cy), r in zip(((x0, y0), (x1, y0), (x0, y1), (x1, y1)), radii):
        sx, sy = (1 if cx == x0 else -1), (1 if cy == y0 else -1)
        rr = max(r - inset, 0.0)
        c = (cx + sx * (inset + rr), cy + sy * (inset + rr))
        t = 0.002                                           # a square corner: a speck just inside it
        pts.append(CrossSection.circle(rr, P["SEG"]).translate(c) if rr > 0.02 else
                   CrossSection.square((t, t)).translate((c[0] - (t if sx < 0 else 0.0), c[1] - (t if sy < 0 else 0.0))))
    return CrossSection.batch_hull(pts)


def slab(x0, x1, y0, y1, z0, z1, radii=(0.0,) * 4, ch_hi=0.0, ch_lo=0.0):
    """Box with rounded vertical corners and a 45° chamfer round its +Z face (ch_hi) and / or its -Z face (ch_lo):
    the edges a hand, a knee or a cable meets are never left sharp."""
    za, zb, t = min(z0, z1), max(z0, z1), 0.001
    parts = [outline(x0, x1, y0, y1, radii).extrude(zb - za - ch_hi - ch_lo).translate((0, 0, za + ch_lo))]
    if ch_hi > 0:
        parts.append(Manifold.batch_hull([
            outline(x0, x1, y0, y1, radii).extrude(t).translate((0, 0, zb - ch_hi - t)),
            outline(x0, x1, y0, y1, radii, ch_hi).extrude(t).translate((0, 0, zb - t))]))
    if ch_lo > 0:
        parts.append(Manifold.batch_hull([
            outline(x0, x1, y0, y1, radii).extrude(t).translate((0, 0, za + ch_lo)),
            outline(x0, x1, y0, y1, radii, ch_lo).extrude(t).translate((0, 0, za))]))
    return union(parts)


def union(parts):
    parts = [p for p in parts if p is not None]
    return Manifold.batch_boolean(parts, OpType.Add) if len(parts) > 1 else parts[0]


def bbox(m):
    return [round(v, 3) for v in m.bounding_box()]


def overlap(a, b):
    return (a ^ b).volume()


# ------------------------------------------------------------------------------------------------- the carrier PCB
# Footprint families that stay under 3 mm (chip parts to 1206, SOD / SMA / SMB / SMC diodes, SOT-23, TO-252, SO and
# TSSOP packages, test pads). Anything else (inductors, electrolytics, connectors, sockets, fuses) counts as tall.
LOW_PARTS = re.compile(r"^(Resistor_SMD:|Capacitor_SMD:C_|LED_SMD:|Diode_SMD:|Package_TO_SOT_SMD:|Package_SO:|"
                       r"TestPoint:|MountingHole:|Inductor_SMD:L_0603|TPMS2:SOP-4|TPMS2:TI_SO-PowerPAD-8)")
# Heights of the other families that sit near the lid fan (mm above the board). MWSA1004S: 11.0 x 10.0 x 3.8 mm in
# KiCad's library footprint L_Sunlord_MWSA1004S, which cites Sunlord's datasheet; 4.0 with its tolerance. Parts with
# a height in carrier_layout.HEIGHTS use that.
PART_H = {"Inductor_SMD:L_Sunlord_MWSA1004S": 4.0}


def carrier_layout():
    """01-hardware/v2/carrier/carrier_layout.py as a module: the board's outline, holes and keep-outs."""
    path = CARRIER_DIR / "carrier_layout.py"
    if not path.exists():
        sys.exit(f"{path} not found: the enclosure is checked against the real carrier layout")
    spec = importlib.util.spec_from_file_location("carrier_layout", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _blocks(text, head, tabs):
    """S-expression blocks of a KiCad file that start with head at the given indentation (brackets inside quoted
    strings don't count)."""
    key, i = "\n" + "\t" * tabs + "(" + head, 0
    while True:
        j = text.find(key, i)
        if j < 0:
            return
        k, depth, quoted = j + 1, 0, False
        while True:
            ch = text[k]
            if quoted:
                k += ch == "\\"
                quoted = ch != '"'
            elif ch == '"':
                quoted = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        yield text[j + 1:k + 1]
        i = k


def carrier_footprints(lay):
    """Every footprint of the routed board: (reference, library name, courtyard x0, y0, x1, y1) in the fit template's
    frame (mm from the board's top-left corner, parts side up)."""
    path = CARRIER_DIR / "tpms_v2_carrier.kicad_pcb"
    if not path.exists():
        sys.exit(f"{path} not found: the enclosure is checked against the routed carrier")
    raw = []
    for fp in _blocks(path.read_text(encoding="utf-8"), 'footprint "', 1):
        name = re.match(r'\s*\(footprint "([^"]+)"', fp).group(1)
        at = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", fp)
        ref = re.search(r'\(property "Reference" "([^"]+)"', fp)
        if not at or not ref:
            sys.exit(f"{path.name}: footprint {name} has no position or reference (file format changed?)")
        x, y, a = float(at.group(1)), float(at.group(2)), math.radians(float(at.group(3) or 0))
        pts = []
        for gr in _blocks(fp, "fp_", 2):
            if '(layer "F.CrtYd")' not in gr:
                continue
            xy = [(float(p), float(q)) for p, q in re.findall(r"\((?:start|end|center|xy) ([-\d.]+) ([-\d.]+)\)", gr)]
            if gr.lstrip().startswith("(fp_circle") and len(xy) == 2:
                (cx, cy), r = xy[0], math.hypot(xy[1][0] - xy[0][0], xy[1][1] - xy[0][1])
                xy = [(cx - r, cy - r), (cx + r, cy + r)]
            pts += xy
        pts = pts or [(0.0, 0.0)]
        gl = [(x + lx * math.cos(a) + ly * math.sin(a), y - lx * math.sin(a) + ly * math.cos(a)) for lx, ly in pts]
        raw.append((ref.group(1), name, min(p[0] for p in gl), min(p[1] for p in gl), max(p[0] for p in gl),
                    max(p[1] for p in gl), x, y))
    h1 = next((r for r in raw if r[0] == "H1"), None)
    if h1 is None:
        sys.exit(f"{path.name}: no mounting hole H1 to place the board by")
    ox, oy = h1[6] - lay.HOLES[0][0], h1[7] - lay.HOLES[0][1]
    return [(ref, name, x0 - ox, y0 - oy, x1 - ox, y1 - oy) for ref, name, x0, y0, x1, y1, _, _ in raw]


# ------------------------------------------------------------------------------------------------- geometry
def build():
    g = {}
    W, H, dx = P["MOD_W"], P["MOD_H"], P["SCREEN_DX"]
    mx0, mx1, my0, my1 = dx - W / 2, dx + W / 2, -H / 2, H / 2          # display board over the ears
    mh, ew = P["MAIN_H"] / 2, P["EAR_W"]
    holes_d = [(x, y) for x in (mx0 + P["HOLE_IN_X"], mx1 - P["HOLE_IN_X"])
               for y in (my0 + P["HOLE_IN_Y"], my1 - P["HOLE_IN_Y"])]
    gx0, gx1 = dx - P["GW"] / 2, dx + P["GW"] / 2
    gy0, gy1 = P["GLASS_DY"] - P["GH"] / 2, P["GLASS_DY"] + P["GH"] / 2
    acx, acy = dx + P["ACTIVE_DX"], P["GLASS_DY"] + P["ACTIVE_DY"]
    act = (acx - P["ACTIVE_W"] / 2, acx + P["ACTIVE_W"] / 2, acy - P["ACTIVE_H"] / 2, acy + P["ACTIVE_H"] / 2)
    lc = P["LIP_COVER"]
    win = (gx0 + lc, gx1 - lc, gy0 + lc, gy1 - lc)

    # ---- Z levels (negative = behind the glass)
    z_bb = -P["MODULE_T"]                        # back of the display's board
    z_bf = z_bb + P["BOARD_T"]                   # front of the board = front face of the ears
    z_pf = z_bb - P["BACK_H"] - P["BACK_CLR"]    # plate front
    z_pb = z_pf - P["PLATE_T"]                   # plate back
    z_pi_bot = z_pb - P["PI_POST_H"]
    z_pi_top = z_pi_bot - P["PI_BOARD_T"]
    z_pi_tall = z_pi_top - P["PI_TOP_H"]
    z_pcb_bot = z_pi_tall - P["AIR_GAP"] - P["PCB_PIN_H"]
    z_pcb_top = z_pcb_bot - P["PCB_T"]
    z_comp = z_pcb_top - P["PCB_COMP_H"]
    z_lid_in = z_comp - P["LID_GAP"]
    z_lid_out = z_lid_in - P["LID_T"]
    z_lip0, z_lip1 = P["LIP_GAP"], P["LIP_GAP"] + P["LIP_T"]

    # ---- bezel outline, centred on the console opening
    bx = P["BEZEL_W"] / 2
    c = P["MOD_CLR"]
    cav = (-bx + P["BEZEL_SIDE"], bx - P["BEZEL_SIDE"], my0 - c, my1 + c)
    by0, by1 = cav[2] - P["BEZEL_TB"], cav[3] + P["BEZEL_TB"]

    # ---- rear box: as wide as the PCB needs, centred; it stands on the pocket floor, 1 mm above the opening's bottom
    # edge, so the bezel (as tall as the opening) lines up with the opening's top and bottom edges
    s = 1.0                                       # the Pi's USB/Ethernet end faces the driver's right (+X)
    ix1 = P["PCB_W"] / 2 + P["PCB_EDGE"]
    ix0 = -ix1
    ox0, ox1 = ix0 - P["WALL"], ix1 + P["WALL"]
    oy0 = by0 + 1.0
    iy0 = oy0 + P["WALL"]
    oy1 = by1 - P["BOX_TOP_GAP"]
    iy1 = oy1 - P["WALL"]
    pcb_x0 = ix0 + P["PCB_EDGE"]
    pcb_x1 = pcb_x0 + P["PCB_W"]
    pcb_y1 = iy1 - P["PCB_EDGE"]
    pcb_y0 = pcb_y1 - P["PCB_W"]
    xpc, ypc = (pcb_x0 + pcb_x1) / 2, (pcb_y0 + pcb_y1) / 2

    def tpl(x, y):                        # fit-template PCB coords (component side, from the top-left) -> X, Y
        return xpc - (x - 50.0), ypc + (50.0 - y)

    holes = [tpl(hx, hy) for hx in (P["PCB_HOLE_IN"], P["PCB_W"] - P["PCB_HOLE_IN"])
             for hy in (P["PCB_HOLE_IN"], P["PCB_W"] - P["PCB_HOLE_IN"])]

    # ---- Pi 4: parts toward the lid, USB/Ethernet end toward the driver's right. That is the Pi's usual
    # orientation turned 180° about X (not mirrored), so its HDMI / USB-C edge is on top and the GPIO header at the
    # bottom. It sits between the PCB's posts. Its three jacks pass through the port-side wall, their faces flush
    # with the wall's outside, each in its own opening (like every Pi case): the box stays closed round them, and no
    # opening is wider than a jack. Fitting it: set the Pi on its posts a few millimetres short of the wall, slide it
    # into the openings, then drive the four screws.
    jo = PI4["jack_over"]
    pi_x1 = min(ox1 - jo, ix1 - 0.3)
    pi_x0 = pi_x1 - PI4["board"][0]
    post_lo, post_hi = min(y for _, y in holes), max(y for _, y in holes)
    pi_y0 = post_lo + 3.5 + 2.0
    pi_y1 = pi_y0 + PI4["board"][1]

    def pxy(xl, yl):                      # Pi local (x toward the USB/Ethernet end, y toward the GPIO header) -> X, Y
        return pi_x0 + xl, pi_y1 - yl

    def prect(x0, x1, y0, y1):
        (xa, ya), (xb, yb) = pxy(x0, y0), pxy(x1, y1)
        return min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)

    pi_posts = [pxy(x, y) for x, y in PI4["holes"]]
    jc = P["JACK_CLR"]
    jacks = {k: (prect(xs, PI4["board"][0] + jo, ya, yb), h) for k, (ya, yb, h, xs) in PI4["jacks"].items()}
    jack_open = {k: (r[2] - jc, r[3] + jc, z_pi_top - h - jc, z_pi_top + jc) for k, (r, h) in jacks.items()}   # Y, Z
    usb_y = (min(jacks["usb2"][0][2], jacks["usb3"][0][2]), max(jacks["usb2"][0][3], jacks["usb3"][0][3]))
    win_y = (min(o[0] for o in jack_open.values()), max(o[1] for o in jack_open.values()))
    ss_y0 = win_y[1] + 3.0                        # display-lead slot above the jacks, level with the Pi's HDMI ports
    ss_y1 = ss_y0 + P["SIDE_SLOT"][0]
    ss_z1 = z_pi_top - 1.5 + P["SIDE_SLOT"][1] / 2
    ss_z0 = ss_z1 - P["SIDE_SLOT"][1]
    # micro-SD: under the Pi's far end. A slot in the wall it faces lets tweezers pull the card straight out, so a
    # re-flash doesn't mean taking the lid, the harness and the carrier off.
    sd_w, sd_h = P["SD_SLOT"]
    sd_y0, sd_y1 = pi_y1 - PI4["sd_y"] - sd_w / 2, pi_y1 - PI4["sd_y"] + sd_w / 2
    sd_z0, sd_z1 = z_pi_bot - 1.2, z_pi_bot - 1.2 + sd_h
    port_x, other_x = ox1 + 3.0, ox0 - 3.0
    ears = [(port_x, oy0 + 16.0), (port_x, ss_y1 + 6.5),
            (other_x, sd_y0 - 10.0), (other_x, oy1 - 15.5)]          # the lower one below the micro-SD slot
    # antenna lead: the module's jack as EBYTE draws it, on the carrier as carrier_layout.py places the module
    lay = carrier_layout()
    mod = lay.CC1101_BOARD                                   # x0, y0, x1, y1 in the fit template's frame
    pl_len, pl_ax, pl_reach, pl_d = P["ANT_PLUG"]
    ant_xt = (mod[0] + mod[2]) / 2                           # the jack's axis: the module's centre line
    ant_tip = mod[3] - E07["length"]                         # the jack's tip
    ant_nut = ant_tip + P["ANT_NUT_ON"]                      # the plug's nut ends here, over the jack's thread
    ant_yt = ant_nut - pl_ax                                 # the cable's axis: from here straight to the wall
    ant_x, ant_y = tpl(ant_xt, ant_yt)
    ant_z = z_pcb_top - P["ANT_JACK_H"]
    ant_wall_in, ant_wall_out = (ix0, ox0) if s > 0 else (ix1, ox1)
    ant_free = abs(ant_wall_in - ant_x) - pl_reach           # free cable between the plug's ferrule and the wall
    nw, cd_a = P["ANT_NOTCH_W"], P["COAX_D"]
    notch_z = ant_z + cd_a / 2 + P["ANT_FLOAT"]              # the notch's floor, under the lowest lead
    tongue_z = ant_z - cd_a / 2 - P["ANT_FLOAT"]             # the lid's tongue ends above the highest

    # display cables: HDMI and micro-USB plugs at the board's right edge, rising inside the bezel to a slot in the
    # plate that lies inside the console opening, then behind the plate beside the box
    hd, hw, hh, ho = P["HDMI_SOCK"]
    ud, uw, uh, uo = P["USB_SOCK"]
    hl, hpw, hpt = P["HDMI_PLUG"]
    ul, upw, upt = P["USB_PLUG"]
    hface, uface = mx1 + ho, mx1 + uo
    zh, zu = z_bb - hh / 2, z_bb - uh / 2
    plugs_y1 = max(P["HDMI_Y"] + hpw / 2, P["USB_Y"] + upw / 2)
    cs_x0 = mx1 + P["CSLOT"][0]
    cs_x1 = cs_x0 + P["CSLOT"][1]
    cs_y0 = P["CSLOT"][2]
    cs_y1 = cs_y0 + P["CSLOT"][3]

    # bezel screws: from the back of the plate into bosses in the bezel; outside the box, clear of the ears
    sbd = P["SCREW_BOSS_D"]
    strip_x = ox1 + 5.5
    strip_y = cav[3] - sbd / 2 + 0.5
    bez_screws = [(-strip_x, strip_y), (strip_x, strip_y), (-strip_x, -strip_y), (strip_x, -strip_y),
                  ((cav[0] + mx0 - c) / 2, -25.0), (cav[1] - sbd / 2 - 0.2, -50.5)]
    # M3 fastening: heat-set inserts where a screw is opened for service or holds a load in the heat (lid, bezel to
    # plate, PCB, wing), self-tapped pilots otherwise
    ins = P["USE_INSERTS"] > 0.5
    ins_d, ins_l, ins_w = P["INSERT"]
    m3_d = ins_d if ins else P["PILOT_D"]
    m3_deep = ins_l + 1.0 if ins else 10.0                 # blind hole: insert length + 1 mm (maker's guideline)
    scr_plate, scr_lid, scr_wing = (8.0, 8.0, 8.0) if ins else (10.0, 12.0, 10.0)

    # 12 V piezo: in the bezel's right cavity below the display's plugs and the wing's bottom screw, firing at the
    # driver through the intake slots there. Three fingers on the bezel's skin hold it with its face 2 mm off the
    # skin, so the cabin air still reaches those slots. Its two wires go up the cavity with the display leads.
    bz_x = (mx1 + c + cav[1]) / 2
    bz_y = -32.0
    bz_z1 = z_lip0 - P["BUZ_GAP"]                          # its face
    bz_z0 = bz_z1 - P["BUZ_H"]

    # Twin USB passthrough wing on the bezel's right side (two sockets stacked along Y, like v1's H5 + H6). Both
    # axes run along X, so the long bodies lie along the trim instead of needing depth behind it. Double-D cuts
    # (Ø25.8 × 23.8 mm, from your caliper photos: 25.16 mm thread, 23.28 mm flats) stop either socket twisting when
    # a cable is plugged in, and the wing has room for a 36 mm nut to spin on the bench from the open back (or from
    # outside if rear-mounted). It prints front face down (open back on top, the -Z flat bridges clean). 3 × M3
    # from inside the bezel's right cavity hold it: top and bottom gusseted tabs plus a centre post straight off the
    # front wall, leaving an 8 mm cable channel behind both bodies so the lower cable climbs behind the centre post
    # and both cables drop into one notch in the bezel's side wall, then go through the plate's slot into the pocket.
    # The screw holes lie across the layers, where a self-tapped thread wedges the layers apart: hence the inserts.
    nut_ac, nut_t = P["PASS_NUT"]
    nut_af = nut_ac * math.cos(math.pi / 6)
    col_d, col_t = P["PASS_COLLAR"]
    ww = P["WING_WALL"]
    cd = P["PASS_CABLE_D"]
    plug_w, plug_t = P["PASS_PLUG"]
    z_trim = z_pb - 2.0                                    # the console trim, behind the plate's 2 mm bumps
    pz = z_trim + 0.3 + nut_af / 2                         # socket axes: nuts (flats level) 0.3 mm off the trim
    pys = tuple(sorted(P["PASS_YS"], reverse=True))        # (upper, lower)
    py_hi, py_lo = pys[0], pys[1]
    in_h = nut_ac / 2 + 0.6                                # room for a 36 mm nut to spin on the bench
    in_t = max(nut_ac / 2 + 0.5, col_d / 2 + 0.4, P["PASS_THREAD_D"] / 2 + 0.4)
    chan_w = cd + 2.5                                      # behind both bodies: the lower cable climbs here
    xw0, xw1 = bx, bx + chan_w + P["PASS_REAR_L"] + ww     # bezel side, end face
    wy0, wy1 = py_lo - in_h - ww, py_hi + in_h + ww
    wz0, wz1 = z_trim, pz + in_t + ww
    x_rear = xw1 - ww - P["PASS_REAR_L"]                   # where each cable leaves its body
    x_chan = xw0 + chan_w / 2                              # the lower cable's climb inside the wing
    z_climb = -12.5                                        # behind the centre screw post, clear of the trim
    z_open = z_lip0 - 0.5 - (plug_t + 1.0) / 2             # the cables cross the bezel's side wall here, under its skin
    so_y0, so_y1 = 30.5, 55.5                              # 25 mm tall: passes plug #2 alongside cable #1
    so_z1 = z_open + (plug_t + 1.0) / 2                    # a notch from here to the wall's back edge (no bridge to
                                                           # print; the cables are laid in, the plate closes it)
    tab_z = z_lip0 - 0.6 - 5.5 / 2                         # wing screws: heads under the skin, above the HDMI adapter
    tab_y = [py_lo - in_h + P["WING_SCREW"], (py_hi + py_lo) / 2, py_hi + in_h - P["WING_SCREW"]]
    tab_l = 7.5                                            # tabs/post along X, 0.5 clear of x_rear
    tab_h = max(3.5, ins_d / 2 + ins_w + 0.1) if ins else 3.5   # half their thickness: an insert needs its wall
    tab_in = in_h - (P["PASS_THREAD_D"] / 2 + 0.4)         # top/bottom tab depth, clear of the socket bodies
    x_drop = cs_x1 - 0.5 - cd / 2                          # both cables go down through the plate's slot here
    y_drops = (55.5, 45.5)                                 # 4.5 mm clear between cables, both well inside the slot
    y_cross = (52.5, 45.5)                                 # where upper and lower cables cross the bezel's side wall

    # ================================================================ dummies (what goes inside)
    board = box(mx0, mx1, -mh, mh, z_bb, z_bf)
    for xa, xb in ((mx0, mx0 + ew), (mx1 - ew, mx1)):
        board = board + box(xa, xb, my0, -mh + 0.01, z_bb, z_bf) + box(xa, xb, mh - 0.01, my1, z_bb, z_bf)
    for X, Y in holes_d:
        board = board - cyl_z(X, Y, z_bb - 1, z_bf + 1, P["HOLE_D"])
    fx0, fx1 = dx + P["LCD_FPC_X"][0], dx + P["LCD_FPC_X"][1]
    g["display"] = union([
        board,
        box(gx0, gx1, gy0, gy1, z_bf, 0.0),                                                 # glass + LCD
        box(mx0 + 1.5, mx1 - 1.5, -mh + 1.5, mh - 1.5, z_bb - P["BACK_H"], z_bb),            # parts on the back
        box(hface - hd, hface, P["HDMI_Y"] - hw / 2, P["HDMI_Y"] + hw / 2, z_bb - hh, z_bb),   # HDMI socket
        box(uface - ud, uface, P["USB_Y"] - uw / 2, P["USB_Y"] + uw / 2, z_bb - uh, z_bb),     # micro-USB socket
        box(fx0, fx1, -mh - 1.7, gy0 + 1.0, z_bb - 0.6, z_bf - 0.2),                        # LCD flex round the edge
    ])
    top_h = zh + hpt / 2                                     # front face of the HDMI adapter
    g["cables"] = union([
        box(hface, hface + hl, P["HDMI_Y"] - hpw / 2, P["HDMI_Y"] + hpw / 2, zh - hpt / 2, top_h),     # HDMI FPC adapter
        box(hface + hl, hface + hl + 1.5, P["HDMI_Y"] - hpw / 2, plugs_y1 + 3.0, z_pf + 0.3, top_h),   # flat cable folds up
        box(cs_x0 + 1.0, hface + hl + 1.5, plugs_y1, plugs_y1 + 3.0, z_pf + 0.3, z_pf + 2.0),        # and runs over it
        box(cs_x0 + 0.6, cs_x0 + 5.6, plugs_y1, cs_y1 - 1.0, z_pf + 0.3, z_pf + 5.0),                # to the slot
        box(uface, uface + ul, P["USB_Y"] - upw / 2, P["USB_Y"] + upw / 2, zu - upt / 2, zu + upt / 2),  # 90° micro-USB
        box(uface + 2.0, uface + 6.5, P["USB_Y"] + upw / 2, cs_y0 + 3.0, top_h + 0.3, -1.0),         # its lead, in front
        box(uface + 2.0, uface + 6.5, cs_y0, cs_y0 + 3.0, z_pf + 0.3, -1.0),                         # of the HDMI adapter
    ])

    bw, bh = PI4["board"]
    under = box(*prect(0, bw, 0, bh), z_pi_bot, z_pi_bot + 2.0)                               # solder joints, SD socket
    for X, Y in pi_posts:
        under = under - cyl_z(X, Y, z_pi_bot - 1, z_pi_bot + 3, 6.4)                          # keep-out round the holes
    # the two plugs on the Pi's HDMI / USB-C edge, 14.8 mm apart (HDMI0) on the drawing: both are bought parts
    hp_l, hp_w, hp_t = P["PI_HDMI_PLUG"]
    uc_l, uc_w, uc_t = P["PI_USBC_PLUG"]
    hdmi_x = (PI4["hdmi1"] if P["PI_HDMI_PORT"] > 0.5 else PI4["hdmi0"])[0]
    usbc_x = PI4["usb_c"][0]
    z_port = z_pi_top - 1.5                                  # port axes above the board (drawing: Z 3.0 and 3.2)
    g["pi_hdmi"] = box(*prect(hdmi_x - hp_w / 2, hdmi_x + hp_w / 2, -hp_l, 0.0),
                       z_port - hp_t / 2 - 4.5, z_port + hp_t / 2)     # the adapter, its flat cable folded over it
    g["pi_usbc"] = box(*prect(usbc_x - uc_w / 2, usbc_x + uc_w / 2, -uc_l, 0.0), z_pi_top - uc_t + 1.0, z_pi_top + 1.0)
    plug_gap = abs(hdmi_x - usbc_x) - hp_w / 2 - uc_w / 2
    sd_card = prect(-2.5, 15.0, PI4["sd_y"] - 6.0, PI4["sd_y"] + 6.0)
    g["pi"] = union([
        box(*prect(0, bw, 0, bh), z_pi_top, z_pi_bot),                                     # board
        box(*prect(0, bw, 0, bh), z_pi_tall, z_pi_top),                                    # everything on top
        *[box(*r, z_pi_top - h, z_pi_top) for r, h in jacks.values()],                     # USB 2, USB 3, Ethernet
        g["pi_usbc"],                                                                      # 90° USB-C plug
        g["pi_hdmi"],                                                                      # micro-HDMI FPC adapter
        box(*prect(4.5, 60.5, 49.5, 56.0), z_pi_top - 12.5, z_pi_top),                    # 40-pin ribbon's IDC plug
        box(*prect(5.0, 60.0, 49.5, 70.0), z_pi_top - 13.7, z_pi_top - 12.5),              # its ribbon, toward the box bottom
        box(*sd_card, z_pi_bot, z_pi_bot + 1.5),                                           # micro-SD card
        under,
    ])
    # the card's way out: straight through the slot in the wall it faces
    g["sd_path"] = box(ox0 - 3.0, sd_card[0] + 0.01, sd_card[2] + 0.5, sd_card[3] - 0.5, z_pi_bot, z_pi_bot + 1.0)

    pcb = box(pcb_x0, pcb_x1, pcb_y0, pcb_y1, z_pcb_top, z_pcb_bot)
    for X, Y in holes:
        pcb = pcb - cyl_z(X, Y, z_pcb_top - 1, z_pcb_bot + 1, 3.2)
    g["pcb"] = pcb
    fan_x, fan_y = tpl(*P["FAN_PCB_XY"])
    fz = P["FAN"] / 2 + 1
    env = box(pcb_x0, pcb_x1, pcb_y0, pcb_y1, z_comp, z_pcb_top)
    pins = box(pcb_x0, pcb_x1, pcb_y0, pcb_y1, z_pcb_bot, z_pcb_bot + P["PCB_PIN_H"])
    for X, Y in holes:                                        # no pins round the mounting holes / post ribs
        pins = pins - box(X - 5.0, X + 5.0, Y - 5.0, Y + 5.0, z_pcb_bot - 1, z_pcb_bot + P["PCB_PIN_H"] + 1)
        pins = pins - box(X, (pcb_x0 if X < xpc else pcb_x1), Y - 1.6, Y + 1.6, z_pcb_bot - 1, z_pcb_bot + 4)
        pins = pins - box(X - 1.6, X + 1.6, Y, (pcb_y0 if Y < ypc else pcb_y1), z_pcb_bot - 1, z_pcb_bot + 4)
    env = env - box(fan_x - fz, fan_x + fz, fan_y - fz, fan_y + fz, z_comp - 1, z_pcb_top - P["FAN_ZONE_H"])
    # the fan's four screws go in from INSIDE: button heads under the fan, nuts outside the lid, so only the heads
    # hang below the fan. Driven from outside, an M3 x 16 would end a nut and 1.1 mm of thread lower, 4.0 mm above the
    # board: on top of the carrier's Pi-buck inductor L201 (3.8 mm tall, its edge right under one screw).
    fh_d, fh_h = 5.7, 1.65                                   # ISO 7380 M3 button head
    fs_l = next((L for L in (10.0, 12.0, 16.0, 20.0, 25.0) if L >= P["LID_T"] + P["FAN_T"] + 2.4), None)
    if fs_l is None:
        sys.exit("FAN_T is too large for an M3 x 25 fan screw")
    fan_scr = [(fan_x + ddx, fan_y + ddy) for ddx in (-P["FAN_HOLE"] / 2, P["FAN_HOLE"] / 2)
               for ddy in (-P["FAN_HOLE"] / 2, P["FAN_HOLE"] / 2)]
    z_fan_bot = z_lid_in + P["FAN_T"]
    z_fs_low = z_fan_bot + fh_h                              # the lowest point of the fan's hardware
    fsz_d, fsz_h = P["FAN_SCREW_ZONE"]
    for X, Y in fan_scr:
        env = env - cyl_z(X, Y, z_comp - 1, z_pcb_top - fsz_h, fsz_d)
    g["fan_screws"] = union([cyl_z(X, Y, z_fan_bot, z_fs_low, fh_d) + cyl_z(X, Y, z_fan_bot - fs_l, z_fan_bot + 0.1, 3.0)
                             + Manifold.cylinder(2.4, 5.5 / math.sqrt(3), 5.5 / math.sqrt(3), 6)
                             .translate((X, Y, z_lid_out - 2.4)) for X, Y in fan_scr])
    # under the antenna plug and its lead the parts stay low (the routed board is checked against this too)
    ant_zone = [(ant_xt - pl_d / 2 - 0.5, ant_nut - pl_len - 0.5, ant_xt + pl_d / 2 + 0.5, ant_nut + 0.5),
                (ant_xt, ant_yt - 2.5, P["PCB_W"], ant_yt + 2.5)]            # template frame: x0, y0, x1, y1
    for x0, y0, x1, y1 in ant_zone:
        (xa, ya), (xb, yb) = tpl(x0, y0), tpl(x1, y1)
        env = env - box(xa, xb, ya, yb, z_comp - 1, z_pcb_top - P["ANT_UNDER"])
    g["pcb_parts"] = env + pins
    g["fan"] = box(fan_x - P["FAN"] / 2, fan_x + P["FAN"] / 2, fan_y - P["FAN"] / 2, fan_y + P["FAN"] / 2,
                   z_lid_in, z_lid_in + P["FAN_T"])
    side = -1.0 if s > 0 else 1.0                                                        # toward the antenna wall
    g["ant_lead"] = union([
        cyl_y(ant_x, ant_z, tpl(ant_xt, ant_nut)[1], tpl(ant_xt, ant_nut - pl_len)[1], pl_d),   # plug, on the jack
        cyl_x(ant_y, ant_z, ant_x, ant_x + side * pl_reach, 4.0),                           # its arm and ferrule
        cyl_x(ant_y, ant_z, ant_x + side * (pl_reach - 0.5), ant_wall_out + side * (P["COAX_BEND_R"] + cd_a / 2),
              cd_a),                                                                        # RG316, to its bend
    ])
    g["screws"] = union([cyl_z(X, Y, z_pb - 2.0, z_pb, 6.0) for X, Y in bez_screws])      # bezel screw heads
    g["buzzer"] = cyl_z(bz_x, bz_y, bz_z0, bz_z1, P["BUZ_D"])
    fr_d, fr_l = P["PASS_FRONT"]

    def pass_body(py_):
        return [
            cyl_x(py_, pz, xw1, xw1 + col_t, col_d),                                    # collar / flange
            cyl_x(py_, pz, xw1 + col_t, xw1 + fr_l, fr_d),                              # the socket
            double_d_x(py_, pz, x_rear, xw1, P["PASS_THREAD_D"], P["PASS_FLAT_D"]),     # double-D thread + body
            hex_x(py_, pz, xw1 - ww - nut_t, xw1 - ww, nut_af),                         # nut, flats level
        ]

    g["usb_pass_1"] = union(pass_body(py_hi) + [
        Manifold.batch_hull([cyl_x(py_hi, pz, x_rear - 0.5, x_rear, cd),                # upper cable -> the bezel's side notch
                             cyl_x(y_cross[0], z_open, xw0, xw0 + 0.5, cd)]),
        cyl_x(y_cross[0], z_open, x_drop, xw0 + 0.5, cd),                               # across the cavity,
        cyl_y(x_drop, z_open, y_cross[0], y_drops[0], cd),
        cyl_z(x_drop, y_drops[0], z_pb - 12.0, z_open, cd),                             # down into the pocket
    ])
    g["usb_pass_2"] = union(pass_body(py_lo) + [
        Manifold.batch_hull([cyl_x(py_lo, pz, x_rear - 0.5, x_rear, cd),                # lower cable -> channel behind
                             cyl_y(x_chan, z_climb, py_lo + 6.0, py_lo + 6.5, cd)]),    # the centre screw post,
        cyl_y(x_chan, z_climb, py_lo + 6.0, 38.0, cd),
        Manifold.batch_hull([cyl_y(x_chan, z_climb, 37.5, 38.0, cd),                    # up into the side notch,
                             cyl_x(y_cross[1], z_open, xw0, xw0 + 0.5, cd)]),
        cyl_x(y_cross[1], z_open, x_drop, xw0 + 0.5, cd),                               # across the cavity,
        cyl_z(x_drop, y_drops[1], z_pb - 12.0, z_open, cd),                             # down into the pocket
    ])
    g["usb_pass"] = g["usb_pass_1"] + g["usb_pass_2"]
    g["wing_screws"] = union([cyl_x(Y, tab_z, cav[1] - 3.0, cav[1], 5.5) + cyl_x(Y, tab_z, cav[1], cav[1] + scr_wing, 3.0)
                              for Y in tab_y])                                          # 3× M3 socket cap

    # ================================================================ bezel
    er, ech = P["EDGE_R"], P["EDGE_CH"]
    bez = slab(-bx, bx, by0, by1, z_pf, z_lip1, (er,) * 4, ch_hi=ech)                     # corners round, front edge broken
    bez = bez - box(cav[0], cav[1], cav[2], cav[3], z_pf - 1, z_lip0)                     # one cavity behind the skin
    bez = bez - box(win[0], win[1], win[2], win[3], z_lip0 - 1, z_lip1 + 1)               # window
    slots, rslots = [], []                                                                # cabin-air intake
    lx0, lx1 = cav[0] + 1.2, mx0 - c - 1.2
    rx0, rx1 = mx1 + c + 1.5, bez_screws[5][0] - sbd / 2 - 1.0
    y = cav[2] + 3.0
    while y + P["SLOT_W"] <= cav[3] - 3.0:
        if abs(y + P["SLOT_W"] / 2 - bez_screws[4][1]) > sbd / 2 + 1.5:                    # clear of the left boss
            slots.append(box(lx0, lx1, y, y + P["SLOT_W"], z_lip0 - 1, z_lip1 + 1))
        if y + P["SLOT_W"] <= P["USB_Y"] - upw / 2 - 3.0:                                 # below the plugs
            rslots.append(box(rx0, rx1, y, y + P["SLOT_W"], z_lip0 - 1, z_lip1 + 1))
        y += 5.0
    slots += rslots
    bez = bez - union(slots)
    intake_mm2 = sum((bb[3] - bb[0]) * (bb[4] - bb[1]) for bb in (sl.bounding_box() for sl in slots))
    face = cyl_z(bz_x, bz_y, z_lip0 - 1, z_lip1 + 1, P["BUZ_D"])                         # the piezo's face, projected
    buz_slots = sum(1 for sl in rslots if (sl ^ face).volume() > 1.0)
    buz_open = (union(rslots) ^ face).volume() / (z_lip1 - z_lip0 + 2)
    for X, Y in holes_d:                  # the display hangs on these: M3 x 6 from behind, through its ears
        bez = bez + (cyl_z(X, Y, z_bf, z_lip0 + 0.01, P["BOSS_D"]) - cyl_z(X, Y, z_bf - 1, z_bf + 6.0, P["PILOT_D"]))
    for X, Y in bez_screws:               # the plate screws on from behind, into inserts set in the bosses' ends
        bez = bez + (cyl_z(X, Y, z_pf, z_lip0 + 0.01, sbd) - cyl_z(X, Y, z_pf - 1, z_pf + m3_deep, m3_d))
    for Y in tab_y:                       # the USB wing: M3 from inside the cavity, heads on the wall's inner face
        bez = bez - cyl_x(Y, tab_z, cav[1] - 1.0, bx + 1.0, P["CLEAR_D"])
    # the piezo's 3 fingers: a 2 mm ledge on the skin under its face's edge, then 4 mm of grip round its side
    rw, rg = P["BUZ_RING"]
    bd = P["BUZ_D"] + 0.4
    grip = (cyl_z(bz_x, bz_y, bz_z1 - rg, z_lip0 + 0.01, bd + 2 * rw) - cyl_z(bz_x, bz_y, bz_z1 - rg - 1, z_lip0 + 1, bd))
    ledge = (cyl_z(bz_x, bz_y, bz_z1, z_lip0 + 0.01, bd + 2 * rw)
             - cyl_z(bz_x, bz_y, bz_z1 - 1, z_lip0 + 1, P["BUZ_D"] - 3.0))
    sectors = []
    for a0 in (0.0, 120.0, 240.0):
        pts = [(0.0, 0.0)] + [(30 * math.cos(math.radians(a0 + d)), 30 * math.sin(math.radians(a0 + d)))
                              for d in (-20, -10, 0, 10, 20)]
        sectors.append(CrossSection([pts]).extrude(30.0).translate((bz_x, bz_y, z_lip0 - 20.0)))
    fingers = (grip + ledge) ^ union(sectors)
    fingers = fingers ^ box(mx1 + c + 0.3, bx, cav[2], cav[3], z_pf, z_lip0 + 0.01)
    bez = bez + fingers
    # both USB passthrough cables cross the right side wall under the skin, in a notch open to the wall's back edge:
    # they are laid in from behind (no plug to thread, no bridge to print) and the plate closes it; the wing hides it
    bez = bez - box(cav[1] - 1.0, bx + 1.0, so_y0, so_y1, z_pf - 1.0, so_z1)
    g["bezel"] = bez

    # ================================================================ housing: plate + box
    plate = slab(-bx, bx, by0, by1, z_pb, z_pf, (er,) * 4, ch_lo=min(ech, 0.8))           # same outline as the bezel
    walls = box(ox0, ox1, oy0, oy1, z_lid_in, z_pb + 0.01)
    ear_solids = []
    for X, Y in ears:
        ear_solids.append(cyl_z(X, Y, z_lid_in, z_pb, 8.0))
        ear_solids.append(box(X, ox0 + 1 if X < ox0 else ox1 - 1, Y - 4.0, Y + 4.0, z_lid_in, z_pb))
    housing = union([plate, walls] + ear_solids)
    housing = housing - box(ix0, ix1, iy0, iy1, z_lid_in - 1, z_pb)                       # inside of the box
    posts = []
    for X, Y in holes:                    # PCB posts, each tied to its two nearest walls
        z0, z1 = z_pcb_bot, z_pb + 0.6
        posts.append(cyl_z(X, Y, z0, z1, sbd))
        posts.append(box(X, ix0 if X < xpc else ix1, Y - 1.0, Y + 1.0, z0, z1))
        posts.append(box(X - 1.0, X + 1.0, Y, iy0 if Y < ypc else iy1, z0, z1))
    for X, Y in pi_posts:                 # Pi posts (M2.5), flat-topped: the Pi slides on them into the jack openings
        posts.append(cyl_z(X, Y, z_pi_bot, z_pb + 0.6, 6.0))
    housing = housing + union(posts)
    for X, Y in holes:
        housing = housing - cyl_z(X, Y, z_pcb_bot - 1, z_pcb_bot + m3_deep, m3_d)
    for X, Y in pi_posts:
        housing = housing - cyl_z(X, Y, z_pi_bot - 1, z_pi_bot + 6.0, P["PI_PILOT_D"])
    # air intake windows behind the display: bezel slots -> behind the display -> these -> past the Pi -> lid fan
    ppx = sorted({round(p[0], 3) for p in pi_posts})
    ppy = sorted({round(p[1], 3) for p in pi_posts})
    intake = [(ix0 + 3.0, ppx[0] - 5.0, post_lo + 5.0, post_hi - 5.0),
              (ppx[1] + 5.0, ix1 - 3.0, ppy[0] + 4.0, ppy[1] - 4.0),
              (ppx[0], ppx[1], pi_y1 + 3.0, post_hi - 5.0)]
    for x0, x1, y0, y1 in intake:
        housing = housing - box(x0, x1, y0, y1, z_pb - 0.5, z_pf + 0.5)
    # display cables through the plate (outside the box, inside the console opening) and into the box
    housing = housing - rbox_z(cs_x0, cs_x1, cs_y0, cs_y1, z_pb - 1, z_pf + 1, P["CSLOT_R"])
    housing = housing - box(ix1 - 1, ox1 + 1, ss_y0, ss_y1, ss_z0, ss_z1)
    for X, Y in bez_screws:
        housing = housing - cyl_z(X, Y, z_pb - 1, z_pf + 1, P["CLEAR_D"])
    for X, Y in ears:                     # 2 mm deeper than an insert needs: a P-clip screw is longer
        housing = housing - cyl_z(X, Y, z_lid_in - 1, z_lid_in + m3_deep + 2.0, m3_d)
    # the Pi's USB 2, USB 3 and Ethernet jacks, each through its own opening in the port-side wall (2 mm and more of
    # wall stays between them: nothing to bridge wider than a jack, and no hole a finger or a coin fits)
    for ya, yb, za, zb in jack_open.values():
        housing = housing - box(ix1 - 1, ox1 + 1, ya, yb, za, zb)
    # micro-SD slot in the wall the card faces
    housing = housing - box(ox0 - 1, ix0 + 1, sd_y0, sd_y1, sd_z0, sd_z1)
    # antenna lead: a notch in the rim of the wall away from the ports, in line with the plug's cable arm. The
    # lead is laid in with the lid off (its far end is an SMA jack: nothing to thread); the lid's tongue closes it
    housing = housing - box(ant_wall_out - 1, ant_wall_in + 1, ant_y - nw / 2, ant_y + nw / 2, z_lid_in - 1, notch_z)
    # AMPS 30 x 38 pattern in the bottom wall, M4 nuts captured in bosses inside (RAM base or a car bracket)
    amps_x0 = (ix0 + ix1) / 2
    amps_z0 = (z_pb + z_lid_in) / 2
    amps = [(amps_x0 + ddx, amps_z0 + ddz) for ddx in (-P["AMPS"][0] / 2, P["AMPS"][0] / 2)
            for ddz in (-P["AMPS"][1] / 2, P["AMPS"][1] / 2)]
    housing = housing + union([cyl_y(X, Z, iy0 - 0.5, iy0 + 5.0, 11.0) for X, Z in amps])
    for X, Z in amps:
        housing = housing - cyl_y(X, Z, oy0 - 1, iy0 + 6.0, P["AMPS_D"])
        housing = housing - hex_y(X, Z, iy0 + 5.0 - P["M4_NUT_T"], iy0 + 6.0, P["M4_NUT_AF"] + 0.3)
    # bumps on the back of the plate: a 2 mm gap to the trim lets the fan's air out round the edge (Option A)
    bumps = [(X, Y) for X in (-(bx - 6), bx - 6) for Y in (by0 + 6, 0.0, by1 - 6)]
    housing = housing + union([cyl_z(X, Y, z_pb - 2.0, z_pb + 0.01, 6.0) for X, Y in bumps])
    g["housing"] = housing

    # ================================================================ lid with the fan
    lid = box(ox0, ox1, oy0, oy1, z_lid_out, z_lid_in)
    for X, Y in ears:
        lid = lid + cyl_z(X, Y, z_lid_out, z_lid_in, 8.0)
        lid = lid + box(X, ox0 + 1 if X < ox0 else ox1 - 1, Y - 4.0, Y + 4.0, z_lid_out, z_lid_in)
    rim = box(ix0 + 0.3, ix1 - 0.3, iy0 + 0.3, iy1 - 0.3, z_lid_in, z_lid_in + 2.0)
    rim = rim - box(ix0 + 1.9, ix1 - 1.9, iy0 + 1.9, iy1 - 1.9, z_lid_in - 1, z_lid_in + 3.0)
    lid = lid + rim
    lid = lid + box(ant_wall_out, ant_wall_in - side * 0.4, ant_y - nw / 2 + 0.2, ant_y + nw / 2 - 0.2,
                    z_lid_in - 0.01, tongue_z)                 # tongue: fills the antenna notch down to the lead
    (rx0, ry0), (rx1, ry1) = tpl(ant_xt - pl_d / 2 - 1.5, ant_nut - pl_len - 1.5), tpl(ant_xt + pl_d / 2 + 1.5, ant_nut + 1.5)
    lid = lid - box(rx0, rx1, ry0, ry1, z_lid_in - P["ANT_LID_RELIEF"], z_lid_in + 0.5)   # room above the plug's nut
    for X, Y in ears:
        lid = lid - cyl_z(X, Y, z_lid_out - 1, z_lid_in + 1, P["CLEAR_D"])
    gb, gp = P["GRILLE_BAR"], P["GRILLE_BAR"] + P["SLOT_W"]            # bar width, pitch: a bar across the hub, gaps SLOT_W
    grille = cyl_z(fan_x, fan_y, z_lid_out - 1, z_lid_in + 1, P["FAN"] - 2.0)
    n_bar = int((P["FAN"] / 2) // gp)
    bars = union([box(fan_x - P["FAN"], fan_x + P["FAN"], fan_y + k * gp - gb / 2, fan_y + k * gp + gb / 2,
                      z_lid_out - 2, z_lid_in + 2) for k in range(-n_bar, n_bar + 1)])
    lid = lid - (grille - bars)
    grille_open = (grille - bars).volume() / (P["LID_T"] + 2)          # mm² of the Ø28 opening left open
    grille_annulus = ((grille - bars) - cyl_z(fan_x, fan_y, z_lid_out - 2, z_lid_in + 2, P["FAN_HUB"])).volume() \
        / (P["LID_T"] + 2)                                             # ... of it in front of the blades
    for X, Y in fan_scr:
        lid = lid - cyl_z(X, Y, z_lid_out - 1, z_lid_in + 1, P["CLEAR_D"])
    cw, ch = P["CABLE_SLOT"]
    cx_, cy_ = xpc + s * 20.0, iy0 + 10.0
    slot2d = CrossSection.batch_hull([CrossSection.circle(ch / 2, P["SEG"]).translate((cx_ - cw / 2 + ch / 2, cy_)),
                                      CrossSection.circle(ch / 2, P["SEG"]).translate((cx_ + cw / 2 - ch / 2, cy_))])
    lid = lid - slot2d.extrude(P["LID_T"] + 2).translate((0, 0, z_lid_out - 1))
    g["lid"] = lid

    # ================================================================ twin USB passthrough wing (bezel's right side)
    # Prints front face down: the open back is on top, every wall upright, the two double-D flats bridge clean.
    # Top and bottom tabs sit on 45° gussets; the centre screw post stands straight off the front wall, leaving the
    # rear open for the lower cable to climb behind it. Its outer end corners are rounded (radius = wall) and its
    # front face chamfered: it stands proud of the trim on the passenger's side.
    wing_out = slab(xw0, xw1, wy0, wy1, wz0, wz1, (0.0, ww, 0.0, ww), ch_hi=ech)
    wing = wing_out - (box(xw0 - 1.0, xw1 - ww, wy0 + ww, wy1 - ww, wz0 - 1.0, z_lip1)        # open toward the bezel,
                       + box(xw0 + ww, xw1 - ww, wy0 + ww, wy1 - ww, z_lip1 - 1.0, wz1 - ww))  # closed in front of it
    for py_ in pys:
        wing = wing - double_d_x(py_, pz, xw1 - ww - 1.0, xw1 + 1.0, P["PASS_HOLE_D"], P["PASS_FLAT_W"])
    for sg, py_, Y in ((-1, py_lo, tab_y[0]), (1, py_hi, tab_y[2])):
        yw = py_ + sg * (in_h + 0.05)                # into the top / bottom wall
        ye = py_ + sg * (in_h - tab_in)              # clear of the socket body
        za, zb = tab_z - tab_h, tab_z + tab_h
        tab = box(xw0, xw0 + tab_l, min(yw, ye), max(yw, ye), za, zb)
        foot = box(xw0, xw0 + tab_l, min(yw, yw - sg * 0.05), max(yw, yw - sg * 0.05), zb, zb + tab_in)
        wing = wing + Manifold.batch_hull([tab, foot])
    # centre screw post straight off the front wall (zero overhang; cable 2 passes behind it at z_climb)
    wing = wing + box(xw0, xw0 + tab_l, tab_y[1] - tab_h, tab_y[1] + tab_h, tab_z - tab_h, wz1 - ww + 0.05)
    for Y in tab_y:                                  # insert (or pilot) from the face against the bezel, then relief
        wing = wing - cyl_x(Y, tab_z, xw0 - 1.0, xw0 + min(m3_deep, tab_l + 1.0), m3_d)
        wing = wing - cyl_x(Y, tab_z, xw0, xw0 + tab_l + 1.0, 3.2 if ins else P["PILOT_D"])
    g["usb_wing"] = wing

    # ================================================================ go / no-go gauge for the display (print first)
    # A 45-minute frame that is the bezel's cavity round the display's board: lay the display face down on a cloth
    # and set the gauge on its back. It seats only if the board's outline, its four ear holes, the two sockets on
    # its right edge and the LCD flex are where this model has them, and if the printer's shrink compensation is
    # right (its outside is a caliper reference). Built here behind the board, as it sits: floor strips on the backs
    # of the ears, a wall round the board, a peg in each ear hole. It prints floor down.
    gt, gf, gwall = 2.0, 2.6, 4.0
    q0, q1, r0, r1 = mx0 - c, mx1 + c, my0 - c, my1 + c
    gauge = slab(q0 - gwall, q1 + gwall, r0 - gwall, r1 + gwall, z_bb - gt, z_bb + gf, (2.0,) * 4)
    gauge = gauge - box(q0, q1, r0, r1, z_bb, z_bb + gf + 1)                           # the board drops in
    gauge = gauge - box(q0, q1, -(mh + 0.6), mh + 0.6, z_bb - gt - 1, z_bb + 1)        # its back parts pass through
    for Yc, w_, over in ((P["HDMI_Y"], hw, ho), (P["USB_Y"], uw, uo)):                 # sockets overhang the edge
        gauge = gauge - box(q1 - 0.01, mx1 + over + 1.0, Yc - w_ / 2 - 1.0, Yc + w_ / 2 + 1.0,
                            z_bb - gt - 1, z_bb + gf + 1)
    gauge = gauge - box(fx0 - 2.0, fx1 + 2.0, -(mh + 3.0), -(mh + 0.5), z_bb - gt - 1, z_bb + 1)   # the LCD flex
    for X, Y in holes_d:
        gauge = gauge + cyl_z(X, Y, z_bb - 0.01, z_bb + 2.2, P["HOLE_D"] - 0.3)
    g["ts7_gauge"] = gauge
    gauge_out = (q1 - q0 + 2 * gwall, r1 - r0 + 2 * gwall, gt + gf)

    # ---- every opening into the rear box: (what, smaller side, larger side, what fills it)
    openings = [("USB 2 jack clearance", jc, jacks["usb2"][0][3] - jacks["usb2"][0][2] + 2 * jc, ""),
                ("USB 3 jack clearance", jc, jacks["usb3"][0][3] - jacks["usb3"][0][2] + 2 * jc, ""),
                ("Ethernet jack clearance", jc, jacks["ethernet"][0][3] - jacks["ethernet"][0][2] + 2 * jc, ""),
                ("display-lead slot", min(P["SIDE_SLOT"]), max(P["SIDE_SLOT"]), ""),
                ("micro-SD slot", min(P["SD_SLOT"]), max(P["SD_SLOT"]), ""),
                ("fan grille gap", P["SLOT_W"], P["FAN"] - 2.0, ""),
                ("plate windows", min(x1 - x0 for x0, x1, _, _ in intake), max(y1 - y0 for _, _, y0, y1 in intake),
                 "behind the display"),
                ("lid cable exit", min(cw, ch), max(cw, ch), "split grommet + harness"),
                ("antenna-lead notch", nw, notch_z - z_lid_in, "the lid's tongue and the lead"),
                ("AMPS holes", P["AMPS_D"], P["AMPS_D"], "M4 screws, or tape when unused")]
    jack_leak = sum((yb - ya) * (zb - za) - (jacks[k][0][3] - jacks[k][0][2]) * jacks[k][1]
                    for k, (ya, yb, za, zb) in jack_open.items())
    air = dict(
        intake_slots=intake_mm2,
        behind_display=2 * (P["BACK_H"] + P["BACK_CLR"]) * P["MAIN_H"],        # both side edges, if the back were bare
        plate_windows=sum((x1 - x0) * (y1 - y0) for x0, x1, y0, y1 in intake),
        round_pcb=3 * P["PCB_EDGE"] * P["PCB_W"] + (pcb_y0 - iy0) * (ix1 - ix0),
        fan_inlet_worst=math.pi * (P["FAN"] - 2.0) * (z_pcb_top - P["FAN_ZONE_H"] - z_fan_bot),   # over 6 mm parts
        grille=grille_open, grille_annulus=grille_annulus,
        fan_annulus=math.pi / 4 * ((P["FAN"] - 2.0) ** 2 - P["FAN_HUB"] ** 2),
        exhaust=math.pi * (P["FAN"] - 2.0) * P["BEHIND_LID"],
        leak=jack_leak + P["SIDE_SLOT"][0] * P["SIDE_SLOT"][1] + sd_w * sd_h)   # box <-> pocket, past the fan

    geo = dict(s=s, bx=bx, by0=by0, by1=by1, cav=cav, module=(mx0, mx1, my0, my1), main_h=mh,
               glass=(gx0, gx1, gy0, gy1), active=act, window=win, holes_d=holes_d,
               box_outer=(ox0, ox1, oy0, oy1), box_inner=(ix0, ix1, iy0, iy1),
               pcb=(pcb_x0, pcb_x1, pcb_y0, pcb_y1), pcb_center=(xpc, ypc), pi=(pi_x0, pi_x1, pi_y0, pi_y1),
               z=dict(lip_front=z_lip1, glass=0.0, display_board_back=z_bb, plate_front=z_pf, plate_back=z_pb,
                      pi_bottom=z_pi_bot, pi_top=z_pi_top, pi_tall=z_pi_tall, pcb_bottom=z_pcb_bot,
                      pcb_top=z_pcb_top, parts_top=z_comp, lid_inner=z_lid_in, lid_outer=z_lid_out),
               bez_screws=bez_screws, ears=ears, amps=amps, fan=(fan_x, fan_y),
               ant=dict(xy=(ant_x, ant_y), z=ant_z, tpl=(ant_xt, ant_yt), tip=ant_tip, nut=ant_nut, free=ant_free,
                        zone=ant_zone, notch=(nw, notch_z - z_lid_in), tongue=tongue_z - z_lid_in,
                        wall=(ant_wall_in, ant_wall_out)),
               port_window=win_y, usb_ports=usb_y, side_slot=(ss_y0, ss_y1), cable_slot=(cs_x0, cs_x1, cs_y0, cs_y1),
               pcb_holes=holes, pi_posts=pi_posts, slots=len(slots), intake_mm2=intake_mm2,
               plug_end_x=max(hface + hl + 1.5, uface + ul),
               jacks=jacks, jack_open=jack_open, sd_slot=(sd_y0, sd_y1, sd_z0, sd_z1), sd_reach=sd_card[0] - ix0,
               fan_screws=fan_scr, fan_screw_l=fs_l, fan_screw_low=z_fs_low, fan_z=z_fan_bot, air=air, openings=openings,
               inserts=dict(on=ins, d=ins_d, l=ins_l, wall=ins_w,
                            z=dict(bezel=[(X, Y, z_pf) for X, Y in bez_screws], housing=[(X, Y, z_lid_in) for X, Y in ears]
                                   + [(X, Y, z_pcb_bot) for X, Y in holes]),
                            x=dict(usb_wing=[(xw0, Y, tab_z) for Y in tab_y])),
               screw_len=dict(plate=scr_plate, lid=scr_lid, wing=scr_wing),
               pi_plugs=dict(gap=plug_gap, port=int(P["PI_HDMI_PORT"] > 0.5)),
               gauge=dict(outer=gauge_out, floor=gt, wall=gf), edge=dict(r=er, ch=ech),
               front=dict(          # front-view outlines for the 1:1 fit template (X right, Y up, mm)
                   bezel=[-bx, bx, by0, by1], board=[mx0, mx1, my0, my1], main_h=2 * mh, ear_w=ew,
                   ear_holes=[list(p) for p in holes_d], glass=[gx0, gx1, gy0, gy1], window=list(win),
                   active=list(act), lcd_flex=[fx0, fx1, -mh - 1.7, -mh + 4.0],
                   hdmi_socket=[hface - hd, hface, P["HDMI_Y"] - hw / 2, P["HDMI_Y"] + hw / 2],
                   usb_socket=[uface - ud, uface, P["USB_Y"] - uw / 2, P["USB_Y"] + uw / 2],
                   hdmi_plug=[hface, hface + hl, P["HDMI_Y"] - hpw / 2, P["HDMI_Y"] + hpw / 2],
                   usb_plug=[uface, uface + ul, P["USB_Y"] - upw / 2, P["USB_Y"] + upw / 2],
                   cable_slot=[cs_x0, cs_x1, cs_y0, cs_y1], box=[ox0, ox1, oy0, oy1],
                   bezel_screws=[list(p) for p in bez_screws], opening_bottom_y=oy0 - 1.0,
                   buzzer=[bz_x, bz_y, P["BUZ_D"]],
                   usb_wing=[xw0, xw1, wy0, wy1], usb_holes=[[xw1, py_, P["PASS_HOLE_D"]] for py_ in pys]),
               buzzer=dict(center=(bz_x, bz_y), d=P["BUZ_D"], h=P["BUZ_H"], face_z=bz_z1, back_z=bz_z0,
                           ring=P["BUZ_RING"], slots=buz_slots, open_mm2=buz_open, skin_z=z_lip0),
               usb=dict(axis_ys=pys, axis_z=pz, hole_d=P["PASS_HOLE_D"], thread_d=P["PASS_THREAD_D"],
                        flat_d=P["PASS_FLAT_D"], flat_w=P["PASS_FLAT_W"],
                        collar=(col_d, col_t), front=P["PASS_FRONT"], rear_l=P["PASS_REAR_L"],
                        nut=(nut_ac, nut_t), nut_af=nut_af, cable_d=cd, plug=(plug_w, plug_t),
                        wing=(xw0, xw1, wy0, wy1, wz0, wz1), wall=ww, inner=(in_h, in_t), x_rear=x_rear,
                        z_open=z_open, z_trim=z_trim, side_open=((so_y0 + so_y1) / 2, z_open, so_y1 - so_y0, so_z1 - z_pf),
                        tabs=[(Y, tab_z) for Y in tab_y], tab_l=tab_l, tab_in=tab_in,
                        drops=[(x_drop, yd) for yd in y_drops], bezel_wall=bx - cav[1], front_z=z_lip1))
    return g, geo


# ------------------------------------------------------------------------------------------------- export
def stl_triangles(man):
    """The triangles to write, and each corner's id once vertices are joined by position (0.1 µm, on the float32
    values an STL stores): that is all a slicer, or run_checks.py, has to go on.
    Where faces in one plane were joined, manifold3d can leave a zero-area fold: two triangles on the same three points
    of one line, facing opposite ways. They enclose nothing, but they make an edge look shared four times, so they are
    left out. Nothing else is touched: a mesh without folds is written exactly as manifold3d made it."""
    mesh = man.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    tri = v[np.asarray(mesh.tri_verts, dtype=np.int64)]
    p = tri.astype(np.float32).astype(np.float64)
    _, inv = np.unique(np.round(p.reshape(-1, 3) / 1e-4).astype(np.int64), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])       # not collapsed to a point or a line
    edge = np.stack([p[:, 1] - p[:, 0], p[:, 2] - p[:, 1], p[:, 0] - p[:, 2]], axis=1)
    longest = np.linalg.norm(edge, axis=2).max(axis=1)
    height = np.linalg.norm(np.cross(edge[:, 0], edge[:, 1]), axis=1) / np.where(longest == 0, 1, longest)
    facing = {}
    for i in np.flatnonzero(keep & (height < 1e-4)):                               # its three corners on one line
        a = int(np.argmin(f[i]))
        way = bool(f[i][(a + 1) % 3] < f[i][(a + 2) % 3])
        facing.setdefault(tuple(sorted(f[i].tolist())), {True: [], False: []})[way].append(int(i))
    for both in facing.values():
        for i, j in zip(both[True], both[False]):                                  # one facing each way: a fold
            keep[i] = keep[j] = False
    return tri[keep], f[keep]


def write_stl(man, path):
    tri, _ = stl_triangles(man)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(ln == 0, 1, ln)
    rec = np.zeros(len(tri), dtype=[("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(b"Yaris iA v2 enclosure (make_enclosure.py), mm".ljust(80, b" "))
        fh.write(np.uint32(len(tri)).tobytes())
        fh.write(rec.tobytes())
    return len(tri)


def closed_by_position(man):
    """True if the STL's triangles close up: every edge used exactly once in each direction. manifold3d's own
    status says nothing about that (see stl_triangles)."""
    _, f = stl_triangles(man)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    _, cnt = np.unique(np.sort(e, axis=1), axis=0, return_counts=True)
    _, dcnt = np.unique(e, axis=0, return_counts=True)
    return bool(len(f) and np.all(cnt == 2) and np.all(dcnt == 1))


def to_print(name, m, geo):
    z = geo["z"]
    if name == "bezel":               # face down
        return m.rotate((180, 0, 0)).translate((0, 0, z["lip_front"]))
    if name == "housing":             # front of the plate down, box upward
        return m.rotate((180, 0, 0)).translate((0, 0, z["plate_front"]))
    if name == "lid":                 # outside face down
        return m.translate((0, 0, -z["lid_outer"]))
    if name == "usb_wing":            # front face down, the open back on top
        return m.rotate((180, 0, 0)).translate((0, 0, geo["usb"]["wing"][5]))
    if name == "ts7_gauge":           # floor down, walls and pegs up
        return m.translate((0, 0, geo["gauge"]["floor"] - geo["z"]["display_board_back"]))
    return m


def to_viewer(m, geo):
    """Viewer frame: PCB centre at the origin, component side up (+Z). A rotation, so nothing is mirrored."""
    xpc, ypc = geo["pcb_center"]
    zmid = (geo["z"]["pcb_bottom"] + geo["z"]["pcb_top"]) / 2
    return m.translate((-xpc, -ypc, -zmid)).rotate((0, 180, 0))


# ------------------------------------------------------------------------------------------------- print physics
PRINTED = ("bezel", "housing", "lid", "usb_wing", "ts7_gauge")     # the print_*.stl files
OVERHANG_LIMIT = 50.0       # degrees from vertical that ASA takes without support
BRIDGE_MAX = 20.0           # mm: the longest unsupported span the parts may ask of the printer


def unsupported_spans(m, min_area=2.0):
    """Every patch of the part (in print orientation, bed at z = 0) that faces down more steeply than
    OVERHANG_LIMIT: (span, area, centre). The span is twice the farthest any point of the patch lies from an edge
    with plastic under it: the full length of a bridge held at both ends, twice the reach of a cantilever, and
    infinite for a patch that hangs in the air."""
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    f = np.asarray(mesh.tri_verts, dtype=np.int64)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    nz = np.where(ln > 1e-12, n[:, 2] / np.where(ln > 1e-12, ln, 1.0), 0.0)
    down = (nz < -math.sin(math.radians(OVERHANG_LIMIT))) & (tri[:, :, 2].mean(axis=1) > 0.05) & (ln > 1e-12)
    edges = {}
    for fi, (a, b, c) in enumerate(f):
        for e in ((a, b), (b, c), (c, a)):
            edges.setdefault((min(e), max(e)), []).append(fi)
    parent = {int(i): int(i) for i in np.nonzero(down)[0]}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for fs in edges.values():
        if len(fs) == 2 and down[fs[0]] and down[fs[1]]:
            parent[find(fs[0])] = find(fs[1])
    patches = {}
    for i in parent:
        patches.setdefault(find(i), []).append(i)
    out = []
    for faces in patches.values():
        area = float(0.5 * ln[faces].sum())
        if area < min_area:
            continue
        inside = set(faces)
        held = []                                           # boundary edges with plastic below them
        for fi in faces:
            a, b, c = f[fi]
            for e in ((a, b), (b, c), (c, a)):
                other = [o for o in edges[(min(e), max(e))] if o not in inside]
                if not other:
                    continue
                third = [int(i) for i in f[other[0]] if i not in e][0]
                if v[third, 2] < min(v[e[0], 2], v[e[1], 2]) - 1e-6:
                    held.append((v[e[0], :2], v[e[1], :2]))
        pts = []                                            # sample the patch every ~0.5 mm
        for fi in faces:
            a, b, c = v[f[fi]][:, :2]
            k = int(min(60, max(1, math.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - a),
                                                 np.linalg.norm(c - b)) / 0.5))))
            i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
            keep = i + j <= k
            pts.append(a + (i[keep] / k)[:, None] * (b - a) + (j[keep] / k)[:, None] * (c - a))
        pts = np.concatenate(pts)
        if held:
            p0 = np.array([h[0] for h in held])
            d = np.array([h[1] for h in held]) - p0
            dd = np.maximum((d * d).sum(axis=1), 1e-12)
            far = 0.0
            for chunk in np.array_split(pts, max(1, len(pts) * len(held) // 2_000_000 + 1)):
                t = np.clip(((chunk[:, None, :] - p0[None]) * d[None]).sum(axis=2) / dd[None], 0.0, 1.0)
                far = max(far, float(np.linalg.norm(chunk[:, None, :] - (p0[None] + t[..., None] * d[None]),
                                                    axis=2).min(axis=1).max()))
            span = 2.0 * far + 0.5                         # + the sampling pitch: never read short
        else:
            span = float("inf")
        out.append((span, area, tuple(float(x) for x in np.round(v[np.unique(f[faces])].mean(axis=0), 1))))
    return sorted(out, reverse=True)


# ------------------------------------------------------------------------------------------------- checks
def run_checks(g, geo):
    res = []

    def check(name, ok, detail):
        res.append(dict(check=name, ok=bool(ok), detail=detail))

    bed, brim = P["BED"], P["BRIM"]
    for name in PRINTED:
        m = g[name]
        st = str(m.status())
        pm = to_print(name, m, geo)
        shut = closed_by_position(pm) and closed_by_position(to_viewer(m, geo))
        check(f"{name}: valid solid", st.endswith("NoError") and m.volume() > 0 and shut,
              f"{st.split('.')[-1]}, {m.volume() / 1000:.1f} cm³, genus {m.genus()}"
              + ("" if shut else "; its STL is NOT closed (an edge is not shared by exactly two triangles)"))
        b = bbox(pm)
        size = (b[3] - b[0], b[4] - b[1], b[5] - b[2])
        need = (size[0] + 2 * brim, size[1] + 2 * brim)
        flat = (need[0] <= bed[0] and need[1] <= bed[1]) or (need[1] <= bed[0] and need[0] <= bed[1])
        check(f"{name}: fits the Kobra S1's {bed[0]:.0f} × {bed[1]:.0f} bed with its brim",
              flat and size[2] <= bed[2] and abs(b[2]) < 1e-6,
              f"print size {size[0]:.1f} × {size[1]:.1f} × {size[2]:.1f} mm, flat face on the bed, "
              f"{brim:g} mm brim all round")
        spans = unsupported_spans(pm)
        worst = spans[0] if spans else (0.0, 0.0, (0, 0, 0))
        check(f"{name}: prints without supports", worst[0] <= BRIDGE_MAX,
              f"{len(spans)} bridges / overhangs past {OVERHANG_LIMIT:.0f}°, the longest {worst[0]:.1f} mm "
              f"(limit {BRIDGE_MAX:g} mm)" if spans else f"nothing overhangs past {OVERHANG_LIMIT:.0f}°")

    pairs = [("bezel", "display"), ("bezel", "cables"), ("display", "cables"), ("housing", "display"),
             ("housing", "cables"), ("housing", "pi"), ("housing", "pcb"), ("housing", "pcb_parts"),
             ("housing", "fan"), ("housing", "lid"), ("housing", "screws"), ("lid", "pcb_parts"), ("lid", "pcb"),
             ("fan", "pcb_parts"), ("pi", "pcb_parts"), ("pi", "pcb"),
             ("ant_lead", "pcb_parts"), ("ant_lead", "housing"), ("ant_lead", "lid"), ("ant_lead", "fan"),
             ("bezel", "housing"),
             ("buzzer", "bezel"), ("buzzer", "housing"), ("buzzer", "display"), ("buzzer", "cables"),
             ("usb_pass", "usb_wing"), ("usb_pass", "bezel"), ("usb_pass", "housing"), ("usb_pass", "display"),
             ("usb_pass", "cables"), ("usb_pass", "buzzer"), ("usb_pass", "screws"),
             ("usb_pass_1", "usb_pass_2"),
             ("usb_wing", "bezel"), ("usb_wing", "housing"), ("usb_wing", "display"),
             ("wing_screws", "bezel"), ("wing_screws", "cables"), ("wing_screws", "usb_pass"),
             ("wing_screws", "display"), ("wing_screws", "buzzer"),
             ("fan_screws", "lid"), ("fan_screws", "housing"), ("fan_screws", "pcb_parts"), ("fan_screws", "pcb"),
             ("sd_path", "housing"), ("pi_hdmi", "pi_usbc")]
    for a, b in pairs:
        v = overlap(g[a], g[b])
        check(f"no clash: {a} / {b}", v < 0.05, f"overlap {v:.3f} mm³")

    hd = geo["holes_d"]
    xs, ys = sorted({round(p[0], 3) for p in hd}), sorted({round(p[1], 3) for p in hd})
    mx0, mx1, my0, my1 = geo["module"]
    r = P["BOSS_D"] / 2

    def on_ear(x, y):                     # the boss sits on the ear, clear of the board's main edge
        ex0, ex1 = (mx0, mx0 + P["EAR_W"]) if x < (mx0 + mx1) / 2 else (mx1 - P["EAR_W"], mx1)
        return abs(y) - r >= geo["main_h"] + 0.2 and x - r >= ex0 - 0.01 and x + r <= ex1 + 0.01

    on_ears = all(on_ear(x, y) for x, y in hd)
    check("display hangs on 4 bezel bosses, on its ears only", on_ears,
          f"ear holes {xs[1] - xs[0]:.1f} × {ys[1] - ys[0]:.1f} mm; Ø{P['BOSS_D']:g} bosses clear of the board's "
          f"main edge; M3 × 6 from behind")
    gx0, gx1, gy0, gy1 = geo["glass"]
    w = geo["window"]
    a = geo["active"]
    cover = min(w[0] - gx0, gx1 - w[1], w[2] - gy0, gy1 - w[3])
    clear = min(a[0] - w[0], w[1] - a[1], a[2] - w[2], w[3] - a[3])
    check("lip covers the glass edge, clears the active area", cover >= 1.5 and clear >= 0.5,
          f"lip over the glass {cover:.1f} mm, {P['LIP_GAP']:g} mm in front of it; window ≥ {clear:.1f} mm beyond "
          f"the active area (estimated position)")
    check("plugs fit inside the bezel", geo["plug_end_x"] <= geo["cav"][1] - 0.5,
          f"HDMI adapter + folded cable end {geo['plug_end_x']:.1f} mm, cavity wall {geo['cav'][1]:.1f} mm")
    ph = geo["pcb_holes"]
    hx, hy = sorted({round(p[0], 3) for p in ph}), sorted({round(p[1], 3) for p in ph})
    check("PCB posts on 92 × 92", abs(hx[1] - hx[0] - 92) < 0.01 and abs(hy[1] - hy[0] - 92) < 0.01,
          f"{hx[1] - hx[0]:.2f} × {hy[1] - hy[0]:.2f}")
    pp = geo["pi_posts"]
    px, py = sorted({round(p[0], 3) for p in pp}), sorted({round(p[1], 3) for p in pp})
    check("Pi posts on 58 × 49", abs(px[1] - px[0] - 58) < 0.01 and abs(py[1] - py[0] - 49) < 0.01,
          f"{px[1] - px[0]:.2f} × {py[1] - py[0]:.2f}, M2.5 into {P['PI_PILOT_D']} mm pilots")
    z = geo["z"]
    gap = z["pi_tall"] - z["pcb_bottom"] - P["PCB_PIN_H"]
    check("air gap Pi -> PCB pins", gap >= P["AIR_GAP"] - 1e-6, f"{gap:.1f} mm")
    ops = geo["openings"]
    wide = [f"{n} {a:g} × {b:g}" for n, a, b, fill in ops if not fill and a > P["FINGER_MAX"]]
    slits = "; ".join(f"{n} {a:g} × {b:.1f}" for n, a, b, fill in ops if not fill)
    filled = "; ".join(f"{n} ({fill})" for n, a, b, fill in ops if fill)
    check("no open hole into the box takes a finger", P["SLOT_W"] <= 2.5 and not wide,
          f"{geo['slots']} bezel intake slots {P['SLOT_W']} mm wide ({geo['intake_mm2']:.0f} mm²); into the rear box: "
          f"{slits} mm, all ≤ {P['FINGER_MAX']:g} mm (IEC 61032 probe 19); closed by a part: {filled}"
          if not wide else "too wide: " + ", ".join(wide))

    # console opening (v1 paper fit): the box stands 1 mm above the opening's bottom edge
    top, bot, hgt = CFG.OPENING_TOP_WIDTH, CFG.OPENING_BOTTOM_WIDTH, CFG.OPENING_HEIGHT
    ox0, ox1, oy0, oy1 = geo["box_outer"]
    y_floor = oy0 - 1.0

    def margin(x, y):
        hb = y - y_floor
        half = (bot + (top - bot) * min(max(hb, 0), hgt) / hgt) / 2
        return min(half - abs(x), hgt - hb)

    pts = [(ox0, oy0), (ox1, oy0), (ox0, oy1), (ox1, oy1)]
    pts += [(x + d, y) for x, y in geo["ears"] for d in (-4.0, 4.0)]
    wy0, wy1 = geo["usb_ports"]
    sy0, sy1 = geo["side_slot"]
    plug_x = ox1 + 15.0 if geo["s"] > 0 else ox0 - 15.0
    lead_x = ox1 + 12.0 if geo["s"] > 0 else ox0 - 12.0
    ant_x = ox0 - 15.0 if geo["s"] > 0 else ox1 + 15.0                   # the antenna lead turns within 15 mm
    pts += [(plug_x, wy0), (plug_x, wy1), (lead_x, sy0), (lead_x, sy1), (ant_x, geo["ant"]["xy"][1])]
    u = geo["usb"]
    for dx, dy in u["drops"]:
        pts += [(dx + sx * u["cable_d"] / 2, dy + sy * u["cable_d"] / 2) for sx in (-1, 1) for sy in (-1, 1)]
    worst = min(margin(x, y) for x, y in pts)
    check("box, ears, 90° USB plugs, display leads, antenna lead and both USB passthrough cables fit the console "
          "opening",
          worst >= 0, f"tightest margin {worst:.1f} mm (opening {top:g} top / {bot:g} bottom × {hgt:g})")
    cx0, cx1, cy0, cy1 = geo["cable_slot"]
    cm = min(margin(x, y) for x in (cx0, cx1) for y in (cy0, cy1))
    check("display-cable slot in the plate opens into the pocket", cm >= 1.0,
          f"slot {cx1 - cx0:.0f} × {cy1 - cy0:.0f} mm at x {cx0:.1f}-{cx1:.1f}; ≥ {cm:.1f} mm inside the opening's edge")
    bez_h = geo["by1"] - geo["by0"]
    over = geo["by1"] - (y_floor + hgt)
    check("bezel stays below the HVAC panel", bez_h <= hgt + 0.5 and over <= 0.5,
          f"bezel {2 * geo['bx']:.1f} × {bez_h:.1f} mm; its top {over:+.1f} mm from the opening's top edge (HVAC above)")

    bz = geo["buzzer"]
    gap = bz["skin_z"] - bz["face_z"]
    back = bz["back_z"] - geo["z"]["plate_front"]
    check("piezo inside the dash unit, behind the right intake slots", bz["slots"] >= 3 and gap >= 1.0
          and bz["open_mm2"] >= 60.0 and back >= 0.5,
          f"Ø{bz['d']:g} piezo on 3 fingers from the bezel's skin, its face {gap:.1f} mm behind it (air still flows); "
          f"{bz['slots']} slots ({bz['open_mm2']:.0f} mm²) in front of it; {back:.1f} mm clear of the plate")

    hole, thr, fw, fd = u["hole_d"], u["thread_d"], u["flat_w"], u["flat_d"]
    col_d, _ = u["collar"]
    flat_ok = fw <= 0 or (fw - fd >= 0.3 and fw < hole)
    check("both USB passthroughs use the v1 cut (with measured double-D flats)",
          abs(hole - CFG.USB_HOLE_DIAMETER) < 1e-9 and hole - thr >= 0.3 and flat_ok
          and min(col_d, u["nut_af"]) >= hole + 1.5,
          f"2× Ø{hole:g} × {fw:g} mm double-D (v1 Ø{hole:g} for Ø{thr:g} thread + {fd:g} flats, "
          f"{hole - thr:.2f} / {fw - fd:.2f} mm clearance); collar Ø{col_d:g} and nut {u['nut_af']:.1f} mm A/F cover it")
    ac = u["nut"][0]
    pitch = abs(u["axis_ys"][0] - u["axis_ys"][1])
    spin_front = u["inner"][1] - ac / 2
    spin_side = u["inner"][0] - ac / 2
    spin_mid = pitch - ac
    trim_gap = u["axis_z"] - u["nut_af"] / 2 - u["z_trim"]
    check("both 36 mm nuts spin on the bench and clear the trim when tightened",
          min(spin_front, spin_side) >= 0.4 and spin_mid >= 1.5 and trim_gap >= 0.29,
          f"pitch {pitch:g} mm ({spin_mid:.1f} mm between spinning {ac:g} mm nuts), ≥ {min(spin_front, spin_side):.1f} mm "
          f"to the walls; flats level = {trim_gap:.1f} mm off the trim (or nut outside if rear-mounted)")

    pw, pt = u["plug"]
    cd = u["cable_d"]
    _, _, so_w, so_t = u["side_open"]
    cx0, cx1, cy0, cy1 = geo["cable_slot"]
    W, L, rr = min(cx1 - cx0, cy1 - cy0), max(cx1 - cx0, cy1 - cy0), P["CSLOT_R"]
    L_rem = L - cd                                                    # cable #1 already in the slot when plug #2 passes
    ex, ey = pt / 2 - (W / 2 - rr), pw / 2 - (L_rem / 2 - rr)
    spare = min(W / 2 - pt / 2, L_rem / 2 - pw / 2, rr - math.hypot(ex, ey) if ex > 0 and ey > 0 else rr)
    hole_ok = (pw <= hole - 1.0 and pt <= (fw if fw > 0 else hole) - 1.0
               and math.hypot(pw, pt) <= hole - 1.0)
    check("both USB plugs pass every opening (plug #2 alongside cable #1)",
          hole_ok and so_w - cd >= pw + 1.0 and so_t >= pt + 1.0 and spare >= 0.5,
          f"{pw:g} × {pt:g} mm plugs: Ø{hole:g}×{fw:g} end holes, {so_w:g} × {so_t:g} notch in the bezel's side wall, "
          f"open to the back ({so_w - cd:.1f} mm free beside cable #1), {W:.1f} × {L:.1f} plate slot "
          f"({spare:.1f} mm spare for plug #2 before display leads)")

    xw0, xw1, wy0, wy1, wz0, wz1 = u["wing"]
    tw, th = P["TRIM_RIGHT"]
    reach = xw1 + u["front"][1] - geo["bx"]
    proud = wz1 - u["front_z"]
    check("twin USB wing fits the trim beside the bezel (MEASURE the trim)",
          xw1 - xw0 <= tw and wy1 - wy0 <= th and wy1 <= geo["by1"] and wy0 >= geo["by0"],
          f"wing {xw1 - xw0:.1f} × {wy1 - wy0:.1f} mm on the trim (assumed {tw:g} × {th:g} free); sockets end "
          f"{reach:.1f} mm right of the bezel; wing front {proud:.1f} mm proud of bezel")
    sl = geo["screw_len"]
    bite = sl["wing"] - u["bezel_wall"]
    ins = geo["inserts"]
    check(f"wing screws: 3× M3 × {sl['wing']:g} from inside the bezel", 4.5 <= bite <= u["tab_l"] - 0.5,
          f"through the {u['bezel_wall']:g} mm wall, {bite:g} mm into "
          + (f"the M3 × {ins['l']:g} inserts in " if ins["on"] else "") + f"{u['tab_l']:g} mm tabs/post (top, centre, "
          f"bottom); heads under the skin, clear of the HDMI adapter and piezo")

    # ---- the Pi as its maker draws it: jacks through the wall, plugs side by side, the card within reach
    jk, jo_ = geo["jacks"], geo["jack_open"]
    face = max(r[1] for r, _ in jk.values()) - ox1                    # jack faces against the wall's outside
    walls = sorted((jo_[k][0], jo_[k][1]) for k in jo_)
    between = min(b[0] - a[1] for a, b in zip(walls, walls[1:]))
    widest = max(o[1] - o[0] for o in jo_.values())
    slide = geo["pi"][0] - geo["box_inner"][0]
    check("Pi 4 jacks through the wall, each in its own opening (Raspberry Pi's drawing)",
          abs(face) <= 0.6 and between >= 2.0 and slide >= PI4["jack_over"] + 2.0,
          f"USB 2, USB 3 and Ethernet faces {face:+.1f} mm from the wall's outside; openings {P['JACK_CLR']:g} mm "
          f"larger than the jacks, the widest {widest:.1f} mm, ≥ {between:.1f} mm of wall between them; the Pi slides "
          f"in from {slide:.1f} mm of free space at its SD end")
    pg = geo["pi_plugs"]
    check("USB-C plug and micro-HDMI adapter fit side by side on the Pi (MEASURE both)", pg["gap"] >= 0.1,
          f"{pg['gap']:.2f} mm between a {P['PI_USBC_PLUG'][1]:g} mm wide USB-C plug and the {P['PI_HDMI_PLUG'][1]:g} mm "
          f"wide adapter in HDMI{pg['port']} (ports {abs((PI4['hdmi1'] if pg['port'] else PI4['hdmi0'])[0] - PI4['usb_c'][0]):g} mm"
          f" apart)" + ("" if pg["port"] else "; if yours touch, use HDMI1: --set PI_HDMI_PORT=1"))
    sy0_, sy1_, sz0_, sz1_ = geo["sd_slot"]
    check("micro-SD card comes out through its wall slot", sy1_ - sy0_ >= 12.0 and sz1_ - sz0_ >= 3.0
          and geo["sd_reach"] <= 25.0,
          f"{sy1_ - sy0_:g} × {sz1_ - sz0_:g} mm slot facing the card, {geo['sd_reach']:.1f} mm from the wall to the "
          f"card's end (tweezers); the lid, the harness and the carrier stay on")

    # ---- fasteners
    fl, flow = geo["fan_screw_l"], z["pcb_top"] - geo["fan_screw_low"]
    check("fan screws: heads under the fan, clear of the PCB parts", flow >= P["FAN_SCREW_ZONE"][1] + 1.0,
          f"4× M3 × {fl:g} button head from inside (fan {P['FAN_T']:g} + lid {P['LID_T']:g} + nut 2.4 outside): the heads "
          f"hang {flow:.2f} mm above the board, over zones kept to {P['FAN_SCREW_ZONE'][1]:g} mm parts; from outside the "
          f"same screw would end {z['pcb_top'] - z['lid_outer'] - fl:.1f} mm above the board")
    if ins["on"]:
        short = []
        ring_d = ins["d"] + 2 * ins["wall"] - 0.05
        for part, spots in ins["z"].items():
            for X, Y, z0 in spots:
                ring = cyl_z(X, Y, z0 + 0.05, z0 + ins["l"], ring_d) - cyl_z(X, Y, z0 - 1, z0 + ins["l"] + 1, ins["d"])
                if (ring - g[part]).volume() > 0.02:
                    short.append(f"{part} ({X:.1f}, {Y:.1f})")
        for part, spots in ins["x"].items():
            for x0, Y, Z in spots:
                ring = cyl_x(Y, Z, x0 + 0.05, x0 + ins["l"], ring_d) - cyl_x(Y, Z, x0 - 1, x0 + ins["l"] + 1, ins["d"])
                if (ring - g[part]).volume() > 0.02:
                    short.append(f"{part} (y {Y:.1f})")
        n_ins = sum(len(v) for v in ins["z"].values()) + sum(len(v) for v in ins["x"].values())
        check("heat-set inserts have their wall", not short,
              f"{n_ins} × M3 × {ins['l']:g} inserts (hole Ø{ins['d']:g} × {ins['l'] + 1:g} deep): ≥ {ins['wall']:g} mm of "
              f"plastic round each (bezel 6, lid ears 4, PCB posts 4, wing 3)" if not short else
              "wall under " + f"{ins['wall']:g} mm at: " + ", ".join(short))

    # ---- nothing sharp where a hand or a knee can reach: the bezel's and the plate's corners, the front edges
    er, ech = geo["edge"]["r"], geo["edge"]["ch"]
    bx, by0, by1 = geo["bx"], geo["by0"], geo["by1"]
    k = 0.25 * er
    probes = [("bezel", box(sx * bx, sx * (bx - k), yy, yy + sy * k, z["plate_front"], z["lip_front"]))
              for sx in (-1, 1) for yy, sy in ((by0, 1), (by1, -1))]
    probes += [("housing", box(sx * bx, sx * (bx - k), yy, yy + sy * k, z["plate_back"], z["plate_front"]))
               for sx in (-1, 1) for yy, sy in ((by0, 1), (by1, -1))]
    c = 0.45 * ech
    probes += [("bezel", box(-bx + 10, bx - 10, yy, yy + sy * c, z["lip_front"] - c, z["lip_front"]))
               for yy, sy in ((by0, 1), (by1, -1))]
    probes += [("bezel", box(sx * bx, sx * (bx - c), by0 + 10, by1 - 10, z["lip_front"] - c, z["lip_front"]))
               for sx in (-1, 1)]
    probes += [("usb_wing", box(xw1, xw1 - c, wy0 + 10, wy1 - 10, wz1 - c, wz1)),
               ("usb_wing", box(xw1, xw1 - 0.25 * u["wall"], wy0, wy0 + 0.25 * u["wall"], wz0, wz1)),
               ("usb_wing", box(xw1, xw1 - 0.25 * u["wall"], wy1, wy1 - 0.25 * u["wall"], wz0, wz1))]
    sharp = [name for name, pr in probes if overlap(g[name], pr) > 1e-4]
    check("no sharp edge toward the cabin", er >= 2.5 and ech >= 1.0 and not sharp,
          f"bezel and plate corners R{er:g}, {ech:g} mm chamfer round the bezel's and the wing's front faces, wing end "
          f"corners R{u['wall']:g} ({len(probes)} probes)" if not sharp else "still sharp: " + ", ".join(sharp))

    # ---- air: in at the bezel, out at the lid, and not round in a circle
    air = geo["air"]
    check("air path: intake, grille and exhaust", air["grille_annulus"] >= 0.6 * air["fan_annulus"]
          and air["exhaust"] >= air["grille"] and air["intake_slots"] >= 1.5 * air["fan_annulus"],
          f"bezel slots {air['intake_slots']:.0f} mm² -> behind the display -> plate windows {air['plate_windows']:.0f} "
          f"-> round the PCB {air['round_pcb']:.0f} -> fan (blade ring {air['fan_annulus']:.0f}) -> grille "
          f"{air['grille_annulus']:.0f} open in front of the blades ({100 * air['grille_annulus'] / air['fan_annulus']:.0f} %)"
          f" -> {P['BEHIND_LID']:g} mm behind the lid ({air['exhaust']:.0f})")
    check("the box does not breathe its own exhaust", air["leak"] <= 0.4 * air["intake_slots"],
          f"openings between the box and the pocket other than the fan: {air['leak']:.0f} mm² (jack clearances, "
          f"display-lead slot, micro-SD slot), {100 * air['leak'] / air['intake_slots']:.0f} % of the intake; plug the "
          f"plate's cable slot with foam once the cables are in")

    # ---- the carrier PCB as it is laid out and routed (not as this file assumes it)
    lay = carrier_layout()
    fps = carrier_footprints(lay)
    fx, fy = P["FAN_PCB_XY"]
    fzh = P["FAN"] / 2 + 1
    cw = P["CABLE_SLOT"][0]
    exit_x = 50.0 - 20.0 * geo["s"]
    want = dict(
        board=((lay.BOARD_W, lay.BOARD_H), (P["PCB_W"], P["PCB_W"])),
        holes=(sorted(lay.HOLES), sorted((x, y) for x in (P["PCB_HOLE_IN"], P["PCB_W"] - P["PCB_HOLE_IN"])
                                         for y in (P["PCB_HOLE_IN"], P["PCB_W"] - P["PCB_HOLE_IN"]))),
        fan_zone=(tuple(lay.FAN_ZONE), (fx - fzh, fy - fzh, fx + fzh, fy + fzh)),
        lid_cable_exit=(tuple(lay.LID_CABLE_EXIT), (exit_x - cw / 2, exit_x + cw / 2)))
    differ = [f"{key}: board {a}, enclosure {b}" for key, (a, b) in want.items()
              if np.max(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))) > 0.01]
    tall = [f"{ref} {h:g} mm" for ref, h in lay.HEIGHTS.items() if h > P["PCB_COMP_H"]]
    if lay.MAX_H > P["PCB_COMP_H"] or lay.FAN_MAX_H > P["FAN_ZONE_H"]:
        tall.append(f"the board's limits ({lay.MAX_H:g} / {lay.FAN_MAX_H:g} mm) exceed the enclosure's")
    check("carrier PCB: outline, holes and keep-outs as in carrier_layout.py", not differ and not tall,
          f"{lay.BOARD_W:g} × {lay.BOARD_H:g} mm, 4 holes, fan zone and lid cable exit agree; tallest part "
          f"{max(lay.HEIGHTS.values()):g} mm under a {P['PCB_COMP_H']:g} mm budget" if not differ and not tall
          else "; ".join(differ + tall))
    fsz_d, fsz_h = P["FAN_SCREW_ZONE"]
    near, bad = {}, []
    for ref, name, x0, y0, x1, y1 in fps:
        h = 3.0 if LOW_PARTS.match(name) else lay.HEIGHTS.get(ref, PART_H.get(name))
        for X, Y in geo["fan_screws"]:
            tx, ty = 50.0 - (X - geo["pcb_center"][0]), 50.0 - (Y - geo["pcb_center"][1])     # -> template frame
            if math.hypot(max(x0 - tx, 0.0, tx - x1), max(y0 - ty, 0.0, ty - y1)) < fsz_d / 2:
                if h is None:
                    bad.append(f"{ref} (height of {name} unknown: add it to PART_H)")
                elif h > fsz_h:
                    bad.append(f"{ref} {h:g} mm")
                else:
                    near[ref] = h
    top = max(near, key=lambda r: (near[r], r)) if near else None
    # the fan draws its air from the gap between its underside and the parts below it
    fx0, fy0, fx1, fy1 = fx - P["FAN"] / 2, fy - P["FAN"] / 2, fx + P["FAN"] / 2, fy + P["FAN"] / 2
    below = {ref: (3.0 if LOW_PARTS.match(name) else lay.HEIGHTS.get(ref, PART_H.get(name)))
             for ref, name, x0, y0, x1, y1 in fps if x0 < fx1 and x1 > fx0 and y0 < fy1 and y1 > fy0}
    unknown = sorted(r for r, h in below.items() if h is None)
    hi = max((h for h in below.values() if h is not None), default=0.0)
    inlet_gap = z["pcb_top"] - geo["fan_z"] - hi
    air["fan_inlet_board"] = math.pi * (P["FAN"] - 2.0) * inlet_gap
    check("carrier PCB: the fan can draw air over the parts below it", not unknown and
          air["fan_inlet_board"] >= 0.6 * air["fan_annulus"],
          f"tallest part under the fan {hi:g} mm, so {inlet_gap:.1f} mm under the fan: {air['fan_inlet_board']:.0f} mm² "
          f"of inlet for a {air['fan_annulus']:.0f} mm² blade ring" if not unknown else
          "height unknown (add to PART_H): " + ", ".join(unknown))
    check("carrier PCB: nothing reaches the fan's screw heads", len(fps) > 100 and not bad,
          f"the routed board (tpms_v2_carrier.kicad_pcb): within {fsz_d / 2:g} mm of the four screws no part over "
          f"{fsz_h:g} mm" + (f", the tallest {top} at {near[top]:g} mm" if top and near[top] > 3.0 else "")
          if not bad else f"over {fsz_h:g} mm under a fan screw: " + ", ".join(sorted(set(bad))))

    # ---- antenna lead: from the CC1101 module's jack (EBYTE's drawing, on the board where carrier_layout.py puts the
    # module) straight through its notch. Nothing bends inside the box.
    a = geo["ant"]
    pl_len, pl_ax, pl_reach, pl_d = P["ANT_PLUG"]
    cd, rb = P["COAX_D"], P["COAX_BEND_R"]
    lid_h = z["pcb_top"] - z["lid_inner"]
    fl = P["ANT_FLOAT"]
    top = P["ANT_JACK_H"] + fl + pl_d / 2                              # the plug's top with the module at its highest
    low = P["ANT_JACK_H"] - fl - pl_d / 2
    ear_gap = min(abs(a["xy"][1] - Y) for X, Y in geo["ears"] if (X < 0) == (a["wall"][1] < 0)) - 4.0 - a["notch"][0] / 2
    drawn = lay.CC1101_SMA[1]
    ok = (a["free"] >= 6.0 and top <= lid_h + P["ANT_LID_RELIEF"] - 0.3 and P["LID_T"] - P["ANT_LID_RELIEF"] >= 1.4
          and low >= P["ANT_UNDER"] + 0.3 and ear_gap >= 3.0 and rb + cd / 2 <= 15.0 and rb >= 13.0
          and cd + 1.0 <= a["notch"][0] <= 5.0 and a["tip"] >= drawn - 0.01)
    check("antenna lead: straight from the CC1101 module's jack through its notch (MEASURE the plug)", ok,
          f"right-angle SMA plug ({pl_len:g} mm along the jack, {pl_reach:g} mm arm) on the jack EBYTE draws "
          f"{E07['length']:g} mm from the module's far end (tip at template y {a['tip']:.1f}; the board draws it at "
          f"{drawn:g}); the lead leaves at y {a['tpl'][1]:.1f}, {P['ANT_JACK_H']:g} ± {fl:g} mm above the board: the "
          f"plug's nut between {low:.2f} mm (parts below it ≤ {P['ANT_UNDER']:g}) and {top:.2f} mm (the lid is at "
          f"{lid_h:g}, with a {P['ANT_LID_RELIEF']:g} mm pocket above the plug); {a['free']:.1f} mm of free cable to the "
          f"wall, then a {a['notch'][0]:g} × {a['notch'][1]:.1f} mm notch that the lid's tongue closes; no bend inside "
          f"the box, {rb:g} mm radius outside it ({rb + cd / 2:.1f} of the 15 mm the pocket check allows)")
    under, unk = {}, []
    for ref, name, x0, y0, x1, y1 in fps:
        if any(x0 < zx1 and x1 > zx0 and y0 < zy1 and y1 > zy0 for zx0, zy0, zx1, zy1 in a["zone"]):
            h = 3.0 if LOW_PARTS.match(name) else lay.HEIGHTS.get(ref, PART_H.get(name))
            if h is None:
                unk.append(ref)
            else:
                under[ref] = h
    hi_a = max(under.values(), default=0.0)
    check("carrier PCB: nothing reaches the antenna plug or its lead", not unk and hi_a <= P["ANT_UNDER"],
          f"the routed board: {len(under)} parts under them, the tallest {hi_a:g} mm (limit {P['ANT_UNDER']:g}; the "
          f"plug's underside is at least {low:.2f} mm above the board)" if not unk else
          "height unknown (add to PART_H): " + ", ".join(sorted(unk)))

    # ---- the gauge is the bezel's cavity
    gx, gy, gz = geo["gauge"]["outer"]
    check("display gauge: the bezel's cavity, a peg in each ear hole", abs(gx - (mx1 - mx0 + 2 * P["MOD_CLR"] + 8.0))
          < 1e-6 and overlap(g["ts7_gauge"], g["display"]) < 0.05,
          f"{gx:.1f} × {gy:.1f} × {gz:.1f} mm frame (caliper its outside: {gx:.1f} mm long), pocket "
          f"{P['MOD_CLR']:g} mm round the board, 4 pegs Ø{P['HOLE_D'] - 0.3:g}, notches at both sockets and the LCD flex")
    return res


# ------------------------------------------------------------------------------------------------- main
COLORS = dict(bezel="#1f2937", housing="#334155", lid="#475569", display="#0b1220", pi="#15803d",
              pcb="#065f46", pcb_parts="#f59e0b", fan="#111827", cables="#f97316", buzzer="#e11d48",
              usb_wing="#1f2937", usb_pass="#94a3b8", wing_screws="#cbd5e1")
LABELS = dict(
    bezel="Bezel: front frame, the display hangs on its 4 bosses; intake slots beside the screen; 3 fingers hold the "
          "piezo behind the right slots (print face down)",
    housing="Housing: plate + rear box for the Pi and the PCB (print plate down)",
    lid="Lid: 30 mm exhaust fan + cable exit (print outside face down)",
    display="SunFounder TS-7 7\" HDMI touch display (dummy)",
    pi="Raspberry Pi 4 with its plugs: micro-HDMI adapter, 90° USB-C, 40-pin ribbon IDC (dummy)",
    pcb="100 × 100 mm carrier PCB (dummy)", pcb_parts="PCB part-height budget (dummy)", fan="30 mm fan (dummy)",
    cables="HDMI flat-cable adapter and 90° micro-USB plug, rising to the plate's cable slot (dummy)",
    buzzer="12 V active piezo, behind the right intake slots (dummy)",
    usb_wing="Twin USB wing: holds both car USB passthroughs beside the bezel, v1's Ø25.8 × 23.8 double-D cuts (print front face down)",
    usb_pass="Both v1 USB passthroughs (ALTW 25.16 / 23.28 double-D): sockets facing right, both cables into the pocket (dummy)",
    wing_screws="3× M3 from inside the bezel into the wing's top, centre and bottom bosses (dummy)")


def _r2(v):
    return [_r2(x) for x in v] if isinstance(v, (list, tuple)) else round(float(v), 2)


def main():
    out = parse_args()
    g, geo = build()
    checks = run_checks(g, geo)
    stl = out / "stl"
    stl.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in PRINTED:
        n = write_stl(to_print(name, g[name], geo), stl / f"print_{name}.stl")
        files[f"print_{name}"] = dict(file=f"stl/print_{name}.stl", triangles=n)
    for name in ("bezel", "housing", "lid", "display", "cables", "pi", "pcb", "pcb_parts", "fan", "buzzer",
                 "usb_wing", "usb_pass", "wing_screws"):
        n = write_stl(to_viewer(g[name], geo), stl / f"asm_{name}.stl")
        files[f"asm_{name}"] = dict(file=f"stl/asm_{name}.stl", triangles=n, color=COLORS[name], label=LABELS[name])

    z = geo["z"]
    ox0, ox1, oy0, oy1 = geo["box_outer"]
    behind = z["plate_back"] - z["lid_outer"]
    hd = geo["holes_d"]
    xs, ys = sorted({round(p[0], 2) for p in hd}), sorted({round(p[1], 2) for p in hd})
    cx0, cx1, cy0, cy1 = geo["cable_slot"]
    ins, sl, air = geo["inserts"], geo["screw_len"], geo["air"]
    n_ins = sum(len(v) for v in ins["z"].values()) + sum(len(v) for v in ins["x"].values()) if ins["on"] else 0
    into = f"M3 × {ins['l']:g} heat-set inserts" if ins["on"] else f"{P['PILOT_D']} mm pilots"
    fsz_d, fsz_h = P["FAN_SCREW_ZONE"]
    fan_scr_tpl = [[round(50.0 - (X - geo["pcb_center"][0]), 1), round(50.0 - (Y - geo["pcb_center"][1]), 1)]
                   for X, Y in geo["fan_screws"]]
    report = dict(
        generator="01-hardware/enclosure/make_enclosure.py",
        display="SunFounder TS-7 7\" HDMI touch display (1024 × 600 IPS)",
        mount="normal (IPS: no need to turn it upside down)",
        overall_mm=dict(width=round(2 * geo["bx"], 2), height=round(geo["by1"] - geo["by0"], 2),
                        depth=round(z["lip_front"] - z["lid_outer"], 2)),
        proud_of_trim_mm=round(z["lip_front"] - z["plate_back"] + 2.0, 1),
        screen_offset_mm=P["SCREEN_DX"],
        box_mm=dict(width=round(ox1 - ox0, 2), width_with_ears=round(ox1 - ox0 + 14.0, 2),
                    height=round(oy1 - oy0, 2), behind_plate=round(behind, 2),
                    behind_lid=P["BEHIND_LID"],
                    clear_pocket_depth_needed=round(behind + 2.0 + P["BEHIND_LID"], 1)),
        z_levels_mm={k: round(v, 2) for k, v in z.items()},
        ports_face="driver's right (+X)" if geo["s"] > 0 else "driver's left (-X)",
        display_mount=dict(
            ear_holes_mm=[round(xs[1] - xs[0], 2), round(ys[1] - ys[0], 2)],
            screws="4× M3 × 6 from behind, through the ears into the bezel's bosses",
            cable_slot=f"{cx1 - cx0:.0f} × {cy1 - cy0:.0f} mm in the plate, {cx0:.1f}-{cx1:.1f} mm right of centre, "
                       f"{cy0:.0f}-{cy1:.0f} mm up: the HDMI flat cable and the micro-USB lead go through it into the "
                       f"pocket, then into the box through the {P['SIDE_SLOT'][0]:g} × {P['SIDE_SLOT'][1]:g} mm slot "
                       f"above the USB jacks",
            intake_slots_mm2=round(geo["intake_mm2"])),
        front_view_mm={k: _r2(v) for k, v in geo["front"].items()},
        viewer_frame=dict(
            pcb_center_mm=_r2(geo["pcb_center"]), z_mid_mm=round((z["pcb_bottom"] + z["pcb_top"]) / 2, 3),
            rule="every asm_*.stl: this frame moved by (-x, -y, -z_mid), then turned 180° about Y (PCB centre at the "
                 "origin, its parts up)"),
        console_opening_mm=dict(top_width=CFG.OPENING_TOP_WIDTH, bottom_width=CFG.OPENING_BOTTOM_WIDTH,
                                height=CFG.OPENING_HEIGHT, bottom_y=round(oy0 - 1.0, 2)),
        pcb_constraints=dict(
            outline="100 × 100 mm, parts face the lid, 4× M3 on 92 × 92 into the posts",
            max_part_height_mm=P["PCB_COMP_H"],
            fan_zone=f"{P['FAN'] + 2:.0f} × {P['FAN'] + 2:.0f} mm centred at template {list(P['FAN_PCB_XY'])} "
                     f"(mm from the top-left, parts side up): parts ≤ {P['FAN_ZONE_H']:g} mm",
            fan_screws=f"within {fsz_d / 2:g} mm of the four fan screws at template {fan_scr_tpl}: parts ≤ {fsz_h:g} mm "
                       f"(the screws' heads hang {z['pcb_top'] - geo['fan_screw_low']:.2f} mm above the board)",
            # the key keeps its old name (the viewer prints it); the strip for an SMA bulkhead is no longer needed
            sma_strip="under the antenna plug and its lead (template "
                      + "; ".join(f"x {x0:.1f}-{x1:.1f}, y {y0:.1f}-{y1:.1f}" for x0, y0, x1, y1 in geo["ant"]["zone"])
                      + f"): parts ≤ {P['ANT_UNDER']:g} mm",
            corners="10 × 10 mm round each mounting hole: no through-hole pins (posts and ribs underneath)",
            pins_below_mm=P["PCB_PIN_H"]),
        hardware=dict(
            display_to_bezel="4× M3 × 6 pan or button head, from behind through the display's ears (self-tapped, "
                             "snug only)",
            bezel_to_plate=f"{len(geo['bez_screws'])}× M3 × {sl['plate']:g} from the back of the plate into {into}",
            pi_to_posts="4× M2.5 × 6 into 2.2 mm pilots",
            lid_to_box=f"4× M3 × {sl['lid']:g} into {into} in the ears (M3 × {sl['lid'] + 2:g} where a P-clip sits "
                       f"under the head)",
            pcb_to_posts="4× M3 × 6" + (f" into {into}" if ins["on"] else ""),
            inserts=f"{n_ins}× M3 × {ins['l']:g} heat-set inserts, Ø{ins['d'] + 0.6:g} outside (CNC Kitchen / ruthex "
                    f"RX-M3x5.7): bezel 6, lid ears 4, PCB posts 4, wing 3" if ins["on"] else "none (USE_INSERTS=0)",
            fan=f"30 mm 5 V fan from the black Pi case, blowing OUT through the lid: 4× M3 × {geo['fan_screw_l']:g} button "
                f"head from INSIDE (heads under the fan) + washers and nuts outside the lid, for a {P['FAN_T']:g} mm "
                f"thick fan; never from outside (the screw ends would reach the carrier's inductor L201)",
            amps="4× M4 nuts in the bottom bosses, M4 × 10 (RAM-B-202U round base, or a car bracket)",
            antenna="RG316 lead, 30 cm or longer: a RIGHT-ANGLE SMA plug on the CC1101 module's jack, an SMA jack for "
                    "the whip at the far end. It leaves straight through the notch in the wall away from the Pi's "
                    "ports; one small cable tie pulled tight round it just inside the wall and one just outside "
                    "(over a turn of tape) stop it there. No bulkhead, no pigtail",
            strain_relief="2× nylon P-clips (6 mm) under the port-side lid screws: one for the two camera leads and "
                          "the touch lead, one for the harness",
            piezo="pressed into the 3 fingers on the bezel's skin (face on their 2 mm ledges), a dab of RTV on each; "
                  "leads up the right cavity and out through the plate's slot",
            usb_wing=f"3× M3 × {sl['wing']:g} socket cap from inside the bezel's right cavity (before the display goes "
                     f"in) into {into}, VHB on its back to the trim",
            usb_passthrough="2× ALTW USB 3.0 passthroughs with their own hex nuts, tightened on the bench before the "
                            "wing screws onto the bezel (the double-D flats stop them turning)"),
        buzzer=dict(
            part=f"12 V active piezo Ø{geo['buzzer']['d']:g} × {geo['buzzer']['h']:g} mm (MEASURE yours)",
            where=f"in the bezel's right cavity below the display's plugs and the wing's bottom screw, centre "
                  f"{_r2(geo['buzzer']['center'])} mm (right of / above the bezel's centre), held by 3 fingers on the skin",
            fires_through=f"{geo['buzzer']['slots']} right intake slots "
                          f"({geo['buzzer']['open_mm2']:.0f} mm² open), "
                          f"{geo['buzzer']['skin_z'] - geo['buzzer']['face_z']:.1f} mm behind the bezel's skin",
            wiring="J4 (BUZ) on the carrier: pin 3 + and pin 4 - only; the button pins 1-2 stay unused",
            behaviour="blind-spot beeps auto-mute after 4 s (the side LED keeps flashing); a TPMS warning beeps "
                      "twice, then only the screen shows it"),
        usb_passthrough=dict(
            count=2,
            hole=f"2× Ø{geo['usb']['hole_d']:g} mm (v1 CFG.USB_HOLE_DIAMETER) × {geo['usb']['flat_w']:g} mm double-D "
                 f"(measured {geo['usb']['thread_d']:g} thread, {geo['usb']['flat_d']:g} flats), in the wing's end wall",
            faces="the passenger side (+X), stacked vertically at Y = "
                  f"{geo['usb']['axis_ys'][0]:g} and {geo['usb']['axis_ys'][1]:g} mm "
                  f"({abs(geo['usb']['axis_ys'][0] - geo['usb']['axis_ys'][1]):g} mm pitch)",
            wing_mm=_r2([geo["usb"]["wing"][1] - geo["usb"]["wing"][0], geo["usb"]["wing"][3] - geo["usb"]["wing"][2],
                         geo["usb"]["wing"][5] - geo["usb"]["wing"][4]]),
            socket_reach_right_of_bezel_mm=round(geo["usb"]["wing"][1] + geo["usb"]["front"][1] - geo["bx"], 1),
            wing_front_proud_of_bezel_mm=round(geo["usb"]["wing"][5] - geo["usb"]["front_z"], 1),
            cable="the lower cable climbs behind the centre screw post inside the wing; both cables are laid into one "
                  "notch in the bezel's side wall (hidden by the wing), cross above the display's plugs, and drop through "
                  "the plate's cable slot into the pocket (car USB port + second USB / flush 12 V charger)",
            assembly=["fit BOTH USB passthroughs into the wing on the bench first (double-D flats lock them; tighten "
                      "the nuts with two flats level so they clear the trim, or from outside if rear-mounted)",
                      "bezel face down: lay both cables into the notch in the bezel's side wall and "
                      f"screw the wing on with 3× M3 × {sl['wing']:g} from inside the right cavity",
                      "fit the piezo and the display, then thread BOTH USB plugs through the plate's cable slot "
                      "FIRST (one after the other), before the display's leads and piezo wires",
                      f"fit the plate (6× M3 × {sl['plate']:g})"],
            measure=["thread Ø 25.16 mm and double-D flats 23.28 mm (already measured from your caliper photos)",
                     "collar / front flange Ø and thickness (or confirm rear-mounted with front nut)",
                     "socket body Ø and how far it stands out",
                     "body/boot length behind the panel up to where the cable leaves",
                     "nut across corners / flats and thickness", "cable Ø and tightest bend",
                     "the male plug's moulding (w × t × length)",
                     "free flat trim right of the bezel's edge (≥ wing size) and anything in front of it"]),
        raspberry_pi=dict(
            source="https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf",
            jacks_through_wall={k: dict(opening_mm=_r2([o[1] - o[0], o[3] - o[2]]), jack_mm=_r2(
                [geo["jacks"][k][0][3] - geo["jacks"][k][0][2], geo["jacks"][k][1]])) for k, o in geo["jack_open"].items()},
            jack_clearance_mm=P["JACK_CLR"],
            fitting="set the Pi on its four posts short of the port-side wall, slide it until the jacks sit in their "
                    "openings, then drive the 4× M2.5 × 6",
            hdmi_port=f"HDMI{geo['pi_plugs']['port']}",
            plug_gap_mm=round(geo["pi_plugs"]["gap"], 2),
            sd_slot_mm=_r2([geo["sd_slot"][1] - geo["sd_slot"][0], geo["sd_slot"][3] - geo["sd_slot"][2]]),
            sd_card="pull it with tweezers through the slot in the wall away from the ports; push a new one in the same "
                    "way until it stops"),
        pcb_bay_mm=dict(      # fit-template frame: mm from the board's top-left corner, parts side up
            edge_gap=P["PCB_EDGE"], bottom_gap=round(geo["pcb"][2] - geo["box_inner"][2], 2),
            lid_above_board=round(z["pcb_top"] - z["lid_inner"], 2),
            fan=dict(centre=list(P["FAN_PCB_XY"]), size=P["FAN"], thick=P["FAN_T"], grille_d=P["FAN"] - 2.0,
                     screws=fan_scr_tpl, screw_zone=list(P["FAN_SCREW_ZONE"]),
                     under_fan=round(z["pcb_top"] - z["lid_inner"] - P["FAN_T"], 2)),
            lid_cable_exit=_r2([50.0 - 20.0 * geo["s"] - P["CABLE_SLOT"][0] / 2,
                                50.0 - 20.0 * geo["s"] + P["CABLE_SLOT"][0] / 2,
                                100.0 + geo["pcb"][2] - geo["box_inner"][2] - 10.0 - P["CABLE_SLOT"][1] / 2,
                                100.0 + geo["pcb"][2] - geo["box_inner"][2] - 10.0 + P["CABLE_SLOT"][1] / 2]),
            antenna=dict(jack=_r2([geo["ant"]["tpl"][0], geo["ant"]["tip"]]), lead_y=round(geo["ant"]["tpl"][1], 2),
                         above_board=P["ANT_JACK_H"], float=P["ANT_FLOAT"], plug=list(P["ANT_PLUG"]),
                         nut_on=P["ANT_NUT_ON"],
                         free_cable=round(geo["ant"]["free"], 2), notch=_r2(geo["ant"]["notch"]),
                         zone=_r2(geo["ant"]["zone"])),
            post_d=P["SCREW_BOSS_D"]),
        airflow_mm2={k: round(v) for k, v in air.items()},
        openings_into_box=[dict(what=n, mm=_r2([a, b]), closed_by=fill) for n, a, b, fill in geo["openings"]],
        printing=dict(
            printer="Anycubic Kobra S1 (enclosed), bed " + " × ".join(f"{v:g}" for v in P["BED"]) + " mm",
            material="ASA (or ABS); PETG only for a test fit; never PLA",
            brim_mm=P["BRIM"], supports="none", longest_bridge_mm=BRIDGE_MAX,
            shrink="set the slicer's ASA shrinkage compensation from the gauge: its outside must measure "
                   f"{geo['gauge']['outer'][0]:.1f} × {geo['gauge']['outer'][1]:.1f} mm within 0.2 mm",
            order=["print_ts7_gauge.stl (45 min): seat it on the back of the display", "print_bezel.stl",
                   "print_housing.stl", "print_lid.stl", "print_usb_wing.stl"]),
        test_prints=dict(ts7_gauge=dict(
            file="stl/print_ts7_gauge.stl", size_mm=_r2(geo["gauge"]["outer"]),
            volume_cm3=round(g["ts7_gauge"].volume() / 1000, 1),
            use="display face down on a cloth, the gauge on its back, pegs into the four ear holes: it must drop on "
                "without force and sit flat on all four ears. If it does not, measure, --set, regenerate")),
        parameters={k: v for k, v in P.items()},
        volumes_cm3={k: round(g[k].volume() / 1000, 1) for k in ("bezel", "housing", "lid", "usb_wing")},
        files=files,
        checks=checks,
        all_ok=all(c["ok"] for c in checks),
    )
    (out / "enclosure_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    def asc(t):                           # the Windows console may not be UTF-8
        for a, b_ in (("×", "x"), ("³", "3"), ("²", "2"), ("≥", ">="), ("≤", "<="), ("°", " deg"), ("→", "->"),
                      ("Ø", "D")):
            t = t.replace(a, b_)
        return t

    w = max(len(c["check"]) for c in checks)
    for c in checks:
        print(asc(f"{'PASS' if c['ok'] else 'FAIL'}  {c['check']:<{w}}  {c['detail']}"))
    o, b = report["overall_mm"], report["box_mm"]
    print(asc(f"\noverall {o['width']} × {o['height']} × {o['depth']} mm; stands {report['proud_of_trim_mm']} mm "
              f"proud of the trim; box {b['width']} × {b['height']} mm, {b['behind_plate']} mm behind the plate; "
              f"needs ≥ {b['clear_pocket_depth_needed']} mm clear pocket depth"))
    print(f"{sum(c['ok'] for c in checks)}/{len(checks)} checks passed -> {out / 'enclosure_report.json'}")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
