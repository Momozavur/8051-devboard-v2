"""Signal patch matrix: one 0.1 in shorting jumper per connection.

Two shapes of header appear here.

PAIRWISE   row A pin k is one port pin, row B pin k is one peripheral
           signal.  A shunt across the pair connects them; no shunt leaves
           both pins free for a patch wire.

SELECTOR   every row A pin is the same node - an interrupt or a timer
           input - and row B offers N candidate sources.  One shunt picks
           the source.  Two shunts wire-OR two open-drain sources, which is
           legal and occasionally what you want.
"""

from common import (P, FP, hdr2_fp, new_sheet, box, note)


def _f(key):
    return dict(P[key])


# The matrix as data, so the board generator can silkscreen the same names
# next to the same pins.  (ref, kind, title, rows) - rows is [(A, B), ...]
# for a pairwise header and [(node, [candidate, ...]), ...] for a selector.
MATRIX = [
    ("JP50", "pairwise", "P1 BUS SERVICES", [
        ("P1.0", "ADC_CS"),
        ("P1.1", "DAC_CS"),
        ("P1.2", "I2C_SDA_5V"),
        ("P1.3", "I2C_SCL_5V"),
        ("P1.4", "BUZZ"),
        ("P1.5_MOSI", "SPI_MOSI"),
        ("P1.6_MISO", "SPI_MISO"),
        ("P1.7_SCK", "SPI_SCK"),
    ]),
    ("JP51", "pairwise", "DISPLAY CONTROL", [
        ("P2.0", "DSEL1"),
        ("P2.1", "DSEL2"),
        ("P2.2", "DSEL3"),
        ("P2.3", "DSEL4"),
        ("P2.4", "LCD_RS"),
        ("P2.5", "LCD_RW"),
        ("P2.6", "LCD_E"),
        ("P2.7", "EXT_DIO"),
    ]),
    ("JP52", "pairwise", "AUXILIARY SINK DRIVE", [
        ("P0.0", "AUX1_IN"),
        ("P0.1", "AUX2_IN"),
        ("P0.2", "AUX3_IN"),
        ("P0.3", "AUX4_IN"),
        ("P0.4", "AUX5_IN"),
        ("P0.5", "AUX6_IN"),
        ("P0.6", "MOT_SLEEP"),
        ("P0.7", "US_TRIG"),
    ]),
    ("JP53", "pairwise", "ACTUATOR DRIVE", [
        ("P2.0", "SRV1"),
        ("P2.1", "SRV2"),
        ("P2.2", "SRV3"),
        ("P2.3", "SRV4"),
        ("P2.4", "MOT_AIN1"),
        ("P2.5", "MOT_AIN2"),
        ("P2.6", "MOT_BIN1"),
        ("P2.7", "MOT_BIN2"),
        ("P3.6", "RLY1_DRV"),
        ("P3.7", "RLY2_DRV"),
    ]),
    ("JP54", "selector", "INT0  /  INT1  SOURCE", [
        ("P3.2", ["INT0_BTN", "IR_OUT", "ENC1A", "US_ECHO",
                  "IMU_INT1", "TEMP_OS", "RTC_INT", "MOT_FAULT"]),
        ("P3.3", ["INT1_BTN", "ENC1B", "ENC2A", "ENC2B",
                  "IMU_INT2", "PD_FAULT", "RTC_32K", "AUX6_O"]),
    ]),
    ("JP55", "selector", "T0  /  T1  COUNTER SOURCE", [
        ("P3.4", ["ENC1A", "ENC2A", "RTC_32K", "IR_OUT"]),
        ("P3.5", ["ENC1B", "ENC2B", "RTC_32K", "US_ECHO"]),
    ]),
    ("JP56", "pairwise", "ADC CHANNEL SOURCE", [
        ("AIN1", "NTC_OUT"),
        ("AIN2", "PHOTO_OUT"),
        ("AIN3", "DAC_A"),
        ("AIN4", "DAC_B"),
        ("AIN5", "EXT_AIN0"),
        ("AIN6", "EXT_AIN1"),
        ("AIN7", "VIN_SENSE"),
    ]),
]

AT = {          # ref -> (x0, cy) on its sheet
    "JP50": (20.32, 95.25), "JP51": (143.51, 95.25), "JP52": (266.70, 95.25),
    "JP53": (20.32, 172.72), "JP54": (143.51, 172.72), "JP55": (266.70, 172.72),
    "JP56": (20.32, 231.14),
}


