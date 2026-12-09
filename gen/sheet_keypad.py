"""4x4 matrix keypad."""

from common import (P, FP, header, new_sheet, box, note, stub, gnd, v5, res)

KEYS = (("1", "2", "3", "A"), ("4", "5", "6", "B"),
        ("7", "8", "9", "C"), ("*", "0", "#", "D"))


def _f(key):
    return dict(P[key])


def build(lib):
    sh = new_sheet(lib, "keypad", "4x4 Keypad")

    box(sh, (20.32, 66.04), (228.6, 186.69), "keypad", "4 x 4 MATRIX KEYPAD")
    box(sh, (234.95, 66.04), (330.2, 130.81), "keypad", "KEYPAD HEADER")
    box(sh, (234.95, 137.16), (393.7, 184.15), "keypad", "KEY MAP AND SCAN PATTERN")

    rows = (97.79, 115.57, 133.35, 151.13)       # horizontal row wires
    cols = (101.6, 137.16, 172.72, 208.28)       # vertical column wires
    pin1x = tuple(x - 10.16 for x in cols)       # where a key taps its row

    # ------------------------------------------------- row pull-ups
    for i, y in enumerate(rows):
        r = res(sh, "R%d" % (50 + i), "10k", (55.88, y), rot=90, fields=_f("RES"))
        sh.wire(r.pin("1"), (45.72, y))
        sh.wire(r.pin("2"), (pin1x[-1], y))
        stub(sh, (74.93, y), "D", "KROW%d" % (i + 1), length=6.35, size=1.4)
        sh.junction((74.93, y))
    sh.wire((45.72, rows[0]), (45.72, rows[-1]))
    for y in rows[1:-1]:
        sh.junction((45.72, y))
    v5(sh, (45.72, rows[0]), length=6.35)

    # --------------------------------------------------- the matrix
    # Each key sits 7.62 above its row wire and drops onto it with a stub, so
    # the row wire can cross the column wires without touching them.
    n = 6
    for i, y in enumerate(rows):
        ky = y - 7.62
        for j, cx in enumerate(cols):
            sw = sh.symbol("Switch:SW_Push", "SW%d" % n, KEYS[i][j],
                           at=(cx - 5.08, ky),
                           footprint="Button_Switch_THT:SW_PUSH_6mm",
                           datasheet=P["TACT"]["Datasheet"],
                           ref_at=(cx - 5.08, ky - 7.62),
                           val_at=(cx - 5.08, ky - 5.08), fields=_f("TACT"))
            n += 1
            sh.wire(sw.pin("1"), (pin1x[j], y))
            sh.junction((pin1x[j], y))
            sh.junction((cx, ky))

    # ------------------------------------------- columns and series R
    for j, cx in enumerate(cols):
        sh.wire((cx, 90.17), (cx, 158.75))
        sh.wire((cx, 158.75), (cx, 161.29))
        r = res(sh, "R%d" % (54 + j), "1k", (cx, 163.83), fields=_f("RES"))
        stub(sh, r.pin("2"), "D", "KCOL%d" % (j + 1), length=6.35, size=1.4)

    j23 = header(sh, "J23", 8, (250.19, 85.09), face="R", value="KEYPAD",
                 hide_val=False, ref_at=(245.11, 76.2), val_at=(245.11, 78.74),
                 fields=_f("HDR1X40"))
    for i in range(4):
        stub(sh, j23.pin(str(i + 1)), "R", "KROW%d" % (i + 1), length=7.62,
             size=1.4, label="global")
        stub(sh, j23.pin(str(i + 5)), "R", "KCOL%d" % (i + 1), length=7.62,
             size=1.4, label="global")
    note(sh, "Pins 1-4 are the rows (read these),\npins 5-8 the columns (drive these).",
         (237.49, 111.76), size=1.3)

    # Column-aligned key map: build it so the digits land under the headings.
    colx = (14, 25, 36, 47)
    def _row(label, cells):
        out = list(" " * 60)
        out[2:2 + len(label)] = label
        for x, c in zip(colx, cells):
            out[x + 2] = c
        return "".join(out).rstrip()

    head = list(" " * 60)
    for x, c in zip(colx, ("KCOL1", "KCOL2", "KCOL3", "KCOL4")):
        head[x:x + 5] = c
    table = ["".join(head).rstrip()]
    for i in range(4):
        table.append(_row("KROW%d" % (i + 1), KEYS[i]))

    note(sh, "\n".join(table) + "\n"
         "\n"
         "SCAN PATTERN     keypad patched to P1, rows on P1.0-P1.3,\n"
         "                 columns on P1.4-P1.7\n"
         "\n"
         "     MOV  P1, #11101111b      read P1.0-P1.3   ->  column 1\n"
         "     MOV  P1, #11011111b      read P1.0-P1.3   ->  column 2\n"
         "     MOV  P1, #10111111b      read P1.0-P1.3   ->  column 3\n"
         "     MOV  P1, #01111111b      read P1.0-P1.3   ->  column 4\n"
         "\n"
         "A zero in the row nibble means the key at that crossing is down.",
         (237.49, 146.05), size=1.6, color=(70, 70, 70, 1.0))

    # ---------------------------------------------------------- notes
    sh.text("4 x 4 KEYPAD", (20.32, 20.32), size=5.0, bold=True,
            color=(50, 50, 50, 1.0), justify="left top")
    note(sh, "Sixteen tactile switches in a matrix, with the two resistor jobs that\n"
             "keypad schematics usually skip.",
         (20.32, 29.21), size=1.9, color=(80, 80, 80, 1.0))
    note(sh,
         "THE TWO SETS OF RESISTORS, AND WHY BOTH ARE THERE\n"
         "    R50-R53 hold the four row lines high so an unpressed matrix reads 0xF0 instead of whatever the\n"
         "    last scan left floating.  The 8051's internal pull-ups would mostly do this, but they are tens of\n"
         "    kilohms and they vanish on Port 0 - make it explicit and the module behaves the same on any port.\n"
         "\n"
         "    R54-R57 are the ones people leave out.  Scanning drives one column LOW and the other three HIGH.\n"
         "    Press two keys in the same row and those two column pins are shorted together through the\n"
         "    contacts: one pin trying to pull to 0 V, the other to 5 V.  On a bare matrix that is a dead short\n"
         "    between two outputs.  With 1 k in each column the current is capped at 5 mA and nothing cares.\n"
         "\n"
         "SCANNING, IN ONE PARAGRAPH\n"
         "    Drive one column LOW, leave the rest HIGH, read the rows.  A zero bit means the key at that\n"
         "    row/column crossing is down.  Step to the next column.  Four passes covers all sixteen keys.\n"
         "    Debounce in software: the switches here are mechanical and bounce for a millisecond or two.",
         (20.32, 198.12), size=1.6, color=(70, 70, 70, 1.0))
    return sh
