"""Build 8051_DevBoard_V2.kicad_pcb: outline, placement, nets, silkscreen.

Placement and silkscreen only - no traces.

Run with KiCad's bundled interpreter:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen/mkpcb.py
"""
import glob
import io
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew                                   # noqa: E402
import netparse                                 # noqa: E402
from pcblib import Board, overlaps, outside, fill_zones, tomm  # noqa: E402
from place_lib import Placer                    # noqa: E402
import logo_yale                                # noqa: E402
from sheet_bus import BLOCKS as BUS_BLOCKS      # noqa: E402
from sheet_patch import MATRIX                  # noqa: E402

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NET = os.path.join(PROJ, "build", "v2.net")
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")

W, H = 300.0, 265.0

SILK = pcbnew.F_SilkS
CMT = pcbnew.Cmts_User
EDGE = pcbnew.Edge_Cuts

# Module frames: key -> (x0, y0, x1, y1, title, note)
MODULES = [
    ("power",     2.0,   2.0, 118.0,  64.0, "POWER INPUT AND RAILS",
     "USB-C PD or 9-15 V jack"),
    ("usbprog", 122.0,   2.0, 200.0,  64.0, "USB-C PROGRAMMER",
     "JP3 off: port 1 free"),
    # Two rows tall.  An NHD-0216K1Z is 80 x 36 mm of solid module; it and a
    # 4-digit 7-segment will not both fit in a 98 x 62 bay, and the rest of
    # the Displays sheet still has to go somewhere.
    ("display", 204.0,   2.0, 298.0, 130.0, "LCD AND 7-SEGMENT",
     "common anode, U5 sinks"),
    ("mcu",       2.0,  68.0, 104.0, 130.0, "AT89S52 CORE",
     "JP1 open = internal flash"),
    ("bus",     108.0,  68.0, 200.0, 130.0, "PORT BUS SELECTORS",
     "shunt UP = P0    DOWN = P2"),
    ("patch",     2.0, 134.0, 128.0, 196.0, "SIGNAL PATCH MATRIX",
     "top row = port pin"),
    ("keypad",  132.0, 134.0, 204.0, 196.0, "4x4 MATRIX KEYPAD",
     "drive a column low"),
    ("userio",  208.0, 134.0, 298.0, 196.0, "LEDS, SWITCHES, BUZZER",
     "active LOW"),
    ("analog",    2.0, 200.0,  78.0, 262.0, "ADC, DAC, ANALOG SENSORS",
     "SPI mode 0,0"),
    ("sensors",  82.0, 200.0, 152.0, 262.0, "I2C SENSORS",
     "3.3 V side of the shifter"),
    ("extio",   156.0, 200.0, 214.0, 262.0, "EXTERNAL I/O",
     "330R in series on every pin"),
    ("act",     218.0, 200.0, 298.0, 262.0, "RELAYS, MOTORS, SERVOS",
     "30 V DC / 24 V AC max"),
]

MOUNT = [(6.0, 6.0), (294.0, 6.0), (6.0, 132.0),
         (294.0, 132.0), (6.0, 259.0), (294.0, 259.0)]

# Jumper fields are placed pad-1-first so their rows share one 0.1 in grid.
# rot 270 puts pin 1 at the right-hand end and the odd row on top, which is
# what makes "shunt UP = P0" true on the board as well as on the schematic,
# and it numbers the columns 7..0 left to right - a byte, written normally.
HDR_ROT = 270

# Pad 1 of each 2x8.  A block runs 19.6 mm left of pad 1 (eight columns of
# 0.1 in plus the courtyard) and about 5 mm right of it (the P0/BLK/P2 row
# labels), so 30 mm of pitch keeps the titles from touching.  Three across
# and two down, because the display bay took the right half of this row.
BUS_AT = [(130.0, 84.0), (160.0, 84.0), (190.0, 84.0),
          (130.0, 112.0), (160.0, 112.0)]

# Pad 1 of each patch header.  Each row is justified across the bay: the
# left-hand block starts at the same x in both rows, the right-hand block
# ends at the same x, and the slack is split evenly between them, so the
# field reads as a grid instead of a pile.
PATCH_AT = {
    "JP50": (24.5, 150.0), "JP51": (55.5, 150.0), "JP52": (87.0, 150.0),
    "JP53": (123.0, 150.0),
    "JP54": (45.0, 180.0), "JP55": (85.5, 180.0), "JP56": (123.0, 180.0),
}

# A block's own title is centred on it, so a long one overhangs both sides
# equally.  Only JP56 needs shortening: it is the right-hand block of the
# lower row, and its full name would reach the module frame.
PATCH_TITLES = {"JP56": "ADC SOURCE"}

SLOTS = []          # relay isolation slots, filled in by place()


