#!/usr/bin/env python3
"""1:1 fit template for the v2 build (no dependencies: the PDF is written directly).

Page 1: the SunFounder TS-7 7" display in its printed bezel, front view as seen by the driver, over the Yaris iA
        console opening: board outline and ear holes, glass, sockets and plugs, cable slot, rear box. Lay the
        display face up on the printout to check its outline and holes before printing the enclosure.
Page 2: the 100 x 100 mm v2 carrier PCB as it is laid out (01-hardware/v2/carrier/carrier_layout.py), in the
        enclosure's PCB bay: posts, lid fan and its screws, the antenna plug and its lead, lid cable exit, the tall parts.

    python 01-hardware/scripts/make_v2_fit_template.py   ->  01-hardware/docs/v2_fit_template_1to1.pdf

Print at 100 % ("Actual size") on US Letter landscape and check the 100 mm bar with a caliper.
Geometry: 01-hardware/enclosure/enclosure_report.json, so run make_enclosure.py first after changing a measurement.
Console opening: the v1 paper fit (panel_config.py).
"""
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import panel_config as CFG  # noqa: E402

OUT = HERE.parent / "docs" / "v2_fit_template_1to1.pdf"
PT = 72 / 25.4
PAGE_W, PAGE_H = 279.4, 215.9                      # US Letter landscape, like the v1 template

REPORT = HERE.parent / "enclosure" / "enclosure_report.json"
ENC = json.loads(REPORT.read_text(encoding="utf-8"))
FV, E = ENC["front_view_mm"], ENC["parameters"]

_spec = importlib.util.spec_from_file_location("carrier_layout", HERE.parent / "v2" / "carrier" / "carrier_layout.py")
LAY = importlib.util.module_from_spec(_spec)          # the carrier PCB as laid out: page 2 draws it, not a plan
_spec.loader.exec_module(LAY)

WIN_ANSI = {"×": 0xD7, "°": 0xB0, "Ø": 0xD8, "±": 0xB1, "–": 0x96, "—": 0x97, "µ": 0xB5, "’": 0x92, "·": 0xB7,
            "²": 0xB2}


def pdf_text(s):
    out = []
    for ch in s:
        if ch in "\\()":
            out.append("\\" + ch)
        elif ch in WIN_ANSI:
            out.append("\\%03o" % WIN_ANSI[ch])
        elif ord(ch) < 128:
            out.append(ch)
        else:
            out.append("?")
    return "".join(out)


class Page:
    def __init__(self):
        self.ops = []

    def _p(self, x, y):
        return x * PT, (PAGE_H - y) * PT

    def style(self, rgb=(0, 0, 0), width=0.25, dash=None):
        r, g, b = rgb
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG {r:.3f} {g:.3f} {b:.3f} rg {width * PT:.3f} w")
        self.ops.append(f"[{dash[0] * PT:.2f} {dash[1] * PT:.2f}] 0 d" if dash else "[] 0 d")

    def line(self, x1, y1, x2, y2):
        a, b = self._p(x1, y1), self._p(x2, y2)
        self.ops.append(f"{a[0]:.3f} {a[1]:.3f} m {b[0]:.3f} {b[1]:.3f} l S")

    def poly(self, pts, close=True):
        a = self._p(*pts[0])
        path = [f"{a[0]:.3f} {a[1]:.3f} m"] + [f"{p[0]:.3f} {p[1]:.3f} l" for p in (self._p(*q) for q in pts[1:])]
        self.ops.append(" ".join(path) + (" h S" if close else " S"))

    def rect(self, x, y, w, h):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])

    def circle(self, cx, cy, r, cross=True):
        k = 0.5523 * r
        pts = [(cx + r, cy), (cx + r, cy + k), (cx + k, cy + r), (cx, cy + r), (cx - k, cy + r), (cx - r, cy + k),
               (cx - r, cy), (cx - r, cy - k), (cx - k, cy - r), (cx, cy - r), (cx + k, cy - r), (cx + r, cy - k),
               (cx + r, cy)]
        p = [self._p(*q) for q in pts]
        seg = [f"{p[0][0]:.3f} {p[0][1]:.3f} m"]
        for i in range(1, 13, 3):
            seg.append(" ".join(f"{p[j][0]:.3f} {p[j][1]:.3f}" for j in (i, i + 1, i + 2)) + " c")
        self.ops.append(" ".join(seg) + " S")
        if cross:
            self.line(cx - r - 1, cy, cx + r + 1, cy)
            self.line(cx, cy - r - 1, cx, cy + r + 1)

    def text(self, x, y, s, size=7.0, bold=False, rgb=(0, 0, 0), center=False):
        if center:
            x -= len(s) * size * 0.5 / PT / 2
        px, py = self._p(x, y)
        r, g, b = rgb
        self.ops.append(f"BT {r:.3f} {g:.3f} {b:.3f} rg /{'F2' if bold else 'F1'} {size:.1f} Tf "
                        f"{px:.3f} {py:.3f} Td ({pdf_text(s)}) Tj ET")

    def wrapped(self, x, y, width, s, size=7.0, bold=False, lead=3.3, rgb=(0, 0, 0)):
        per_line = max(10, int(width * PT / (size * 0.5)))
        words, line = s.split(), ""
        for w in words:
            if line and len(line) + 1 + len(w) > per_line:
                self.text(x, y, line, size, bold, rgb)
                y += lead
                line = w
            else:
                line = f"{line} {w}" if line else w
        if line:
            self.text(x, y, line, size, bold, rgb)
            y += lead
        return y

    def scale_bar(self, x, y):
        self.style((0, 0, 0), 0.35)
        self.line(x, y, x + 100, y)
        for i in range(11):
            self.line(x + 10 * i, y, x + 10 * i, y - (2.5 if i % 5 == 0 else 1.5))
        self.text(x, y + 4, "100 mm: print at 100 % (Actual size) and check this bar with a caliper", 6.5)


