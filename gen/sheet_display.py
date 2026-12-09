"""Displays: 16x2 HD44780 character LCD and a 4-digit multiplexed 7-segment."""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, cap, res)

SEG = ("A", "B", "C", "D", "E", "F", "G", "DP")


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "display", "Displays")

    box(sh, (20.32, 76.2), (180.34, 215.9), "display", "16x2 CHARACTER LCD")
    box(sh, (186.69, 76.2), (266.7, 177.8), "display", "SEGMENT SINK DRIVER")
    box(sh, (273.05, 76.2), (400.05, 177.8), "display", "4-DIGIT DISPLAY")
    box(sh, (186.69, 184.15), (400.05, 215.9), "display",
        "SEGMENT CURRENT LIMITING")
    box(sh, (20.32, 222.25), (294.64, 279.4), "display", "DIGIT DRIVERS")
    box(sh, (300.99, 222.25), (380.0, 251.46), "display", "DIGIT SELECT HEADER")

    # ======================================================== 16x2 LCD
    lcd = sh.symbol("Display_Character:LCD-016N002L", "LCD1", P["LCD"]["MPN"],
                    at=(120.65, 130.81),
                    # Not a bare 1x16 header: the board has to reserve the
                    # whole 80 x 36 mm module, or something ends up under it.
                    footprint=FP["LCD"],
                    datasheet=P["LCD"]["Datasheet"],
                    ref_at=(93.98, 151.13), val_at=(93.98, 153.67),
                    ref_justify="right", val_justify="right", fields=_f("LCD"))

    j15 = header(sh, "J15", 8, (76.2, 128.27), face="R", value="LCD DATA",
                 hide_val=False, ref_at=(71.12, 119.38), val_at=(71.12, 121.92),
                 fields=_f("HDR1X40"))
    for i in range(8):
        y = 128.27 + 2.54 * i
        sh.wire((76.2, y), (110.49, y))
        sh.glabel("LCD_D%d" % i, (93.98, y), 0, size=1.2)

    for pin, lab in (("4", "LCD_RS"), ("5", "LCD_RW"), ("6", "LCD_E")):
        stub(sh, lcd.pin(pin), "L", lab, length=13.97, size=1.4)
    j16 = header(sh, "J16", 3, (76.2, 101.6), face="R", value="LCD CTRL",
                 hide_val=False, ref_at=(71.12, 92.71), val_at=(71.12, 95.25),
                 fields=_f("HDR1X40"))
    for i, lab in enumerate(("LCD_RS", "LCD_RW", "LCD_E")):
        stub(sh, j16.pin(str(i + 1)), "R", lab, length=10.16, size=1.4,
             label="global")

    gnd(sh, lcd.pin("1"), length=6.35)
    sh.wire(lcd.pin("2"), (120.65, 102.87))
    jp6_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "2", (120.65, 102.87))
    jp6 = sh.symbol("Connector_Generic:Conn_01x02", "JP6", "LCD PWR", at=jp6_at,
                    footprint=hdr_fp(2), ref_at=(127.0, 99.06),
                    val_at=(127.0, 101.6), ref_justify="left",
                    val_justify="left", fields=_f("HDR1X40"))
    v5(sh, jp6.pin("1"), length=6.35)
    sh.junction((120.65, 106.68))
    sh.wire((120.65, 106.68), (109.22, 106.68))
    sh.symbol("power:PWR_FLAG", "#FLG10", "PWR_FLAG", at=(109.22, 106.68),
              hide_ref=True, val_at=(109.22, 102.87))

    # contrast
    sh.wire(lcd.pin("3"), (135.89, 115.57))
    sh.wire((135.89, 115.57), (135.89, 97.79))
    sh.wire((135.89, 97.79), (166.37, 97.79))
    rv1 = sh.symbol("Device:R_Potentiometer_US", "RV1", "10k", at=(162.56, 97.79),
                    footprint="Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical",
                    datasheet=P["TRIM10K"]["Datasheet"],
                    ref_at=(156.21, 93.98), val_at=(156.21, 96.52),
                    ref_justify="right", val_justify="right", fields=_f("TRIM10K"))
    v5(sh, rv1.pin("1"), length=5.08)
    gnd(sh, rv1.pin("3"), length=5.08)

    # backlight
    sh.wire(lcd.pin("15"), (143.51, 123.19))
    sh.wire((143.51, 123.19), (143.51, 170.18))
    sh.junction((143.51, 123.19))
    sh.wire((143.51, 123.19), (143.51, 118.11))
    sh.symbol("power:PWR_FLAG", "#FLG11", "PWR_FLAG", at=(143.51, 118.11),
              hide_ref=True, val_at=(146.05, 118.11), val_justify="left")
    r24 = res(sh, "R24", "150R", (152.4, 170.18), rot=90, fields=_f("RES"))
    sh.wire((143.51, 170.18), r24.pin("1"))
    sh.wire(r24.pin("2"), (160.02, 170.18))
    sh.wire((160.02, 170.18), (160.02, 165.1))
    jp7_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "2", (160.02, 165.1))
    jp7 = sh.symbol("Connector_Generic:Conn_01x02", "JP7", "BACKLIGHT", at=jp7_at,
                    footprint=hdr_fp(2), ref_at=(166.37, 161.29),
                    val_at=(166.37, 163.83), ref_justify="left",
                    val_justify="left", fields=_f("HDR1X40"))
    v5(sh, jp7.pin("1"), length=6.35)
    sh.wire(lcd.pin("16"), (137.16, 125.73))
    sh.wire((137.16, 125.73), (137.16, 177.8))
    gnd(sh, (137.16, 177.8), length=6.35)
    for pin in ("A1", "A2", "K1", "K2"):
        sh.nc(lcd.pin(pin))

    jp5_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "1", (86.36, 160.02))
    jp5 = sh.symbol("Connector_Generic:Conn_01x02", "JP5", "R/W=GND", at=jp5_at,
                    footprint=hdr_fp(2), ref_at=(92.71, 157.48),
                    val_at=(92.71, 160.02), ref_justify="left",
                    val_justify="left", fields=_f("HDR1X40"))
    stub(sh, jp5.pin("1"), "L", "LCD_RW", length=10.16, size=1.4)
    gnd(sh, jp5.pin("2"), length=6.35)

    note(sh, "R/W is brought out, not hard-wired low, so you can poll the busy flag\n"
             "instead of padding every write with a delay loop.  Shunt JP5 if you\n"
             "would rather keep a port pin free and write blind.",
         (22.86, 185.42), size=1.4)
    note(sh, "RV1 sets contrast.  Nothing appears on a 16x2 until it is adjusted -\n"
             "a blank display almost always means the wiper, not the firmware.",
         (22.86, 198.12), size=1.4)

    # ================================================ segment sink driver
    j17 = header(sh, "J17", 8, (196.85, 142.24), face="R", value="SEG DATA",
                 hide_val=False, ref_at=(191.77, 133.35), val_at=(191.77, 135.89),
                 fields=_f("HDR1X40"))
    u5 = sh.symbol("Transistor_Array:ULN2803A", "U5", P["SEGDRV"]["MPN"],
                   at=(228.6, 147.32), footprint=FP["SO18W"],
                   ref_at=(241.3, 168.91), val_at=(241.3, 171.45),
                   ref_justify="left", val_justify="left", fields=_f("SEGDRV"))
    for i in range(8):
        y = 142.24 + 2.54 * i
        sh.wire((196.85, y), (218.44, y))
        sh.glabel("SEG_" + SEG[i], (207.01, y), 0, size=1.2)
        stub(sh, u5.pin(str(18 - i)), "R", "SR_" + SEG[i], length=7.62, size=1.4)
    gnd(sh, u5.pin("9"), length=6.35)
    sh.wire(u5.pin("10"), (238.76, 133.35))
    v5(sh, (238.76, 133.35), length=6.35)
    c24 = cap(sh, "C24", "100nF", (205.74, 120.65))
    v5(sh, c24.pin("1"), length=6.35)
    gnd(sh, c24.pin("2"), length=6.35)

    # ==================================================== 4-digit display
    ds1 = sh.symbol("Display_Character:CA56-12EWA", "DS1", P["SEG4"]["MPN"],
                    at=(320.04, 149.86),
                    footprint="Display_7Segment:CA56-12EWA",
                    datasheet=P["SEG4"]["Datasheet"],
                    ref_at=(292.1, 129.54), val_at=(292.1, 132.08),
                    ref_justify="left", val_justify="left", fields=_f("SEG4"))
    cath = ("11", "7", "4", "2", "1", "10", "5", "3")     # a b c d e f g dp
    for i, pin in enumerate(cath):
        stub(sh, ds1.pin(pin), "L", "SD_" + SEG[i], length=7.62, size=1.4)
    for i, pin in enumerate(("12", "9", "8", "6")):
        stub(sh, ds1.pin(pin), "R", "DIG%d" % (i + 1), length=7.62, size=1.4)

    # ============================================= segment current limiting
    for i, name in enumerate(SEG):
        x = 203.2 + 25.4 * i
        r = res(sh, "R%d" % (25 + i), "150R", (x, 200.66), fields=_f("RES"))
        # Labels read across, not up and down: a vertical flag at this
        # pitch runs through the box title above and out of the box below.
        sh.wire(r.pin("1"), (x, 194.31))
        sh.glabel("SR_" + name, (x, 194.31), 0, size=1.4)
        sh.wire(r.pin("2"), (x, 207.01))
        sh.glabel("SD_" + name, (x, 207.01), 0, size=1.4)

    # ======================================================= digit drivers
    for i in range(4):
        x0 = 33.02 + 66.04 * i
        y = 252.73
        sh.glabel("DSEL%d" % (i + 1), (x0, y), 180, size=1.4)
        sh.wire((x0, y), (x0 + 10.16, y))
        r = res(sh, "R%d" % (33 + i), "680R", (x0 + 12.7, y), rot=90,
                fields=_f("RES"))
        q = sh.symbol("Transistor_BJT:BC807", "Q%d" % (3 + i), P["PNP"]["MPN"],
                      at=(x0 + 22.86, y), mirror="x", footprint=FP["SOT23"],
                      datasheet=P["PNP"]["Datasheet"],
                      ref_at=(x0 + 29.21, y - 2.54), val_at=(x0 + 29.21, y),
                      ref_justify="left", val_justify="left", fields=_f("PNP"))
        sh.wire(r.pin("2"), q.pin("1"))
        v5(sh, q.pin("2"), length=6.35)
        sh.wire(q.pin("3"), (x0 + 25.4, y + 12.7))
        sh.glabel("DIG%d" % (i + 1), (x0 + 25.4, y + 12.7), 270, size=1.4)

    j18 = header(sh, "J18", 4, (317.5, 234.95), face="R", value="DIGIT SEL",
                 hide_val=False, ref_at=(312.42, 229.87), val_at=(312.42, 232.41),
                 fields=_f("HDR1X40"))
    for i in range(4):
        stub(sh, j18.pin(str(i + 1)), "R", "DSEL%d" % (i + 1), length=7.62,
             size=1.4, label="global")
    note(sh, "Active LOW: pull a digit line low to light that digit.",
         (302.26, 247.65), size=1.3)

    # ---------------------------------------------------------- page text
    sh.text("DISPLAYS", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "A 16x2 HD44780 character module and a 4-digit multiplexed 7-segment,\n"
             "each on its own signal header and its own power jumper.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))

    note(sh,
         "WHY THE 7-SEGMENT DID NOT WORK ON V1, AND WHAT IS DIFFERENT HERE\n"
         "    V1 hung four 74F573 latches off the bus with no decoupling capacitor near them, left *OE and LE with no\n"
         "    defined idle state, and gave no value at all for the segment resistor packs.  A '573 switching eight outputs\n"
         "    at once draws a spike the supply cannot answer without a local capacitor, so the latches held garbage.\n"
         "    V2 drops the latches.  Multiplexing four digits is a few lines of assembly in a timer interrupt, and that is\n"
         "    the exercise you want on a trainer board.  What is left is the part you cannot get right by guessing.\n"
         "\n"
         "    U5 is a TBD62083, not the ULN2803 that every 8051 board uses, and that matters.  A ULN2803 input is a\n"
         "    Darlington base wanting about 1 mA; an 8051 port pin driving HIGH sources only tens of microamps through its\n"
         "    weak internal pull-up, so segments come up dim or dark.  The TBD62083 has DMOS inputs that draw nothing and\n"
         "    drops 0.5 V instead of 1.3 V.  Pin-compatible, same DIP-18 socket.  Q3-Q6 source each common anode, PNPs, so\n"
         "    a LOW turns a digit on - the same polarity as every other active-low thing on this board.  At 150 ohm a lit\n"
         "    segment draws about 20 mA, a full digit 160 mA for its 1-in-4 slice: inside both the BC327 and the TBD62083.",
         (20.32, 41.91), size=1.55, color=(70, 70, 70, 1.0))
    return sh