def _refkey(ref):
    m = re.match(r"([A-Za-z#]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


# --------------------------------------------------------------- placement
LED_DIGITS = ["D%d" % (5 + i) for i in range(8)]

KEYS = {"SW6": "1", "SW7": "2", "SW8": "3", "SW9": "A",
        "SW10": "4", "SW11": "5", "SW12": "6", "SW13": "B",
        "SW14": "7", "SW15": "8", "SW16": "9", "SW17": "C",
        "SW18": "*", "SW19": "0", "SW20": "#", "SW21": "D"}

# ref -> silk text, offset from the courtyard centre, justification,
# rotation.  One caption for the whole part - anything whose individual
# pins need naming is in HDR_PINS instead.
PORT_LABELS = [
    ("J9", "+5V", 0.0, -3.4, 0, 0), ("J10", "GND", 0.0, -3.4, 0, 0),
    ("J11", "+5VP", 0.0, -3.4, 0, 0), ("J12", "+3V3", 0.0, -3.4, 0, 0),
    ("J4", "PD POWER IN", 7.2, 0.0, -1, 0),
    ("J8", "9-15 V", 0.0, 7.2, 0, 0),
    ("TP1", "+5V", 0.0, 2.8, 0, 0), ("TP2", "GND", 0.0, 2.8, 0, 0),
    ("TP3", "+5VP", 0.0, 2.8, 0, 0), ("TP4", "+3V3", 0.0, 2.8, 0, 0),
    ("U32", "IR 38 kHz", 0.5, -4.2, 0, 0),
    ("SW1", "RESET", 0.0, -5.0, 0, 0), ("SW2", "32U4 RST", 0.0, -5.0, 0, 0),
    ("SW4", "INT0", 0.0, -5.0, 0, 0), ("SW5", "INT1", 0.0, -5.0, 0, 0),
    ("RV1", "CONTRAST", 0.0, -4.4, 0, 0),
    ("RV2", "AIN0 TRIM", 0.0, -6.6, 0, 0),
    ("BT1", "CR2032", 0.0, -15.5, 0, 0),
    # Two-pin shorting jumpers: both holes are the same decision, so what
    # they need is the name of the decision, not a name per pin.
    ("JP1", "EA / EXT MEM", 0.0, -3.0, 0, 0),
    ("JP5", "R/W = GND", 0.0, -4.0, 0, 0),
    ("JP6", "LCD PWR", 3.5, 0.0, -1, 0),
    ("JP7", "BACKLIGHT", 0.0, -3.0, 0, 0),
    ("JP8", "LED PWR", 0.0, -3.0, 0, 0),
    ("JP10", "BUZZ PWR", 0.0, -7.6, 0, 0),
    ("JP11", "ADC PWR", 0.0, -4.2, 0, 0),
    ("JP12", "POT", 0.0, -4.2, 0, 0),
    ("JP20", "HPI SDA", -4.2, 0.0, 1, 0),
    ("JP21", "HPI SCL", -4.2, 0.0, 1, 0),
]


LABEL_SIZE = 1.1


def label_rect(bd, ref, txt, dx, dy, hj, rot, size=LABEL_SIZE):
    """Where a PORT_LABELS caption will land, in board mm.

    Silk is drawn long after placement, so the flow has to know.
    """
    x0, y0, x1, y1 = bd.bbox(ref)
    ax = (x0 + x1) / 2.0 + dx
    ay = (y0 + y1) / 2.0 + dy
    run = len(txt) * size * 0.95 + 0.8          # along the text
    thk = size * 1.6                            # across it
    if rot:
        lo = ay - run if hj == -1 else (ay if hj == 1 else ay - run / 2.0)
        return (ax - thk / 2.0, lo, ax + thk / 2.0, lo + run)
    lo = ax if hj == -1 else (ax - run if hj == 1 else ax - run / 2.0)
    return (lo, ay - thk / 2.0, lo + run, ay + thk / 2.0)


# ----------------------------------------------------------- pin legends
# A caption that says "AIN0-7" tells you the header carries eight analogue
# inputs; it does not tell you which hole is AIN3.  Every connector a wire
# gets pushed into therefore names each of its pins on the silk.
#
# side:  T     pins run across; names stand up above the header
#        B     pins run across; names hang below it
#        L     pins run down; names sit flat to its left
#        R     pins run down; names sit flat to its right
#        LR    2xN; odd pins named to the left, even pins to the right
#        ROWR  2xN shorting block; one name per row, to the right
#
# The title is centred on the connector, just beyond the names, so the band
# reads as one object.  `nudge` shifts it when that spot is taken.
PIN_SIZE = 0.9
PIN_THICK = 0.14
PIN_GAP = 0.8
PIN_TITLE = 1.1
PIN_TITLE_THICK = 0.17


def hp(side, title, names, size=PIN_SIZE, nudge=(0.0, 0.0)):
    return (side, title, tuple(names), size, nudge)


_ISP = ["MISO", "+5V", "SCK", "MOSI", "RST", "GND"]
_ENC = ["+5V", "A", "B", "GND"]
_SRV = ["S", "V", "G"]
SRV_SIZE = 0.8                 # the board minimum; 0.7 failed min_text_height


HDR_PINS = {
    # ------------------------------------------------------------- power
    "JP22": hp("L", "VIN SELECT", ["JACK", "VIN", "PD"]),
    "JP23": hp("T", "LOGIC SRC", ["+5VP", "+5V", "USB"]),
    # -------------------------------------------------------- programmer
    "J13": hp("LR", "AVR ISP", _ISP),
    "J14": hp("LR", "32U4 ISP", _ISP, nudge=(-8.0, -2.6)),
    "JP3": hp("ROWR", "ISP ENABLE", ["SCK", "MOSI", "MISO", "RST"]),
    "JP4": hp("ROWR", "UART ENABLE", ["TXD", "RXD"]),
    # --------------------------------------------------------- mcu core
    "J1": hp("T", "PORT 1", ["P1.0", "P1.1", "P1.2", "P1.3", "P1.4",
                             "P1.5 MOSI", "P1.6 MISO", "P1.7 SCK"]),
    "J2": hp("T", "PORT 0", ["P0.%d" % i for i in range(8)]),
    "J3": hp("T", "PORT 3", ["P3.0 RXD", "P3.1 TXD", "P3.2", "P3.3",
                             "P3.4", "P3.5", "P3.6", "P3.7"]),
    "J5": hp("T", "PORT 2", ["P2.%d" % i for i in range(8)]),
    "J6": hp("T", "BUS CTRL", ["PSEN", "ALE"]),
    # --------------------------------------------------------- displays
    "J15": hp("R", "LCD DATA", ["D%d" % i for i in range(8)]),
    "J16": hp("R", "LCD CTRL", ["RS", "RW", "E"]),
    "J17": hp("R", "SEGMENTS", ["A", "B", "C", "D", "E", "F", "G", "DP"]),
    "J18": hp("R", "DIGITS", ["DIG1", "DIG2", "DIG3", "DIG4"]),
    # ----------------------------------------------------------- keypad
    "J23": hp("T", "KEYPAD", ["ROW1", "ROW2", "ROW3", "ROW4",
                              "COL1", "COL2", "COL3", "COL4"]),
    # --------------------------------------------------------- user i/o
    "J19": hp("T", "LED BANK", ["LED%d" % i for i in range(8)]),
    "J20": hp("T", "DIP SWITCH", ["SW%d" % i for i in range(8)]),
    "J21": hp("T", "BUZZER", ["BUZZ", "GND"]),
    "J22": hp("T", "INT BUTTONS", ["INT0", "INT1"]),
    # ----------------------------------------------------- analog / adc
    "J25": hp("T", "ADC SPI", ["SCK", "MISO", "MOSI", "*CS"]),
    "J26": hp("T", "ADC INPUTS", ["AIN%d" % i for i in range(8)]),
    # ---------------------------------------------------------- sensors
    "J30": hp("T", "I2C EXPANSION", ["+3V3", "SDA", "SCL", "GND"]),
    # ----------------------------------------------------- external i/o
    "J40": hp("T", "ENCODER 1", _ENC),
    "J41": hp("T", "ENCODER 2", _ENC),
    "J42": hp("T", "HC-SR04", ["+5V", "TRIG", "ECHO", "GND"]),
    "J43": hp("T", "SENSOR PORT",
              ["+5V", "+3V3", "AIN0", "AIN1", "DIO", "GND"]),
    # ------------------------------------------- relays, motors, servos
    # The relay terminals have the relay body on one side and the board
    # edge on the other, so the names go in the 5 mm channel between them
    # and the RELAY 1 / RELAY 2 captions sit under the relays themselves.
    "J31": hp("L", None, ["NO", "NC", "COM"], size=0.8),
    "J32": hp("L", None, ["NO", "NC", "COM"], size=0.8),
    "J33": hp("T", "MOTOR A", ["A1", "A2"]),
    "J34": hp("T", "MOTOR B", ["B1", "B2"]),
    "J35": hp("T", "SRV1", _SRV, size=SRV_SIZE),
    "J36": hp("T", "SRV2", _SRV, size=SRV_SIZE),
    "J37": hp("T", "SRV3", _SRV, size=SRV_SIZE),
    "J38": hp("T", "SRV4", _SRV, size=SRV_SIZE),
    "J39": hp("T", "AUX OUTPUTS",
              ["AUX1", "AUX2", "AUX3", "AUX4", "AUX5", "AUX6",
               "RLY_V", "GND"]),
}


def _pin_pads(bd, ref):
    """(pin, x, y) for the numbered pads of a header, in pin order."""
    out = []
    for p in bd.fps[ref].Pads():
        n = p.GetNumber()
        if not n.isdigit():
            continue
        q = p.GetPosition()
        out.append((int(n), tomm(q.x) - bd.ox, tomm(q.y) - bd.oy))
    out.sort()
    return out


def pin_legend(bd, ref):
    """Silk for one connector: a name beside every pin, plus a title.

    Returns (texts, rects).  `texts` are kwargs for bd.text, `rects` are
    what the flow has to keep clear - the two come from one place because
    placement runs long before the silkscreen is drawn.
    """
    side, title, names, size, nudge = HDR_PINS[ref]
    x0, y0, x1, y1 = bd.bbox(ref)
    pads = _pin_pads(bd, ref)
    run = max(len(n) for n in names if n) * size * 0.95 + 0.8
    thk = size * 1.6
    texts, rects = [], []

    def put(txt, x, y, rot, hj, sz, bold=False):
        texts.append(dict(txt=txt, p=(x, y), size=sz,
                          thick=PIN_TITLE_THICK if bold else PIN_THICK,
                          rot=rot, hjust=hj, bold=bold))

    def column(idxs, ax, flat_hj):
        for i in idxs:
            if i >= len(names) or not names[i] or i >= len(pads):
                continue
            put(names[i], ax, pads[i][2], 0, flat_hj, size)

    if side in ("T", "B"):
        up = side == "T"
        ay = y0 - PIN_GAP if up else y1 + PIN_GAP
        for i, name in enumerate(names):
            if not name or i >= len(pads):
                continue
            put(name, pads[i][1], ay, 90, -1 if up else 1, size)
        rects.append((x0, ay - run, x1, y0) if up else (x0, y1, x1, ay + run))
        ty = ay - run - 1.0 if up else ay + run + 1.0
        tx, thj = (x0 + x1) / 2.0, 0
    elif side in ("L", "R"):
        left = side == "L"
        ax = x0 - PIN_GAP if left else x1 + PIN_GAP
        column(range(len(names)), ax, 1 if left else -1)
        rects.append((ax - run, y0 - thk, x0, y1 + thk) if left
                     else (x1, y0 - thk, ax + run, y1 + thk))
        ty = y0 - 1.0 - PIN_TITLE * 0.8
        tx, thj = (x0 + x1) / 2.0, 0
    elif side == "LR":
        column(range(0, len(names), 2), x0 - PIN_GAP, 1)
        column(range(1, len(names), 2), x1 + PIN_GAP, -1)
        rects.append((x0 - PIN_GAP - run, y0 - thk, x0, y1 + thk))
        rects.append((x1, y0 - thk, x1 + PIN_GAP + run, y1 + thk))
        ty = y0 - 1.0 - PIN_TITLE * 0.8
        tx, thj = (x0 + x1) / 2.0, 0
    elif side == "ROWR":
        ax = x1 + PIN_GAP
        for row, name in enumerate(names):
            i = row * 2
            if not name or i >= len(pads):
                continue
            put(name, ax, pads[i][2], 0, -1, size)
        rects.append((x1, y0 - thk, ax + run, y1 + thk))
        ty = y0 - 1.0 - PIN_TITLE * 0.8
        tx, thj = (x0 + x1) / 2.0, 0
    else:
        raise ValueError("unknown pin-legend side: " + side)

    if title:
        tx += nudge[0]
        ty += nudge[1]
        put(title, tx, ty, 0, thj, PIN_TITLE, bold=True)
        trun = len(title) * PIN_TITLE * 0.95 + 0.8
        tthk = PIN_TITLE * 1.6 + 0.8
        lo = tx if thj == -1 else (tx - trun if thj == 1 else tx - trun / 2.0)
        rects.append((lo - 0.3, ty - tthk / 2.0,
                      lo + trun + 0.3, ty + tthk / 2.0))
    return texts, rects


def pin_rects(bd, ref):
    return pin_legend(bd, ref)[1]


# Clusters dragged by hand in Pcbnew, as the offsets they were dragged by.
# The generator is the source of truth for this board, so an edit made in
# the editor is written back here rather than left in the .kicad_pcb, where
# the next run of this script would wipe it.  Offsets rather than absolute
# positions, so a cluster keeps its nudge if its module is ever re-laid.
HAND_MOVES = [
    (0.241, -3.438,                       # LED bank and friends, up a little
     "RN2 RN4 SW3 SW4 SW5 JP8 JP10 D5-D12 R37-R44 R45-R49 "
     "J19 J20 J21 J22 BZ1 Q7 C25 C26"),
    (3.383, -8.944,                       # external I/O passives, up and right
     "R150-R164 C150-C154"),
    (2.802, -3.663, "J40 J41 J42 J43 U32"),
    (1.353, -7.745, "BT1"),
]


def hand_refs(spec):
    """"D5-D12 J19" -> every reference it names."""
    out = []
    for tok in spec.split():
        m = re.match(r"^([A-Za-z]+)(\d+)-\1?(\d+)$", tok)
        if m:
            out += ["%s%d" % (m.group(1), i)
                    for i in range(int(m.group(2)), int(m.group(3)) + 1)]
        else:
            out.append(tok)
    return out


# Designators sited by hand are given in board coordinates, so they have to
# be carried along by the same offset as the part they belong to.
HAND_DELTA = dict((r, (dx, dy)) for dx, dy, spec in HAND_MOVES
                  for r in hand_refs(spec))


# The sixth slot of the bus grid has no bus block in it - five fit, not six -
# which leaves the largest clear rectangle inside any module frame.
LOGO_AT = (183.25, 112.0)
LOGO_W = 25.5                             # 30 mm looked heavy beside the legends


def logo_box(cx=LOGO_AT[0], cy=LOGO_AT[1], w=LOGO_W):
    h = w * logo_yale.ASPECT
    return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def draw_logo(bd, cx=LOGO_AT[0], cy=LOGO_AT[1], w=LOGO_W, layer=None):
    """The Yale Engineering mark, as filled silkscreen polygons.

    gen/mklogo.py traced it from the artwork once; gen/logo_yale.py holds
    the result in a unit box, so nothing here needs the image.
    """
    layer = pcbnew.F_SilkS if layer is None else layer
    x0, y0, _, _ = logo_box(cx, cy, w)
    for poly in logo_yale.POLYS:
        pts = pcbnew.VECTOR_VECTOR2I()
        for px, py in poly:
            pts.append(bd.abs(x0 + px * w, y0 + py * w))
        sh = pcbnew.PCB_SHAPE(bd.b)
        sh.SetShape(pcbnew.SHAPE_T_POLY)
        sh.SetPolyPoints(pts)
        sh.SetLayer(layer)
        sh.SetFilled(True)
        sh.SetWidth(0)
        bd.b.Add(sh)
    return len(logo_yale.POLYS)


# Silk that is not a PORT_LABELS caption but still needs its own space.
EXTRA_KEEPOUTS = [
    (259.0, 219.8, 267.5, 223.2),     # RELAY 1 caption, under K1
    (259.0, 243.8, 267.5, 247.2),     # RELAY 2, under K2
    (229.0, 89.0, 297.0, 127.0),      # board title block
    tuple(v + d for v, d in zip(logo_box(), (-1.5, -1.5, 1.5, 1.5))),
    # JP20/JP21 name their function on one side and need the other side
    # for their designators, so nothing flows into that strip.
    (47.5, 11.0, 51.5, 20.0),
    # SW2 is a 6 mm button with a caption above it, so its own designator
    # has to go below; a flowed 0805 landing there pushes its designator
    # sideways onto SW2's.
    (125.0, 34.0, 136.0, 37.6),
]


def place(bd, comps):
    pl = Placer(bd)
    P, A, E = pl.pad, pl.at, pl.edge
    for r in EXTRA_KEEPOUTS:
        pl.keepout(r)

    # Where each symbol sits on its sheet.  A netlist cannot say that a
    # 100 nF cap belongs to U4 - both its pins are on rails - but the
    # schematic can, because that is where it is drawn.
    sch = netparse.sheet_positions(
        sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))))

    def target(ref):
        here = sch.get(ref)
        if here is None:
            return None
        sheet = comps[ref]["sheet"]
        near = []
        for r in pl.placed:
            there = sch.get(r)
            if there is None or comps.get(r, {}).get("sheet") != sheet:
                continue
            near.append((math.hypot(there[0] - here[0], there[1] - here[1]), r))
        if not near:
            return None
        near.sort()
        tx = ty = tot = 0.0
        for d, r in near[:3]:
            x0, y0, x1, y1 = bd.bbox(r)
            wt = 1.0 / (d + 5.0)
            tx += wt * (x0 + x1) / 2.0
            ty += wt * (y0 + y1) / 2.0
            tot += wt
        return (tx / tot, ty / tot)

    def F(refs, box):
        """Flow leftovers, keeping clear of everything drawn later.

        Silkscreen comes after placement, so each caption - and the strip
        above every part where its reference designator goes - has to be
        reserved before the leftovers land on it.
        """
        for ref, txt, dx, dy, hj, rot in PORT_LABELS:
            if ref in pl.placed:
                pl.keepout(label_rect(bd, ref, txt, dx, dy, hj, rot))
        for ref in HDR_PINS:
            if ref in pl.placed:
                for r in pin_rects(bd, ref):
                    pl.keepout(r)
        for ref in sorted(pl.placed):
            x0, y0, x1, y1 = bd.bbox(ref)
            cx = (x0 + x1) / 2.0
            pl.keepout((cx - 2.0, y0 - 2.2, cx + 2.0, y0 - 0.2))
            pl.keepout((cx - 2.0, y1 + 0.2, cx + 2.0, y1 + 2.2))
            if ref in KEYS:                      # keypad legend, to the left
                cy = (y0 + y1) / 2.0
                pl.keepout((x0 - 4.8, cy - 1.8, x0 - 0.4, cy + 1.8))
            if ref in LED_DIGITS or ref == "SW3":
                w = 2.2 if ref == "SW3" else 1.2
                pl.keepout((cx - w, y0 - 3.6, cx + w, y0 - 1.0))
        return pl.flow(refs, box, target=target)

    frames = dict((m[0], m[1:5]) for m in MODULES)

    def FR(key, inset=3.0):
        """The inside of a module frame - where leftovers may land."""
        x0, y0, x1, y1 = frames[key]
        return (x0 + inset, y0 + inset, x1 - inset, y1 - inset)
    by_sheet = {}
    for ref, c in comps.items():
        by_sheet.setdefault(c["sheet"], []).append(ref)

    def rest(*sheets):
        out = []
        for s in sheets:
            out += sorted((r for r in by_sheet.get(s, [])
                           if not r.startswith("MH")), key=_refkey)
        return out

    # Mounting holes first: they are obstacles for everything that flows.
    for i, (x, y) in enumerate(MOUNT):
        A("MH%d" % (i + 1), x, y)

    # ============================================= POWER INPUT AND RAILS
    E("J4", "L", 20.0, rot=270)          # USB-C PD inlet, opening left
    E("J8", "L", 46.0, rot=0)            # barrel jack, opening left
    A("U10", 28.0, 15.0)                 # CYPD3177 PD sink
    A("C101", 21.0, 15.0)
    A("C102", 35.0, 15.0)
    A("D101", 16.0, 29.0)                # VBUS TVS
    A("JP20", 44.0, 13.0, 90)            # PD voltage select
    A("JP21", 44.0, 18.0, 90)
    A("R113", 54.0, 13.0)                # 0R VDC_OUT link
    A("Q1", 26.0, 48.0)                  # reverse-polarity FET on the jack
    A("D102", 34.0, 48.0)
    A("C107", 46.0, 43.5)                # jack bulk, radial
    A("U11", 66.0, 15.0)                 # TPS54340 buck
    A("L1", 80.0, 15.0)
    A("D103", 72.0, 23.0)                # catch diode, tight to U11 and L1
    A("C110", 60.0, 31.5)                # input bulk, radial
    A("C111", 70.0, 31.5)
    A("C112", 75.0, 31.5)
    A("C113", 80.0, 31.5)
    A("C116", 90.0, 14.0)                # output bulk
    A("C117", 90.0, 19.0)
    A("C118", 95.0, 14.0)
    A("C119", 95.0, 19.0)
    A("C120", 105.0, 17.0)               # output bulk, radial
    A("F10", 90.0, 29.0)                 # logic branch PPTC
    A("U12", 62.0, 45.0)                 # AP2112K 3V3
    A("C123", 55.0, 45.0)
    A("C124", 69.0, 45.0)
    A("D104", 100.0, 29.0)
    A("R126", 100.0, 36.5)
    A("D105", 108.0, 29.0)
    A("R127", 108.0, 36.5)
    for i, ref in enumerate(["J9", "J10", "J11", "J12"]):
        P(ref, 1, 60.0 + i * 16.0, 54.0, 90)      # rail breakouts, 1x4
    for i, ref in enumerate(["TP1", "TP2", "TP3", "TP4"]):
        A(ref, 60.0 + i * 16.0, 60.0)
    A("JP22", 54.8, 56.4)                # VIN select, names down its left
    A("JP23", 24.0, 59.0, 90)            # logic source select
    F(rest("Power Inlets: PD and Jack", "5V/3A Buck and Logic Rails"),
      FR("power"))

    # ==================================================== USB PROGRAMMER
    E("J7", "T", 160.0, rot=180)         # USB-C data, opening up
    A("U4", 142.0, 26.0)                 # ATmega32U4
    A("Y2", 141.6, 37.0)                 # XTAL1/2 are U4.16/17, bottom edge
    # Load caps just outboard of each crystal pad.  Below Y2 is where the
    # 32U4 ISP header's pin names go, so they go beside it instead.
    A("C20", 132.0, 38.0)
    A("C21", 151.0, 37.0)
    A("F1", 172.0, 13.0)
    A("R3", 167.0, 18.0)
    A("R4", 171.0, 18.0)
    A("SW2", 128.0, 30.0)                # bridge reset
    A("JP3", 183.0, 30.0)                # ISP enable, 2x4
    A("JP4", 183.0, 44.0)                # UART enable, 2x2
    P("J13", 1, 164.0, 42.0, 0)          # AVR ISP 2x3 to the AT89S52
    P("J14", 1, 134.0, 42.0, 0)          # 32U4 ISP, under U4
    A("Q2", 134.0, 56.0)
    A("D2", 150.0, 56.0)
    A("D3", 158.0, 56.0)
    A("D4", 166.0, 56.0)
    F(rest("USB-C Programmer and Console"), FR("usbprog"))

    # ========================================================= DISPLAYS
    # The LCD gets the top of the bay to itself.  Its footprint is the whole
    # 80 x 36 mm module, so everything else is placed below y = 46 and the
    # flow treats the module as the obstacle it physically is.
    P("LCD1", 1, 216.0, 10.0, 0)         # pin 1 of the 1x16; body 208..288
    A("DS1", 240.0, 58.0, 90)            # 4-digit 7-segment
    P("J17", 1, 272.0, 49.0, 0)          # SEG A-DP
    P("J18", 1, 282.0, 49.0, 0)          # DIG 1-4
    A("U5", 220.0, 80.0)                 # segment sink array
    A("C24", 219.0, 89.0)                # under U5, clear of the title block
    A("Q3", 238.0, 78.0)                 # digit drivers, in display order
    A("Q4", 246.0, 78.0)
    A("Q5", 254.0, 78.0)
    A("Q6", 262.0, 78.0)
    A("RV1", 280.0, 80.0)                # LCD contrast
    A("JP5", 229.3, 76.6)                # R/W tied low
    A("JP6", 267.3, 72.1)                # LCD power
    A("JP7", 291.0, 62.0, 90)            # backlight, clear of J17's names
    P("J15", 1, 212.0, 96.0, 0)          # LCD D0-D7
    P("J16", 1, 222.0, 96.0, 0)          # RS RW E
    F(rest("Displays"), FR("display"))

    # ====================================================== AT89S52 CORE
    P("U1", 1, 28.0, 86.0, 90)           # DIP-40 socket, pin 1 top left
    A("Y1", 72.0, 93.5)                  # directly below XTAL1/XTAL2
    A("C4", 61.0, 93.5)                  # load caps, one beside each end of
    A("C5", 83.0, 93.5)                  # Y1; below it is J2's name band
    A("C1", 84.0, 74.0)                  # VCC decoupling
    A("C2", 90.0, 91.0)                  # board bulk, radial
    A("SW1", 12.0, 84.0)                 # reset
    A("JP1", 92.0, 78.0, 90)             # EA
    A("R2", 92.0, 84.0)
    A("RN1", 40.0, 100.0)                # port 0 pull-ups, low nibble
    A("RN3", 48.0, 100.0)                # ... and high nibble
    A("J6", 90.0, 108.0, 90)             # PSEN / ALE, clear of J2's names
    # 16 mm between the rows: each one names its eight pins in the gap
    # above itself, and P3.0 RXD is the longest of those names.
    for ref, x, y in (("J1", 10.0, 106.0), ("J3", 10.0, 122.0),
                      ("J2", 56.0, 106.0), ("J5", 56.0, 122.0)):
        P(ref, 1, x, y, 90)              # 1x8 port breakouts
    F(rest("MCU Core"), FR("mcu"))

    # ================================================ PORT BUS SELECTORS
    for (title, ref2, ref1, sigs), (x, y) in zip(BUS_BLOCKS, BUS_AT):
        P(ref2, 1, x, y, HDR_ROT)                # 2x8: P0 on top, block below
        P(ref1, 1, x, y + 5.08, HDR_ROT)         # 1x8: P2

    # ================================================ SIGNAL PATCH MATRIX
    for ref, (x, y) in PATCH_AT.items():
        P(ref, 1, x, y, HDR_ROT)

    # =========================================================== KEYPAD
    for i, ref in enumerate("SW%d" % n for n in range(6, 22)):
        A(ref, 147.0 + (i % 4) * 15.0, 154.0 + (i // 4) * 12.0)
    P("J23", 1, 140.0, 147.0, 90)        # row/col names above it
    F(rest("4x4 Keypad"), FR("keypad"))

    # ========================================================= USER I/O
    A("SW3", 216.0, 164.0)               # 8-way DIP switch
    A("RN2", 240.0, 144.0)               # DIP switch pull-ups, low nibble
    A("RN4", 248.0, 144.0)               # ... and high nibble
    # The LED digits are read far more often than the resistors are, so
    # the series resistors and the bank's power jumper sit in their own
    # row well above them and leave the numbers a clear strip.
    A("JP8", 225.5, 152.0, 90)           # LED bank power
    for i in range(8):
        A("R%d" % (37 + i), 232.0 + i * 7.5, 152.0)
        A("D%d" % (5 + i), 232.0 + i * 7.5, 162.0)
    A("SW4", 220.0, 188.0)               # INT0
    A("SW5", 240.0, 188.0)               # INT1
    A("BZ1", 272.0, 188.0)
    A("Q7", 258.0, 188.0)
    P("J19", 1, 232.0, 176.0, 90)        # LED bank breakout
    P("J20", 1, 262.0, 176.0, 90)        # DIP switch breakout
    A("JP10", 281.3, 188.1)              # buzzer power
    A("J21", 290.0, 188.0, 90)           # buzzer
    A("J22", 290.0, 176.0, 90)           # INT buttons
    F(rest("LEDs, Switches, Buzzer"), FR("userio"))

    # ============================================ ADC, DAC, ANALOG SENSORS
    A("U6", 18.0, 212.0)                 # MCP3208
    A("RV2", 34.0, 226.0)                # ADC demo trimmer
    A("U23", 48.0, 212.0)                # MCP4922
    A("U24", 48.0, 228.0)                # MCP6002 buffers
    A("TH1", 66.0, 240.0)                # NTC
    A("Q30", 72.0, 252.0)                # phototransistor
    A("JP11", 7.3, 225.6)                # ADC power
    A("JP12", 25.8, 237.6)               # trimmer to CH0
    P("J25", 1, 8.0, 240.0, 90)          # ADC SPI breakout
    P("J26", 1, 8.0, 253.0, 90)          # AIN0-7 breakout
    F(rest("Analog / ADC", "Analog Out and Sensors"), FR("analog"))

    # ======================================================= I2C SENSORS
    A("U20", 92.0, 212.0)                # LM75B
    A("U22", 112.0, 212.0)               # LSM6DSO
    A("Q20", 92.0, 224.0)                # level shifter
    A("Q21", 98.0, 224.0)
    A("U21", 96.0, 240.0)                # DS3231M
    A("C131", 102.0, 248.0)              # clear of J30's pin names
    A("BT1", 126.0, 240.0)               # CR2032 holder
    P("J30", 1, 86.0, 257.0, 90)         # I2C expansion
    F(rest("I2C Sensors"), FR("sensors"))

    # ====================================================== EXTERNAL I/O
    A("U32", 161.0, 257.0)               # IR receiver, looking off the edge
    P("J42", 1, 174.0, 257.0, 90)        # HC-SR04
    P("J43", 1, 192.0, 257.0, 90)        # general sensor port
    P("J40", 1, 160.0, 238.0, 90)        # encoder 1
    P("J41", 1, 186.0, 238.0, 90)        # encoder 2
    F(rest("External I/O"), (159.0, 203.0, 211.0, 228.0))

    # ============================================ RELAYS, MOTORS, SERVOS
    A("U30", 228.0, 210.0)               # TBD62083 sink array
    A("U31", 228.0, 232.0)               # DRV8833
    A("F11", 240.0, 213.0)
    A("F12", 222.0, 222.0)
    A("F13", 222.0, 244.0)
    A("D110", 240.0, 206.5)
    A("D111", 247.5, 206.5)
    A("C140", 240.0, 232.0)              # motor bulk, radial, beside U31
    A("C145", 230.0, 243.0)              # servo bulk, clear of J39's names
    P("K1", 1, 262.0, 210.0, 90)         # relay 1, contacts facing right
    P("K2", 1, 262.0, 234.0, 90)         # relay 2
    # MKDS wire entry faces +y at rot 0, so the terminals face off-board
    # at rot 90 on the right edge and rot 0 on the bottom edge.
    # 5 mm of channel between the relay body and the terminal block is
    # just enough for NO / NC / COM to be written beside the right holes.
    P("J31", 1, 293.3, 215.0, 90)        # relay 1 out, screw terminal
    P("J32", 1, 293.3, 239.0, 90)        # relay 2 out
    P("J33", 1, 265.0, 258.0, 0)         # motor A
    P("J34", 1, 280.0, 258.0, 0)         # motor B
    for i, ref in enumerate(["J35", "J36", "J37", "J38"]):
        P(ref, 1, 220.0 + i * 10.0, 257.5, 90)    # servo ports
    # The AUX bus sits directly above the servo ports, so it moves up far
    # enough for both to name their pins in the gap above themselves.
    P("J39", 1, 237.0, 249.0, 90)        # AUX sink breakout
    F(rest("Relays, H-Bridge, Servos"), FR("act"))

    # Two slots per relay with a bridge left for the COM track.  The G5LE's
    # COM pin sits on the coil side of the package, so a single slot across
    # the body cannot separate the two sides; a pair of slots lengthens the
    # creepage path instead of pretending to break it.
    for cy in (210.0, 234.0):
        SLOTS.append((272.0, cy - 7.5, cy - 3.0))
        SLOTS.append((272.0, cy + 3.0, cy + 7.5))

    # Last, so a hand move wins over both the pinned placements and the
    # flow.  Everything drawn from a footprint position - pin names, LED
    # digits, designators - follows, because all of that is computed later.
    for dx, dy, spec in HAND_MOVES:
        for ref in hand_refs(spec):
            fp = bd.fps[ref]
            at = fp.GetPosition()
            bd.put(ref, tomm(at.x) - bd.ox + dx, tomm(at.y) - bd.oy + dy,
                   fp.GetOrientationDegrees())

    return pl


# --------------------------------------------------------------- silkscreen
# Module frames are drawn as broken lines: the title and the note sit *on*
# the top line, and every mounting hole, edge connector or part that has to
# cross a frame opens a gap in it.  Nothing is drawn over anything.
FRAME_GAPS = {
    ("power", "L"): [(11.0, 54.0)],      # J4 and J8 hang off the left edge
    ("usbprog", "T"): [(151.0, 169.0)],  # J7 hangs off the top edge
    ("act", "B"): [(258.0, 289.0)],      # motor terminals cross the bottom
    ("act", "R"): [(201.5, 218.5), (225.5, 242.5)],
                                     # J31/J32 cross the right edge
}
# Three global fiducials for the pick-and-place camera: 1 mm copper dot in a
# 2 mm mask window, as asymmetric a triangle as the corners allow.  Each spot
# is at least 6 mm in from the edge and 2.5 mm from any pad, track, silk or
# courtyard, found by scanning the finished layout (gen/fidpatch.py keeps the
# routed board in step).  The top-right corner is under the LCD, so the third
# mark sits at bottom-right instead.
FIDUCIAL_FP = "Fiducial:Fiducial_1mm_Mask2mm"
FIDUCIALS = [("FID1", 12.0, 6.5), ("FID2", 12.5, 259.0), ("FID3", 294.0, 252.5)]
FID_CLEAR = 1.0        # pour stays this far off the dot: outside the mask window


def mark_fiducial(fp):
    """Board-only: no symbol, not in the BOM, not in the placement file."""
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    fp.Reference().SetVisible(False)
    for p in fp.Pads():
        p.SetLocalClearance(pcbnew.FromMM(FID_CLEAR))


def fiducials(bd):
    for ref, x, y in FIDUCIALS:
        fp = bd.add(ref, FIDUCIAL_FP, "Fiducial")
        bd.put(ref, x, y)
        mark_fiducial(fp)
    return len(FIDUCIALS)


MOUNT_R = 3.6                            # 6 mm pad + silk clearance


def tw(txt, size):
    """Stroke-font width, near enough for reserving a gap."""
    return len(txt) * size * 0.82


def _cut(segs, gaps):
    for g0, g1 in gaps:
        out = []
        for a, b in segs:
            if g1 <= a or g0 >= b:
                out.append((a, b))
                continue
            if a < g0:
                out.append((a, g0))
            if g1 < b:
                out.append((g1, b))
        segs = out
    return segs


def _mount_gaps(along0, along1, across, horizontal):
    gaps = []
    for mx, my in MOUNT:
        a, c = (mx, my) if horizontal else (my, mx)
        if abs(c - across) < MOUNT_R and along0 - MOUNT_R < a < along1 + MOUNT_R:
            gaps.append((a - MOUNT_R, a + MOUNT_R))
    return gaps


def hline(bd, y, x0, x1, gaps=(), layer=None, w=0.2):
    gaps = list(gaps) + _mount_gaps(x0, x1, y, True)
    for a, b in _cut([(x0, x1)], gaps):
        if b - a > 0.4:
            bd.seg((a, y), (b, y), SILK if layer is None else layer, w)


def vline(bd, x, y0, y1, gaps=(), layer=None, w=0.2):
    gaps = list(gaps) + _mount_gaps(y0, y1, x, False)
    for a, b in _cut([(y0, y1)], gaps):
        if b - a > 0.4:
            bd.seg((x, a), (x, b), SILK if layer is None else layer, w)


def _box_mm(bd, item, grow=0.5):
    """An item's bounding box in board millimetres."""
    bb = item.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()) - bd.ox - grow,
            pcbnew.ToMM(bb.GetTop()) - bd.oy - grow,
            pcbnew.ToMM(bb.GetRight()) - bd.ox + grow,
            pcbnew.ToMM(bb.GetBottom()) - bd.oy + grow)


