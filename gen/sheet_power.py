"""Power inlets: USB-C PD sink (CYPD3177), barrel jack, source select.

The 5 V rails themselves are on the `rails` sheet; this page only gets a
9-24 V bus called VIN_PWR onto the board and says where it came from.

Every CYPD3177 number here is quoted from docs/PD_CONFIG.md, which in turn
quotes Infineon 002-25383 Rev *C.
"""

from common import (P, FP, hdr_fp, header, place_at_pin, new_sheet, box, note,
                    stub, gnd, rail, cap_s, res_s)


def _f(key):
    return dict(P[key])


# Table 2 / 3 / 4 of the BCR datasheet.  (pull-up, pull-down) in ohms-as-text;
# None means "leave the position empty".
PD_CONFIG = [
    # ref-pair   pin  label          pull-up  pull-down  meaning
    ("R101", "R102", "1", "VBUS_MIN",    "5.1k", "1k",   "9 V minimum"),
    ("R103", "R104", "2", "VBUS_MAX",    "5.1k", "5.1k", "15 V maximum"),
    ("R105", "R106", "5", "ISNK_COARSE", "5.1k", "2.4k", "2 A coarse"),
    ("R107", "R108", "6", "ISNK_FINE",   None,   "0R",   "+0 mA fine"),
]