BLACK, GREY, RED, BLUE, GREEN, ORANGE = (0, 0, 0), (0.45, 0.45, 0.45), (0.8, 0.1, 0.1), (0.1, 0.3, 0.8), \
    (0.1, 0.5, 0.2), (0.85, 0.45, 0.0)


def page_display():
    pg = Page()
    pg.text(10, 9, "v2 fit template 1:1  ·  SunFounder TS-7 7\" display in the Yaris iA console", 11, True)
    pg.text(10, 14, "Front view from the driver's seat. Lay the display face up on this page: its board must cover the "
                    "blue outline and its ear holes the orange circles. Dashed = behind the display.", 7)
    bx0, bx1, by0, by1 = FV["bezel"]
    ox, oy = 9.0, 23.0                         # page position of the bezel's top-left corner

    def pt(x, y):                              # front view (X right, Y up, mm) -> page
        return ox + x - bx0, oy + by1 - y

    def box(r):
        (a, b), (c, d) = pt(r[0], r[3]), pt(r[1], r[2])
        pg.rect(a, b, c - a, d - b)

    def label(x, y, s, size=6.0, rgb=BLACK, center=False):
        pg.text(*pt(x, y), s, size, rgb=rgb, center=center)

    top, bottom, height = CFG.OPENING_TOP_WIDTH, CFG.OPENING_BOTTOM_WIDTH, CFG.OPENING_HEIGHT
    yf = FV["opening_bottom_y"]
    pg.style(RED, 0.3, (2.5, 1.5))
    pg.poly([pt(-top / 2, yf + height), pt(top / 2, yf + height), pt(bottom / 2, yf), pt(-bottom / 2, yf)])
    label(-bottom / 2 + 1, yf - 3.6, f"console opening {top:g} / {bottom:g} × {height:g}", 5.8, RED)

    pg.style(GREY, 0.25, (1.5, 1.0))
    box(FV["box"])
    x0, x1, y0, y1 = FV["box"]
    label(x0 + 2, y0 + 3, f"rear box {x1 - x0:.0f} × {y1 - y0:.0f}, {ENC['box_mm']['behind_plate']:.1f} deep "
                          f"(needs {ENC['box_mm']['clear_pocket_depth_needed']:.1f} mm of pocket depth)", 5.6, GREY)
    pg.style(RED, 0.3, (1.0, 0.8))
    box(FV["cable_slot"])
    cx0, cx1, cy0, cy1 = FV["cable_slot"]
    label(cx1 + 1, cy1 - 1, "cable slot:", 5.6, RED)
    label(cx1 + 1, cy1 - 3.6, "display leads", 5.6, RED)
    label(cx1 + 1, cy1 - 6.2, "+ car USB", 5.6, RED)

    pg.style(BLACK, 0.45)
    box(FV["bezel"])
    label(bx0 + 1.5, by1 + 1.6, f"printed bezel {bx1 - bx0:.1f} × {by1 - by0:.1f}", 6.5, BLACK)
    box(FV["usb_wing"])
    wx0, wx1, wy0, wy1 = FV["usb_wing"]
    (col_d, col_t), (fr_d, fr_l) = E["PASS_COLLAR"], E["PASS_FRONT"]
    pg.style(GREY, 0.3)
    for hx, hy, hd in FV["usb_holes"]:
        box([hx, hx + col_t, hy - col_d / 2, hy + col_d / 2])
        box([hx + col_t, hx + fr_l, hy - fr_d / 2, hy + fr_d / 2])
    hd = FV["usb_holes"][0][2]
    label(wx0 + 1, wy0 - 3.4, f"twin USB wing {wx1 - wx0:.0f} × {wy1 - wy0:.0f} on the trim:", 5.6, BLACK)
    label(wx0 + 1, wy0 - 6.0, f"2× Ø{hd:g} × {E['PASS_FLAT_W']:g} double-D (facing right)", 5.6, BLACK)
    pg.style(GREY, 0.25, (1.0, 0.8))
    zx, zy, zd = FV["buzzer"]
    pg.circle(*pt(zx, zy), zd / 2, cross=False)
    label(zx - zd / 2, zy - zd / 2 - 3.0, "piezo (behind)", 5.4, GREY)

    mx0, mx1, my0, my1 = FV["board"]
    mh, ew = FV["main_h"] / 2, FV["ear_w"]
    pg.style(BLUE, 0.35)
    pg.poly([pt(mx0, my1), pt(mx0 + ew, my1), pt(mx0 + ew, mh), pt(mx1 - ew, mh), pt(mx1 - ew, my1), pt(mx1, my1),
             pt(mx1, my0), pt(mx1 - ew, my0), pt(mx1 - ew, -mh), pt(mx0 + ew, -mh), pt(mx0 + ew, my0), pt(mx0, my0)])
    label(mx0 + ew + 2, mh + 2.0, f"TS-7 board {mx1 - mx0:.1f} × {my1 - my0:.1f} over the ears (MEASURE)", 6, BLUE)
    pg.style(ORANGE, 0.3)
    hs = FV["ear_holes"]
    for x, y in hs:
        pg.circle(*pt(x, y), E["HOLE_D"] / 2)
    xs, ys = sorted({h[0] for h in hs}), sorted({h[1] for h in hs})
    label(xs[0] + 4.0, ys[0] + 0.8, f"4× M3 ear holes {xs[1] - xs[0]:.1f} × {ys[1] - ys[0]:.1f} (MEASURE)", 6, ORANGE)

    pg.style(BLACK, 0.3)
    box(FV["glass"])
    pg.style(BLACK, 0.25, (3.0, 1.0))
    box(FV["window"])
    gx0, gx1, gy0, gy1 = FV["glass"]
    label(gx0 + 3, gy1 - 7.0, f"glass {gx1 - gx0:.1f} × {gy1 - gy0:.1f}; dashed = bezel window (the lip covers "
                              f"{E['LIP_COVER']:g} mm of the glass)", 6.5, BLACK)
    pg.style(BLUE, 0.25, (1.0, 1.0))
    box(FV["active"])
    ax0, ax1, ay0, ay1 = FV["active"]
    label((ax0 + ax1) / 2, (ay0 + ay1) / 2, f"active area {ax1 - ax0:.1f} × {ay1 - ay0:.1f} (1024 × 600, position "
                                            "estimated)", 7.5, BLUE, center=True)
    label((ax0 + ax1) / 2, (ay0 + ay1) / 2 - 5, f"screen {abs(E['SCREEN_DX']):g} mm toward the driver, so the plugs "
                                                "fit on the right", 6.5, BLUE, center=True)

    pg.style(GREY, 0.25, (1.5, 1.0))
    box(FV["lcd_flex"])
    fx0, fx1, fy0, fy1 = FV["lcd_flex"]
    label(fx0, fy0 - 3.0, "LCD flex wraps round this edge", 5.6, GREY)
    box(FV["hdmi_socket"])
    box(FV["usb_socket"])
    pg.style(ORANGE, 0.3, (1.5, 1.0))
    box(FV["hdmi_plug"])
    box(FV["usb_plug"])
    hx0, hx1, hy0, hy1 = FV["hdmi_plug"]
    label(hx0 + 0.8, hy1 - 3.0, "HDMI FPC", 5.4, ORANGE)
    label(hx0 + 0.8, hy1 - 5.6, "adapter", 5.4, ORANGE)
    ux0, ux1, uy0, uy1 = FV["usb_plug"]
    label(ux0 + 0.6, uy0 - 3.0, "90° micro-USB", 5.4, ORANGE)
    pg.style(GREY, 0.25)
    for x, y in FV["bezel_screws"]:
        pg.circle(*pt(x, y), 1.7, cross=False)

    x, y, w = 216.0, 115.0, 59.0
    y = pg.wrapped(x, y, w, "BEFORE PRINTING THE ENCLOSURE", 7.2, True, 3.2)
    gauge = ENC["test_prints"]["ts7_gauge"]["size_mm"]
    notes = [
        "1. Lay the display face up on this page: board on the blue outline, ear holes on the orange circles "
        "(within 0.5 mm). Measure with calipers and regenerate if off (enclosure/README.md).",
        "2. Measure: board height over ears (listed 121, photos ~124.4), ear holes, HDMI / micro-USB sockets, "
        "tallest back part, HDMI adapter, micro-USB plug.",
        f"3. Print print_ts7_gauge.stl first ({gauge[0]:.1f} × {gauge[1]:.1f} mm outside: caliper it for the ASA "
        "shrink setting). It must drop onto the back of the display, a peg in each ear hole.",
        f"4. Mock-up: cut out the bezel, glue to foam board with a {ENC['box_mm']['width']:.0f} × "
        f"{ENC['box_mm']['height']:.0f} × {ENC['box_mm']['behind_plate']:.0f} mm block behind it, plus "
        f"{ENC['box_mm']['behind_lid']:.0f} mm for the harness and the fan's air "
        f"({ENC['box_mm']['clear_pocket_depth_needed']:.1f} mm of pocket in all). Check shifter P-R-N-D-M and HVAC "
        f"knobs ({ENC['proud_of_trim_mm']:.0f} mm proud of trim).",
        "5. IPS panel: normal way up. Rated -10..+60 °C (250 cd/m²): keep out of direct sun.",
        f"6. Twin USB wing: {ENC['usb_passthrough']['wing_mm'][0]:.0f} × {ENC['usb_passthrough']['wing_mm'][1]:.0f} mm "
        f"on the right trim, {ENC['usb_passthrough']['wing_front_proud_of_bezel_mm']:.0f} mm proud of bezel; "
        f"sockets end {ENC['usb_passthrough']['socket_reach_right_of_bezel_mm']:.0f} mm right of bezel. "
        "Check free trim and remaining passthrough dims (enclosure/README.md).",
        "Sources: TS-7 photos (SunFounder publishes no drawing); enclosure_report.json; v1 panel_config.py.",
    ]
    for n in notes:
        y = pg.wrapped(x, y, w, n, 5.6, lead=2.5) + 0.8
    pg.scale_bar(12, 196)
    return pg