def silkscreen(bd):
    """Module frames, with the caption sitting in a gap in the top line."""
    for key, x0, y0, x1, y1, title, note in MODULES:
        tx, nx = x0 + 3.0, x1 - 3.0
        for mx, my in MOUNT:                      # keep clear of the holes
            if abs(my - y0) < MOUNT_R + 1.0:
                if x0 - 2.0 < mx < x0 + 20.0:
                    tx = max(tx, mx + MOUNT_R + 1.0)
                if x1 - 20.0 < mx < x1 + 2.0:
                    nx = min(nx, mx - MOUNT_R - 1.0)
        t = bd.text(title, (tx, y0), SILK, size=1.8, thick=0.28,
                    hjust=-1, bold=True)
        n = bd.text(note, (nx, y0), SILK, size=1.1, thick=0.17, hjust=1)
        gaps = FRAME_GAPS.get((key, "T"), []) + [
            (_box_mm(bd, t)[0], _box_mm(bd, t)[2]),
            (_box_mm(bd, n)[0], _box_mm(bd, n)[2])]
        hline(bd, y0, x0, x1, gaps)
        hline(bd, y1, x0, x1, FRAME_GAPS.get((key, "B"), []))
        vline(bd, x0, y0, y1, FRAME_GAPS.get((key, "L"), []))
        vline(bd, x1, y0, y1, FRAME_GAPS.get((key, "R"), []))

    title_block(bd)
    draw_logo(bd)