def build(lib):
    sh = new_sheet(lib, "power", "Power Inlets: USB-C PD and Barrel Jack")

    box(sh, (20.32, 60.96), (142.24, 172.72), "power", "USB-C PD POWER INLET")
    box(sh, (147.32, 60.96), (281.94, 172.72), "power",
        "CYPD3177  EZ-PD BCR  SINK CONTROLLER")
    box(sh, (147.32, 177.80), (281.94, 254.00), "power",
        "CONTRACT CONFIGURATION  (datasheet tables 2, 3, 4)")
    box(sh, (20.32, 177.80), (142.24, 254.00), "power",
        "BARREL JACK  7-24 V")
    box(sh, (287.02, 60.96), (398.78, 137.16), "power",
        "SOURCE SELECT  ->  VIN_PWR")
    box(sh, (287.02, 142.24), (398.78, 251.46), "power",
        "WHY IT IS BUILT THIS WAY")

    # ------------------------------------------------- USB-C PD receptacle
    j2 = sh.symbol("Connector:USB_C_Receptacle_USB2.0_16P", "J4",
                   P["USBC2"]["MPN"], at=(53.34, 106.68),
                   footprint="Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
                   ref_at=(33.02, 67.31), val_at=(33.02, 69.85),
                   ref_justify="left", val_justify="left",
                   fields=dict(_f("USBC2"), Role="PD POWER IN - no data"))

    # VBUS out to the right, into the local VBUS_PD node.
    sh.wire(j2.pin("A4"), (127.00, 91.44))
    sh.glabel("VBUS_PD", (127.00, 91.44), 0, size=1.4)
    sh.junction((76.20, 91.44))
    sh.wire((76.20, 91.44), (76.20, 81.28))
    sh.symbol("power:PWR_FLAG", "#FLG20", "PWR_FLAG", at=(76.20, 81.28),
              hide_ref=True, val_at=(76.20, 77.47))

    # CC lines straight to the BCR.  No 5.1k Rd here: the BCR presents Rd
    # itself, and a second Rd in parallel would mis-advertise the sink.
    for pin, lab in (("A5", "PD_CC1"), ("B5", "PD_CC2")):
        stub(sh, j2.pin(pin), "R", lab, length=12.70, label="global", size=1.4)
    # This connector is power only.  Data lines are not routed anywhere.
    for pin in ("A6", "A7", "A8", "B6", "B7", "B8"):
        sh.nc(j2.pin(pin))
    gnd(sh, j2.pin("A1"), length=6.35)
    gnd(sh, j2.pin("SH"), length=6.35)

    # Inlet bulk + bleed.  10 uF is 50 V rated: a 20 V PDO is legal on this pin.
    for x, ref, val, key in ((109.22, "C101", "10uF 50V", None),
                             (124.46, "C102", "100nF", None)):
        sh.junction((x, 91.44))
        c = cap_s(sh, ref, val, (x, 99.06))
        sh.wire((x, 91.44), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)
    r109 = res_s(sh, "R109", "10k", (97.79, 99.06))
    sh.junction((97.79, 91.44))
    sh.wire((97.79, 91.44), r109.pin("1"))
    gnd(sh, r109.pin("2"), length=6.35)

    note(sh, "J4 is a POWER INLET ONLY.  D+/D- are not connected; the\n"
             "programming and console port is J7 on the next sheet.  Two\n"
             "separate connectors so a laptop can program the board while\n"
             "a charger runs the motors, and so neither role can brown the\n"
             "other out.\n"
             "\n"
             "No 5.1k Rd resistors here.  The CYPD3177 presents Rd on CC1\n"
             "and CC2 itself; a second pair in parallel would advertise the\n"
             "wrong sink and some chargers would refuse to attach.\n"
             "\n"
             "R109 bleeds VBUS down when the cable is pulled, so the next\n"
             "insertion starts from zero volts.",
         (22.86, 143.51), size=1.4)

    # -------------------------------------------------------- BCR controller
    u10 = sh.symbol("Interface_USB:CYPD3177-24LQ", "U10", P["PDSINK"]["MPN"],
                    at=(213.36, 114.30), footprint=FP["QFN24"],
                    ref_at=(190.50, 66.04), val_at=(190.50, 68.58),
                    ref_justify="left", val_justify="left", fields=_f("PDSINK"))

    sh.wire(u10.pin("18"), (213.36, 83.82))
    sh.glabel("VBUS_PD", (213.36, 83.82), 90, size=1.4)
    gnd(sh, u10.pin("19"), length=5.08)

    # VDDD: the internal 3.3 V regulator.  Datasheet: "Connect 1 uF and
    # 2x 100-nF capacitors".  It powers the config dividers and nothing else.
    sh.wire(u10.pin("23"), (218.44, 76.20))
    sh.wire((218.44, 76.20), (269.24, 76.20))
    rail(sh, "VDDD", (269.24, 76.20), "U", length=5.08)
    for x, ref, val in ((231.14, "C103", "1uF"), (243.84, "C104", "100nF"),
                        (256.54, "C105", "100nF")):
        sh.junction((x, 76.20))
        c = cap_s(sh, ref, val, (x, 83.82))
        sh.wire((x, 76.20), c.pin("1"))
        gnd(sh, c.pin("2"), length=6.35)
    # VCCD: internal 1.8 V regulator, 1 uF, no other load.
    sh.wire(u10.pin("24"), (208.28, 78.74))
    sh.wire((208.28, 78.74), (182.88, 78.74))
    c106 = cap_s(sh, "C106", "1uF", (182.88, 86.36), side="L")
    sh.wire((182.88, 78.74), c106.pin("1"))
    gnd(sh, c106.pin("2"), length=6.35)
    note(sh, "VCCD 1.8V int.", (170.18, 74.93), size=1.3)

    for pin, lab in (("15", "PD_CC1"), ("14", "PD_CC2")):
        stub(sh, u10.pin(pin), "L", lab, length=12.70, label="global", size=1.4)

    # FLIP: open drain.  Datasheet: a 50k pull-up sets the UFP VDO
    # data-capability bit to 0.  This port carries no data, so say so.
    r110 = res_s(sh, "R110", "49.9k", (241.30, 101.60), rot=90)
    sh.wire(u10.pin("10"), r110.pin("1"))
    sh.wire(r110.pin("2"), (269.24, 101.60))
    rail(sh, "VDDD", (269.24, 101.60), "U", length=6.35)
    note(sh, "49.9k, not 4.7k:\nthis port is not\ndata capable.",
         (148.34, 99.06), size=1.3)

    # FAULT: driven HIGH when the contract cannot be met.  LED plus a tap.
    sh.wire(u10.pin("9"), (241.30, 124.46))
    sh.junction((241.30, 124.46))
    r111 = res_s(sh, "R111", "680R", (248.92, 124.46), rot=90)
    sh.wire((241.30, 124.46), r111.pin("1"))
    d101 = sh.symbol("Device:LED_Small", "D101", "RED", at=(259.08, 124.46),
                     footprint=FP["LED"], ref_at=(259.08, 118.11),
                     val_at=(259.08, 120.65), fields=_f("LEDR"))
    sh.wire(r111.pin("2"), d101.pin("1"))
    sh.wire(d101.pin("2"), (266.70, 124.46))
    gnd(sh, (266.70, 124.46), length=6.35)
    sh.wire((241.30, 124.46), (241.30, 134.62))
    sh.glabel("PD_FAULT", (241.30, 134.62), 270, size=1.4)

    # HPI: an I2C window into the negotiated contract.  Off by default - the
    # BCR is powered from VBUS_PD, so with no charger attached its pins are
    # unpowered and would drag the 3V3 I2C bus down through their ESD diodes.
    for pin, ref, lab, y in (("12", "JP20", "I2C_SDA_3V3", 109.22),
                             ("13", "JP21", "I2C_SCL_3V3", 106.68)):
        sh.wire(u10.pin(pin), (248.92, y))
        at = place_at_pin(sh, "Connector_Generic:Conn_01x02", "1",
                          (248.92, y), rot=90)
        jp = sh.symbol("Connector_Generic:Conn_01x02", ref, "HPI", at=at,
                       rot=90, footprint=hdr_fp(2),
                       ref_at=(248.92, 113.03 if ref == "JP20" else 98.55),
                       val_at=(248.92, 116.84), hide_val=True,
                       ref_justify="right", val_justify="right",
                       fields=_f("HDR1X40"))
        sh.wire(jp.pin("2"), (266.70, y))
        sh.glabel(lab, (266.70, y), 0, size=1.3)

    # Everything the datasheet says to leave alone.
    for pin in ("3", "4", "7", "8", "11", "16", "17", "20", "21"):
        if pin == "11":
            continue
        sh.nc(u10.pin(pin))
    # VDC_OUT must see the rail it is monitoring.  With no pass FETs in the
    # path that rail is VBUS_PD itself.
    sh.wire(u10.pin("11"), (236.22, 132.08))
    sh.wire((236.22, 132.08), (236.22, 147.32))
    r113 = res_s(sh, "R113", "0R", (226.06, 147.32), rot=90)
    sh.wire((236.22, 147.32), r113.pin("2"))
    sh.wire(r113.pin("1"), (205.74, 147.32))
    sh.glabel("VBUS_PD", (205.74, 147.32), 180, size=1.4)

    note(sh, "NO PASS FETs.  The datasheet's reference design gates VBUS with a\n"
             "back-to-back PFET pair so the load never sees power before a\n"
             "contract exists.  Here the load is a buck converter whose EN pin is\n"
             "divided for a 7.0 V start, and an un-negotiated Type-C port sits at\n"
             "5 V - below that threshold.  The buck is its own gate, for free, with\n"
             "no 0.5 W of FET conduction loss.\n"
             "\n"
             "VDC_OUT still has to see the rail it monitors, so R113 is a 0 ohm\n"
             "link from VDC_OUT to VBUS_PD.  Fit pass FETs one day and R113 is\n"
             "where you cut.",
         (152.40, 149.86), size=1.30)

    # --------------------------------------------------- config dividers
    note(sh, "Each pin reads a divider off VDDD (3.3 V).  Values are table 2, 3 and 4\n"
             "of Infineon 002-25383 Rev *C - see docs/PD_CONFIG.md for the full tables.",
         (152.40, 185.42), size=1.4)
    for i, (rup, rdn, pin, label, vup, vdn, meaning) in enumerate(PD_CONFIG):
        x = 170.18 + i * 29.21
        if vup:
            ru = res_s(sh, rup, vup, (x, 207.01))
            rail(sh, "VDDD", ru.pin("1"), "U", length=6.35)
            top = ru.pin("2")
        else:
            top = None
        rd = res_s(sh, rdn, vdn, (x, 222.25))
        if top:
            sh.wire(top, rd.pin("1"))
            sh.junction((x, 215.90))
        else:
            sh.wire((x, 215.90), rd.pin("1"))
        gnd(sh, rd.pin("2"), length=6.35)
        sh.wire((x, 215.90), (x - 10.16, 215.90))
        sh.glabel(label, (x - 10.16, 215.90), 180, size=1.2)
        sh.text(meaning, (x, 237.49), size=1.3, justify="center",
                color=(90, 90, 90, 1.0))
    for pin, label in (("1", "VBUS_MIN"), ("2", "VBUS_MAX"),
                       ("5", "ISNK_COARSE"), ("6", "ISNK_FINE")):
        stub(sh, u10.pin(pin), "L", label, length=15.24, size=1.3)
    note(sh, "R107 is deliberately not fitted: 'open' is the table's own entry\n"
             "for +0 mA of fine current.  R108 is a 0 ohm link, not a wire, so\n"
             "the position stays visible on the board.",
         (152.40, 243.84), size=1.3)

    # ------------------------------------------------------- barrel jack
    jack = sh.symbol("Connector:Barrel_Jack_Switch", "J8", P["JACK"]["MPN"],
                     at=(45.72, 203.20),
                     footprint="Connector_BarrelJack:BarrelJack_Horizontal",
                     ref_at=(33.02, 185.42), val_at=(33.02, 187.96),
                     ref_justify="left", val_justify="left", fields=_f("JACK"))
    sh.wire(jack.pin("1"), (60.96, 200.66))
    sh.wire((60.96, 200.66), (60.96, 203.20))
    sh.wire((60.96, 203.20), (66.04, 203.20))
    sh.wire(jack.pin("2"), (53.34, 214.63))
    gnd(sh, (53.34, 214.63), length=0)
    sh.nc(jack.pin("3"))

    q1 = sh.symbol("Transistor_FET:Q_PMOS_GSD", "Q1", P["PFET"]["MPN"],
                   at=(71.12, 205.74), rot=90, mirror="y", footprint=FP["SOT23"],
                   ref_at=(77.47, 195.58), val_at=(77.47, 198.12),
                   ref_justify="left", val_justify="left", fields=_f("PFET"))
    sh.wire(q1.pin("3"), (99.06, 203.20))
    sh.wire(q1.pin("1"), (71.12, 215.90))
    r112 = res_s(sh, "R112", "100k", (71.12, 220.98))
    sh.wire((71.12, 215.90), r112.pin("1"))
    gnd(sh, r112.pin("2"), length=6.35)

    sh.junction((86.36, 203.20))
    c107 = cap_s(sh, "C107", "100uF 50V", (86.36, 212.09), polarized=True,
                 side="L", footprint="Capacitor_THT:CP_Radial_D10.0mm_P5.00mm")
    sh.wire((86.36, 203.20), c107.pin("1"))
    gnd(sh, c107.pin("2"), length=6.35)
    sh.wire((99.06, 203.20), (116.84, 203.20))
    sh.glabel("DC_IN", (116.84, 203.20), 0, size=1.4)
    sh.junction((99.06, 203.20))
    sh.wire((99.06, 203.20), (99.06, 193.04))
    sh.symbol("power:PWR_FLAG", "#FLG21", "PWR_FLAG", at=(99.06, 193.04),
              hide_ref=True, val_at=(99.06, 189.23))

    note(sh, "7-24 V, centre positive.  Q1 blocks a reversed plug with no\n"
             "forward drop.  The buck is good to 42 V but the jack and C107\n"
             "are the limit, so the silkscreen says 24 V.",
         (22.86, 238.76), size=1.4)

    # ------------------------------------------------------ source select
    jp22 = sh.symbol("Jumper:Jumper_3_Open", "JP22", "PWR SRC", at=(342.90, 86.36),
                     rot=180, footprint=hdr_fp(3),
                     ref_at=(342.90, 92.71), val_at=(342.90, 95.25),
                     fields=_f("HDR1X40"))
    sh.wire(jp22.pin("3"), (317.50, 86.36))
    sh.glabel("VBUS_PD", (317.50, 86.36), 180, size=1.4)
    sh.wire(jp22.pin("1"), (368.30, 86.36))
    sh.glabel("DC_IN", (368.30, 86.36), 0, size=1.4)
    sh.wire(jp22.pin("2"), (342.90, 73.66))
    rail(sh, "VIN_PWR", (342.90, 73.66), "U", length=0)
    sh.junction((342.90, 73.66))
    sh.wire((342.90, 73.66), (358.14, 73.66))
    sh.symbol("power:PWR_FLAG", "#FLG22", "PWR_FLAG", at=(358.14, 73.66),
              hide_ref=True, val_at=(358.14, 69.85))

    d102 = sh.symbol("Diode:SMAJ5.0A", "D102", P["TVS5"]["MPN"],
                     at=(320.04, 106.68), rot=270, footprint=FP["D_SMA"],
                     ref_at=(325.12, 104.14), val_at=(325.12, 106.68),
                     ref_justify="left", val_justify="left", fields=_f("TVS5"))
    sh.wire(d102.pin("1"), (320.04, 96.52))
    sh.glabel("VIN_PWR", (320.04, 96.52), 90, size=1.3)
    gnd(sh, d102.pin("2"), length=6.35)

    note(sh, "Shunt LEFT  -> USB-C PD\nShunt RIGHT -> barrel jack",
         (289.56, 96.52), size=1.35)
    note(sh, "A jumper, not OR-ing diodes: no forward drop at 2 A, and the\n"
             "unused inlet is physically open so a 24 V supply can never be\n"
             "pushed back into a charger.  Use a gold shunt; this one carries\n"
             "the whole input current, about 1.9 A worst case.",
         (289.56, 124.46), size=1.35)

    # --------------------------------------------------------- page notes
    sh.text("POWER IN", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "A USB-C charger negotiated up to 15 V, or a barrel jack, selected by one jumper.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "WHY A PD SINK AND NOT JUST 5 V FROM USB\n"
         "    A plain USB-C port gives 5 V at 500 mA - 2.5 W.  Two hobby servos under load are 2 A on their own, and a\n"
         "    small geared motor starting against friction is another amp.  There is no arrangement of a 2.5 W source\n"
         "    that runs them.  The CYPD3177 asks a charger for 9 V, 12 V or 15 V at 2 A, so the board gets 18-30 W in,\n"
         "    and a buck turns that into 5 V at 3 A.  The charger is the thing every student already owns.\n"
         "\n"
         "    No firmware and no host processor: four resistor dividers set the voltage window and the current to ask\n"
         "    for, and the part runs the USB-PD protocol on its own.",
         (20.32, 40.64), size=1.6, color=(70, 70, 70, 1.0))

    note(sh,
         "CONTRACT REQUESTED\n"
         "\n"
         "    minimum  9 V       R101 5.1k / R102 1k\n"
         "    maximum 15 V       R103 5.1k / R104 5.1k\n"
         "    current  2 A       R105 5.1k / R106 2.4k\n"
         "                       R107 open / R108 0R\n"
         "\n"
         "The BCR takes the highest fixed PDO inside the\n"
         "window, so a 15 V charger gives 30 W and a 9 V-only\n"
         "charger still gives 18 W.\n"
         "\n"
         "Asking for 3 A instead of 2 A would make most 20 W\n"
         "and 30 W chargers fail the contract outright and\n"
         "fall back to 5 V.  2 A is satisfied by essentially\n"
         "every charger that offers 9 V at all - 9 V / 2.22 A\n"
         "is the standard 20 W PDO.\n"
         "\n"
         "WHAT HAPPENS WITH THE WRONG SUPPLY\n"
         "\n"
         "    Plain 5 V USB-C source, or a laptop port:\n"
         "    no contract, VBUS stays at 5 V, D101 lights,\n"
         "    and the buck's 7.0 V UVLO keeps the actuator\n"
         "    rail dead.  Logic and programming still work\n"
         "    from J7 on the rails sheet.  This is the\n"
         "    intended failure mode, not an accident.\n"
         "\n"
         "    Nothing plugged into J4 at all: identical,\n"
         "    minus the fault LED.",
         (289.56, 149.86), size=1.4, color=(70, 70, 70, 1.0))

    # Mechanical only - here so the board and the schematic stay in step
    # when the layout is updated from the schematic.
    box(sh, (287.02, 20.32), (398.78, 55.88), "power", "MOUNTING")
    for i in range(6):
        x = 302.26 + (i % 3) * 30.48
        y = 33.02 + (i // 3) * 13.97
        sh.symbol("Mechanical:MountingHole", "MH%d" % (i + 1), "M3",
                  at=(x, y), footprint="MountingHole:MountingHole_3.2mm_M3_Pad",
                  ref_at=(x, y + 3.81), val_at=(x, y + 6.35),
                  exclude_from_bom=True)
    return sh
