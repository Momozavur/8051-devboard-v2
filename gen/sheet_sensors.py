"""Sensors: 5V<->3V3 I2C level shift, LM75B, DS3231M RTC, LSM6DSO IMU."""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, v33, cap_s, res_s)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "sensors", "I2C Sensors: Temperature, RTC, IMU")

    box(sh, (20.32, 60.96), (144.78, 168.91), "analog",
        "5V  <->  3V3  I2C LEVEL SHIFT")
    box(sh, (20.32, 173.99), (144.78, 215.90), "analog", "I2C EXPANSION PORT")
    box(sh, (20.32, 218.44), (144.78, 254.00), "analog", "BUS ADDRESSES")
    box(sh, (149.86, 60.96), (266.70, 137.16), "analog",
        "LM75B  DIGITAL TEMPERATURE")
    box(sh, (149.86, 142.24), (266.70, 254.00), "analog",
        "LSM6DSO  6-AXIS IMU")
    box(sh, (271.78, 60.96), (398.78, 175.26), "analog",
        "DS3231M  REAL-TIME CLOCK  +  CR2032 BACKUP")
    box(sh, (271.78, 180.34), (398.78, 251.46), "analog", "NOTES")

    # ================================================== I2C level shifter
    # Two BSS138s in the standard bidirectional arrangement: gate on the low
    # rail, source on the low side, drain on the high side, a pull-up on each.
    sh.wire((55.88, 81.28), (106.68, 81.28))
    v5(sh, (55.88, 81.28), length=6.35)
    sh.wire((71.12, 137.16), (127.00, 137.16))
    v33(sh, (127.00, 137.16), length=6.35)

    chans = (("Q20", "SDA", 71.12, "R130", "R131", 50.80, 180),
             ("Q21", "SCL", 106.68, "R132", "R133", 127.00, 0))
    gates = []
    for qref, name, x, rhi, rlo, lx, lrot in chans:
        q = sh.symbol("Transistor_FET:BSS138", qref, P["NFET"]["MPN"],
                      at=(x - 2.54, 106.68), footprint=FP["SOT23"],
                      ref_at=(x + 3.81, 105.41), val_at=(x + 3.81, 107.95),
                      ref_justify="left", val_justify="left", fields=_f("NFET"))
        gates.append(q.pin("1"))
        # high side
        ru = res_s(sh, rhi, "4.7k", (x, 86.36))
        sh.junction((x, 81.28))
        sh.wire((x, 81.28), ru.pin("1"))
        sh.wire(ru.pin("2"), q.pin("3"))
        sh.junction((x, 95.25))
        sh.wire((x, 95.25), (lx, 95.25))
        sh.glabel("I2C_%s_5V" % name, (lx, 95.25), lrot, size=1.4)
        # low side
        rd = res_s(sh, rlo, "4.7k", (x, 127.00))
        sh.wire(q.pin("2"), rd.pin("1"))
        sh.wire(rd.pin("2"), (x, 137.16))
        sh.junction((x, 137.16))
        sh.junction((x, 118.11))
        sh.wire((x, 118.11), (lx, 118.11))
        sh.glabel("I2C_%s_3V3" % name, (lx, 118.11), lrot, size=1.4)
    # gates, both to +3V3
    for g in gates:
        sh.wire(g, (86.36, 106.68))
    sh.junction((86.36, 106.68))
    sh.wire((86.36, 106.68), (86.36, 137.16))
    sh.junction((86.36, 137.16))

    note(sh, "The 8051 side of this board is 5 V and nothing is going to change that.\n"
             "The IMU, the RTC and the temperature sensor are 3.3 V parts - there is no\n"
             "5 V MEMS IMU on the market at any price.  So one bus, two voltages, and\n"
             "two MOSFETs doing the translation.\n"
             "\n"
             "It works because the body diode pulls the high side down whenever the low\n"
             "side is driven low, and the MOSFET turns on and finishes the job.  Drive\n"
             "the high side low instead and the gate-source voltage turns the FET on\n"
             "from the other direction.  Neither side ever has to know.\n"
             "\n"
             "4.7k on each side.  Do not add more pull-ups out at J30: four devices and\n"
             "a metre of ribbon is already near the 400 pF the spec allows.",
         (22.86, 139.70), size=1.3)

    # ===================================================== I2C expansion
    j30 = header(sh, "J30", 4, (104.14, 190.50), face="R", value="I2C OUT",
                 hide_val=False, ref_at=(99.06, 181.61), val_at=(99.06, 184.15),
                 fields=_f("HDR1X40"))
    v33(sh, j30.pin("1"), length=5.08)
    for pin, lab in (("2", "I2C_SDA_3V3"), ("3", "I2C_SCL_3V3")):
        stub(sh, j30.pin(pin), "L", lab, length=25.40, label="global", size=1.3)
    gnd(sh, j30.pin("4"), length=7.62)
    note(sh, "3V3 / SDA / SCL / GND, in that order.  Everything\n"
             "that speaks I2C at 3.3 V plugs in here: a BME280, an\n"
             "OLED, a second IMU on a different address.",
         (22.86, 205.74), size=1.3)

    note(sh,
         "    0x48   LM75B temperature      A2 A1 A0 = 000\n"
         "    0x68   DS3231M real-time clock           fixed\n"
         "    0x6A   LSM6DSO IMU            SA0 = 0\n"
         "    0x40   CYPD3177 PD controller (HPI, off by default)\n"
         "\n"
         "    free:  everything else, out at J30",
         (22.86, 226.06), size=1.45, color=(70, 70, 70, 1.0))

    # ======================================================== LM75B temp
    u20 = sh.symbol("Sensor_Temperature:LM75B", "U20", P["TEMPD"]["MPN"],
                    at=(208.28, 96.52), footprint=FP["SO8"],
                    ref_at=(185.42, 66.04), val_at=(185.42, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("TEMPD"))
    v33(sh, u20.pin("8"), length=6.35)
    gnd(sh, u20.pin("4"), length=6.35)
    for pin in ("5", "6", "7"):
        pt = u20.pin(pin)
        sh.wire(pt, (187.96, pt[1]))
    sh.wire((187.96, 93.98), (187.96, 99.06))
    sh.junction((187.96, 96.52))
    gnd(sh, (187.96, 99.06), length=6.35)
    for pin, lab in (("1", "I2C_SDA_3V3"), ("2", "I2C_SCL_3V3")):
        stub(sh, u20.pin(pin), "R", lab, length=5.08, label="global", size=1.3)
    r134 = res_s(sh, "R134", "10k", (243.84, 93.98), side="R")
    sh.wire(u20.pin("3"), (243.84, 99.06))
    sh.wire(r134.pin("2"), (243.84, 99.06))
    v33(sh, r134.pin("1"), length=6.35)
    sh.junction((243.84, 99.06))
    sh.wire((243.84, 99.06), (254.00, 99.06))
    sh.glabel("TEMP_OS", (254.00, 99.06), 0, size=1.3)
    c130 = cap_s(sh, "C130", "100nF", (172.72, 96.52), side="L")
    v33(sh, c130.pin("1"), length=6.35)
    gnd(sh, c130.pin("2"), length=6.35)
    note(sh, "O.S. is an open-drain thermostat output: program a trip point and a\n"
             "hysteresis and it asserts on its own, with no polling.  Wire it to\n"
             "INT0 and the board has a hardware over-temperature interrupt.\n"
             "\n"
             "Resolution is 0.125 C, accuracy +/-2 C.  Compare it against the NTC\n"
             "on ADC channel 2 - that is the point of having both.",
         (152.40, 117.00), size=1.35)

    # =========================================================== DS3231M
    u21 = sh.symbol("Timer_RTC:DS3231MZ", "U21", P["RTC"]["MPN"],
                    at=(330.20, 109.22), footprint=FP["SO8"],
                    ref_at=(307.34, 66.04), val_at=(307.34, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("RTC"))
    # One +3V3 rail across the top of the block, with the decoupling cap and
    # both pull-ups tapped off it.  Keeping it clear of the battery rail above
    # is what stops any of this crossing the DS3231M body.
    sh.wire(u21.pin("2"), (330.20, 83.82))
    sh.wire((330.20, 83.82), (365.76, 83.82))
    sh.junction((335.28, 83.82))
    sh.wire((335.28, 83.82), (335.28, 80.01))
    v33(sh, (335.28, 80.01), length=0)
    gnd(sh, u21.pin("5"), length=6.35)
    for pin, lab in (("7", "I2C_SDA_3V3"), ("8", "I2C_SCL_3V3")):
        stub(sh, u21.pin(pin), "L", lab, length=17.78, label="global", size=1.3)
    sh.nc(u21.pin("4"))

    # battery: straight to VBAT, no series diode.  The DS3231M switches over
    # internally and a diode would drop the cell below its own cut-off.
    sh.wire(u21.pin("6"), (327.66, 72.39))
    sh.wire((327.66, 72.39), (375.92, 72.39))
    sh.wire((375.92, 72.39), (375.92, 83.82))
    bt1 = sh.symbol("Device:Battery_Cell", "BT1", "CR2032", at=(375.92, 88.90),
                    footprint=FP["COIN"], ref_at=(380.00, 86.36),
                    val_at=(380.00, 88.90), ref_justify="left",
                    val_justify="left", fields=_f("CR2032"))
    gnd(sh, bt1.pin("2"), length=6.35)
    sh.junction((370.84, 72.39))
    sh.wire((370.84, 72.39), (370.84, 67.31))
    sh.symbol("power:PWR_FLAG", "#FLG30", "PWR_FLAG", at=(370.84, 67.31),
              hide_ref=True, val_at=(370.84, 63.50))
    sh.text("holder:\nKeystone 106", (380.00, 92.00), size=1.2,
            color=(90, 90, 90, 1.0))

    for pin, ref, lab, y, rx, lx in (("1", "R135", "RTC_32K", 104.14,
                                      350.52, 360.68),
                                     ("3", "R136", "RTC_INT", 111.76,
                                      365.76, 373.38)):
        sh.wire(u21.pin(pin), (rx, y))
        r = res_s(sh, ref, "10k", (rx, 93.98))
        sh.wire(r.pin("2"), (rx, y))
        sh.wire(r.pin("1"), (rx, 83.82))
        if rx != 365.76:                       # 365.76 is the rail's own end
            sh.junction((rx, 83.82))
        sh.junction((rx, y))
        sh.wire((rx, y), (lx, y))
        sh.glabel(lab, (lx, y), 0, size=1.3)
    sh.junction((342.90, 83.82))
    c131 = cap_s(sh, "C131", "100nF", (342.90, 92.71), side="L")
    sh.wire((342.90, 83.82), c131.pin("1"))
    gnd(sh, c131.pin("2"), length=0)

    note(sh, "DS3231M, not DS3231SN: the M has its MEMS resonator on the die, so\n"
             "there is no 32.768 kHz tuning fork to crack when the board is dropped\n"
             "and nothing to lay out badly.  +/-5 ppm over the whole range, which is\n"
             "about 2.5 minutes a year.\n"
             "\n"
             "The coin cell holds the time, nothing else - it does not keep the I2C\n"
             "interface alive.  Reading the clock still needs the board powered.\n"
             "\n"
             "32KHZ is a free running 32.768 kHz square wave.  Feed it into T0 or T1\n"
             "and the 8051 has a time base that does not depend on its own crystal:\n"
             "that is how you measure how far 11.0592 MHz has actually drifted.",
         (274.32, 132.08), size=1.35)

    # =========================================================== LSM6DSO
    u22 = sh.symbol("Sensor_Motion:LSM6DSL", "U22", P["IMU"]["MPN"],
                    at=(205.74, 190.50), footprint=FP["LGA14"],
                    ref_at=(182.88, 147.32), val_at=(182.88, 149.86),
                    ref_justify="left", val_justify="left", fields=_f("IMU"))
    sh.wire(u22.pin("5"), (205.74, 167.64))
    sh.wire(u22.pin("8"), (208.28, 170.18))
    sh.wire((208.28, 170.18), (205.74, 170.18))
    sh.junction((205.74, 170.18))
    v33(sh, (205.74, 167.64), length=6.35)
    gnd(sh, u22.pin("6"), length=6.35)
    for pin, lab in (("14", "I2C_SDA_3V3"), ("13", "I2C_SCL_3V3")):
        stub(sh, u22.pin(pin), "L", lab, length=22.86, label="global", size=1.3)
    for pin, lab in (("4", "IMU_INT1"), ("9", "IMU_INT2")):
        stub(sh, u22.pin(pin), "R", lab, length=17.78, label="global", size=1.3)
    # CS high = I2C mode;  SDO/SA0 low = address 0x6A.
    sh.wire(u22.pin("12"), (190.50, 215.90))
    sh.wire((190.50, 215.90), (177.80, 215.90))
    v33(sh, (177.80, 215.90), length=6.35)
    sh.wire(u22.pin("1"), (177.80, 182.88))
    gnd(sh, (177.80, 182.88), length=2.54)
    for pin in ("2", "3", "10", "11"):
        sh.nc(u22.pin(pin))
    for x, ref in ((228.60, "C132"), (241.30, "C133")):
        c = cap_s(sh, ref, "100nF", (x, 157.48))
        v33(sh, c.pin("1"), length=5.08)
        gnd(sh, c.pin("2"), length=5.08)
    sh.text("VDD      VDDIO", (228.60, 172.72), size=1.2,
            color=(90, 90, 90, 1.0))

    note(sh, "LSM6DSO: 3-axis accelerometer to +/-16 g and 3-axis gyroscope to\n"
             "+/-2000 dps, both 16-bit, in a 2.5 x 3 mm package.\n"
             "\n"
             "CS tied high selects I2C.  SDO/SA0 tied low makes the address 0x6A;\n"
             "lift it to 3V3 and it becomes 0x6B, so a second one can go on J30.\n"
             "\n"
             "INT1 and INT2 are programmable: data-ready, free-fall, wake-on-motion,\n"
             "tap, tilt, or a step count.  Jumper either to INT0 or INT1 on the bus\n"
             "sheet and the 8051 can sleep until the board is actually moved.\n"
             "\n"
             "The part is pin-for-pin compatible with the LSM6DSL that this symbol\n"
             "is drawn from, and with the LSM6DSM - ST AN5192.  Any of the three\n"
             "fits the footprint, which matters because the DS3 variant this board\n"
             "originally specified went to a 16-week lead time.",
         (152.40, 219.00), size=1.3)
    # The read-out recipe lives in the NOTES box: the IMU box has no room
    # left under the part for another six lines at this size.
    note(sh, "READING THE LSM6DSO FROM ASSEMBLY\n"
             "    WHO_AM_I at register 0x0F returns 0x6C.  Check that first; if it comes back 0xFF the\n"
             "    level shifter or the 3V3 rail is the problem, not your code.  Then write 0x60 to\n"
             "    CTRL1_XL (0x10) for the accelerometer at 416 Hz and 0x60 to CTRL2_G (0x11) for the\n"
             "    gyro, and read six bytes from 0x28 for X, Y, Z - little endian, signed.",
         (274.32, 234.95), size=1.3)

    # ------------------------------------------------------------- notes
    note(sh,
         "WHY TWO TEMPERATURE SENSORS\n"
         "    The NTC on the analog sheet and the LM75B here measure\n"
         "    the same thing by completely different routes, and the\n"
         "    comparison is the lesson.\n"
         "\n"
         "    The NTC is a resistance.  You put it in a divider, read\n"
         "    a voltage with the ADC, and then you own the problem:\n"
         "    the divider is non-linear, the Steinhart-Hart or beta\n"
         "    equation needs floating point the 8051 does not have,\n"
         "    self-heating shifts the answer, and the reference\n"
         "    voltage's own error lands straight in the result.\n"
         "\n"
         "    The LM75B hands you 0.125 C over two bytes and none of\n"
         "    that is your problem.  It also costs more, needs a\n"
         "    working I2C bus and a 3.3 V rail, and tells you nothing\n"
         "    about why.\n"
         "\n"
         "    Put them side by side on the bench, heat them both with\n"
         "    a finger, and plot the two against each other.  That is\n"
         "    a better instrumentation lab than either one alone.",
         (274.32, 186.69), size=1.4, color=(70, 70, 70, 1.0))

    sh.text("SENSORS", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "One I2C bus, translated once, carrying temperature, time and motion.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "The 8051 has no I2C peripheral, so SDA and SCL are two ordinary port pins - P1.2 and P1.3 - bit-banged in software.  That is\n"
         "not a limitation worth apologising for: I2C was designed to be bit-banged, the timing has no minimum, and writing the\n"
         "start/stop/ack sequence by hand once is how the protocol stops being magic.  Hold SCL low for as long as you like between\n"
         "bits; every device on this bus will wait.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