# The display bay runs out of parts below the LCD breakouts, which leaves
# the largest clear rectangle on the board - 68 x 38 mm.  That is where the
# title goes, boxed and large enough to read across a bench.
TITLE_BOX = (230.0, 90.0, 296.0, 126.0)


def title_block(bd):
    x0, y0, x1, y1 = TITLE_BOX
    cx = (x0 + x1) / 2.0
    bd.rect((x0, y0), (x1, y1), SILK, 0.3)
    bd.text("8051", (cx, y0 + 10.0), SILK, size=9.0, thick=1.3, bold=True)
    bd.text("DEVELOPMENT BOARD", (cx, y0 + 22.5), SILK,
            size=3.4, thick=0.55, bold=True)
    hline(bd, y0 + 26.5, x0 + 2.0, x1 - 2.0)
    bd.text("AT89S52", (x0 + 3.5, y0 + 31.5), SILK,
            size=2.4, thick=0.38, hjust=-1)
    bd.text("V2", (cx, y0 + 31.5), SILK, size=2.4, thick=0.38)
    bd.text("REV B", (x1 - 3.5, y0 + 31.5), SILK,
            size=2.4, thick=0.38, hjust=1)


def bus_boxes(bd):
    """One outline around each 2x8 + 1x8 pair.

    The two stock footprints butt at exactly 0.1 in so the three rows read as
    a single field; their own outlines would overlap, so they are dropped and
    replaced by one box around the pair.
    """
    for _, ref2, ref1, _ in BUS_BLOCKS:
        xs, ys = [], []
        for r in (ref2, ref1):
            bd.clear_silk(r)
            bd.fps[r].Reference().SetVisible(False)
            x0, y0, x1, y1 = bd.bbox(r)
            xs += [x0, x1]
            ys += [y0, y1]
        bd.rect((min(xs) - 0.3, min(ys) - 0.3),
                (max(xs) + 0.3, max(ys) + 0.3), SILK, 0.15)