def page_pcb():
    """The carrier as laid out, seen from the lid, in the enclosure's PCB bay (everything from carrier_layout.py and
    enclosure_report.json)."""
    bay = ENC["pcb_bay_mm"]
    fan = bay["fan"]
    pg = Page()
    pg.text(10, 9, "v2 fit template 1:1  ·  100 × 100 mm carrier PCB (rev A, 2-layer) in the enclosure's PCB bay", 11, True)
    pg.text(10, 14, "Parts side up, as you see it with the enclosure lid off. Outlines and keep-outs: carrier_layout.py "
                    "and enclosure_report.json. Set the real board and its parts on this page.", 7)
    bx, by = 36.0, 30.0

    def rect(r, dx=0.0, dy=0.0):                    # x0, y0, x1, y1 in the board's frame
        pg.rect(bx + r[0] + dx, by + r[1] + dy, r[2] - r[0], r[3] - r[1])

    g, bg = bay["edge_gap"], bay["bottom_gap"]
    pg.style(GREY, 0.3, (2.0, 1.2))
    pg.rect(bx - g, by - g, LAY.BOARD_W + 2 * g, LAY.BOARD_H + g + bg)                       # the box's inner walls
    pg.text(bx - g + 1, by + LAY.BOARD_H + bg - 1.5, f"box wall: {g:g} mm from the board on three sides, {bg:g} mm "
                                                     "below it (plugs, harness)", 5.6, rgb=GREY)
    pg.style(BLACK, 0.45)
    pg.rect(bx, by, LAY.BOARD_W, LAY.BOARD_H)
    pg.style(ORANGE, 0.3)
    for x, y in LAY.HOLES:
        pg.circle(bx + x, by + y, 1.6)
        pg.circle(bx + x, by + y, bay["post_d"] / 2, cross=False)
    pg.text(bx + 9, by + 5.2, f"4× M3 on posts Ø{bay['post_d']:g} (heat-set inserts)", 5.6, rgb=ORANGE)

    pg.style(BLUE, 0.3)
    rect(LAY.DEVKIT_BOARD)
    pg.text(bx + LAY.DEVKIT_BOARD[0] + 1, by + LAY.DEVKIT_BOARD[1] + 9.5, "ESP32 DevKit", 5.8, rgb=BLUE)
    pg.text(bx + LAY.DEVKIT_BOARD[0] + 1, by + LAY.DEVKIT_BOARD[1] + 12.3, f"{LAY.HEIGHTS['A1']:g} mm tall", 5.8, rgb=BLUE)
    rect(LAY.CC1101_BOARD)
    rect(LAY.CC1101_SMA)
    pg.text(bx + LAY.CC1101_BOARD[0] + 1, by + LAY.CC1101_BOARD[1] + 20, "CC1101", 5.8, rgb=BLUE)
    pg.text(bx + LAY.CC1101_BOARD[0] + 1, by + LAY.CC1101_BOARD[1] + 22.8, f"{LAY.HEIGHTS['A2']:g} mm", 5.8, rgb=BLUE)
    pg.style(BLUE, 0.2, (1.0, 0.8))
    rect(LAY.ANTENNA_KEEPOUT)
    rect(LAY.COAX_ZONE)
    pg.text(bx + LAY.COAX_ZONE[0] + 1, by + LAY.COAX_ZONE[1] + 3.2, f"low parts (max {LAY.COAX_MAX_H:g} mm)", 5.2, rgb=BLUE)

    pg.style(RED, 0.3, (1.0, 0.8))
    rect(LAY.FAN_ZONE)
    rect(LAY.SMA_STRIP)
    rect(LAY.J5_BEND_STRIP)
    pg.text(bx + LAY.FAN_ZONE[0] + 1, by + LAY.FAN_ZONE[1] - 1.2,
            f"FAN ZONE: parts max {LAY.FAN_MAX_H:g} mm (fan {fan['under_fan']:g} mm above the board)", 5.6, rgb=RED)
    pg.style(GREY, 0.3)
    fx, fy = fan["centre"]
    pg.rect(bx + fx - fan["size"] / 2, by + fy - fan["size"] / 2, fan["size"], fan["size"])
    pg.circle(bx + fx, by + fy, fan["grille_d"] / 2)
    pg.text(bx + fx - 13, by + fy + 5, f"lid fan {fan['size']:g} × {fan['thick']:g}", 5.6, rgb=GREY)
    pg.text(bx + fx - 13, by + fy + 7.8, "blows out", 5.6, rgb=GREY)
    pg.style(RED, 0.3)
    for x, y in fan["screws"]:
        pg.circle(bx + x, by + y, fan["screw_zone"][0] / 2, cross=False)
        pg.circle(bx + x, by + y, 1.5, cross=False)
    pg.text(bx + LAY.FAN_ZONE[0] + 1, by + LAY.FAN_ZONE[3] + 2.8,
            f"red circles: fan screw heads,", 5.6, rgb=RED)
    pg.text(bx + LAY.FAN_ZONE[0] + 1, by + LAY.FAN_ZONE[3] + 5.4,
            f"parts max {fan['screw_zone'][1]:g} mm", 5.6, rgb=RED)
    ant = bay["antenna"]                            # the antenna lead: plug on the module's jack, out through a notch
    (jx, tip), ly = ant["jack"], ant["lead_y"]
    pl_len, _, pl_reach, pl_d = ant["plug"]
    nut = tip + ant["nut_on"]
    pg.style(BLACK, 0.3)
    pg.rect(bx + jx - pl_d / 2, by + nut - pl_len, pl_d, pl_len)                             # the right-angle plug
    pg.rect(bx + jx, by + ly - 2.0, pl_reach, 4.0)                                           # its arm and ferrule
    pg.rect(bx + jx + pl_reach, by + ly - 1.3, LAY.BOARD_W + g + 2.5 - jx - pl_reach, 2.6)   # RG316, through the wall
    pg.rect(bx + LAY.BOARD_W + g, by + ly - ant["notch"][0] / 2, 2.5, ant["notch"][0])       # the notch in the rim
    pg.text(bx + LAY.BOARD_W + g + 3.5, by + ly - 2.0, "antenna lead:", 5.6)
    pg.text(bx + LAY.BOARD_W + g + 3.5, by + ly + 0.8, "notch in the rim,", 5.6)
    pg.text(bx + LAY.BOARD_W + g + 3.5, by + ly + 3.6, f"{ant['above_board']:g} mm above the board", 5.6)
    ex0, ex1, ey0, ey1 = bay["lid_cable_exit"]
    pg.style(GREEN, 0.35)
    pg.rect(bx + ex0, by + ey0, ex1 - ex0, ey1 - ey0)
    pg.text(bx + ex0 + 0.8, by + ey0 + 4.6, "lid cable exit", 5.4, rgb=GREEN)

    pg.style(GREY, 0.25)
    fixed = LAY.fixed()
    names = {"J1": ("J1 12 V in", 1.3, -1.0), "J5": ("J5 5 V out", -21.0, 3.2), "J2": ("J2", 1.3, -1.0),
             "J3": ("J3", 1.3, -1.0), "J4": ("J4 piezo", -17.5, 3.0), "J6": ("J6 Pi link", 1.3, -1.0),
             "J7": ("J7 GPS", -9.0, -1.6), "J8": ("J8 fan", 1.3, -1.0)}
    for ref, (name, dx, dy) in names.items():       # pad 1 of each connector, its height in mm
        x, y, _ = fixed[ref]
        pg.circle(bx + x, by + y, 0.9, cross=False)
        h = LAY.HEIGHTS.get(ref)
        pg.text(bx + x + dx, by + y + dy, name + (f" ({h:g})" if h else ""), 5.2, rgb=GREY)
    pg.text(bx + 50, by - 6.5, "top edge: J5's wires turn down through the gap to the Pi (silicone 18 AWG, no "
                               "insulated ferrules)", 6.0, center=True)
    pg.text(bx - 30, by + 46.5, "left edge:", 6.2)
    pg.text(bx - 30, by + 49.5, "the Pi's USB jacks", 6.2)
    pg.text(bx - 30, by + 52.5, "are in this wall", 6.2)

    x, y, w = 182.0, 30.0, 90.0
    notes = [
        f"The board rides behind the Pi on 4 posts (M3, {LAY.HOLES[1][0] - LAY.HOLES[0][0]:g} × "
        f"{LAY.HOLES[2][1] - LAY.HOLES[0][1]:g} mm), parts facing the lid. Its underside faces the Pi with a 3 mm air "
        f"gap: trim through-hole pins to {ENC['pcb_constraints']['pins_below_mm']:g} mm.",
        f"Lid: {bay['lid_above_board']:g} mm above the board. Tallest parts: DevKit {LAY.HEIGHTS['A1']:g} mm, CC1101 "
        f"{LAY.HEIGHTS['A2']:g} mm (limit {ENC['pcb_constraints']['max_part_height_mm']:g}). Straight plugs on the "
        "vertical XH headers (J4, J6): fold their wires over at once.",
        f"Fan: {fan['size']:g} mm, its underside {fan['under_fan']:g} mm above the board. Its 4 screws go in from "
        "INSIDE (button heads under the fan, nuts outside the lid). A screw driven from outside ends on the Pi-buck "
        "inductor L201.",
        f"Antenna: an RG316 lead with a RIGHT-ANGLE SMA plug goes on the CC1101's jack and straight out through a notch "
        f"in the right wall's rim ({ant['free_cable']:g} mm of free cable, no bend inside). A cable tie on each side of "
        "the wall stops it. Its far end takes the 315 MHz whip away from the Pi and the display. Lay your plug on its "
        "outline here: the notch follows the plug (ANT_PLUG).",
        "Harness (12 V, doors, GPS) leaves through the lid's slot below J1 with a split grommet, then under a P-clip "
        "on the nearest lid screw.",
        "Sources: carrier_layout.py (outline, holes, zones, heights), enclosure_report.json (bay, fan, lid).",
    ]
    for n in notes:
        y = pg.wrapped(x, y, w, n, 6.6, lead=3.0) + 1.6
    pg.scale_bar(36, 196)
    return pg


def write_pdf(pages, path):
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for pg in pages:
        stream = "\n".join(pg.ops).encode("latin-1")
        objs.append(f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream")
        content = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W * PT:.2f} {PAGE_H * PT:.2f}] "
                    f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content} 0 R >>")
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode("latin-1")
        out += body if isinstance(body, bytes) else body.encode("latin-1")
        out += b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1")
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode("latin-1")
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1")
    path.write_bytes(out)


if __name__ == "__main__":
    write_pdf([page_display(), page_pcb()], OUT)
    print(OUT)
