"""Actuators: two mains-rated relays, a dual H-bridge, four servo ports.

Everything on this page runs from 5V_PWR, the buck output, not from the logic
rail.  Each branch has its own PPTC so one jammed mechanism trips its own
fuse and leaves the MCU running.
"""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, rail, cap_s, cap_s_fields, res_s)


def _f(key):
    return dict(P[key])


def _branch(sh, ref, ampstr, key, at, label):
    """A PPTC from +5VP to a named branch rail."""
    f = sh.symbol("Device:Polyfuse_Small", ref, ampstr, at=at,
                  footprint=FP["FUSE_S"],
                  ref_at=(at[0] - 3.81, at[1] - 1.27),
                  val_at=(at[0] - 3.81, at[1] + 1.27),
                  ref_justify="right", val_justify="right", fields=_f(key))
    rail(sh, "+5VP", f.pin("1"), "U", length=6.35)
    sh.wire(f.pin("2"), (at[0], at[1] + 10.16))
    sh.glabel(label, (at[0], at[1] + 10.16), 270, size=1.4)
    sh.junction((at[0], at[1] + 7.62))
    sh.wire((at[0], at[1] + 7.62), (at[0] + 12.70, at[1] + 7.62))
    sh.symbol("power:PWR_FLAG", "#FLGA%s" % ref[1:], "PWR_FLAG",
              at=(at[0] + 12.70, at[1] + 7.62), rot=90, hide_ref=True,
              val_at=(at[0] + 13.97, at[1] + 4.44))
    return f