def bus_legends(bd):
    """Name every pin of every jumper field on the silk.

    An unlabelled jumper matrix is unusable, so the names come straight from
    the tables the schematic itself is generated from.
    """
    for (title, ref2, ref1, sigs), (x, y) in zip(BUS_BLOCKS, BUS_AT):
        left = x - 7 * 2.54
        # 1.2, not 1.4: three blocks across a 92 mm bay only clear each
        # other if the longest title stays inside its own column.
        bd.text("%s/%s  %s" % (ref2, ref1[2:], title), (left, y - 11.0),
                SILK, size=1.2, thick=0.19, hjust=-1, bold=True)
        for col, name in enumerate(sigs):
            cx = x - col * 2.54
            bd.text(name, (cx, y - 3.4), SILK, size=1.0, thick=0.15,
                    rot=90, hjust=-1)
            bd.text("%d" % col, (cx, y + 8.8), SILK, size=1.0, thick=0.15)
        for dy, lab in ((0.0, "P0"), (2.54, "BLK"), (5.08, "P2")):
            bd.text(lab, (x + 3.6, y + dy), SILK, size=1.1, thick=0.17,
                    hjust=-1)

    for ref, kind, title, rows in MATRIX:
        x, y = PATCH_AT[ref]
        if kind == "pairwise":
            cols = list(rows)
        else:
            cols = []
            for node, cands in rows:
                cols += [(node, c) for c in cands]
        # Centred on the block it names, not hung off its left-hand pin:
        # a caption that starts over pin 7 and runs past pin 0 reads as the
        # name of whatever is to the right of it.
        bd.text("%s  %s" % (ref, PATCH_TITLES.get(ref, title)),
                (x - (len(cols) - 1) * 2.54 / 2.0, y - 13.0),
                SILK, size=1.2, thick=0.19, bold=True)
        for col, (a, b) in enumerate(cols):
            cx = x - col * 2.54
            bd.text(a, (cx, y - 2.4), SILK, size=0.9, thick=0.14,
                    rot=90, hjust=-1)
            bd.text(b, (cx, y + 5.0), SILK, size=0.9, thick=0.14,
                    rot=90, hjust=1)