def pairwise(sh, ref, x0, cy, title, rows, width=118.0):
    """2xN header, row A = port pin, row B = peripheral signal."""
    n = len(rows)
    span = 2.54 * (n - 1)
    box(sh, (x0, cy - span / 2.0 - 14.0), (x0 + width, cy + span / 2.0 + 10.16),
        "io", title)
    lib = "Connector_Generic:Conn_02x%02d_Odd_Even" % n
    cx = x0 + 45.72
    jp = sh.symbol(lib, ref, "PATCH", at=(cx, cy), footprint=hdr2_fp(n),
                   ref_at=(cx, cy - span / 2.0 - 8.89),
                   val_at=(cx, cy - span / 2.0 - 6.35), hide_val=True,
                   fields=_f("HDR2X20"))
    for k, (port, sig) in enumerate(rows):
        a = jp.pin(str(2 * k + 1))
        b = jp.pin(str(2 * k + 2))
        sh.wire(a, (a[0] - 17.78, a[1]))
        sh.glabel(port, (a[0] - 17.78, a[1]), 180, size=1.2)
        sh.wire(b, (b[0] + 17.78, b[1]))
        sh.glabel(sig, (b[0] + 17.78, b[1]), 0, size=1.2)


def selector(sh, ref, x0, cy, title, groups, width=118.0):
    """2xN header where each group of row-A pins is one shared node.

    groups: [(node name, [candidate, ...]), ...]
    """
    n = sum(len(c) for _, c in groups)
    span = 2.54 * (n - 1)
    # 17.78 of head room, not the 14.0 pairwise() uses: the node label's
    # flag has to clear the box title above it.
    box(sh, (x0, cy - span / 2.0 - 17.78), (x0 + width, cy + span / 2.0 + 10.16),
        "io", title)
    lib = "Connector_Generic:Conn_02x%02d_Odd_Even" % n
    cx = x0 + 45.72
    jp = sh.symbol(lib, ref, "SELECT", at=(cx, cy), footprint=hdr2_fp(n),
                   ref_at=(cx, cy - span / 2.0 - 8.89),
                   val_at=(cx, cy - span / 2.0 - 6.35), hide_val=True,
                   fields=_f("HDR2X20"))
    k = 0
    for gi, (node, cands) in enumerate(groups):
        rail_x = jp.pin("1")[0] - 10.16 - gi * 7.62
        ytop = ybot = None
        for j, cand in enumerate(cands):
            a = jp.pin(str(2 * (k + j) + 1))
            b = jp.pin(str(2 * (k + j) + 2))
            if ytop is None:
                ytop = a[1]
            ybot = a[1]
            sh.wire(a, (rail_x, a[1]))
            if j:
                sh.junction((rail_x, a[1]))
            sh.wire(b, (b[0] + 17.78, b[1]))
            sh.glabel(cand, (b[0] + 17.78, b[1]), 0, size=1.2)
        sh.wire((rail_x, ytop), (rail_x, ybot))
        sh.wire((rail_x, ytop), (rail_x, ytop - 2.54))
        sh.glabel(node, (rail_x, ytop - 2.54), 90, size=1.2)
        k += len(cands)


def build(lib):
    sh = new_sheet(lib, "patch", "Signal Patch Matrix")

    for ref, kind, title, rows in MATRIX:
        x0, cy = AT[ref]
        if kind == "pairwise":
            pairwise(sh, ref, x0, cy, title, rows)
        else:
            selector(sh, ref, x0, cy, title, rows)

    box(sh, (143.51, 211.46), (393.70, 251.46), "io",
        "WHY THE BOARD IS BUILT THIS WAY")
    note(sh,
         "An AT89S52 has 32 I/O pins.  This board has about sixty signals that want one.  There is no arrangement of copper that\n"
         "resolves that, so the board does not try: it presents the conflict as a field of jumpers and makes you choose.\n"
         "\n"
         "Three consequences worth knowing before the first lab.\n"
         "\n"
         "    Port 0 is open drain.  RN1/RN3 on the MCU sheet pull it up.  Anything you shunt onto P0 sees 10k, not a push-pull\n"
         "    driver, so an LED bank on P0 is dimmer than the same bank on P2.  That is the chip, not the board.\n"
         "\n"
         "    Every port pin is weak when high.  An 8051 sources tens of microamps and sinks milliamps, which is why every\n"
         "    peripheral on this board is active low and why the segment and relay drivers are DMOS rather than Darlington.\n"
         "\n"
         "    P3 is the scarce one.  Two interrupts and two counter inputs have to cover an IR receiver, two encoders, a\n"
         "    rangefinder, two IMU interrupts, a thermostat, an RTC alarm and a motor fault.  JP54 and JP55 are 1-of-N\n"
         "    selectors rather than pairwise headers precisely because that is the resource you will run out of first.",
         (146.05, 216.54), size=1.4, color=(70, 70, 70, 1.0))

    sh.text("PATCH MATRIX", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "Which port pin drives what, decided with a jumper rather than with a PCB revision.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "Read a header as a sentence: left column is what the MCU offers, right column is what the board wants.  A shunt across a\n"
         "row makes the sentence true.  Pull every shunt and the board is 32 unconnected port pins on four 1x8 headers and a pile of\n"
         "peripherals on their own headers - which is Rev A of this board, and still a perfectly good way to work.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
