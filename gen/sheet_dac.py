"""Analog out and analog sensors: MCP4922 DAC, NTC thermistor, phototransistor."""

from common import (P, FP, new_sheet, box, note, stub, gnd, v5, cap_s, res_s)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "dac", "Analog Out and Analog Sensors")

    box(sh, (20.32, 60.96), (147.32, 180.34), "analog",
        "MCP4922  DUAL 12-BIT SPI DAC")
    box(sh, (152.40, 60.96), (266.70, 180.34), "analog",
        "UNITY-GAIN OUTPUT BUFFERS")
    box(sh, (271.78, 60.96), (398.78, 180.34), "analog", "WRITING TO IT")
    box(sh, (20.32, 185.42), (147.32, 254.00), "analog",
        "NTC THERMISTOR  ->  AIN1")
    box(sh, (152.40, 185.42), (266.70, 254.00), "analog",
        "PHOTOTRANSISTOR  ->  AIN2")
    box(sh, (271.78, 185.42), (398.78, 251.46), "analog", "NOTES")

    # ============================================================== DAC
    u23 = sh.symbol("Analog_DAC:MCP4922-ESL", "U23", P["DAC"]["MPN"],
                    at=(96.52, 114.30), footprint=FP["SO14"],
                    ref_at=(73.66, 66.04), val_at=(73.66, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("DAC"))
    v5(sh, u23.pin("1"), length=6.35)
    gnd(sh, u23.pin("12"), length=6.35)
    for pin, lab in (("3", "DAC_CS"), ("4", "SPI_SCK"), ("5", "SPI_MOSI")):
        stub(sh, u23.pin(pin), "L", lab, length=22.86, label="global", size=1.3)
    # LDAC low: both channels update the moment CS rises.  SHDN high: awake.
    sh.wire(u23.pin("8"), (73.66, 116.84))
    gnd(sh, (73.66, 116.84), length=8.89)
    sh.wire(u23.pin("9"), (66.04, 119.38))
    v5(sh, (66.04, 119.38), length=11.43)
    for pin in ("2", "6", "7"):
        sh.nc(u23.pin(pin))

    # Vref on both channels is the 5 V rail, so one count is 1.22 mV.
    v5(sh, u23.pin("13"), length=6.35)
    sh.wire(u23.pin("11"), (99.06, 138.43))
    sh.wire((99.06, 138.43), (123.19, 138.43))
    v5(sh, (123.19, 138.43), length=6.35)
    c160 = cap_s(sh, "C160", "100nF", (135.89, 114.30))
    v5(sh, c160.pin("1"), length=6.35)
    gnd(sh, c160.pin("2"), length=6.35)

    # ========================================================= buffers
    u24a = sh.symbol("Amplifier_Operational:MCP6002-xSN", "U24",
                     P["OPAMP"]["MPN"], at=(187.96, 109.22), unit=1,
                     footprint=FP["SO8"], ref_at=(187.96, 99.06),
                     val_at=(187.96, 101.60), fields=_f("OPAMP"))
    u24b = sh.symbol("Amplifier_Operational:MCP6002-xSN", "U24",
                     P["OPAMP"]["MPN"], at=(187.96, 147.32), unit=2,
                     footprint=FP["SO8"], ref_at=(187.96, 137.16),
                     val_at=(187.96, 139.70), hide_ref=True, hide_val=True,
                     fields=_f("OPAMP"))
    u24c = sh.symbol("Amplifier_Operational:MCP6002-xSN", "U24",
                     P["OPAMP"]["MPN"], at=(240.03, 114.30), unit=3,
                     footprint=FP["SO8"], ref_at=(240.03, 99.06),
                     val_at=(240.03, 101.60), hide_ref=True, hide_val=True,
                     fields=_f("OPAMP"))
    v5(sh, u24c.pin("8"), length=6.35)
    gnd(sh, u24c.pin("4"), length=6.35)
    c161 = cap_s(sh, "C161", "100nF", (256.54, 114.30))
    v5(sh, c161.pin("1"), length=6.35)
    gnd(sh, c161.pin("2"), length=6.35)

    for amp, vout_pin, inp, inn, outp, ymid, rref, lab in (
            (u24a, "14", "3", "2", "1", 92.71, "R170", "DAC_A"),
            (u24b, "10", "5", "6", "7", 165.10, "R171", "DAC_B")):
        src = u23.pin(vout_pin)
        dst = amp.pin(inp)
        sh.wire(src, (160.02, src[1]))
        sh.wire((160.02, src[1]), (160.02, dst[1]))
        sh.wire((160.02, dst[1]), dst)
        out = amp.pin(outp)
        sh.wire(out, (205.74, out[1]))
        sh.wire((205.74, out[1]), (205.74, ymid))
        sh.wire((205.74, ymid), (175.26, ymid))
        sh.wire((175.26, ymid), (175.26, amp.pin(inn)[1]))
        sh.wire((175.26, amp.pin(inn)[1]), amp.pin(inn))
        sh.junction((205.74, out[1]))
        r = res_s(sh, rref, "100R", (215.90, out[1]), rot=90)
        sh.wire((205.74, out[1]), r.pin("1"))
        # Stops short of 236.22: U24's power unit sits there and its +5V
        # lead would run through the label flag.
        sh.wire(r.pin("2"), (223.52, out[1]))
        sh.glabel(lab, (223.52, out[1]), 0, size=1.3)

    note(sh, "The MCP4922 can drive a few mA into a resistive load and nothing\n"
             "capacitive at all.  A unity-gain MCP6002 behind each channel makes\n"
             "the outputs safe to patch anywhere on the board, including into a\n"
             "scope probe or a metre of wire, and the 100R stops the follower\n"
             "oscillating into that wire's capacitance.\n"
             "\n"
             "Rail-to-rail in and out, so the buffer does not clip the DAC's own\n"
             "range at either end.",
         (154.94, 68.58), size=1.35)

    # ===================================================== NTC divider
    th1 = sh.symbol("Device:Thermistor_NTC_US", "TH1", "10k", at=(55.88, 203.20),
                    footprint=FP["R_S"], ref_at=(60.96, 201.93),
                    val_at=(60.96, 204.47), ref_justify="left",
                    val_justify="left", fields=_f("NTC10K"))
    v5(sh, th1.pin("1"), length=3.81)
    r172 = res_s(sh, "R172", "10k", (55.88, 220.98))
    sh.wire(th1.pin("2"), r172.pin("1"))
    gnd(sh, r172.pin("2"), length=6.35)
    sh.junction((55.88, 212.09))
    r173 = res_s(sh, "R173", "1k", (71.12, 212.09), rot=90)
    sh.wire((55.88, 212.09), r173.pin("1"))
    sh.wire(r173.pin("2"), (99.06, 212.09))
    sh.junction((86.36, 212.09))
    c162 = cap_s(sh, "C162", "100nF", (86.36, 220.98))
    sh.wire((86.36, 212.09), c162.pin("1"))
    gnd(sh, c162.pin("2"), length=6.35)
    sh.glabel("NTC_OUT", (99.06, 212.09), 0, size=1.3)
    note(sh, "NTC on top, 10k below: the voltage RISES with temperature,\n"
             "which is the sign most people expect.  At 25 C the divider\n"
             "sits at half scale, 2048 counts.  Beta is 3984 K, so a\n"
             "10 degree rise is about 300 counts near room temperature and\n"
             "far fewer out at 80 C - the non-linearity is the point of the\n"
             "exercise, not a defect.  Compare it against the LM75B.",
         (22.86, 238.76), size=1.3)

    # ================================================== phototransistor
    q30 = sh.symbol("Device:Q_Photo_NPN", "Q30", P["PHOTO"]["MPN"],
                    at=(187.96, 205.74), footprint=FP["PHOTO"],
                    ref_at=(195.58, 203.20), val_at=(195.58, 205.74),
                    ref_justify="left", val_justify="left", fields=_f("PHOTO"))
    v5(sh, q30.pin("1"), length=6.35)
    r174 = res_s(sh, "R174", "10k", (190.50, 222.25))
    sh.wire(q30.pin("2"), (190.50, 215.90))
    sh.wire((190.50, 215.90), r174.pin("1"))
    gnd(sh, r174.pin("2"), length=6.35)
    sh.junction((190.50, 218.44))
    r175 = res_s(sh, "R175", "1k", (205.74, 218.44), rot=90)
    sh.wire((190.50, 218.44), r175.pin("1"))
    sh.wire(r175.pin("2"), (233.68, 218.44))
    sh.glabel("PHOTO_OUT", (233.68, 218.44), 0, size=1.3)
    note(sh, "Collector to the rail, 10k on the emitter: more light, more\n"
             "current, higher voltage.  A PT334-6C in a clear 3 mm lens\n"
             "peaks in the near infrared but responds across the visible,\n"
             "so it reads daylight, a desk lamp and a TV remote.\n"
             "\n"
             "Through-hole, deliberately: it has to point at the light.",
         (154.94, 238.76), size=1.3)

    # ------------------------------------------------------------ notes
    note(sh,
         "ONE 24-BIT WRITE PER CHANNEL, MSB FIRST\n"
         "\n"
         "    bit 15    channel:  0 = A, 1 = B\n"
         "    bit 14    buffer Vref:  0 (Vref is the rail, no point buffering it)\n"
         "    bit 13    gain:  1 = x1, so full scale is Vref.  0 would be x2 and clip.\n"
         "    bit 12    not shutdown:  1 = output active\n"
         "    bits 11-0 the value, 0 to 4095\n"
         "\n"
         "    So channel A at half scale is 3000h + 800h = 3800h: pull CS low, clock out\n"
         "    38h then 00h, raise CS.  LDAC is tied low, so the output moves on that\n"
         "    rising edge with no second strobe.\n"
         "\n"
         "    One count is 5 V / 4096 = 1.22 mV, the same as the ADC.  Patch DAC_A to\n"
         "    AIN3 on the patch sheet and the board can measure its own output - which is\n"
         "    the fastest way to find out that neither converter is as accurate as its\n"
         "    twelve bits suggest.\n"
         "\n"
         "WHAT IT IS FOR\n"
         "\n"
         "    A reference for the comparator exercise, a slow function generator, a\n"
         "    0-5 V setpoint into a motor driver's analogue input, or a control voltage\n"
         "    for the servo PWM loop to chase.  It shares SCK and MOSI with the ADC, so\n"
         "    the two chip selects are the whole difference.",
         (274.32, 66.04), size=1.4, color=(70, 70, 70, 1.0))

    note(sh,
         "Three ways to measure the same room:\n"
         "\n"
         "    TH1       a resistance, read as a voltage\n"
         "    LM75B     a number, read over I2C\n"
         "    Q30       a current, read as a voltage\n"
         "\n"
         "The first and the third need the ADC, a divider\n"
         "and arithmetic.  The second needs a bus and a\n"
         "driver.  Doing all three is how the difference\n"
         "between a sensor and a measurement becomes\n"
         "obvious.",
         (274.32, 190.50), size=1.4, color=(70, 70, 70, 1.0))

    sh.text("ANALOG OUT", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "Two buffered 12-bit outputs, and the two analogue sensors that read back in.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "The DAC hangs off the same three SPI wires as the MCP3208 - SPI_SCK, SPI_MOSI and SPI_MISO on the patch sheet - with its\n"
         "own chip select.  That is the point of putting them on one page: a shared bus with per-device selects is the thing the\n"
         "8051 has no peripheral for and that you therefore have to write yourself, once, correctly.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