def legends(bd):
    for ref, ch in KEYS.items():
        x0, y0, x1, y1 = bd.bbox(ref)
        bd.text(ch, (x0 - 2.2, (y0 + y1) / 2.0), SILK, size=2.2, thick=0.38,
                bold=True)
    for i in range(8):
        x0, y0, x1, y1 = bd.bbox("D%d" % (5 + i))
        bd.text(str(i), ((x0 + x1) / 2.0, y0 - 2.2), SILK, size=1.2, thick=0.18)
    x0, y0, x1, y1 = bd.bbox("SW3")
    bd.text("ON", ((x0 + x1) / 2.0, y0 - 2.2), SILK, size=1.2, thick=0.2)
    for ref, txt, dx, dy, hj, rot in PORT_LABELS:
        if ref not in bd.fps:
            continue
        x0, y0, x1, y1 = bd.bbox(ref)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        bd.text(txt, (cx + dx, cy + dy), SILK, size=1.1, thick=0.17,
                hjust=hj, rot=rot)

    # A name beside every pin of every connector a wire goes into.
    for ref in sorted(HDR_PINS, key=_refkey):
        if ref not in bd.fps:
            continue
        for t in pin_legend(bd, ref)[0]:
            bd.text(t["txt"], t["p"], SILK, size=t["size"],
                    thick=t["thick"], rot=t["rot"], hjust=t["hjust"],
                    bold=t["bold"])

    # Ratings worth having in copper, next to the thing they limit.  The
    # relay captions go under the relays: the channel beside the terminal
    # blocks is spoken for by NO / NC / COM.
    bd.text("RELAY 1", (259.2, 221.5), SILK, size=1.2, thick=0.18, hjust=-1)
    bd.text("RELAY 2", (259.2, 245.5), SILK, size=1.2, thick=0.18, hjust=-1)
    bd.text("30 V DC / 24 V AC MAX  -  NOT FOR MAINS", (296.0, 197.0), CMT,
            size=1.6, thick=0.25, hjust=1)
    # The reference designator defaults to just above the courtyard, which
    # is exactly where these captions go; push it to the far side.
    REF_AT = {"J33": (275.0, 256.0, 90.0), "J34": (275.0, 261.0, 90.0),
              "J31": (292.0, 219.6, 0.0), "J32": (292.0, 243.6, 0.0),
              "J22": (285.0, 176.0, 90.0),   # J21's title owns the row below
              "J23": (161.5, 147.0, 0.0),    # the keypad owns the row below
              "JP22": (54.8, 62.0, 0.0),
              "SW2": (134.0, 30.0, 90.0)}

    def ref_at(ref):
        rx, ry, ra = REF_AT[ref]
        dx, dy = HAND_DELTA.get(ref, (0.0, 0.0))
        r = bd.fps[ref].Reference()
        r.SetTextAngleDegrees(ra)
        r.SetPosition(bd.abs(rx + dx, ry + dy))

    # A connector that names its pins has its designator pushed to the far
    # side of the body, out of the band the names occupy.
    for ref in HDR_PINS:
        if ref not in bd.fps:
            continue
        if ref in REF_AT:
            ref_at(ref)
            continue
        side = HDR_PINS[ref][0]
        x0, y0, x1, y1 = bd.bbox(ref)
        r = bd.fps[ref].Reference()
        if side == "T":
            r.SetTextAngleDegrees(0.0)
            r.SetPosition(bd.abs((x0 + x1) / 2.0, y1 + 1.2))
        elif side == "B":
            r.SetTextAngleDegrees(0.0)
            r.SetPosition(bd.abs((x0 + x1) / 2.0, y0 - 1.2))
        elif side == "L":
            r.SetTextAngleDegrees(90.0)
            r.SetPosition(bd.abs(x1 + 1.2, (y0 + y1) / 2.0))
        elif side == "R":
            r.SetTextAngleDegrees(90.0)
            r.SetPosition(bd.abs(x0 - 1.2, (y0 + y1) / 2.0))
        else:                                    # LR, ROWR: both sides
            r.SetTextAngleDegrees(0.0)           # are spoken for
            r.SetPosition(bd.abs((x0 + x1) / 2.0, y1 + 1.2))
    for ref, txt, dx, dy, hj, rot in PORT_LABELS:
        if ref not in bd.fps:
            continue
        x0, y0, x1, y1 = bd.bbox(ref)
        r = bd.fps[ref].Reference()
        if ref in REF_AT:
            ref_at(ref)
            continue
        if rot or abs(dx) > abs(dy):
            r.SetTextAngleDegrees(90.0)
            x = x1 + 1.2 if dx < 0 else x0 - 1.2
            r.SetPosition(bd.abs(x, (y0 + y1) / 2.0))
        else:
            r.SetTextAngleDegrees(0.0)
            y = y1 + 1.2 if dy < 0 else y0 - 1.2
            r.SetPosition(bd.abs((x0 + x1) / 2.0, y))


def slots(bd):
    for x, y0, y1 in SLOTS:
        bd.rect((x - 1.0, y0), (x + 1.0, y1), EDGE, 0.1)


# -------------------------------------------------- fields and 3D models
# KiCad 10 ships no STEP for Fuse_1812_4532Metric; the 1812 resistor body is
# the same brick, and it makes the 3D view and the interference check whole.
MODEL_FIX = {
    "Fuse:Fuse_1812_4532Metric":
        "${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_1812_4532Metric.step",
}


def fix_models(bd, comps):
    n = 0
    for ref, fp in bd.fps.items():
        want = MODEL_FIX.get(comps.get(ref, {}).get("footprint"))
        if not want:
            continue
        models = fp.Models()
        models.clear()
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = want
        models.push_back(m)
        n += 1
    return n


# Fields worth carrying into the board itself, so the part number, the
# datasheet and the order link travel with the layout and the fab files.
CARRY = ["MPN", "Manufacturer", "DigiKey", "LCSC", "PartDesc", "Datasheet",
         "Order"]


# Symbol fields that map onto a footprint's own built-ins, or that KiCad adds
# for its own bookkeeping; parity does not expect these as custom fields.
SKIP_FIELDS = set(["Reference", "Value", "Footprint",
                   "Sheetname", "Sheetfile", "ki_keywords", "ki_fp_filters",
                   "ki_description"])


