"""Rails: the 9-24 V -> 5 V / 3 A buck, the logic rail, and 3V3.

Component values come from docs/BUCK_DESIGN.md, which works through the
TPS54340 datasheet (SLVSBK0D) design procedure for this exact operating point.
"""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, v33, rail, cap_s, res_s)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "rails", "5V / 3A Buck and Logic Rails")

    box(sh, (20.32, 60.96), (236.22, 180.34), "power",
        "VIN_PWR  9-24 V  ->  5V_PWR  3 A")
    box(sh, (241.30, 60.96), (398.78, 133.35), "power",
        "LOGIC RAIL SELECT  ->  +5V")
    box(sh, (241.30, 138.43), (398.78, 180.34), "power", "+3V3 FOR SENSORS")
    box(sh, (20.32, 185.42), (198.12, 254.00), "power",
        "RAIL BREAKOUTS, TEST POINTS, INDICATORS")
    box(sh, (203.20, 185.42), (398.78, 251.46), "power", "CURRENT BUDGET")

    # =============================================================== buck
    u11 = sh.symbol("Regulator_Switching:TPS54340DDA", "U11", P["BUCK"]["MPN"],
                    at=(127.00, 106.68), footprint=FP["SO8EP"],
                    ref_at=(114.30, 66.04), val_at=(114.30, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("BUCK"))

    # ---- input side
    sh.wire(u11.pin("2"), (116.84, 101.60))
    sh.wire((116.84, 101.60), (116.84, 81.28))
    sh.wire((116.84, 81.28), (33.02, 81.28))
    rail(sh, "VIN_PWR", (33.02, 81.28), "U", length=6.35)
    for x, ref, val, pol, fp in ((43.18, "C110", "100uF 50V", True,
                                  "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm"),
                                 (55.88, "C111", "10uF 50V", False, None),
                                 (68.58, "C112", "10uF 50V", False, None),
                                 (81.28, "C113", "10uF 50V", False, None),
                                 (93.98, "C114", "100nF", False, None)):
        sh.junction((x, 81.28))
        c = cap_s(sh, ref, val, (x, 88.90), polarized=pol, footprint=fp,
                  field_size=1.0)
        sh.wire((x, 81.28), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)

    # ---- supply monitor: 100k / 10k puts a 24 V input at 2.18 V, inside the
    # ADC's 0-5 V window, so the board can report what it is running on.
    r128 = res_s(sh, "R128", "100k", (33.02, 104.14))
    sh.junction((33.02, 81.28))
    sh.wire((33.02, 81.28), r128.pin("1"))
    r129 = res_s(sh, "R129", "10k", (33.02, 124.46))
    sh.wire(r128.pin("2"), r129.pin("1"))
    gnd(sh, r129.pin("2"), length=6.35)
    sh.junction((33.02, 114.30))
    sh.wire((33.02, 114.30), (50.80, 114.30))
    sh.glabel("VIN_SENSE", (50.80, 114.30), 0, size=1.3)

    # ---- EN divider: 7.0 V start, 6.0 V stop.  See docs/BUCK_DESIGN.md.
    sh.junction((106.68, 81.28))
    r120 = res_s(sh, "R120", "294k", (106.68, 93.98))
    sh.wire((106.68, 81.28), r120.pin("1"))
    sh.wire(r120.pin("2"), (106.68, 114.30))
    sh.wire((106.68, 114.30), u11.pin("3"))
    sh.junction((106.68, 114.30))
    r121 = res_s(sh, "R121", "57.6k", (106.68, 123.19))
    sh.wire((106.68, 114.30), r121.pin("1"))
    gnd(sh, r121.pin("2"), length=6.35)
    note(sh, "UVLO 7.0 V on / 6.0 V off.\nAn un-negotiated 5 V USB-C\nport never starts the buck.",
         (22.86, 144.78), size=1.3)

    # ---- RT: 400 kHz
    sh.wire(u11.pin("4"), (95.25, 106.68))
    r122 = res_s(sh, "R122", "240k", (95.25, 114.30), side="L")
    sh.wire((95.25, 106.68), r122.pin("1"))
    gnd(sh, r122.pin("2"), length=6.35)
    note(sh, "240k -> 405 kHz", (71.12, 121.92), size=1.3)

    # ---- grounds
    sh.wire(u11.pin("7"), (124.46, 124.46))
    sh.wire(u11.pin("9"), (127.00, 124.46))
    sh.wire((124.46, 124.46), (127.00, 124.46))
    gnd(sh, (127.00, 124.46), length=6.35)

    # ---- boot cap
    c115 = cap_s(sh, "C115", "100nF", (144.78, 93.98), rot=90)
    sh.wire(u11.pin("1"), (137.16, 101.60))
    sh.wire((137.16, 101.60), (137.16, 93.98))
    sh.wire((137.16, 93.98), c115.pin("1"))
    sh.wire(c115.pin("2"), (152.40, 93.98))
    sh.wire((152.40, 93.98), (152.40, 106.68))

    # ---- switch node, catch diode, inductor
    sh.wire(u11.pin("8"), (152.40, 106.68))
    sh.junction((152.40, 106.68))
    sh.wire((152.40, 106.68), (165.10, 106.68))
    d103 = sh.symbol("Device:D_Schottky", "D103", P["SCHOTTKY5A"]["MPN"],
                     at=(152.40, 118.11), rot=90, footprint=FP["D_SMC"],
                     # a 90-rotated symbol keeps its field positions as
                     # written but flips justification, so "right" here reads
                     # left-justified: text runs rightwards from x = 156.21.
                     ref_at=(156.21, 114.30), val_at=(156.21, 117.80),
                     ref_justify="right", val_justify="right",
                     fields=_f("SCHOTTKY5A"))
    sh.wire((152.40, 106.68), d103.pin("2"))
    gnd(sh, d103.pin("1"), length=6.35)

    l1 = sh.symbol("Device:L", "L1", "10uH", at=(175.26, 106.68), rot=90,
                   footprint=FP["L_S"], ref_at=(175.26, 99.06),
                   val_at=(175.26, 101.60), fields=_f("IND10"))
    sh.wire((165.10, 106.68), l1.pin("1"))
    sh.wire(l1.pin("2"), (198.12, 106.68))
    rail(sh, "+5VP", (231.14, 106.68), "U", length=0)
    sh.wire((198.12, 106.68), (231.14, 106.68))
    sh.junction((226.06, 106.68))
    sh.wire((226.06, 106.68), (226.06, 96.52))
    sh.symbol("power:PWR_FLAG", "#FLG23", "PWR_FLAG", at=(226.06, 96.52),
              hide_ref=True, val_at=(226.06, 92.71))

    # ---- output capacitors
    for i, (x, ref, val, pol, fp) in enumerate((
            (187.96, "C116", "22uF", False, None),
            (195.58, "C117", "22uF", False, None),
            (203.20, "C118", "22uF", False, None),
            (210.82, "C119", "22uF", False, None),
            (220.98, "C120", "470uF 25V", True, None))):
        sh.junction((x, 106.68))
        c = cap_s(sh, ref, val, (x, 115.57), polarized=pol, footprint=fp,
                  field_size=1.0)
        sh.wire((x, 106.68), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)

    # ---- feedback divider, 5.004 V
    sh.wire((182.88, 106.68), (182.88, 134.62))
    sh.junction((182.88, 106.68))
    r123 = res_s(sh, "R123", "52.3k", (182.88, 139.70))
    sh.wire((182.88, 134.62), r123.pin("1"))
    sh.wire(r123.pin("2"), (182.88, 149.86))
    sh.junction((182.88, 149.86))
    r124 = res_s(sh, "R124", "10k", (182.88, 158.75))
    sh.wire((182.88, 149.86), r124.pin("1"))
    gnd(sh, r124.pin("2"), length=6.35)
    sh.wire((182.88, 149.86), (137.16, 149.86))
    sh.wire((137.16, 149.86), (137.16, 114.30))
    sh.wire((137.16, 114.30), u11.pin("5"))
    note(sh, "52.3k / 10k -> 0.8 x 6.23 = 4.984 V", (193.04, 168.91), size=1.3)

    # ---- compensation
    sh.wire(u11.pin("6"), (144.78, 109.22))
    sh.wire((144.78, 109.22), (144.78, 134.62))
    sh.junction((144.78, 134.62))
    r125 = res_s(sh, "R125", "8.2k", (144.78, 139.70))
    sh.wire((144.78, 134.62), r125.pin("1"))
    c121 = cap_s(sh, "C121", "8.2nF", (144.78, 149.86))
    sh.wire(r125.pin("2"), c121.pin("1"))
    gnd(sh, c121.pin("2"), length=6.35)
    c122 = cap_s(sh, "C122", "100pF", (157.48, 142.24))
    sh.wire((144.78, 134.62), (157.48, 134.62))
    sh.wire((157.48, 134.62), c122.pin("1"))
    gnd(sh, c122.pin("2"), length=12.70)
    note(sh, "fco 19.9 kHz", (160.02, 138.43), size=1.3)

    note(sh, "10 uH / 400 kHz / 4 x 22 uF ceramic + 470 uF.  Peak inductor current at\n"
             "3 A out and 24 V in is 3.5 A, against a 7.8 A saturation rating and a 5.5 A\n"
             "switch limit.  Every number is derived in docs/BUCK_DESIGN.md.",
         (22.86, 168.91), size=1.4)

    # ================================================= logic rail select
    jp23 = sh.symbol("Jumper:Jumper_3_Open", "JP23", "LOGIC SRC",
                     at=(302.26, 88.90), rot=180, footprint=hdr_fp(3),
                     ref_at=(302.26, 95.25), val_at=(302.26, 97.79),
                     fields=_f("HDR1X40"))
    sh.wire(jp23.pin("3"), (276.86, 88.90))
    sh.glabel("USB_5V", (276.86, 88.90), 180, size=1.4)
    sh.wire(jp23.pin("1"), (327.66, 88.90))
    rail(sh, "+5VP", (327.66, 88.90), "U", length=6.35)
    sh.wire(jp23.pin("2"), (302.26, 76.20))
    v5(sh, (302.26, 76.20), length=0)
    sh.junction((302.26, 76.20))
    sh.wire((302.26, 76.20), (320.04, 76.20))
    sh.symbol("power:PWR_FLAG", "#FLG24", "PWR_FLAG", at=(320.04, 76.20),
              hide_ref=True, val_at=(320.04, 72.39))

    f10 = sh.symbol("Device:Polyfuse_Small", "F10", "1.1A", at=(259.08, 88.90),
                    rot=90, footprint=FP["FUSE_S"],
                    ref_at=(259.08, 80.01), val_at=(259.08, 82.55),
                    fields=_f("PTC110"))
    sh.nc(f10.pin("1"))
    sh.nc(f10.pin("2"))

    note(sh, "Shunt LEFT  -> logic runs from the J7 programming port (500 mA).\n"
             "Shunt RIGHT -> logic runs from the buck, with the actuators.\n"
             "\n"
             "A jumper and not a pair of OR-ing Schottkies: two diodes would both\n"
             "drop 0.4 V and the rail would land at 4.6 V, which is under the\n"
             "4.5 V the ATmega32U4 needs at 16 MHz once you allow any droop.\n"
             "This way +5V is 5.00 V from whichever source is selected, and the\n"
             "unselected one is open, so nothing is ever back-fed into a laptop.\n"
             "\n"
             "F10 is a spare 1812 PPTC position, unpopulated and unconnected.",
         (243.84, 102.87), size=1.35)

    # ========================================================== 3V3 LDO
    u12 = sh.symbol("Regulator_Linear:AP2112K-3.3", "U12", P["LDO33"]["MPN"],
                    at=(325.12, 154.94), footprint=FP["SOT235"],
                    ref_at=(332.74, 166.37), val_at=(332.74, 168.91),
                    ref_justify="left", val_justify="left", fields=_f("LDO33"))
    # input cap, regulator, output cap, left to right
    c123 = cap_s(sh, "C123", "1uF", (304.80, 157.48))
    sh.wire((304.80, 147.32), (304.80, 154.94))
    v5(sh, (304.80, 147.32), length=0)
    sh.junction((304.80, 152.40))
    sh.wire((304.80, 152.40), u12.pin("1"))
    gnd(sh, c123.pin("2"), length=6.35)
    # EN tied to VIN: the regulator is always on
    sh.wire(u12.pin("3"), (312.42, 154.94))
    sh.wire((312.42, 154.94), (312.42, 152.40))
    sh.junction((312.42, 152.40))
    gnd(sh, u12.pin("2"), length=6.35)
    sh.nc(u12.pin("4"))
    sh.wire(u12.pin("5"), (353.06, 152.40))
    sh.junction((353.06, 152.40))
    v33(sh, (353.06, 152.40), length=6.35)
    c124 = cap_s(sh, "C124", "1uF", (353.06, 157.48))
    sh.wire((353.06, 152.40), c124.pin("1"))
    gnd(sh, c124.pin("2"), length=6.35)
    note(sh, "3V3 exists for one reason: there is\n"
             "no 5 V MEMS IMU, and the RTC and the\n"
             "digital temperature sensor are happier\n"
             "here too.  600 mA available; the sensors\n"
             "draw under 10 mA between them.\n"
             "\n"
             "Everything on 3V3 reaches the 8051\n"
             "through the I2C level shifter on the\n"
             "sensors sheet - no 3.3 V logic ever\n"
             "touches a port pin.",
         (243.84, 143.51), size=1.35)

    # ====================================== breakouts, test points, LEDs
    rails = (("J9", "+5V", 40.64), ("J10", "GND", 76.20),
             ("J11", "+5VP", 111.76), ("J12", "+3V3", 147.32))
    ytop = 203.20
    for ref, lab, x in rails:
        header(sh, ref, 4, (x, ytop), face="L", value=lab, hide_val=False,
               ref_at=(x + 5.08, ytop - 8.89), val_at=(x + 5.08, ytop - 6.35),
               fields=_f("HDR1X40"))
        bus = x - 10.16
        for k in range(4):
            sh.wire((x, ytop + 2.54 * k), (bus, ytop + 2.54 * k))
        sh.wire((bus, ytop), (bus, ytop + 7.62))
        for k in (1, 2):
            sh.junction((bus, ytop + 2.54 * k))
        if lab == "GND":
            gnd(sh, (bus, ytop + 7.62), length=6.35)
        elif lab == "+5V":
            v5(sh, (bus, ytop), length=6.35)
        elif lab == "+3V3":
            v33(sh, (bus, ytop), length=6.35)
        else:
            rail(sh, "+5VP", (bus, ytop), "U", length=6.35)

    for ref, kind, x in (("TP1", "+5V", 40.64), ("TP2", "GND", 76.20),
                         ("TP3", "+5VP", 111.76), ("TP4", "+3V3", 147.32)):
        tp = sh.symbol("Connector:TestPoint", ref, kind, at=(x, 231.14),
                       footprint="TestPoint:TestPoint_Pad_D1.5mm",
                       exclude_from_bom=True,
                       ref_at=(x + 2.54, 229.87), val_at=(x + 2.54, 232.41),
                       ref_justify="left", val_justify="left")
        if kind == "GND":
            gnd(sh, tp.pin("1"), length=6.35)
        elif kind == "+5V":
            v5(sh, tp.pin("1"), length=6.35)
        elif kind == "+3V3":
            v33(sh, tp.pin("1"), length=6.35)
        else:
            rail(sh, "+5VP", tp.pin("1"), "U", length=6.35)

    leds = (("R126", "D104", "+5V", "LEDG", 170.18),
            ("R127", "D105", "+5VP", "LEDR", 182.88))
    for rref, dref, lab, key, x in leds:
        r = res_s(sh, rref, "2.2k", (x, 203.20))
        if lab == "+5V":
            v5(sh, r.pin("1"), length=6.35)
        else:
            rail(sh, "+5VP", r.pin("1"), "U", length=6.35)
        d = sh.symbol("Device:LED_Small", dref, "GREEN" if key == "LEDG" else "AMBER",
                      at=(x, 215.90), rot=90, footprint=FP["LED"],
                      ref_at=(x + 3.81, 214.63), val_at=(x + 3.81, 217.17),
                      ref_justify="right", val_justify="right", fields=_f(key))
        sh.wire(r.pin("2"), d.pin("2"))
        gnd(sh, d.pin("1"), length=6.35)
    note(sh, "D104 logic\nD105 actuator", (162.56, 233.68), size=1.3)

    sh.symbol("power:PWR_FLAG", "#FLG25", "PWR_FLAG", at=(66.04, 243.84),
              hide_ref=True, val_at=(66.04, 240.03))
    gnd(sh, (66.04, 243.84), length=3.81)

    # ------------------------------------------------------------- budget
    note(sh,
         "LOGIC RAIL  +5V                                 ACTUATOR RAIL  5V_PWR\n"
         "\n"
         "    AT89S52 + crystal . . . . .   25 mA             2 x relay coil  . . . . . .  160 mA\n"
         "    ATmega32U4 USB bridge . . .   30 mA             4 x servo, holding  . . . .  800 mA\n"
         "    16x2 LCD with backlight . .   20 mA             4 x servo, moving . . . . . 2000 mA\n"
         "    4-digit 7-seg, muxed  . . .   35 mA             2 x DC motor, running . . . 1000 mA\n"
         "    8 indicator LEDs  . . . . .   25 mA             2 x DC motor, stalled . . . 3000 mA\n"
         "    MCP3208 + MCP4922 + opamp .    8 mA\n"
         "    sensors on 3V3  . . . . . .   10 mA         A buck rated 3 A cannot do all of that at\n"
         "    IR receiver + pull-ups  . .   12 mA         once, and nothing on the board stops you\n"
         "    ------------------------------------         from trying.  The rail sags, the MCU\n"
         "    about 165 mA typical                         browns out, and the lab goes quiet.\n"
         "\n"
         "INPUT SIDE                                       So: two servos and one motor, or four\n"
         "\n"
         "    15 V x 2 A contract . . . .    30 W          servos, or two motors.  Printed on the\n"
         "     9 V x 2 A contract . . . .    18 W          silkscreen next to the terminal blocks,\n"
         "    buck at ~90%, 5 V out . . .   3 A limit      because nobody reads the schematic.\n"
         "\n"
         "    The 3 A ceiling is the converter, not the charger.  Each actuator branch has its own\n"
         "    PPTC on the actuators sheet, so one stalled motor trips its own fuse instead of the rail.",
         (205.74, 191.77), size=1.45, color=(70, 70, 70, 1.0))

    # --------------------------------------------------------- page notes
    sh.text("RAILS", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "One buck, one jumper, three rails: 5V_PWR for things that move, +5V for logic, +3V3 for sensors.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "WHY A SWITCHER AND NOT THE R-78E MODULE FROM V2 REV A\n"
         "    The R-78E is a 1 A brick and costs more than this whole circuit.  At 3 A the discrete design is the only\n"
         "    option, and laying it out is itself the lesson: the loop from C111-C113 through the IC to D103 and back is\n"
         "    the one that radiates, the feedback divider has to be referenced to quiet ground, and the thermal pad has\n"
         "    to be stitched down with vias or the part shuts off at a current it is nominally rated for.\n"
         "\n"
         "    Every value on this page came out of the datasheet's design procedure rather than a reference design, and\n"
         "    the arithmetic is written out in docs/BUCK_DESIGN.md so it can be checked or redone for a different load.",
         (20.32, 39.37), size=1.6, color=(70, 70, 70, 1.0))
    return sh
