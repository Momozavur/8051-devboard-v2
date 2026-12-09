"""Port bus selectors: which 8-bit block sits on P0, and which on P2.

Each wide block gets a 2x8 header whose top row is the P0 bus and whose
bottom row is the block, and a 1x8 header carrying the P2 bus placed one
0.1 in step below that bottom row.  A PC-style shorting jumper therefore has
three useful positions per bit:

    shunt across the 2x8          block bit  ->  P0
    shunt 2x8 bottom row to 1x8   block bit  ->  P2
    no shunt                      block bit free, available on a patch wire

On the layout the three rows are one continuous 0.1 in grid, so the pair
reads as a single 3x8 jumper field even though it is two stock parts.
"""

from common import (P, FP, hdr_fp, hdr2_fp, header, place_at_pin, new_sheet,
                    box, note)

SEG = ("A", "B", "C", "D", "E", "F", "G", "DP")

BLOCKS = [
    # title,            2x8 ref, 1x8 ref, signal names
    ("LED BANK", "JP40", "JP41", ["LED%d" % i for i in range(8)]),
    ("DIP SWITCH", "JP42", "JP43", ["SW%d" % i for i in range(8)]),
    ("7-SEGMENT DATA", "JP44", "JP45", ["SEG_" + s for s in SEG]),
    ("LCD DATA", "JP46", "JP47", ["LCD_D%d" % i for i in range(8)]),
    ("4x4 KEYPAD", "JP48", "JP49",
     ["KROW%d" % (i + 1) for i in range(4)] + ["KCOL%d" % (i + 1) for i in range(4)]),
]


def _f(key):
    return dict(P[key])


def _selector(sh, x0, cy, title, ref2, ref1, sigs):
    box(sh, (x0, cy - 34.29), (x0 + 120.65, cy + 29.21), "io", title)

    jp = sh.symbol("Connector_Generic:Conn_02x08_Odd_Even", ref2, "P0 / BLOCK",
                   at=(x0 + 40.64, cy), footprint=hdr2_fp(8),
                   ref_at=(x0 + 40.64, cy + 15.24),
                   val_at=(x0 + 40.64, cy + 17.78), fields=_f("HDR2X20"))
    for k, name in enumerate(sigs):
        a = jp.pin(str(2 * k + 1))
        b = jp.pin(str(2 * k + 2))
        sh.wire(a, (a[0] - 17.78, a[1]))
        sh.glabel("P0.%d" % k, (a[0] - 17.78, a[1]), 180, size=1.2)
        sh.wire(b, (b[0] + 17.78, b[1]))
        sh.glabel(name, (b[0] + 17.78, b[1]), 0, size=1.2)

    j1 = header(sh, ref1, 8, (x0 + 93.98, cy - 8.89), face="R", value="P2 BUS",
                hide_val=False, ref_at=(x0 + 88.90, cy - 17.78),
                val_at=(x0 + 88.90, cy - 15.24), fields=_f("HDR1X40"))
    for k in range(8):
        p = j1.pin(str(k + 1))
        sh.wire(p, (p[0] + 13.97, p[1]))
        sh.glabel("P2.%d" % k, (p[0] + 13.97, p[1]), 0, size=1.2)

    sh.text("shunt UP = P0        shunt DOWN = P2",
            (x0 + 3.81, cy + 24.13), size=1.3, color=(90, 90, 90, 1.0))
    return jp


def build(lib):
    sh = new_sheet(lib, "bus", "Port Bus Selectors")

    for i, (title, ref2, ref1, sigs) in enumerate(BLOCKS):
        x0 = 20.32 + (i % 3) * 125.73
        cy = 93.98 + (i // 3) * 95.25
        _selector(sh, x0, cy, title, ref2, ref1, sigs)

    box(sh, (273.05, 154.71), (393.70, 218.21), "io", "HOW TO USE THIS PAGE")
    note(sh,
         "ONE BLOCK PER BUS AT A TIME.\n"
         "\n"
         "Shunting a bit UP on two different blocks puts\n"
         "both of them on the same P0 bit.  Sometimes that\n"
         "is exactly right - the DIP switch and the LED\n"
         "bank on P0 together gives you a latch you can\n"
         "see.  Usually it is a mistake, and an output\n"
         "fighting an output is how port pins die.\n"
         "\n"
         "Shunting a bit UP and DOWN at the same time ties\n"
         "P0.k to P2.k through the block.  That is a real\n"
         "technique - it is how you bridge the buses - but\n"
         "do it deliberately.\n"
         "\n"
         "The canonical first lab: DIP switch shunted UP\n"
         "to P0, LED bank shunted DOWN to P2, and a three\n"
         "instruction loop.\n"
         "\n"
         "        LOOP:  MOV   A, P0\n"
         "               MOV   P2, A\n"
         "               SJMP  LOOP\n"
         "\n"
         "Both blocks are active low, so the LEDs follow\n"
         "the switches without an inversion.",
         (275.59, 160.02), size=1.35, color=(70, 70, 70, 1.0))

    sh.text("PORT BUSES", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "Five 8-bit blocks, two 8-bit buses, and a handful of 0.1 in shorting jumpers.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "Nothing on this page is wired to anything else on this page.  Each header is three parallel rows of pins on a common 0.1 in\n"
         "grid, and the connection is made by the jumper you put on it.  That is the whole mechanism: there is no multiplexer, no\n"
         "analogue switch and no firmware involved, so what the board does can always be read off the board.\n"
         "\n"
         "P1 and P3 are not here.  P1 carries the bus services - SPI, I2C, the chip selects - and P3 carries the interrupts and\n"
         "timers; both are assigned one bit at a time on the patch sheet rather than eight at a time here.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