def copy_fields(bd, comps):
    n = 0
    for ref, fp in bd.fps.items():
        fl = comps.get(ref, {}).get("fields") or {}
        # Every custom field the symbol carries, empty ones included: the
        # schematic-parity check wants the field to exist on both sides.
        for name in sorted(set(CARRY) | set(fl)):
            if name in SKIP_FIELDS or name not in fl:
                continue
            fp.SetField(name, fl[name] or "")
            fld = fp.GetField(name)
            if fld is not None:
                fld.SetVisible(False)
                fld.SetLayer(pcbnew.F_Fab)
                fld.SetPosition(fp.GetPosition())
            n += 1
    return n


def tidy_fields(bd):
    for ref, fp in bd.fps.items():
        fp.Value().SetVisible(False)
        r = fp.Reference()
        if not ref or ref.startswith("MH"):
            r.SetVisible(False)
            continue
        r.SetLayer(pcbnew.F_SilkS)
        r.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8)))
        r.SetTextThickness(pcbnew.FromMM(0.12))
        r.SetVisible(True)
        fp.AutoPositionFields()


def place_refs(bd, keep):
    """Find every reference designator a clear spot.

    KiCad's auto-position only looks at the footprint it belongs to, so on a
    dense board the designators land on their neighbours.  This tries the
    four sides of each part against everything already on the silk - other
    courtyards, captions, and the designators placed before it - and takes
    the first side that is clear.  `keep` is the set of refs whose position
    was chosen by hand.
    """
    fixed = []
    for d in bd.b.GetDrawings():                 # captions are immovable
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
            fixed.append(_box_mm(bd, d, 0.15))
    bodies = dict((r, bd.bbox(r)) for r in bd.fps if r)
    taken = []
    moved = 0
    for ref in sorted(bd.fps, key=_refkey):
        fp = bd.fps[ref]
        t = fp.Reference()
        if not ref or not t.IsVisible():
            continue
        x0, y0, x1, y1 = bodies[ref]
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        here = _box_mm(bd, t, 0.0)
        tw2 = (here[2] - here[0]) / 2.0
        th2 = (here[3] - here[1]) / 2.0
        if t.GetTextAngleDegrees() % 180:
            tw2, th2 = th2, tw2
        tries = [] if ref in keep else [(cx, y0 - th2 - 0.3, 0.0),
                                        (cx, y1 + th2 + 0.3, 0.0)]
        tries = [((here[0] + here[2]) / 2.0, (here[1] + here[3]) / 2.0,
                  t.GetTextAngleDegrees())] + tries
        if ref not in keep:
            tries += [(x0 - th2 - 0.3, cy, 90.0), (x1 + th2 + 0.3, cy, 90.0)]
        best, bestbad = None, None
        for tx, ty, ang in tries:
            w, h = (tw2, th2) if not ang % 180 else (th2, tw2)
            box = (tx - w - 0.15, ty - h - 0.15, tx + w + 0.15, ty + h + 0.15)
            bad = 0.0
            for ox0, oy0, ox1, oy1 in fixed + taken + [
                    v for k, v in bodies.items() if k != ref]:
                ox = min(box[2], ox1) - max(box[0], ox0)
                oy = min(box[3], oy1) - max(box[1], oy0)
                if ox > 0 and oy > 0:
                    bad += ox * oy
            if bad <= 0.0:
                best = (tx, ty, ang, box)
                break
            if bestbad is None or bad < bestbad:
                best, bestbad = (tx, ty, ang, box), bad
        tx, ty, ang, box = best
        if (tx, ty, ang) != tries[0]:
            moved += 1
        t.SetTextAngleDegrees(ang)
        t.SetPosition(bd.abs(tx, ty))
        taken.append(box)
    return moved


# -------------------------------------------------------------- net classes
NETCLASSES = [
    ("Power", 0.80, 0.15, 1.0, 0.5, ["+5V", "GND", "USB_5V", "+3V3"]),
    ("Actuator", 1.20, 0.15, 1.2, 0.6,
     ["+5VP", "RLY_V", "MOT_V", "SRV_V", "VBUS_PD", "VIN_PWR"]),
    ("USB", 0.40, 0.15, 0.7, 0.35, ["USB_D+", "USB_D-"]),
    ("Relay", 1.50, 1.00, 1.2, 0.6, ["Net-(J31-*", "Net-(J32-*"]),
]


def write_netclasses(pro_path, netnames):
    with open(pro_path) as fh:
        pro = json.load(fh)
    ns = pro.setdefault("net_settings", {})
    classes = [c for c in ns.get("classes", []) if c.get("name") == "Default"]
    base = dict(classes[0]) if classes else {"name": "Default"}
    base.update({"track_width": 0.3, "clearance": 0.15,
                 "via_diameter": 0.7, "via_drill": 0.35})
    classes = [base]
    patterns = []
    unmatched = []
    for name, tw, cl, vd, vdr, pats in NETCLASSES:
        c = dict(base)
        c.update({"name": name, "track_width": tw, "clearance": cl,
                  "via_diameter": vd, "via_drill": vdr})
        if name == "USB":
            c.update({"diff_pair_width": 0.4, "diff_pair_gap": 0.2})
        classes.append(c)
        for p in pats:
            if p.endswith("*"):
                if not any(n.startswith(p[:-1]) for n in netnames):
                    unmatched.append(p)
                    continue
            elif p not in netnames:
                unmatched.append(p)
                continue
            patterns.append({"netclass": name, "pattern": p})
    ns["classes"] = classes
    ns["netclass_patterns"] = patterns
    # KiCad wants two thermal spokes on every pad in a pour.  Ground current
    # here travels on the In1 plane, which every ground pad reaches through
    # its own via; the F.Cu and B.Cu pours are shielding and return-path
    # copper, not the connection.  Four crowded pads can only get one spoke
    # out into the outer pour, so the rule is relaxed to one.
    rules = pro.setdefault("board", {}).setdefault(
        "design_settings", {}).setdefault("rules", {})
    rules["min_resolved_spokes"] = 1
    with open(pro_path, "w") as fh:
        json.dump(pro, fh, indent=2)
        fh.write("\n")
    return patterns, unmatched


# ------------------------------------------------------------------ planes
# In1 is ground and In2 is +5 V, both poured edge to edge.  Between them they
# answer 283 of the board's 351 power pads with a via apiece, which is what
# makes the two outer layers routable at all: the signal router then only has
# to find room for 676 connections instead of 676 plus a power tree.
LAYER = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu,
         "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}

PLANES = [
    ("GND", "In1.Cu", "GND PLANE"),
    ("+5V", "In2.Cu", "+5V PLANE"),
]
# The outer layers get ground pour in whatever the router leaves, which is
# poured after routing by gen/route.py - a pour present during routing would
# just look like an obstacle to the autorouter.
OUTER_POUR = "GND"

# The relay contact nets are in the Relay netclass, 1.0 mm clearance to
# everything, because they are allowed to carry mains.  A plane poured to
# within 0.3 mm of a contact pin breaks that on every layer at once, so the
# two relay corners are rule areas: tracks and vias may pass, copper pour
# may not.  Each rectangle clears the nearest contact pin by at least 3.5 mm.
RELAY_KEEPOUTS = [
    (258.0, 199.0, 299.4, 221.0),     # K1 + J31
    (258.0, 224.3, 299.4, 245.0),     # K2 + J32, clear of C141 above it
]


def planes(bd):
    """Pour the two inner layers."""
    poly = bd.rounded_rect_poly(0.6, 0.6, W - 0.6, H - 0.6, r=2.6)
    n = 0
    for net, layer, name in PLANES:
        bd.zone(net, LAYER[layer], poly, priority=0, name=name,
                clearance=0.3, min_width=0.25,
                thermal=True, thermal_gap=0.35, spoke=0.5)
        n += 1
    cu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    for i, (x0, y0, x1, y1) in enumerate(RELAY_KEEPOUTS):
        bd.rule_area([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], cu,
                     name="RELAY %d - NO POUR" % (i + 1))
    return n


# ------------------------------------------------------------- plane vias
# An SMD pad sits on F.Cu only, so the planes two laminations down do it no
# good until something drills through.  Every surface-mount ground and +5 V
# pad therefore gets its own via, as close to the pad as the clearance rules
# allow, with a short fat stub joining the two.  That is 179 connections the
# signal router never sees, and it is also the right answer electrically:
# a decoupling capacitor's return path should be a via, not a trace.
PLANE_VIA_NETS = {"GND": (0.8, 0.4, 0.5), "+5V": (0.8, 0.4, 0.5)}
VIA_CLEAR = 0.2                     # copper-to-copper around a stitching via
BIG_PAD = 1.8                       # a pad this wide takes the via inside it


