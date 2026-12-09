"""Analog: MCP3208 12-bit SPI ADC with a trimmer on CH0."""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, v5, cap, res)


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "analog", "Analog / ADC")

    box(sh, (20.32, 85.09), (196.85, 184.15), "analog", "12-BIT SPI ADC")
    box(sh, (203.2, 85.09), (390.0, 184.15), "analog",
        "PANEL POT AND ANALOG INPUT HEADER")

    # ============================================================ MCP3208
    u6 = sh.symbol("Analog_ADC:MCP3208", "U6", P["ADC"]["MPN"],
                   at=(120.65, 140.97), footprint=FP["SO16"],
                   datasheet=P["ADC"]["Datasheet"],
                   ref_at=(105.41, 166.37), val_at=(105.41, 168.91),
                   ref_justify="left", val_justify="left", fields=_f("ADC"))

    for i in range(8):
        stub(sh, u6.pin(str(i + 1)), "L", "AIN%d" % i, length=10.16, size=1.4)

    # Vdd + Vref
    sh.wire(u6.pin("15"), (118.11, 120.65))
    sh.wire(u6.pin("16"), (125.73, 120.65))
    sh.wire((118.11, 120.65), (135.89, 120.65))
    sh.junction((125.73, 120.65))
    sh.wire((135.89, 120.65), (135.89, 113.03))
    jp11_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "2", (135.89, 113.03))
    jp11 = sh.symbol("Connector_Generic:Conn_01x02", "JP11", "ADC PWR",
                     at=jp11_at, footprint=hdr_fp(2), ref_at=(142.24, 107.95),
                     val_at=(142.24, 110.49), ref_justify="left",
                     val_justify="left", fields=_f("HDR1X40"))
    v5(sh, jp11.pin("1"), length=6.35)
    sh.junction((130.81, 120.65))
    sh.wire((130.81, 120.65), (130.81, 111.76))
    sh.symbol("power:PWR_FLAG", "#FLG12", "PWR_FLAG", at=(130.81, 111.76),
              hide_ref=True, val_at=(130.81, 107.95))

    # grounds
    sh.wire(u6.pin("14"), (118.11, 162.56))
    sh.wire(u6.pin("9"), (125.73, 162.56))
    sh.wire((118.11, 162.56), (125.73, 162.56))
    gnd(sh, (125.73, 162.56), length=6.35)

    # decoupling
    for x, ref, val, key in ((95.25, "C27", "100nF", None), (85.09, "C28", "1uF", "C1U_S")):
        c = cap(sh, ref, val, (x, 115.57), fields=_f(key) if key else None)
        v5(sh, c.pin("1"), length=6.35)
        gnd(sh, c.pin("2"), length=6.35)

    # SPI straight out to a header
    j25 = header(sh, "J25", 4, (170.18, 138.43), face="R", value="ADC SPI",
                 hide_val=False, ref_at=(165.1, 129.54), val_at=(165.1, 132.08),
                 fields=_f("HDR1X40"))
    for (pin, y), lab in zip((("13", 138.43), ("12", 140.97), ("11", 143.51),
                              ("10", 146.05)),
                             ("SPI_SCK", "SPI_MISO", "SPI_MOSI", "ADC_CS")):
        sh.wire((135.89, y), (170.18, y))
        sh.glabel(lab, (149.86, y), 0, size=1.2)
    note(sh, "J25 pin 1 = CLK, 2 = Dout, 3 = Din, 4 = *CS.  The same three bus wires\n"
             "reach the MCP4922 on the analog-out sheet; only the chip select differs.\n"
             "Bit-bang all four on any spare port pins - the MCP3208 is SPI mode 0,0\n"
             "and needs no hardware SPI.",
         (22.86, 173.99), size=1.4)

    # ==================================================== pot and inputs
    rv2 = sh.symbol("Device:R_Potentiometer_US", "RV2", "10k", at=(228.6, 130.81),
                    footprint="Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical",
                    datasheet=P["TRIM10K"]["Datasheet"],
                    ref_at=(222.25, 127.0), val_at=(222.25, 129.54),
                    ref_justify="right", val_justify="right", fields=_f("TRIM10K"))
    v5(sh, rv2.pin("1"), length=6.35)
    gnd(sh, rv2.pin("3"), length=6.35)
    r58 = res(sh, "R58", "1k", (243.84, 130.81), rot=90, fields=_f("RES"))
    sh.wire(rv2.pin("2"), r58.pin("1"))
    sh.wire(r58.pin("2"), (261.62, 130.81))
    sh.junction((254.0, 130.81))
    c29 = cap(sh, "C29", "100nF", (254.0, 139.7))
    sh.wire((254.0, 130.81), c29.pin("1"))
    gnd(sh, c29.pin("2"), length=6.35)
    jp12_at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "1",
                           (261.62, 130.81), rot=90)
    jp12 = sh.symbol("Connector_Generic:Conn_01x02", "JP12", "POT", at=jp12_at,
                     rot=90, footprint=hdr_fp(2), ref_at=(262.89, 118.11),
                     val_at=(262.89, 120.65), fields=_f("HDR1X40"))
    sh.wire(jp12.pin("2"), (279.4, 130.81))
    sh.glabel("AIN0", (279.4, 130.81), 0, size=1.4)

    j26 = header(sh, "J26", 8, (320.04, 114.3), face="R", value="ADC IN",
                 hide_val=False, ref_at=(314.96, 105.41), val_at=(314.96, 107.95),
                 fields=_f("HDR1X40"))
    for i in range(8):
        stub(sh, j26.pin(str(i + 1)), "R", "AIN%d" % i, length=7.62, size=1.4,
             label="global")

    note(sh, "RV2 is the demo input: a 10k trimmer across the rail, its wiper filtered by\n"
             "R58 and C29 so a noisy contact does not show up as a jittery reading.\n"
             "Pull JP12 and CH0 becomes a plain header input like the other seven.  It is\n"
             "the same 3296W 25-turn part as the LCD contrast trimmer RV1, so one tool\n"
             "and one line item covers both.\n"
             "\n"
             "Vref is tied to the 5V rail, so one count is 5V / 4096 = 1.22 mV.  Feed\n"
             "Vref from something quieter if you ever need the bottom two bits to mean\n"
             "anything - on a board with four digits being multiplexed, they will not.",
         (205.74, 155.0), size=1.4)

    box(sh, (20.32, 196.85), (290.0, 252.73), "analog",
        "READING ONE CHANNEL   (3-byte bit-bang, SPI mode 0,0)")
    note(sh,
         "*CS idles HIGH.  Pull it LOW, clock 24 bits MSB first, then raise *CS again.\n"
         "\n"
         "     send byte 1      0 0 0 0 0 1 SGL D2         start bit, SGL = 1 for single-ended, channel bit 2\n"
         "     send byte 2      D1 D0 0 0 0 0 0 0           channel bits 1 and 0 in the top two positions\n"
         "     send byte 3      0 0 0 0 0 0 0 0              filler; the ADC is driving Dout by now\n"
         "\n"
         "     read byte 2       x x x 0 B11 B10 B9 B8       a null bit, then the top four result bits\n"
         "     read byte 3       B7 B6 B5 B4 B3 B2 B1 B0\n"
         "\n"
         "     result = ((byte2 AND 0Fh) * 256) + byte3                 0 .. 4095,  1 count = 1.22 mV\n"
         "\n"
         "Channel select D2 D1 D0:     CH0 = 000    CH1 = 001    CH2 = 010    CH3 = 011\n"
         "                                          CH4 = 100    CH5 = 101    CH6 = 110    CH7 = 111\n"
         "\n"
         "Keep CLK between about 10 kHz and 2 MHz at 5V.  The sample sits on an internal capacitor,\n"
         "so an extremely slow loop drifts; anything a software bit-bang does is comfortably inside that.",
         (22.86, 206.38), size=1.6, color=(70, 70, 70, 1.0))

    # ---------------------------------------------------------- page text
    sh.text("ANALOG", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "A 12-bit, 8-channel SPI ADC - the thing a bare 8051 has no answer for.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "WHY AN EXTERNAL ADC AT ALL\n"
         "    The AT89S52 has no analogue input of any kind.  The usual workarounds - an RC charge-time measurement,\n"
         "    or a PWM output into a comparator - are good exercises but they are slow, drifty, and they eat a timer.\n"
         "    An MCP3208 costs a few dollars, talks a four-wire protocol you can bit-bang in twenty instructions, and\n"
         "    gives you eight channels of 12-bit conversion that are right the first time.\n"
         "\n"
         "    It runs on the same 5V rail as the MCU, so there is no level shifting between them, and its full-scale\n"
         "    input is the rail: a 0-5V sensor needs no conditioning.  Reading it is one 3-byte SPI transaction -\n"
         "    send a start bit, the single/differential bit and three channel-select bits, then clock out 12 bits.",
         (20.32, 41.91), size=1.6, color=(70, 70, 70, 1.0))
    return sh
