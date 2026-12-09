"""MCU core sheet: AT89S52 socket, reset, clock, EA jumper, port headers."""

from common import (P, FP, hdr_fp, new_sheet, box, note, stub, gnd, v5,
                    cap, res, GREY)

# Port pins with a dedicated function get a global label so the programmer
# sheet can reach the same net.
GLOBAL_PORT = {
    "P1.5": "P1.5_MOSI",
    "P1.6": "P1.6_MISO",
    "P1.7": "P1.7_SCK",
    "P3.0": "P3.0_RXD",
    "P3.1": "P3.1_TXD",
}

MCU_AT = (215.9, 139.7)
LX, RX = 200.66, 231.14          # MCU left / right pin columns
HL, HR = 172.72, 271.78          # header pin columns
LBL_L, LBL_R = 191.77, 245.11    # where the plain bus labels sit
LBL_G = 177.80                   # flagged labels get their own column
RST_Y = 111.76


def build(lib):
    sh = new_sheet(lib, "mcu", "MCU Core - AT89S52 + Port Headers")

    # ---------------------------------------------------------------- boxes
    box(sh, (190.5, 71.12), (264.16, 182.88), "mcu", "MCU CORE")
    box(sh, (20.32, 64.77), (147.32, 121.92), "reset", "RESET")
    box(sh, (20.32, 128.27), (147.32, 165.1), "mcu", "BRING-UP CHECKLIST")
    box(sh, (289.56, 147.32), (398.78, 199.39), "mcu", "8051 PIN REFERENCE")
    box(sh, (160.02, 112.4), (176.53, 164.46), "mcu", None)
    box(sh, (266.7, 112.4), (283.21, 163.5), "mcu", None)
    box(sh, (165.1, 186.69), (196.85, 215.9), "clock", "CLOCK",
        label_at=(167.10, 188.50), size=1.8)
    box(sh, (20.32, 196.85), (154.94, 245.11), "mcu", "EA / MEMORY SELECT")

    sh.text("PORT 1", (161.0, 113.0), size=1.6, bold=True, color=(90, 90, 90, 1.0),
            justify="left top")
    sh.text("PORT 3", (161.0, 138.4), size=1.6, bold=True, color=(90, 90, 90, 1.0),
            justify="left top")
    sh.text("PORT 0", (267.7, 113.0), size=1.6, bold=True, color=(90, 90, 90, 1.0),
            justify="left top")
    sh.text("PORT 2", (267.7, 138.4), size=1.6, bold=True, color=(90, 90, 90, 1.0),
            justify="left top")

    # ------------------------------------------------------------------ U1
    u1 = sh.symbol("MCU_Microchip_8051:AT89x51xxP", "U1", P["MCU"]["MPN"],
                   at=MCU_AT, footprint=FP["DIP40"],
                   datasheet=P["MCU"]["Datasheet"],
                   ref_at=(217.17, 96.52), val_at=(217.17, 99.06),
                   ref_justify="left", val_justify="left",
                   fields=dict(dict(P["MCU"]),
                               Socket=P["SOCKET40"]["MPN"] + "  (DigiKey " +
                               P["SOCKET40"]["DigiKey"] + ")"))

    # VCC, bulk and decoupling (kept clear of the chip body, above it)
    sh.wire(u1.pin("40"), (215.9, 86.36))
    v5(sh, (215.9, 86.36), length=5.08)
    sh.wire((195.58, 86.36), (226.06, 86.36))
    sh.junction((215.9, 86.36))
    for x, ref, val, pol, pk, side in ((226.06, "C1", "100nF", False, None, "L"),
                                       (195.58, "C2", "100uF 25V", True, "C100U", "R")):
        f = dict(P[pk]) if pk else None
        c = cap(sh, ref, val, (x, 91.44), polarized=pol, fields=f, side=side)
        sh.wire(c.pin("1"), (x, 86.36))
    sh.wire((195.58, 93.98), (226.06, 93.98))
    sh.junction((210.82, 93.98))
    gnd(sh, (210.82, 93.98), length=2.54)

    gnd(sh, u1.pin("20"), length=5.08)

    # --------------------------------------------------------- port buses
    def port_bus(prefix, mcu_x, hdr_x, y0, lbl_x):
        for i in range(8):
            y = y0 + 2.54 * i
            name = "%s.%d" % (prefix, i)
            sh.wire((mcu_x, y), (hdr_x, y))
            g = GLOBAL_PORT.get(name)
            if g:
                # Flagged labels sit in their own column so their outline
                # never lands on a neighbouring row's text.  One name per net:
                # a second plain label here would be a net-naming conflict.
                sh.glabel(g, (LBL_G, y), 0, size=1.27)
            else:
                # Global, not local: the shunt matrix on the bus and patch
                # sheets reaches every port pin by name.
                sh.glabel(name, (lbl_x, y), 0, size=1.27)

    sh.symbol("Connector_Generic:Conn_01x08", "J1", "PORT1", at=(167.64, 124.46),
              mirror="y", footprint=hdr_fp(8),
              ref_at=(167.64, 137.16), val_at=(167.64, 110.49), hide_val=True,
              fields=dict(P["HDR1X40"]))
    sh.symbol("Connector_Generic:Conn_01x08", "J3", "PORT3", at=(167.64, 149.86),
              mirror="y", footprint=hdr_fp(8),
              ref_at=(167.64, 162.56), val_at=(167.64, 135.89), hide_val=True,
              fields=dict(P["HDR1X40"]))
    sh.symbol("Connector_Generic:Conn_01x08", "J2", "PORT0", at=(276.86, 124.46),
              footprint=hdr_fp(8),
              ref_at=(276.86, 137.16), val_at=(276.86, 110.49), hide_val=True,
              fields=dict(P["HDR1X40"]))
    sh.symbol("Connector_Generic:Conn_01x08", "J5", "PORT2", at=(276.86, 149.86),
              footprint=hdr_fp(8),
              ref_at=(276.86, 162.18), val_at=(276.86, 135.89), hide_val=True,
              fields=dict(P["HDR1X40"]))

    port_bus("P1", LX, HL, 116.84, LBL_L)
    port_bus("P3", LX, HL, 142.24, LBL_L)
    port_bus("P0", RX, HR, 116.84, LBL_R)
    port_bus("P2", RX, HR, 142.24, LBL_R)

    # ------------------------------------------------- Port 0 pull-up pack
    # Two isolated quads rather than one bussed SIP-9.  Nobody stocks a
    # bussed resistor array in a surface-mount package in volume, so the
    # common end of the byte is a wire across the top instead of a pin.
    pull = []
    for k, (ref, ax) in enumerate((("RN1", 241.30), ("RN3", 256.54))):
        rn = sh.symbol("Device:R_Pack04", ref, "10k", at=(ax, 86.36),
                       footprint=FP["RN4"],
                       ref_at=(ax - 5.08, 76.20), val_at=(ax - 5.08, 78.74),
                       ref_justify="left", val_justify="left",
                       fields=dict(P["RNET"]))
        pull.append(rn)
        for i in range(4):
            stub(sh, rn.pin(str(i + 1)), "D", "P0.%d" % (4 * k + i),
                 length=5.08, label="global")
    # One +5V rail along the top of both packs.
    tops = [rn.pin(str(n)) for rn in pull for n in (8, 7, 6, 5)]
    sh.wire(tops[0], tops[-1])
    for p in tops[1:-1]:
        sh.junction(p)
    tap = ((tops[3][0] + tops[4][0]) / 2.0, tops[0][1])
    sh.junction(tap)
    v5(sh, tap, length=5.08)

    # ------------------------------------------------------- ALE and PSEN
    sh.symbol("Connector_Generic:Conn_01x02", "J6", "ALE/PSEN", at=(276.86, 165.1),
              footprint=hdr_fp(2), ref_at=(276.86, 173.99),
              val_at=(276.86, 176.53), hide_val=True,
              fields=dict(P["HDR1X40"]))
    for y, name in ((165.1, "PSEN"), (167.64, "ALE")):
        sh.wire((RX, y), (HR, y))
        sh.glabel(name, (LBL_R, y), 0, size=1.27)
    note(sh, "ALE / PSEN brought\nout for a logic\nanalyser.",
         (266.7, 178.0), size=1.3)

    # -------------------------------------------------------------- RESET
    # RST reaches the MCU as a global label, so no wire has to be dragged
    # across the port headers.
    stub(sh, u1.pin("9"), "L", "RST", length=12.70, label="global", size=1.4)

    RST_BUS = 93.98
    sh.wire((45.72, RST_BUS), (132.08, RST_BUS))
    sh.glabel("RST", (132.08, RST_BUS), 0, size=1.4)
    for x in (45.72, 71.12, 96.52):
        sh.junction((x, RST_BUS))

    c_rst = cap(sh, "C3", "1uF", (45.72, 86.36), side="L",
                fields=dict(P["C1U_S"]))
    sh.wire(c_rst.pin("2"), (45.72, RST_BUS))
    v5(sh, c_rst.pin("1"), length=5.08)

    sw = sh.symbol("Switch:SW_Push", "SW1", "RESET", at=(71.12, 88.9), rot=270,
                   footprint="Button_Switch_THT:SW_PUSH_6mm",
                   ref_at=(66.04, 82.55), val_at=(66.04, 85.09),
                   ref_justify="right", val_justify="right",
                   fields=dict(P["TACT"]))
    sh.wire(sw.pin("2"), (71.12, RST_BUS))
    v5(sh, sw.pin("1"), length=5.08)

    r_rst = res(sh, "R1", "10k", (96.52, 101.6), side="R")
    sh.wire((96.52, RST_BUS), r_rst.pin("1"))
    gnd(sh, r_rst.pin("2"), length=5.08)

    note(sh, "Press SW1 to pull RST up to +5V.  RST is ACTIVE HIGH on the 8051,\n"
             "which is why the USB programmer needs the Q2 inverter on sheet 3.",
         (22.86, 114.3), size=1.4)

    note(sh,
         "1   JP2 on the power sheet picks USB-C or the barrel jack.\n"
         "2   Leave JP1 OPEN so EA stays high and the part runs its\n"
         "       own 8K flash.  Fitting JP1 is for external memory only.\n"
         "3   Check +5V on TP1 and ground on TP2 before fitting U1.\n"
         "4   Seat the AT89S52 in the socket, notch towards pin 1.\n"
         "5   JP3 on the USB sheet picks the on-board programmer or\n"
         "       the external 2x3 ISP header - never both at once.\n"
         "6   Program, then press SW1 to reset and run.",
         (22.86, 137.16), size=1.7, color=(70, 70, 70, 1.0))

    note(sh,
         "PORT 3 ALTERNATE FUNCTIONS  (always live in hardware)\n"
         "     P3.0   RXD      serial receive\n"
         "     P3.1   TXD      serial transmit\n"
         "     P3.2   INT0     external interrupt 0\n"
         "     P3.3   INT1     external interrupt 1\n"
         "     P3.4   T0       timer 0 counter input\n"
         "     P3.5   T1       timer 1 counter input\n"
         "     P3.6   WR       external data memory write\n"
         "     P3.7   RD       external data memory read\n"
         "\n"
         "PORT 1 ISP PINS      P1.5 MOSI    P1.6 MISO    P1.7 SCK\n"
         "     Only driven while RST is held high, so they stay\n"
         "     usable as ordinary I/O once the program runs.\n"
         "\n"
         "PORT 0 is open-drain and needs RN1/RN3 to source a high.",
         (292.1, 156.21), size=1.6, color=(70, 70, 70, 1.0))

    # -------------------------------------------------------------- CLOCK
    x2, x1 = u1.pin("18"), u1.pin("19")
    sh.wire(x2, (187.96, x2[1]))
    sh.wire((187.96, x2[1]), (187.96, 195.58))
    sh.wire(x1, (180.34, x1[1]))
    sh.wire((180.34, x1[1]), (180.34, 195.58))

    y1 = sh.symbol("Device:Crystal_Small", "Y1", "11.0592MHz", at=(184.15, 195.58),
                   footprint=FP["XTAL"], ref_at=(177.8, 194.31),
                   val_at=(177.8, 196.85),
                   ref_justify="right", val_justify="right",
                   fields=dict(P["XTAL11M"]))
    sh.wire((180.34, 195.58), y1.pin("1"))
    sh.wire(y1.pin("2"), (187.96, 195.58))
    for x, ref, side in ((180.34, "C4", "L"), (187.96, "C5", "R")):
        sh.junction((x, 195.58))
        c = sh.symbol("Device:C_Small", ref, "33pF", at=(x, 203.2),
                      footprint=FP["C"],
                      ref_at=(x - 3.0 if side == "L" else x + 3.0, 201.93),
                      val_at=(x - 3.0 if side == "L" else x + 3.0, 204.47),
                      ref_justify="right" if side == "L" else "left",
                      val_justify="right" if side == "L" else "left",
                      fields=dict(P["C33P"]))
        sh.wire((x, 195.58), c.pin("1"))
        gnd(sh, c.pin("2"), length=5.08)

    # ---------------------------------------------------------- EA / VPP
    sh.wire(u1.pin("31"), (200.66, 227.33))
    sh.wire((200.66, 227.33), (147.32, 227.33))
    sh.junction((160.02, 227.33))
    r_ea = res(sh, "R2", "10k", (160.02, 220.98))
    sh.wire(r_ea.pin("2"), (160.02, 227.33))
    v5(sh, r_ea.pin("1"), length=5.08)
    jpea = sh.symbol("Jumper:Jumper_2_Open", "JP1", "EXT MEM", at=(142.24, 227.33),
                     rot=180, footprint=hdr_fp(2), ref_at=(142.24, 220.98),
                     val_at=(142.24, 223.52),
                     fields=dict(P["HDR1X40"]))
    gnd(sh, jpea.pin("2"), length=6.35)
    note(sh, "EA high = run from the on-chip 8K flash. Leave JP1 OPEN.\n"
             "Fit JP1 only to force external program memory.",
         (22.86, 238.76), size=1.4)

    # -------------------------------------------------------- page legend
    sh.text("MCU CORE", (20.32, 22.86), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh,
         "AT89S52 in a machined DIP-40 socket, clocked at 11.0592 MHz.\n"
         "All four ports come out on 1x8 headers - patch from there.",
         (20.32, 32.0), size=1.9, color=(80, 80, 80, 1.0))

    note(sh,
         "DESIGN NOTES\n"
         "\n"
         "Hard-wired signals (everything else is patch-only):\n"
         "    P1.5 = MOSI      P1.6 = MISO      P1.7 = SCK      RST\n"
         "        -> on-board USB programmer and the 2x3 ISP header\n"
         "    P3.0 = RXD      P3.1 = TXD\n"
         "        -> USB serial console, through jumpers on the USB sheet\n"
         "    These idle high-Z, so the pins stay usable as general I/O.\n"
         "\n"
         "EA / Vpp (pin 31) is pulled to +5V through R2.\n"
         "    V1 left this pin floating. A floating EA makes the part try to\n"
         "    fetch code from external memory that is not there, so a\n"
         "    correctly programmed chip still does nothing. This is the single\n"
         "    most likely reason V1 never ran.\n"
         "\n"
         "C3 is 1uF, not the usual 10uF.\n"
         "    A large reset capacitor loads RST enough that an ISP programmer\n"
         "    cannot drive it cleanly. 1uF x 10k still gives a 10 ms power-on\n"
         "    reset, which is far longer than the two machine cycles the\n"
         "    datasheet asks for.\n"
         "\n"
         "RN1 and RN3 pull Port 0 up to +5V.\n"
         "    Port 0 has no internal pull-ups - it is open-drain - so without\n"
         "    them it can only ever drive a low.  Two 4-element arrays, one\n"
         "    per nibble, because the SMD part has no common pin.\n"
         "\n"
         "Decoupling: 100nF (C1) sits right at pin 40, with 100uF (C2) of bulk\n"
         "    beside it. Every driver IC on this board gets its own 100nF.\n"
         "    V1 had four 74F573 latches with no decoupling at all.",
         (292.1, 64.77), size=1.7, color=(70, 70, 70, 1.0))
    return sh
