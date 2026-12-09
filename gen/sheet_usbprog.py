"""USB-C programmer and serial console: ATmega32U4 bridge to the AT89S52."""

from common import (P, FP, hdr_fp, hdr2_fp, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, cap, res)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "usbprog", "USB-C Programmer and Console")

    box(sh, (20.32, 95.25), (90.17, 140.97), "usb", "16 MHz CLOCK")
    box(sh, (95.25, 95.25), (149.86, 140.97), "usb", "U4 DECOUPLING")
    box(sh, (152.4, 85.09), (241.3, 226.06), "usb", "USB BRIDGE   ATmega32U4")
    box(sh, (20.32, 147.32), (142.24, 219.71), "usb",
        "BRIDGE SUPPORT AND FLASH HEADER")
    box(sh, (246.38, 95.25), (398.0, 172.72), "usb", "ISP PATH TO THE AT89S52")
    box(sh, (246.38, 179.07), (330.2, 222.25), "usb", "SERIAL CONSOLE PATH")
    box(sh, (20.32, 222.25), (165.1, 276.0), "reset",
        "TARGET RESET POLARITY INVERTER")

    # ===================================================== 16 MHz crystal
    y2 = sh.symbol("Device:Crystal", "Y2", "16.000MHz", at=(57.15, 107.95),
                   footprint=FP["XTAL"], datasheet=P["XTAL16M"]["Datasheet"],
                   ref_at=(57.15, 100.33), val_at=(57.15, 102.87),
                   fields=_f("XTAL16M"))
    sh.wire(y2.pin("1"), (45.72, 107.95))
    sh.wire(y2.pin("2"), (68.58, 107.95))
    sh.junction((45.72, 107.95))
    sh.junction((68.58, 107.95))
    stub(sh, (45.72, 107.95), "L", "XT1", length=7.62, size=1.4)
    stub(sh, (68.58, 107.95), "R", "XT2", length=7.62, size=1.4)
    for x, ref in ((45.72, "C20"), (68.58, "C21")):
        c = cap(sh, ref, "33pF", (x, 114.3))
        sh.wire((x, 107.95), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)
    note(sh, "The 32U4 needs exactly 16 MHz: USB timing is derived from it.",
         (22.86, 132.08), size=1.3)

    # ======================================================== decoupling
    xs = (97.79, 106.68, 115.57, 124.46, 133.35)
    for i, x in enumerate(xs):
        ref = "C%d" % (15 + i)
        val = "100uF 25V" if i == 4 else "100nF"
        # 8.89 mm pitch and 1.0 mm lettering: at the default size and a
        # 7.62 pitch the value of one capacitor ran under the pin lead of
        # the next.  The box borrowed the width from the clock block, which
        # had 9 mm of empty margin.
        c = cap(sh, ref, val, (x, 116.84), polarized=(i == 4), field_size=1.0)
        sh.wire((x, 106.68), c.pin("1"))
        sh.wire(c.pin("2"), (x, 125.73))
    sh.wire((xs[0], 106.68), (xs[-1], 106.68))
    sh.wire((xs[0], 125.73), (xs[-1], 125.73))
    for x in xs[1:-1]:
        sh.junction((x, 106.68))
        sh.junction((x, 125.73))
    v5(sh, (xs[-1], 106.68), length=6.35)
    gnd(sh, (xs[-1], 125.73), length=6.35)

    # ============================================================= U4
    U = (190.5, 160.02)
    u4 = sh.symbol("MCU_Microchip_ATmega:ATmega32U4-A", "U4", P["BRIDGE"]["MPN"],
                   at=U, footprint=FP["TQFP44"], datasheet=P["BRIDGE"]["Datasheet"],
                   ref_at=(154.94, 97.79), val_at=(154.94, 100.33),
                   ref_justify="left", val_justify="left", fields=_f("BRIDGE"))

    for x in (187.96, 190.5, 193.04):
        sh.wire((x, 114.3), (x, 106.68))
    sh.wire((187.96, 106.68), (198.12, 106.68))
    sh.junction((190.5, 106.68))
    sh.junction((193.04, 106.68))
    v5(sh, (198.12, 106.68), length=6.35)
    for x in (187.96, 190.5):
        sh.wire((x, 205.74), (x, 212.09))
    sh.wire((187.96, 212.09), (190.5, 212.09))
    gnd(sh, (190.5, 212.09), length=5.08)

    left = (("13", "U4_RST", "global"), ("17", "XT1", "global"),
            ("16", "XT2", "global"), ("42", "U4_AREF", "global"),
            ("7", "USB_5V", "global"), ("4", "USB_D+", "global"),
            ("3", "USB_D-", "global"), ("6", "U4_UCAP", "global"))
    for pin, lab, kind in left:
        stub(sh, u4.pin(pin), "L", lab, length=10.16, label=kind, size=1.4)

    right = (("8", "U4_SS"), ("9", "ISP_SCK_B"), ("10", "ISP_MOSI_B"),
             ("11", "ISP_MISO_B"), ("28", "LED_ERR"), ("29", "LED_HB"),
             ("30", "ISP_RSTB"), ("20", "BR_RXD"), ("21", "BR_TXD"),
             ("33", "U4_HWB"), ("1", "LED_PMODE"))
    for pin, lab in right:
        stub(sh, u4.pin(pin), "R", lab, length=7.62, size=1.4)

    for pin in ("12", "31", "32", "18", "19", "25", "22", "26", "27",
                "41", "40", "39", "38", "37", "36"):
        sh.nc(u4.pin(pin))

    # ================================== bridge support and flash header
    r18 = res(sh, "R18", "10k", (45.72, 165.1), fields=_f("RES"))
    v5(sh, r18.pin("1"), length=5.08)
    sh.wire(r18.pin("2"), (45.72, 177.8))
    sh.junction((45.72, 172.72))
    stub(sh, (45.72, 172.72), "R", "U4_RST", length=10.16, size=1.4)
    sw2 = sh.symbol("Switch:SW_Push", "SW2", "RESET", at=(45.72, 182.88), rot=270,
                    footprint="Button_Switch_THT:SW_PUSH_6mm",
                    datasheet=P["TACT"]["Datasheet"],
                    ref_at=(49.53, 181.61), val_at=(49.53, 184.15),
                    ref_justify="left", val_justify="left", fields=_f("TACT"))
    gnd(sh, sw2.pin("2"), length=6.35)

    r20 = res(sh, "R20", "10k", (71.12, 170.18), fields=_f("RES"))
    # Horizontal, not stacked above: a vertical flag here reaches up into
    # the box title.
    sh.wire(r20.pin("1"), (71.12, 161.29))
    sh.glabel("U4_HWB", (71.12, 161.29), 0, size=1.4)
    gnd(sh, r20.pin("2"), length=6.35)

    r19 = res(sh, "R19", "10k", (88.9, 170.18), fields=_f("RES"))
    v5(sh, r19.pin("1"), length=5.08)
    stub(sh, r19.pin("2"), "D", "U4_SS", length=6.35, size=1.4)

    c22 = cap(sh, "C22", "1uF", (106.68, 170.18), fields=_f("C1U_S"))
    stub(sh, c22.pin("1"), "U", "U4_UCAP", length=6.35, size=1.4)
    gnd(sh, c22.pin("2"), length=6.35)

    c23 = cap(sh, "C23", "100nF", (124.46, 170.18))
    stub(sh, c23.pin("1"), "U", "U4_AREF", length=6.35, size=1.4)
    gnd(sh, c23.pin("2"), length=6.35)

    j12_at = place_at_pin(sh, "Connector_Generic:Conn_02x03_Odd_Even", "1",
                          (104.14, 201.93))
    j12 = sh.symbol("Connector_Generic:Conn_02x03_Odd_Even", "J14", "32U4 ISP",
                    at=j12_at, footprint=hdr2_fp(3),
                    ref_at=(110.49, 194.31), val_at=(110.49, 196.85),
                    fields=_f("ISPHDR"))
    stub(sh, j12.pin("1"), "L", "ISP_MISO_B", length=10.16, size=1.4)
    stub(sh, j12.pin("3"), "L", "ISP_SCK_B", length=10.16, size=1.4)
    stub(sh, j12.pin("5"), "L", "U4_RST", length=10.16, size=1.4)
    sh.wire(j12.pin("2"), (127.0, 201.93))
    v5(sh, (127.0, 201.93), length=6.35)
    stub(sh, j12.pin("4"), "R", "ISP_MOSI_B", length=10.16, size=1.4)
    gnd(sh, j12.pin("6"), length=6.35)
    note(sh, "J12 gives the bridge its firmware the first time.",
         (22.86, 212.09), size=1.3)

    # ==================================================== ISP path block
    isp = (("R12", "ISP_SCK_B", 111.76), ("R13", "ISP_MOSI_B", 121.92),
           ("R14", "ISP_MISO_B", 132.08), ("R15", "ISP_RSTB", 142.24))
    for ref, lab, y in isp:
        r = res(sh, ref, "1k", (266.70, y), rot=90, fields=_f("RES"))
        stub(sh, r.pin("1"), "L", lab, length=2.54, size=1.4)

    jp3_at = place_at_pin(sh, "Connector_Generic:Conn_02x04_Odd_Even", "1",
                          (284.48, 127.0))
    jp3 = sh.symbol("Connector_Generic:Conn_02x04_Odd_Even", "JP3", "ISP ENABLE",
                    at=jp3_at, footprint=hdr2_fp(4),
                    ref_at=(290.83, 117.0), val_at=(290.83, 119.54),
                    fields=_f("HDR2X20"))

    funnel = ((111.76, 127.0, 276.86), (121.92, 129.54, 271.78),
              (132.08, 132.08, None), (142.24, 134.62, 276.86))
    for ysrc, ydst, xj in funnel:
        if xj is None:
            sh.wire((269.24, ysrc), (284.48, ydst))
            continue
        sh.wire((269.24, ysrc), (xj, ysrc))
        sh.wire((xj, ysrc), (xj, ydst))
        sh.wire((xj, ydst), (284.48, ydst))
    # Two staggered columns: four flags on one 2.54 mm pitch would overlap.
    for pin, lab, kind, ln in (("2", "P1.7_SCK", "global", 2.54),
                               ("4", "P1.5_MOSI", "global", 20.32),
                               ("6", "P1.6_MISO", "global", 2.54),
                               ("8", "ISP_RST", "global", 20.32)):
        stub(sh, jp3.pin(pin), "R", lab, length=ln, label=kind, size=1.4)

    j13_at = place_at_pin(sh, "Connector_Generic:Conn_02x03_Odd_Even", "1",
                          (368.3, 124.46))
    j13 = sh.symbol("Connector_Generic:Conn_02x03_Odd_Even", "J13", "AVR ISP 2x3",
                    at=j13_at, footprint=hdr2_fp(3),
                    ref_at=(368.3, 110.49), val_at=(368.3, 113.03),
                    fields=_f("ISPHDR"))
    # The 2x3 rows are on a 2.54 pitch: the middle label gets its own column.
    stub(sh, j13.pin("1"), "L", "P1.6_MISO", length=2.54, label="global", size=1.4)
    stub(sh, j13.pin("3"), "L", "P1.7_SCK", length=21.59, label="global", size=1.4)
    stub(sh, j13.pin("5"), "L", "ISP_RST", length=2.54, size=1.4)
    v5(sh, j13.pin("2"), length=6.35)
    stub(sh, j13.pin("4"), "R", "P1.5_MOSI", length=2.54, label="global", size=1.4)
    gnd(sh, j13.pin("6"), length=7.62)

    note(sh, "Shunt all four pairs of JP3 to program from the onboard bridge.  Pull them\n"
             "and the AT89S52's P1.5-P1.7 are plain port pins again, or drive J13 from an\n"
             "external USBasp.  The 1k resistors mean nothing is damaged if the 8051 is\n"
             "driving those pins while a programmer talks to them.",
         (248.92, 152.4), size=1.4)

    # ================================================= serial console path
    for ref, lab, y in (("R16", "BR_RXD", 187.96), ("R17", "BR_TXD", 198.12)):
        r = res(sh, ref, "1k", (264.16, y), rot=90, fields=_f("RES"))
        stub(sh, r.pin("1"), "L", lab, length=5.08, size=1.4)
    jp4_at = place_at_pin(sh, "Connector_Generic:Conn_02x02_Odd_Even", "1",
                          (292.1, 193.04))
    jp4 = sh.symbol("Connector_Generic:Conn_02x02_Odd_Even", "JP4", "UART ENABLE",
                    at=jp4_at, footprint=hdr2_fp(2),
                    ref_at=(298.45, 183.52), val_at=(298.45, 186.06),
                    fields=_f("HDR2X20"))
    for ysrc, ydst in ((187.96, 193.04), (198.12, 195.58)):
        sh.wire((266.7, ysrc), (276.86, ysrc))
        sh.wire((276.86, ysrc), (276.86, ydst))
        sh.wire((276.86, ydst), (292.1, ydst))
    stub(sh, jp4.pin("2"), "R", "P3.1_TXD", length=10.16, label="global", size=1.4)
    stub(sh, jp4.pin("4"), "R", "P3.0_RXD", length=10.16, label="global", size=1.4)
    note(sh, "The bridge listens on RXD1 to what the 8051 transmits, and transmits\n"
             "on TXD1 into the 8051's receiver.  Crossed over, as a console must be.",
         (248.92, 205.74), size=1.4)

    # ================================================== reset inverter
    r9 = res(sh, "R9", "10k", (60.96, 241.3), fields=_f("RES"))
    v5(sh, r9.pin("1"), length=5.08)
    sh.wire(r9.pin("2"), (60.96, 254.0))
    sh.junction((60.96, 248.92))
    stub(sh, (60.96, 248.92), "L", "ISP_RST", length=12.7, size=1.4)
    r10 = res(sh, "R10", "10k", (73.66, 254.0), rot=90, fields=_f("RES"))
    sh.wire((60.96, 254.0), r10.pin("1"))
    q2 = sh.symbol("Transistor_BJT:BC807", "Q2", P["PNP"]["MPN"],
                   at=(86.36, 254.0), mirror="x", footprint=FP["SOT23"],
                   datasheet=P["PNP"]["Datasheet"],
                   ref_at=(93.98, 251.46), val_at=(93.98, 254.0),
                   ref_justify="left", val_justify="left", fields=_f("PNP"))
    sh.wire(r10.pin("2"), q2.pin("1"))
    v5(sh, q2.pin("2"), length=6.35)
    sh.wire(q2.pin("3"), (88.9, 264.16))
    r11 = res(sh, "R11", "1k", (101.6, 264.16), rot=90, fields=_f("RES"))
    sh.wire((88.9, 264.16), r11.pin("1"))
    sh.wire(r11.pin("2"), (116.84, 264.16))
    sh.glabel("RST", (116.84, 264.16), 0, size=1.4)
    note(sh, "Every AVR-style programmer asserts the target reset LOW; the AT89S52 wants it HIGH.\n"
             "Q2 does the translation and nothing else: it can only pull RST up, so R1 on the MCU\n"
             "sheet still sets the idle level, the power-on cap still works, and SW1 still resets.",
         (22.86, 269.24), size=1.3)

    # ==================================================== status LEDs
    box(sh, (336.55, 176.53), (398.0, 231.14), "usb", "BRIDGE STATUS LEDS")
    for ref, lab, colour, key, x in (
            ("D2", "LED_HB", "GREEN", "LEDG", 347.98),
            ("D3", "LED_ERR", "RED", "LEDR", 365.76),
            ("D4", "LED_PMODE", "RED", "LEDR", 383.54)):
        r = res(sh, "R%d" % (21 + (x > 350) + (x > 370)), "1k", (x, 203.2),
                fields=_f("RES"))
        stub(sh, r.pin("1"), "U", lab, length=3.81, size=1.2)
        d = sh.symbol("Device:LED_Small", ref, colour, at=(x, 210.82), rot=90,
                      footprint=FP["LED"], datasheet=P[key]["Datasheet"],
                      ref_at=(x + 3.3, 209.55), val_at=(x + 3.3, 212.09),
                      ref_justify="right", val_justify="right", fields=_f(key))
        sh.wire(r.pin("2"), d.pin("2"))
        gnd(sh, d.pin("1"), length=6.35)

    # =============================== USB-C program / console inlet  (J7)
    # J7 is the data port.  J2 on the power sheet is the PD power inlet and
    # carries no data; keeping them apart means a laptop can hold the console
    # open while a charger runs the motors.
    # Kept in the top-right corner: the bottom-right of every A3 sheet
    # belongs to the title block, and a filled box there hides it.
    box(sh, (246.38, 30.48), (398.0, 93.98), "usb",
        "USB-C PROGRAM / CONSOLE INLET")
    j7 = sh.symbol("Connector:USB_C_Receptacle_USB2.0_16P", "J7",
                   P["USBC"]["MPN"], at=(287.02, 59.69),
                   footprint="Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
                   ref_at=(274.32, 43.18), val_at=(274.32, 45.72),
                   ref_justify="right", val_justify="right",
                   fields=dict(_f("USBC"), Role="DATA + 5V LOGIC"))

    f1 = sh.symbol("Device:Polyfuse_Small", "F1", "1.1A", at=(320.04, 44.45),
                   rot=90, footprint=FP["FUSE_S"], ref_at=(320.04, 38.74),
                   val_at=(320.04, 41.28), fields=_f("PTC110"))
    sh.wire(j7.pin("A4"), f1.pin("1"))
    sh.wire(f1.pin("2"), (355.6, 44.45))
    sh.glabel("USB_5V", (355.6, 44.45), 0, size=1.4)
    sh.junction((340.36, 44.45))
    sh.wire((340.36, 44.45), (340.36, 36.83))
    sh.symbol("power:PWR_FLAG", "#FLG26", "PWR_FLAG", at=(340.36, 36.83),
              hide_ref=True, val_at=(340.36, 33.02))

    # One Rd per CC line.  A single shared resistor would make the cable
    # orientation decide whether the board powers up at all.
    for pin, ref, x, y in (("A5", "R3", 350.52, 49.53),
                           ("B5", "R4", 368.3, 52.07)):
        sh.wire(j7.pin(pin), (x, y))
        r = res(sh, ref, "5.1k", (x, y + 7.62), fields=_f("RES"))
        sh.wire((x, y), r.pin("1"))
        gnd(sh, r.pin("2"), length=6.35)

    for pins, x, lab in ((("A7", "B7"), 320.04, "USB_D-"),
                         (("A6", "B6"), 327.66, "USB_D+")):
        ys = []
        for pin in pins:
            pt = j7.pin(pin)
            sh.wire(pt, (x, pt[1]))
            ys.append(pt[1])
        sh.wire((x, ys[0]), (x, ys[1]))
        sh.junction((x, ys[1]))
        sh.wire((x, ys[0]), (x + 12.7, ys[0]))
        sh.glabel(lab, (x + 12.7, ys[0]), 0, size=1.4)

    sh.nc(j7.pin("A8"))
    sh.nc(j7.pin("B8"))
    gnd(sh, j7.pin("A1"), length=6.35)
    gnd(sh, j7.pin("SH"), length=6.35)

    note(sh, "500 mA from a USB 2.0 host, 900 mA from USB 3.  F1 is a 1.1 A\n"
             "PPTC: it will not stop a host's own protection tripping, but it\n"
             "does stop a shorted patch wire from being the thing that trips it.",
         (304.80, 76.20), size=1.3)

    # --------------------------------------------------------- page text
    sh.text("USB-C PROGRAMMER AND CONSOLE", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "One USB-C socket does everything: it powers the board, it flashes the\n"
             "AT89S52, and it carries the serial console.  An ATmega32U4 is the bridge.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))

    note(sh,
         "WHY A 32U4 AND NOT AN FT232\n"
         "    An FT232 is only a UART; it cannot drive an ISP bus, so a board\n"
         "    built around one still needs a second programmer.  The 32U4 speaks\n"
         "    USB in firmware, so the same chip can be an STK500v1 ISP programmer\n"
         "    or a USB-serial console.  It also runs at 5V, so nothing between it\n"
         "    and the AT89S52 needs level shifting.\n"
         "\n"
         "FIRMWARE   (flash once through J12, then over USB-C)\n"
         "    Programming:  the stock Arduino 'ArduinoISP' sketch.  Pin 9 (PB5)\n"
         "        is the heartbeat, pin 8 (PB4) the error flag, pin 7 (PE6) lights\n"
         "        while in programming mode, pin 10 (PB6) drives the target reset.\n"
         "        Then:   avrdude -c stk500v1 -p 89s52 -P <port> -b 19200\n"
         "                       -U flash:w:prog.hex\n"
         "        Use avrdude 7.x or newer; older builds mis-handle the 89S52.\n"
         "    Console:  any USB-CDC passthrough sketch bridging Serial to Serial1.\n"
         "    The two are separate sketches.  Swapping takes one upload over the\n"
         "    same USB-C port, because the 32U4 keeps its own USB bootloader.\n"
         "\n"
         "CLOCK NOTE\n"
         "    SCK out of the bridge must stay under Fosc/16 of the target, which\n"
         "    is 691 kHz at 11.0592 MHz.  ArduinoISP's default is well below that.",
         (171.45, 228.6), size=1.5, color=(70, 70, 70, 1.0))
    return sh