def _obstacles(bd):
    """Every pad and hole on the board as an (x0, y0, x1, y1) box, in local
    mm, already grown by the clearance a via needs."""
    boxes = []
    for fp in bd.b.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            boxes.append((pad, tomm(bb.GetLeft()) - bd.ox,
                          tomm(bb.GetTop()) - bd.oy,
                          tomm(bb.GetRight()) - bd.ox,
                          tomm(bb.GetBottom()) - bd.oy))
    return boxes


def plane_vias(bd):
    import math
    boxes = _obstacles(bd)
    placed = []                      # (x, y, r) of vias already dropped
    keep = [(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5)
            for x0, y0, x1, y1 in RELAY_KEEPOUTS]
    n_out = n_in = n_fail = 0
    fails = []
    # Candidate offsets: straight out first, then diagonals, then further.
    rings = []
    for r in (1.05, 1.35, 1.7, 2.1, 2.6, 3.2):
        for k in range(24):
            a = math.radians(15.0 * k)
            rings.append((r, r * math.cos(a), r * math.sin(a)))

    for fp in bd.b.GetFootprints():
        for pad in fp.Pads():
            net = pad.GetNetname()
            spec = PLANE_VIA_NETS.get(net)
            if spec is None or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            dia, drill, stub = spec
            half = dia / 2.0 + VIA_CLEAR
            pos = pad.GetPosition()
            px = tomm(pos.x) - bd.ox
            py = tomm(pos.y) - bd.oy
            size = pad.GetSize()
            pw, ph = tomm(size.x), tomm(size.y)

            def clear(x, y, grow, skip):
                """Nothing but `skip` within `grow` of this point."""
                if not (2.0 + grow < x < W - 2.0 - grow
                        and 2.0 + grow < y < H - 2.0 - grow):
                    return False
                for vx, vy, vr in placed:
                    if (vx - x) ** 2 + (vy - y) ** 2 < (vr + grow) ** 2:
                        return False
                for other, x0, y0, x1, y1 in boxes:
                    if other in skip:
                        continue
                    if (x0 - grow < x < x1 + grow
                            and y0 - grow < y < y1 + grow):
                        return False
                return True

            def free(x, y, ignore_own_pad):
                for kx0, ky0, kx1, ky1 in keep:
                    if kx0 < x < kx1 and ky0 < y < ky1:
                        return False
                return clear(x, y, half,
                             (pad,) if ignore_own_pad is not None else ())

            def stub_clear(x, y):
                """The pad-to-via stub must not graze a neighbour either."""
                grow = stub / 2.0 + VIA_CLEAR
                dx, dy = x - px, y - py
                steps = max(3, int(math.hypot(dx, dy) / 0.15))
                for i in range(steps + 1):
                    t = float(i) / steps
                    if not clear(px + dx * t, py + dy * t, grow, (pad,)):
                        return False
                return True

            # A fat pad swallows its own via, which is both shorter and the
            # only thing that works under a PowerPAD.
            if min(pw, ph) >= BIG_PAD and free(px, py, pad):
                bd.via(px, py, net, dia, drill)
                placed.append((px, py, half))
                n_in += 1
                continue

            got = None
            for r, dx, dy in rings:
                x, y = px + dx, py + dy
                if free(x, y, None) and stub_clear(x, y):
                    got = (x, y)
                    break
            if got is None:
                n_fail += 1
                fails.append("%s.%s" % (fp.GetReference(), pad.GetNumber()))
                continue
            bd.via(got[0], got[1], net, dia, drill)
            bd.track((px, py), got, pcbnew.F_Cu, net, stub)
            placed.append((got[0], got[1], half))
            n_out += 1
    return n_in, n_out, n_fail, fails


def apply_design_rules(bd):
    ds = bd.b.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.2)
    ds.m_MinClearance = pcbnew.FromMM(0.15)
    ds.m_ViasMinSize = pcbnew.FromMM(0.6)
    ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
    ds.m_HoleClearance = pcbnew.FromMM(0.15)
    ds.m_SilkClearance = pcbnew.FromMM(0.15)


# ------------------------------------------------------------ drawing sheet
# The board is 300 x 265 mm and the default page is A4, so KiCad drew its
# own frame and title block straight across the middle of the layout.  A2
# is the smallest standard sheet the board fits inside with its margins,
# which puts that title block back in the corner where it belongs.
PAPER = "A2"


def drawing_sheet(bd):
    """Fill in KiCad's own title block - the one in the sheet corner."""
    tb = bd.b.GetTitleBlock()
    tb.SetTitle("8051 Development Board V2")
    tb.SetRevision("B")
    tb.SetComment(0, "AT89S52 - USB-C programmed - shunt-jumper patch matrix")
    tb.SetComment(1, "Generated by gen/mkpcb.py - do not edit by hand")
    bd.b.SetTitleBlock(tb)


def set_paper(path, kind=PAPER):
    """pcbnew's Python API does not expose PAGE_INFO, so patch the file."""
    s = io.open(path, encoding="utf-8").read()
    old = '(paper "A4")'
    if old not in s:
        return False
    io.open(path, "w", encoding="utf-8").write(
        s.replace(old, '(paper "%s")' % kind, 1))
    return True


# --------------------------------------------------------------------- main
def main():
    comps = netparse.components(NET)
    netmap = netparse.nets(NET)

    bd = Board(W, H)
    bd.four_layer()

    for ref in sorted(comps):
        c = comps[ref]
        if not c["footprint"]:
            print("  !! no footprint:", ref)
            continue
        bd.add(ref, c["footprint"], c["value"], c["path"])

    pl = place(bd, comps)

    missing = bd.connect(netmap)
    bd.outline()
    slots(bd)
    nmodels = fix_models(bd, comps)
    tidy_fields(bd)
    nfields = copy_fields(bd, comps)
    ndrill = bd.enlarge_small_drills()
    nfid = fiducials(bd)
    nplanes = planes(bd)
    nvi, nvo, nvf, vfail = plane_vias(bd)
    silkscreen(bd)
    bus_boxes(bd)
    bus_legends(bd)
    legends(bd)
    # JP20/JP21 sit in a field of flowed 0805s whose own designators are
    # placed first, so theirs are left for place_refs to find room for.
    keep = (set(["J33", "J34"]) | set(HDR_PINS) |
            set(r for r, _, _, _, _, _ in PORT_LABELS)) - set(["JP20", "JP21"])
    nmoved = place_refs(bd, keep)
    apply_design_rules(bd)
    drawing_sheet(bd)

    unplaced = sorted(set(comps) - pl.placed, key=_refkey)
    # The 2x8 and the 1x8 of a bus block are butted at exactly 0.1 in so the
    # three rows read as one 3x8 field; their courtyards touch on purpose.
    paired = set()
    for _, ref2, ref1, _ in BUS_BLOCKS:
        paired.add(tuple(sorted((ref2, ref1))))
    ov = [o for o in overlaps(bd) if tuple(sorted(o[:2])) not in paired]
    off = outside(bd)
    bd.save(PCB)
    set_paper(PCB)
    pats, unmatched = write_netclasses(PRO, set(netmap))

    nfilled = fill_zones(PCB, PRO)
    print("board      %.0f x %.0f mm, 4 layers "
          "(F.Cu signal / In1.Cu GND / In2.Cu +5V / B.Cu signal)" % (W, H))
    print("planes     %d poured, %d zones filled" % (nplanes, nfilled))
    print("plane vias %d inside a pad, %d beside one, %d with nowhere to go"
          % (nvi, nvo, nvf))
    if vfail:
        print("  !! no room for a plane via:", " ".join(vfail[:20]))
    print("footprints %d  (%d modules, %d mounting holes, %d fiducials)"
          % (len(comps), len(MODULES), len(MOUNT), nfid))
    print("nets       %d, netclass patterns %d, 3D models patched %d, "
          "drills opened to 0.3 %d"
          % (len(netmap), len(pats), nmodels, ndrill))
    print("           reference designators moved off a neighbour: %d, "
          "part fields carried into the board: %d" % (nmoved, nfields))
    if unmatched:
        print("  !! netclass patterns matching no net:", ", ".join(unmatched))
    if missing:
        print("  !! unconnected pads (%d): %s" % (len(missing), missing[:8]))
    if pl.leftover:
        print("  !! did not fit its flow area (%d): %s"
              % (len(pl.leftover), " ".join(pl.leftover)))
    if unplaced:
        print("  !! never placed (%d): %s" % (len(unplaced), " ".join(unplaced)))
    if off:
        print("  !! outside the outline (%d):" % len(off))
        for r in off[:20]:
            print("       %-6s %7.1f %7.1f  %7.1f %7.1f" % r)
    if ov:
        print("  !! courtyard overlaps (%d):" % len(ov))
        for a, b, ox, oy in ov[:40]:
            print("       %-6s %-6s  %5.2f x %5.2f mm" % (a, b, ox, oy))
    if not (ov or off or unplaced or missing or pl.leftover):
        print("placement clean: no overlaps, nothing off-board, all pads netted")
    print("saved", PCB)


if __name__ == "__main__":
    main()
