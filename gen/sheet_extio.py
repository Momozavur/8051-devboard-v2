"""External I/O: IR receiver, encoder ports, ultrasonic port, sensor port."""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, v33, cap_s, res_s)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "extio", "External I/O: IR, Encoders, Rangefinder")

    box(sh, (20.32, 60.96), (160.02, 160.02), "io", "IR RECEIVER  38 kHz")
    box(sh, (165.10, 60.96), (398.78, 160.02), "io",
        "QUADRATURE ENCODER PORTS  x2")
    box(sh, (20.32, 165.10), (203.20, 254.00), "io",
        "ULTRASONIC RANGEFINDER  (HC-SR04 and friends)")
    box(sh, (208.28, 165.10), (398.78, 251.46), "io",
        "GENERAL SENSOR PORT")

    # ====================================================== IR receiver
    u32 = sh.symbol("Interface_Optical:TSOP382xx", "U32", P["IRRX"]["MPN"],
                    at=(78.74, 101.60), footprint=FP["IRRX"],
                    ref_at=(60.96, 66.04), val_at=(60.96, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("IRRX"))
    # Vishay's own recommended supply filter: 100 ohm series, 4.7 uF to GND.
    r150 = res_s(sh, "R150", "100R", (104.14, 96.52), rot=90)
    sh.wire(u32.pin("3"), (88.90, 96.52))
    sh.wire((88.90, 96.52), r150.pin("1"))
    v5(sh, r150.pin("2"), length=6.35)
    sh.junction((93.98, 96.52))
    sh.wire((93.98, 96.52), (93.98, 88.90))
    sh.symbol("power:PWR_FLAG", "#FLG40", "PWR_FLAG", at=(93.98, 88.90),
              hide_ref=True, val_at=(93.98, 85.09))
    c150 = cap_s(sh, "C150", "10uF", (93.98, 105.41))
    sh.junction((93.98, 96.52))
    sh.wire((93.98, 96.52), c150.pin("1"))
    gnd(sh, c150.pin("2"), length=6.35)
    gnd(sh, u32.pin("2"), length=8.89)

    sh.wire(u32.pin("1"), (104.14, 101.60))
    sh.wire((104.14, 101.60), (139.70, 101.60))
    sh.glabel("IR_OUT", (139.70, 101.60), 0, size=1.4)
    # OUT is open-drain with a weak internal pull-up; 10k to +5V makes the
    # idle level stiff enough for a long ribbon back to INT0.
    r151 = res_s(sh, "R151", "10k", (116.84, 93.98))
    sh.wire(r151.pin("2"), (116.84, 101.60))
    sh.junction((116.84, 101.60))
    v5(sh, r151.pin("1"), length=6.35)

    note(sh, "TSOP38238: 38 kHz carrier, AGC4, active LOW, and it idles high.\n"
             "It is a through-hole part on purpose - it has to look out over\n"
             "the edge of the board, not up at the ceiling.\n"
             "\n"
             "R150 and C150 are not optional decoupling.  The datasheet asks\n"
             "for them because the receiver's own AGC pulls current in bursts\n"
             "at the carrier rate, and a shared rail with four servos on it\n"
             "is exactly the case they were written for.\n"
             "\n"
             "Jumper IR_OUT to INT0 and decode NEC frames in the interrupt:\n"
             "a 9 ms leader, a 4.5 ms space, then 32 bits where a 560 us mark\n"
             "and a 560 us space is 0 and a 1690 us space is 1.  Timer 1 in\n"
             "16-bit mode measures the gaps; no library needed.",
         (22.86, 125.73), size=1.35)

    # ================================================== encoder ports
    # One horizontal row per channel, 24 mm apart.  Stacked at the 2.54 mm
    # connector pitch the two sets of resistor fields and the two output
    # labels land on top of each other, and a pull-up column drawn up from
    # the lower row crosses the upper row's output wire.
    for n in range(2):
        x0 = 190.50 + n * 104.14
        ref = "J%d" % (40 + n)
        j = header(sh, ref, 4, (x0, 88.90), face="R", value="ENCODER %d" % (n + 1),
                   hide_val=False, ref_at=(x0 - 16.51, 80.01),
                   val_at=(x0 - 16.51, 82.55), fields=_f("HDR1X40"))
        v5(sh, j.pin("1"), length=7.62)
        gnd(sh, j.pin("4"), length=7.62)
        for ch, (y, glen) in enumerate(((91.44, 2.54), (115.57, 6.35))):
            pin = str(2 + ch)
            lab = "ENC%d%s" % (n + 1, "AB"[ch])
            xr = x0 + 15.24 + ch * 15.24
            py = j.pin(pin)[1]
            if y == py:
                sh.wire(j.pin(pin), (xr, y))
            else:
                sh.wire(j.pin(pin), (x0 + 7.62, py))
                sh.wire((x0 + 7.62, py), (x0 + 7.62, y))
                sh.wire((x0 + 7.62, y), (xr, y))
            # 10k pull-up: most encoders are open collector or a bare switch
            ru = res_s(sh, "R%d" % (152 + n * 4 + ch * 2), "10k",
                       (xr, y - 10.16))
            sh.wire((xr, y), ru.pin("2"))
            v5(sh, ru.pin("1"), length=3.81)
            sh.junction((xr, y))
            # RC debounce, then a series resistor into the port pin
            cf = cap_s(sh, "C%d" % (151 + n * 2 + ch), "10nF", (xr, y + 11.43))
            sh.wire((xr, y), cf.pin("1"))
            gnd(sh, cf.pin("2"), length=glen)
            rs = res_s(sh, "R%d" % (153 + n * 4 + ch * 2), "1k", (xr + 8.89, y), rot=90)
            sh.wire((xr, y), rs.pin("1"))
            sh.wire(rs.pin("2"), (xr + 17.78, y))
            sh.glabel(lab, (xr + 17.78, y), 0, size=1.3)

    note(sh, "+5V / A / B / GND.  The 10k pull-ups suit an open-collector optical encoder or a bare mechanical\n"
             "one; a push-pull encoder simply ignores them.  10 nF to ground gives a 100 us corner with the 10k,\n"
             "which filters contact bounce and still passes 2000 edges a second - a 20-slot wheel at 100 rev/s.\n"
             "Lift the capacitors if you need more than that: they are the first thing to blame when a fast\n"
             "encoder reads low.\n"
             "\n"
             "Quadrature in software: jumper A to INT0 and read B in the handler.  B high on a falling A edge is\n"
             "one direction, B low is the other - a 2-bit lookup table and about fifteen instructions.  For speed\n"
             "alone, jumper A to T0 and let the hardware counter do it with no interrupt at all.",
         (167.64, 140.97), size=1.3)

    # ================================================= ultrasonic port
    j42 = header(sh, "J42", 4, (60.96, 190.50), face="R", value="HC-SR04",
                 hide_val=False, ref_at=(55.88, 181.61), val_at=(55.88, 184.15),
                 fields=_f("HDR1X40"))
    v5(sh, j42.pin("1"), length=7.62)
    gnd(sh, j42.pin("4"), length=7.62)
    r160 = res_s(sh, "R160", "330R", (83.82, 193.04), rot=90)
    sh.wire(j42.pin("2"), (71.12, 193.04))
    sh.wire((71.12, 193.04), r160.pin("1"))
    sh.wire(r160.pin("2"), (111.76, 193.04))
    sh.glabel("US_TRIG", (111.76, 193.04), 0, size=1.3)
    r161 = res_s(sh, "R161", "330R", (83.82, 203.20), rot=90)
    sh.wire(j42.pin("3"), (71.12, 195.58))
    sh.wire((71.12, 195.58), (71.12, 203.20))
    sh.wire((71.12, 203.20), r161.pin("1"))
    sh.wire(r161.pin("2"), (111.76, 203.20))
    sh.glabel("US_ECHO", (111.76, 203.20), 0, size=1.3)
    note(sh, "+5V / TRIG / ECHO / GND, the HC-SR04 pinout exactly.\n"
             "\n"
             "No divider on ECHO.  Every board that needs one is a 3.3 V board; this\n"
             "one is 5 V logic and the HC-SR04 drives a clean 5 V, so a divider would\n"
             "only add error.  330R in series on both lines limits the damage if the\n"
             "module is plugged in backwards, which it will be.\n"
             "\n"
             "Measuring it: pulse TRIG high for 10 us, then time how long ECHO stays\n"
             "high with Timer 1 in 16-bit mode.  Distance in cm is the echo time in\n"
             "microseconds divided by 58 - and at 11.0592 MHz one machine cycle is\n"
             "1.085 us, so a count of 53 is one centimetre.  Divide by 53, not 58,\n"
             "and skip the microsecond conversion entirely.",
         (22.86, 215.90), size=1.35)

    # ================================================ general sensor port
    j43 = header(sh, "J43", 6, (248.92, 190.50), face="R", value="SENSOR",
                 hide_val=False, ref_at=(243.84, 181.61), val_at=(243.84, 184.15),
                 fields=_f("HDR1X40"))
    sh.wire(j43.pin("1"), (259.08, 190.50))
    sh.wire((259.08, 190.50), (259.08, 185.42))
    v5(sh, (259.08, 185.42), length=0)
    sh.wire(j43.pin("2"), (266.70, 193.04))
    sh.wire((266.70, 193.04), (266.70, 185.42))
    v33(sh, (266.70, 185.42), length=0)
    gnd(sh, j43.pin("6"), length=7.62)
    for i, lab in enumerate(("EXT_AIN0", "EXT_AIN1", "EXT_DIO")):
        pin = str(3 + i)
        py = j43.pin(pin)[1]
        y = 195.58 + i * 8.89
        r = res_s(sh, "R%d" % (162 + i), "330R", (276.86, y), rot=90)
        # a jog column per signal, decreasing to the left, so no drop
        # lands on - or crosses - the one beside it
        xj = 259.08 - i * 2.54
        sh.wire(j43.pin(pin), (xj, py))
        if y != py:
            sh.wire((xj, py), (xj, y))
        sh.wire((xj, y), r.pin("1"))
        sh.wire(r.pin("2"), (297.18, y))
        sh.glabel(lab, (297.18, y), 0, size=1.3)
    note(sh, "1  +5V\n2  +3V3\n3  AIN0\n4  AIN1\n5  DIO\n6  GND",
         (231.14, 187.96), size=1.3, color=(90, 90, 90, 1.0))
    note(sh, "Both rails on one connector so a 3.3 V breakout and a 5 V one use the\n"
             "same cable, and two analogue lines that land on spare MCP3208 channels.\n"
             "\n"
             "330R in series everywhere.  Every SMD part on this board is soldered down\n"
             "for good, so the series resistor is the only thing standing between a\n"
             "student's miswired sensor and a dead chip.  It costs a tenth of a cent\n"
             "and about 0.3% of the ADC reading.",
         (210.82, 222.25), size=1.35)

    sh.text("EXTERNAL I/O", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "The ports that make this a mechatronics board: position in, distance in, remote in.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "Everything on this page terminates in a global label, and every one of those labels appears again on the bus sheet next to\n"
         "a shunt header.  Nothing here owns a port pin.  An encoder channel is worth an interrupt and a rangefinder echo is worth a\n"
         "timer capture, but there are only two external interrupts and two timers on an AT89S52, so the allocation has to be a\n"
         "decision made per lab rather than a decision made once in copper.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
