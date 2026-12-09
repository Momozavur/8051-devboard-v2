"""LEDs, DIP switch, buzzer and interrupt buttons."""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, cap, res)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "userio", "LEDs, Switches, Buzzer")

    box(sh, (20.32, 85.09), (228.6, 177.8), "io", "8 INDICATOR LEDS  (ACTIVE LOW)")
    box(sh, (234.95, 85.09), (400.05, 177.8), "io", "8-WAY DIP SWITCH")
    box(sh, (20.32, 184.15), (140.97, 245.11), "io", "PIEZO BUZZER")
    box(sh, (147.32, 184.15), (298.45, 266.7), "io",
        "INT0 / INT1 PUSHBUTTONS  (DEBOUNCED)")

    # ============================================================== LEDs
    xs = [40.64 + 22.86 * i for i in range(8)]
    for i, x in enumerate(xs):
        r = res(sh, "R%d" % (37 + i), "1k", (x, 116.84), fields=_f("RES"))
        sh.wire((x, 106.68), r.pin("1"))
        d = sh.symbol("Device:LED_Small", "D%d" % (5 + i), "RED",
                      at=(x, 129.54), rot=90, footprint=FP["LED"],
                      datasheet=P["LEDR"]["Datasheet"],
                      ref_at=(x + 3.3, 128.27), val_at=(x + 3.3, 130.81),
                      ref_justify="right", val_justify="right", fields=_f("LEDR"))
        sh.wire(r.pin("2"), d.pin("2"))
        sh.wire(d.pin("1"), (x, 139.7))
        sh.glabel("LED%d" % i, (x, 139.7), 270, size=1.4)
    sh.wire((xs[0], 106.68), (xs[-1], 106.68))
    for x in xs[1:]:
        sh.junction((x, 106.68))
    sh.wire((xs[0], 106.68), (xs[0], 101.6))
    jp8_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "2", (40.64, 101.6))
    jp8 = sh.symbol("Connector_Generic:Conn_01x02", "JP8", "LED PWR", at=jp8_at,
                    footprint=hdr_fp(2), ref_at=(47.0, 96.52),
                    val_at=(47.0, 99.06), ref_justify="left",
                    val_justify="left", fields=_f("HDR1X40"))
    v5(sh, jp8.pin("1"), length=3.81)

    j19 = header(sh, "J19", 8, (30.48, 152.4), face="R", value="LED BANK",
                 hide_val=False, ref_at=(25.4, 143.51), val_at=(25.4, 146.05),
                 fields=_f("HDR1X40"))
    for i in range(8):
        stub(sh, j19.pin(str(i + 1)), "R", "LED%d" % i, length=6.35, size=1.4,
             label="global")
    note(sh, "The LEDs hang between +5V and the port pin, so a LOW lights them.\n"
             "An 8051 sinks 10-20 mA happily but sources only microamps through\n"
             "its weak pull-up - wire an LED the other way round and it stays dark.\n"
             "Pull JP8 to take all eight off the rail at once.",
         (71.12, 152.4), size=1.4)

    # ====================================================== DIP switch
    sw3 = sh.symbol("Switch:SW_DIP_x08", "SW3", P["DIP8"]["MPN"],
                    at=(279.4, 130.81),
                    footprint="Button_Switch_THT:SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm",
                    datasheet=P["DIP8"]["Datasheet"],
                    ref_at=(266.7, 108.0), val_at=(266.7, 110.49),
                    ref_justify="left", val_justify="left", fields=_f("DIP8"))
    for i in range(8):
        y = 120.65 + 2.54 * i
        sh.wire((271.78, y), (259.08, y))
    sh.wire((259.08, 120.65), (259.08, 138.43))
    for i in range(1, 7):
        sh.junction((259.08, 120.65 + 2.54 * i))
    gnd(sh, (259.08, 138.43), length=6.35)
    for i in range(8):
        stub(sh, sw3.pin(str(16 - i)), "R", "SW%d" % i, length=7.62, size=1.4)

    # Same two-quad arrangement as RN1/RN3 on the MCU sheet: the stocked
    # SMD array has four isolated elements and no common pin.
    pull = []
    for k, (ref, ax) in enumerate((("RN2", 320.04), ("RN4", 335.28))):
        rn = sh.symbol("Device:R_Pack04", ref, "10k", at=(ax, 147.32),
                       footprint=FP["RN4"], datasheet=P["RNET"]["Datasheet"],
                       ref_at=(ax - 5.08, 128.27), val_at=(ax - 5.08, 130.81),
                       ref_justify="left", val_justify="left",
                       fields=_f("RNET"))
        pull.append(rn)
        for i in range(4):
            stub(sh, rn.pin(str(i + 1)), "D", "SW%d" % (4 * k + i),
                 length=6.35, size=1.4)
    tops = [rn.pin(str(n)) for rn in pull for n in (8, 7, 6, 5)]
    sh.wire(tops[0], tops[-1])
    for p in tops[1:-1]:
        sh.junction(p)
    tap = ((tops[3][0] + tops[4][0]) / 2.0, tops[0][1])
    sh.junction(tap)
    v5(sh, tap, length=5.08)

    j20 = header(sh, "J20", 8, (370.84, 120.65), face="R", value="DIP SW",
                 hide_val=False, ref_at=(365.76, 111.76), val_at=(365.76, 114.3),
                 fields=_f("HDR1X40"))
    for i in range(8):
        stub(sh, j20.pin(str(i + 1)), "R", "SW%d" % i, length=6.35, size=1.4,
             label="global")
    note(sh, "Closed switch = LOW.  RN2/RN4 hold the open contacts high so the module\n"
             "reads the same wherever you patch it, including Port 0.",
         (236.22, 170.18), size=1.4)

    # ========================================================== buzzer
    sh.glabel("BUZZ", (33.02, 220.98), 180, size=1.4)
    r45 = res(sh, "R45", "1k", (45.72, 220.98), rot=90, fields=_f("RES"))
    sh.wire((33.02, 220.98), r45.pin("1"))
    q7 = sh.symbol("Transistor_BJT:BC817", "Q7", P["NPN"]["MPN"],
                   at=(58.42, 220.98), footprint=FP["SOT23"],
                   datasheet=P["NPN"]["Datasheet"],
                   ref_at=(66.04, 219.71), val_at=(66.04, 222.25),
                   ref_justify="left", val_justify="left", fields=_f("NPN"))
    sh.wire(r45.pin("2"), q7.pin("1"))
    gnd(sh, q7.pin("2"), length=6.35)
    bz1 = sh.symbol("Device:Buzzer", "BZ1", P["BUZZ"]["MPN"], at=(63.5, 208.28),
                    footprint="Buzzer_Beeper:Buzzer_12x9.5RM7.6",
                    ref_at=(69.85, 205.74), val_at=(69.85, 208.28),
                    ref_justify="left", val_justify="left", fields=_f("BUZZ"))
    sh.wire(q7.pin("3"), bz1.pin("2"))
    sh.wire(bz1.pin("1"), (60.96, 200.66))
    jp10_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "2", (60.96, 200.66))
    jp10 = sh.symbol("Connector_Generic:Conn_01x02", "JP10", "BUZZ PWR",
                     at=jp10_at, footprint=hdr_fp(2), ref_at=(67.31, 195.58),
                     val_at=(67.31, 198.12), ref_justify="left",
                     val_justify="left", fields=_f("HDR1X40"))
    v5(sh, jp10.pin("1"), length=6.35)

    j21 = header(sh, "J21", 2, (111.76, 215.9), face="R", value="BUZZER",
                 hide_val=False, ref_at=(106.68, 208.28), val_at=(106.68, 210.82),
                 fields=_f("HDR1X40"))
    stub(sh, j21.pin("1"), "R", "BUZZ", length=7.62, size=1.4, label="global")
    gnd(sh, j21.pin("2"), length=6.35)
    note(sh, "PS1240 is a bare transducer, not\n"
             "a sounder: nothing is heard until\n"
             "BUZZ is toggled with a square\n"
             "wave.  About 4 kHz is loudest.",
         (88.9, 189.23), size=1.4)

    # ============================================== interrupt buttons
    for i, x0 in enumerate((172.72, 238.76)):
        r = res(sh, "R%d" % (46 + 2 * i), "10k", (x0, 201.93), fields=_f("RES"))
        v5(sh, r.pin("1"), length=6.35)
        sh.wire(r.pin("2"), (x0, 215.9))
        sh.junction((x0, 209.55))
        sh.wire((x0, 209.55), (x0 + 15.24, 209.55))
        sh.glabel("INT%d_BTN" % i, (x0 + 15.24, 209.55), 0, size=1.4)
        sh.junction((x0 + 7.62, 209.55))
        c = cap(sh, "C%d" % (25 + i), "100nF", (x0 + 7.62, 218.44))
        sh.wire((x0 + 7.62, 209.55), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)
        r2 = res(sh, "R%d" % (47 + 2 * i), "100R", (x0, 218.44), side="L",
                 fields=_f("RES"))
        swx = sh.symbol("Switch:SW_Push", "SW%d" % (4 + i), "INT%d" % i,
                        at=(x0, 229.87), rot=270,
                        footprint="Button_Switch_THT:SW_PUSH_6mm",
                        datasheet=P["TACT"]["Datasheet"],
                        ref_at=(x0 - 3.81, 228.6), val_at=(x0 - 3.81, 231.14),
                        ref_justify="right", val_justify="right",
                        fields=_f("TACT"))
        sh.wire(r2.pin("2"), swx.pin("1"))
        gnd(sh, swx.pin("2"), length=6.35)

    j22 = header(sh, "J22", 2, (279.4, 193.04), face="R", value="INT BTNS",
                 hide_val=False, ref_at=(274.32, 185.42), val_at=(274.32, 187.96),
                 fields=_f("HDR1X40"))
    for i in range(2):
        stub(sh, j22.pin(str(i + 1)), "R", "INT%d_BTN" % i, length=7.62,
             size=1.4, label="global")
    note(sh, "10k pull-up, 100R to limit the discharge surge, 100nF to swallow\n"
             "the contact bounce.  That is about 1 ms of filtering - enough for a\n"
             "level-triggered read, not enough to let you skip a software debounce\n"
             "on an edge-triggered INT0/INT1.",
         (149.86, 252.73), size=1.4)

    # ---------------------------------------------------------- page text
    sh.text("LEDS, SWITCHES, BUZZER", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "The four blocks a first assembly program actually needs: something to\n"
             "light, something to read, something to hear, something to interrupt on.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "EVERYTHING HERE IS ACTIVE LOW, ON PURPOSE\n"
         "    An 8051 port pin is quasi-bidirectional: the sink transistor is strong, the source is a pull-up of tens of\n"
         "    kilohms.  So the board is built the way the silicon wants - a LOW lights an LED, a LOW selects a digit, a\n"
         "    closed switch reads LOW.  Once that is consistent across every module, a port can be driven with one value\n"
         "    and read with another without any mental arithmetic about polarity.\n"
         "\n"
         "NOTHING IS WIRED TO A FIXED PORT\n"
         "    Each block ends at a 0.1 inch header.  Patch LED0-LED7 to P1 and the DIP switch to P2 one week, swap them\n"
         "    the next.  The power jumpers (JP8, JP10) let you take a block off the 5V rail without unplugging anything.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