def build(lib):
    sh = new_sheet(lib, "actuators", "Relays, H-Bridge, Servos")

    box(sh, (20.32, 60.96), (200.66, 177.80), "io",
        "RELAYS   2 x SPDT, DMOS DRIVER")
    box(sh, (205.74, 60.96), (398.78, 177.80), "io",
        "DRV8833   DUAL H-BRIDGE")
    box(sh, (20.32, 182.88), (200.66, 254.00), "io", "SERVO PORTS  x4")
    box(sh, (205.74, 182.88), (398.78, 251.46), "io", "WHAT YOU CAN AND CANNOT DO")

    # ================================================= relay branch + driver
    _branch(sh, "F11", "1.1A", "PTC110", (33.02, 83.82), "RLY_V")

    u30 = sh.symbol("Transistor_Array:ULN2803A", "U30", P["SEGDRV_SMD"]["MPN"],
                    at=(88.90, 109.22), footprint=FP["SO18W"],
                    ref_at=(76.20, 66.04), val_at=(76.20, 68.58),
                    ref_justify="left", val_justify="left",
                    fields=_f("SEGDRV_SMD"))
    sh.wire(u30.pin("10"), (99.06, 93.98))
    sh.glabel("RLY_V", (99.06, 93.98), 90, size=1.4)
    gnd(sh, u30.pin("9"), length=6.35)

    ins = (("1", "RLY1_DRV"), ("2", "RLY2_DRV"), ("3", "AUX1_IN"),
           ("4", "AUX2_IN"), ("5", "AUX3_IN"), ("6", "AUX4_IN"),
           ("7", "AUX5_IN"), ("8", "AUX6_IN"))
    for pin, lab in ins:
        stub(sh, u30.pin(pin), "L", lab, length=15.24, label="global", size=1.3)
    outs = (("18", "K1_COIL", "global"), ("17", "K2_COIL", "global"),
            ("16", "AUX1_O", "global"), ("15", "AUX2_O", "global"),
            ("14", "AUX3_O", "global"), ("13", "AUX4_O", "global"),
            ("12", "AUX5_O", "global"), ("11", "AUX6_O", "global"))
    for pin, lab, kind in outs:
        stub(sh, u30.pin(pin), "R", lab, length=7.62, label=kind, size=1.3)

    # coil-current indicators
    for rref, dref, lab, y in (("R140", "D110", "K1_COIL", 86.36),
                               ("R141", "D111", "K2_COIL", 132.08)):
        r = res_s(sh, rref, "2.2k", (123.19, y))
        # Short stubs: the K1 branch's bottom flag and the K2 branch's top
        # flag share this column and would otherwise run into each other.
        sh.wire(r.pin("1"), (123.19, y - 6.35))
        sh.glabel("RLY_V", (123.19, y - 6.35), 90, size=1.2)
        d = sh.symbol("Device:LED_Small", dref, "AMBER", at=(123.19, y + 11.43),
                      rot=90, footprint=FP["LED"],
                      ref_at=(126.99, y + 10.16), val_at=(126.99, y + 12.70),
                      ref_justify="right", val_justify="right", fields=_f("LEDR"))
        sh.wire(r.pin("2"), d.pin("2"))
        sh.wire(d.pin("1"), (123.19, y + 15.24))
        sh.glabel(lab, (123.19, y + 15.24), 270, size=1.2)

    j39 = header(sh, "J39", 8, (170.18, 152.40), face="L", value="AUX SINKS",
                 hide_val=False, ref_at=(175.26, 143.51),
                 val_at=(175.26, 146.05), fields=_f("HDR1X40"))
    for i in range(6):
        stub(sh, j39.pin(str(i + 1)), "L", "AUX%d_O" % (i + 1), length=10.16,
             size=1.3)
    sh.wire(j39.pin("7"), (160.02, 167.64))
    sh.glabel("RLY_V", (160.02, 167.64), 180, size=1.3)
    gnd(sh, j39.pin("8"), length=2.54)
    note(sh, "AUX1-6: open collector to GND, 500 mA each,\n"
             "clamped to RLY_V by the array's own diodes.",
         (99.06, 172.72), size=1.2)

    # relays.  Pin map, from Omron K100-E1-08 "Terminal Arrangement /
    # Internal Connections (Bottom View)":  2 and 5 are the coil, 1 is the
    # common pole, 3 is NO and 4 is NC.
    for kref, jref, cy in (("K1", "J31", 96.52), ("K2", "J32", 139.70)):
        k = sh.symbol("Relay:G5LE-1", kref, P["RELAY"]["MPN"],
                      at=(152.40, cy), footprint=FP["RELAY"],
                      ref_at=(163.83, cy - 17.78), val_at=(163.83, cy - 15.24),
                      ref_justify="left", val_justify="left",
                      fields=_f("RELAY"))
        sh.wire(k.pin("5"), (147.32, cy - 15.24))
        sh.glabel("RLY_V", (147.32, cy - 15.24), 90, size=1.3)
        stub(sh, k.pin("2"), "L", kref + "_COIL", length=10.16, size=1.3)

        j = header(sh, jref, 3, (185.42, cy + 2.54), face="L",
                   value="K%s OUT" % kref[-1], hide_val=False,
                   ref_at=(180.34, cy - 6.35), val_at=(180.34, cy - 3.81),
                   footprint=FP["TERM3"], fields=_f("TERM3"))
        # 1 = NO, 2 = NC, 3 = COM, in that order on the terminal block
        sh.wire(k.pin("3"), (165.10, cy - 7.62))
        sh.wire((165.10, cy - 7.62), (165.10, cy + 2.54))
        sh.wire((165.10, cy + 2.54), j.pin("1"))
        # NC goes over the top of the can: straight down from pin 4 would
        # draw the wire across the relay body and its own pin number.
        sh.wire(k.pin("4"), (154.94, cy - 12.70))
        sh.wire((154.94, cy - 12.70), (167.64, cy - 12.70))
        sh.wire((167.64, cy - 12.70), (167.64, cy + 5.08))
        sh.wire((167.64, cy + 5.08), j.pin("2"))
        sh.wire(k.pin("1"), j.pin("3"))
        sh.text("1 NO\n2 NC\n3 COM", (192.0, cy + 1.27), size=1.2,
                color=(90, 90, 90, 1.0))

    note(sh, "TBD62083AFG, a DMOS array, not a Darlington.  A ULN2803's input needs\n"
             "about 1 mA of base current; an 8051 port pin sourcing through its weak\n"
             "internal pull-up cannot supply that, so the classic ULN2803 relay board\n"
             "works from a 5 V micro and not from this one.  The DMOS inputs draw\n"
             "nothing.  Clamp diodes for the coils are inside the package, returned\n"
             "to pin 10 - which is why pin 10 goes to RLY_V and not to +5V.\n"
             "\n"
             "Six channels are spare: 500 mA each to ground, brought out as\n"
             "AUX1..AUX6 for solenoids, valves, or a second pair of relays.",
         (22.86, 148.59), size=1.35)

    # ======================================================== DRV8833
    _branch(sh, "F12", "2.0A", "PTC200", (218.44, 83.82), "MOT_V")

    u31 = sh.symbol("Driver_Motor:DRV8833PWP", "U31", P["HBRIDGE"]["MPN"],
                    at=(294.64, 118.11), footprint=FP["HTSSOP16"],
                    ref_at=(269.24, 66.04), val_at=(269.24, 68.58),
                    ref_justify="left", val_justify="left",
                    fields=_f("HBRIDGE"))
    sh.wire(u31.pin("12"), (302.26, 93.98))
    sh.glabel("MOT_V", (302.26, 93.98), 90, size=1.4)
    gnd(sh, u31.pin("13"), length=6.35)

    # VM bulk: 10 uF minimum per the datasheet, plus an electrolytic because
    # a motor reversing is a far bigger step than the ceramic alone can hold.
    # Under the chip rather than beside it: the band left of pins 1..11 is
    # only 5 mm tall and three grounds will not fit in it without landing on
    # the nSLEEP wire.
    for x, ref, val, pol, fp in ((210.82, "C140", "100uF 25V", True, None),
                                 (228.60, "C141", "22uF", False, None),
                                 (246.38, "C142", "100nF", False, None)):
        c = cap_s(sh, ref, val, (x, 140.97), polarized=pol, footprint=fp)
        sh.wire(c.pin("1"), (x, 134.62))
        sh.glabel("MOT_V", (x, 134.62), 90, size=1.3)
        gnd(sh, c.pin("2"), length=3.81)

    # VINT: 2.2 uF to GND.  VCP: 10 nF to VM.  Both datasheet-mandated.
    sh.wire(u31.pin("14"), (299.72, 88.90))
    sh.wire((299.72, 88.90), (314.96, 88.90))
    sh.junction((309.88, 88.90))
    sh.wire((309.88, 88.90), (309.88, 81.28))
    sh.symbol("power:PWR_FLAG", "#FLG35", "PWR_FLAG", at=(309.88, 81.28),
              hide_ref=True, val_at=(309.88, 77.47))
    sh.junction((314.96, 88.90))
    c143 = cap_s(sh, "C143", "2.2uF", (314.96, 96.52))
    sh.wire((314.96, 88.90), c143.pin("1"))
    gnd(sh, c143.pin("2"), length=6.35)
    c144 = sh.symbol("Device:C_Small", "C144", "10nF", at=(271.78, 110.49),
                     rot=90, footprint=FP["C_S"],
                     ref_at=(268.00, 101.60), val_at=(268.00, 104.14),
                     fields=cap_s_fields("10nF"))
    sh.wire(u31.pin("11"), c144.pin("2"))
    sh.wire(c144.pin("1"), (269.24, 116.84))
    sh.wire((269.24, 116.84), (261.62, 116.84))
    sh.glabel("MOT_V", (261.62, 116.84), 180, size=1.3)

    # No sense resistors: "If current control is not needed, the xISEN pins
    # should be connected directly to ground."
    for pin in ("3", "6"):
        pt = u31.pin(pin)
        sh.wire(pt, (276.86, pt[1]))
    sh.wire((276.86, 113.03), (276.86, 115.57))
    sh.junction((276.86, 115.57))
    sh.wire((276.86, 115.57), (276.86, 118.11))
    sh.wire((276.86, 118.11), (247.65, 118.11))
    gnd(sh, (247.65, 118.11), length=0)

    for pin, lab in (("16", "MOT_AIN1"), ("15", "MOT_AIN2"),
                     ("9", "MOT_BIN1"), ("10", "MOT_BIN2")):
        stub(sh, u31.pin(pin), "L", lab, length=17.78, label="global", size=1.3)

    # nSLEEP has an internal pulldown, so it needs an active high.  10k to
    # +5V enables the bridge by default; a port pin can still sink it low.
    r142 = res_s(sh, "R142", "10k", (262.89, 104.14), side="L")
    sh.wire(u31.pin("1"), (262.89, 107.95))
    sh.wire((262.89, 107.95), r142.pin("2"))
    v5(sh, r142.pin("1"), length=6.35)
    sh.junction((262.89, 107.95))
    sh.wire((262.89, 107.95), (248.92, 107.95))
    sh.glabel("MOT_SLEEP", (248.92, 107.95), 180, size=1.3)

    r143 = res_s(sh, "R143", "10k", (325.12, 104.14))
    sh.wire(u31.pin("8"), (325.12, 115.57))
    sh.wire((325.12, 115.57), r143.pin("2"))
    v5(sh, r143.pin("1"), length=6.35)
    sh.junction((325.12, 115.57))
    sh.wire((325.12, 115.57), (340.36, 115.57))
    sh.glabel("MOT_FAULT", (340.36, 115.57), 0, size=1.3)

    for jref, pins, cy in (("J33", ("2", "4"), 118.11), ("J34", ("7", "5"), 133.35)):
        j = header(sh, jref, 2, (363.22, cy), face="L",
                   value="MOTOR %s" % ("A" if jref == "J33" else "B"),
                   hide_val=False, ref_at=(358.14, cy - 8.89),
                   val_at=(358.14, cy - 6.35), footprint=FP["TERM2"],
                   fields=_f("TERM2"))
        for i, pin in enumerate(pins):
            pt = u31.pin(pin)
            x = 340.36 + i * 5.08
            sh.wire(pt, (x, pt[1]))
            sh.wire((x, pt[1]), (x, cy + 2.54 * i))
            sh.wire((x, cy + 2.54 * i), j.pin(str(i + 1)))

    note(sh, "2.7-10.8 V, 1.5 A rms per bridge, 2 A peak, with the two bridges\n"
             "paralleled for 3 A if you tie AIN to BIN.  Drive IN1/IN2 as\n"
             "10 = forward, 01 = reverse, 00 = coast, 11 = brake; PWM either\n"
             "input for speed.  Timer 0 in mode 2 makes a usable PWM on any pin.\n"
             "\n"
             "xISEN goes straight to ground: no current chopping.  A sense\n"
             "resistor would set a limit at 200 mV / R, but it also costs\n"
             "0.2 V of headroom on a 5 V rail, and the part's own 2-3 A\n"
             "overcurrent trip plus F12 already stop the board being damaged.\n"
             "Measuring motor current is what ADC channels and a shunt are for.",
         (207.01, 152.40), size=1.35)

    # ========================================================== servos
    _branch(sh, "F13", "2.0A", "PTC200", (33.02, 205.74), "SRV_V")
    c145 = cap_s(sh, "C145", "470uF 25V", (63.50, 205.74), polarized=True)
    sh.wire(c145.pin("1"), (63.50, 199.39))
    sh.glabel("SRV_V", (63.50, 199.39), 90, size=1.3)
    gnd(sh, c145.pin("2"), length=6.35)

    for i in range(4):
        x = 85.09 + i * 27.94
        ref = "J%d" % (35 + i)
        r = res_s(sh, "R%d" % (144 + i), "330R", (x, 207.01))
        sh.wire(r.pin("1"), (x, 199.39))
        sh.glabel("SRV%d" % (i + 1), (x, 199.39), 90, size=1.3)
        at = place_at_pin(sh, "Connector_Generic:Conn_01x03", "1",
                          (x, 215.90), mirror="y")
        j = sh.symbol("Connector_Generic:Conn_01x03", ref, "SERVO %d" % (i + 1),
                      at=at, mirror="y", footprint=hdr_fp(3),
                      ref_at=(x + 3.81, 231.14), val_at=(x + 3.81, 233.68),
                      ref_justify="right", val_justify="right", hide_val=False,
                      fields=_f("HDR1X3"))
        sh.wire(r.pin("2"), j.pin("1"))
        sh.wire(j.pin("2"), (x - 7.62, 218.44))
        sh.glabel("SRV_V", (x - 7.62, 218.44), 180, size=1.3)
        gnd(sh, j.pin("3"), length=6.35)

    note(sh, "Pin 1 signal, pin 2 +5V, pin 3 ground - the usual hobby-servo order, so a\n"
             "standard three-wire lead plugs straight on with the brown wire at the\n"
             "ground end.  330R in series with every signal: a servo whose ground lead\n"
             "falls off tries to return its current through the signal pin, and 330R is\n"
             "the difference between a confused servo and a dead port pin.\n"
             "\n"
             "C145 sits right at the connectors.  Four servos starting together is a\n"
             "several-amp step in under a millisecond and the buck's control loop is\n"
             "nowhere near that fast; the charge has to already be there.",
         (22.86, 235.0), size=1.3)

    note(sh,
         "RELAY CONTACTS ARE RATED FOR MAINS.  THIS BOARD IS NOT.\n"
         "\n"
         "    The G5LE-14 is good for 10 A at 250 VAC and the layout gives it the full\n"
         "    creepage and clearance, with a slot milled under the contact side.  That is\n"
         "    there so the part is never the weak point - not as an invitation.\n"
         "\n"
         "    Rated, labelled and documented for 30 V DC / 24 V AC maximum.  Nothing else\n"
         "    on this board is isolated, the terminal blocks are finger-accessible, and it\n"
         "    sits on a bench next to an oscilloscope earth.  Switch a lamp, a fan, a\n"
         "    solenoid, a second supply.  Do not switch mains.\n"
         "\n"
         "WHAT THE 3 A RAIL ACTUALLY SUPPORTS\n"
         "\n"
         "    two servos + one motor          comfortable\n"
         "    four servos, no motor           fine until they all start at once\n"
         "    two motors, no servos           fine; stall either one and F12 opens\n"
         "    four servos + two motors        the rail collapses and the MCU resets\n"
         "\n"
         "    F11, F12 and F13 are separate for exactly this reason: a stalled servo trips\n"
         "    SRV_V and the relays and motors keep going.  A PPTC takes a few seconds to\n"
         "    open and several more to reset - that delay is the point, not a defect.",
         (207.01, 189.00), size=1.4, color=(70, 70, 70, 1.0))

    sh.text("ACTUATORS", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "Things that move, each on its own fused branch of the 5 V / 3 A rail.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "None of these pins is hard-wired to a port.  RLY1_DRV, MOT_AIN1, SRV1 and the rest arrive from the shunt matrix on the bus\n"
         "sheet, so which port bit drives which actuator is a jumper decision and not a PCB decision.  That matters here more than\n"
         "anywhere else on the board: a servo wants a pin with a free timer, a motor wants two adjacent bits so one instruction can\n"
         "change direction, and a relay wants a pin that is low at reset.  Those three wishes conflict, and the board should not\n"
         "pick a winner.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
