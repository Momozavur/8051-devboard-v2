#!/usr/bin/env python3
"""Split the KiCad exports into a JLCPCB assembly package and a DigiKey order.

    python3 -I gen/mfgpack.py <per-reference BOM csv> <position csv>
                              <surface-mount-only position csv> <out dir>
                              [boards]

`boards` writes a second set of DigiKey lists multiplied up for that many
boards, under digikey/<n>-boards/.  Ordinary parts just scale; the breakaway
header strips do not, because a strip is cut across boards - those are
recounted from the total number of pin positions, so three boards need far
fewer than three times the strips.

Nothing here is typed in by hand: every number comes from the schematic's
fields (MPN, Manufacturer, DigiKey, LCSC, Socket) through kicad-cli's BOM
export, and every coordinate from the position export.

JLCPCB builds the surface-mount side: every line with an LCSC number.  Their
BOM and placement files list only those parts, so nothing unmatched shows up
in the order.  The through-hole parts they can also fit (headers, trimmers,
LEDs, screw terminals, the IR receiver, the DIP-40 socket) go into a second,
optional pair of files under jlcpcb/tht/ - that side costs a per-order hand
soldering fee plus a per-joint fee, so it is kept separate from the
surface-mount order rather than merged into it.  Which side a part is on is
read from the board, not guessed from its fields: kicad-cli writes a second
position file with --smd-only, and anything missing from it is through-hole.  Their placement file wants each part's rotation and centre as
their own library draws it, which differs from KiCad's per part (an SOIC is a
quarter turn off, a SOT-23 a half turn, the USB-C's centre sits toward its
pins): gen/jlc_rotations.csv, made by gen/jlcrot.py from JLCPCB's library
data, carries the correction for every LCSC number, and a part without one
is reported as a "!!" line rather than guessed.  DigiKey gets the rest - the through-hole parts, which are
hand-fitted by design, plus U1's socket - and, as a second list, the whole
board for anyone building one without JLCPCB.  Mounting holes, test points
and fiducials are board-only and in neither.
"""
import csv
import math
import os
import re
import sys
from urllib.parse import unquote

ROTATIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jlc_rotations.csv")


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def refkey(ref):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def group(parts, key):
    """Collect references per key, in reference order."""
    out = {}
    for p in sorted(parts, key=lambda p: refkey(p["Reference"])):
        out.setdefault(key(p), []).append(p)
    return out


def alt_mpn(p):
    """(MPN, DigiKey number) of the DigiKey alternate for an LCSC-only part,
    from a "DigiKey alt <MPN> [<DigiKey PN>]" note in the description."""
    m = re.search(r"DigiKey alt\s+(\S+)(?:\s+(\S+-ND))?", p.get("Description", ""))
    return (m.group(1), m.group(2) or "") if m else ("", "")


def strip_length(mpn):
    """Positions per strip for a Sullins PRPC/PREC breakaway header, else 0."""
    m = re.match(r"PR[PE]C(\d{3})[SD]AAN", mpn)
    return int(m.group(1)) if m else 0


def header_label(footprint):
    """"Pin header 2x08 2.54mm" for a header footprint, else ""."""
    m = re.search(r"PinHeader_(\d)x(\d+)_P([\d.]+)mm", footprint)
    return "Pin header %sx%02d %smm" % (m.group(1), int(m.group(2)), m.group(3)) if m else ""


def header_rows(footprint):
    """Pin positions along a PinHeader_RxN footprint (N), else 0."""
    m = re.search(r"PinHeader_(\d)x(\d+)_", footprint)
    return int(m.group(2)) if m else 0


def jlc_place(r, corr):
    """(Mid X, Mid Y, Rotation) for JLCPCB from a KiCad position row and the
    part's correction: KiCad's rotation plus the offset, and KiCad's centre
    moved to JLCPCB's centre point (dx, dy in the footprint frame, y down),
    turned with the part.  The position file is y-up."""
    x, y, rot = float(r["PosX"]), float(r["PosY"]), float(r["Rot"])
    dx, dy = float(corr["DX"]), float(corr["DY"])
    a = math.radians(rot)
    bx, by = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    return x + bx, y - by, (rot + float(corr["Offset"])) % 360


def socket_of(p):
    """(MPN, DigiKey number, LCSC code) from a Socket field, blanks if absent."""
    f = p.get("Socket", "").strip()
    if not f:
        return ("", "", "")
    mpn = re.match(r"(\S+)", f)
    dk = re.search(r"\(DigiKey\s+(\S+?)\)", f)
    lc = re.search(r"\(LCSC\s+(\S+?)\)", f)
    return (mpn.group(1) if mpn else f, dk.group(1) if dk else "", lc.group(1) if lc else "")


def main(bom_csv, pos_csv, smd_pos_csv, out, boards="1"):
    parts = [p for p in read(bom_csv)
             if p.get("DNP", "") == "" and p.get("ExcludeFromBOM", "") == ""]
    pos = dict((r["Ref"], r) for r in read(pos_csv))
    smd_refs = set(r["Ref"] for r in read(smd_pos_csv))
    corr = dict((r["LCSC"], r) for r in read(ROTATIONS))
    jl = os.path.join(out, "jlcpcb")
    dk = os.path.join(out, "digikey")
    os.makedirs(jl, exist_ok=True)
    os.makedirs(dk, exist_ok=True)

    # ---------------------------------------------------------------- JLCPCB
    smd = [p for p in parts if p["LCSC"].strip() and p["Reference"] in smd_refs]
    rows = []
    for (val, lcsc, fp), ps in sorted(group(smd, lambda p: (p["Value"], p["LCSC"], p["Footprint"])).items(),
                                      key=lambda kv: refkey(kv[1][0]["Reference"])):
        rows.append([val, ",".join(p["Reference"] for p in ps), fp.split(":", 1)[-1], lcsc])
    n_bom = write(os.path.join(jl, "8051_DevBoard_V2-bom-jlcpcb.csv"),
                  ["Comment", "Designator", "Footprint", "LCSC Part #"], rows)
    smd_bom_rows = rows

    rows = []
    missing = []
    for p in sorted(smd, key=lambda p: refkey(p["Reference"])):
        r = pos[p["Reference"]]
        side = "T" if r["Side"].strip().lower() in ("top", "front") else "B"
        c = corr.get(p["LCSC"].strip())
        if c is None or c["Footprint"] != p["Footprint"].split(":", 1)[-1]:
            missing.append("%s %s" % (p["Reference"], p["LCSC"]))
            c = {"DX": 0, "DY": 0, "Offset": 0}
        x, y, rot = jlc_place(r, c)
        rows.append([r["Ref"], "%.4f" % x, "%.4f" % y, side, "%.1f" % rot])
    if missing:
        print("!! no JLCPCB rotation entry (run gen/jlcrot.py): " + ", ".join(missing))
    n_cpl = write(os.path.join(jl, "8051_DevBoard_V2-cpl-jlcpcb.csv"),
                  ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], rows)
    smd_cpl_rows = rows

    # ------------------------------------------------ JLCPCB, through-hole
    th = os.path.join(jl, "tht")
    os.makedirs(th, exist_ok=True)
    tht_jlc = [p for p in parts if p["LCSC"].strip() and p["Reference"] not in smd_refs]
    sockets = [p for p in parts if socket_of(p)[2]]

    rows = []
    for (lcsc, fp), ps in sorted(group(tht_jlc, lambda p: (p["LCSC"], p["Footprint"])).items(),
                                 key=lambda kv: refkey(kv[1][0]["Reference"])):
        # One line per part, not per value: a 1x8 header is the same part
        # whether the schematic calls it PORT0 or LCD DATA.  The headers are
        # ordered from DigiKey as long strips and cut down, so their own MPN
        # is not what JLCPCB fits - name those by size instead of quoting a
        # part number that does not match the LCSC code on the same line.
        mpn = ps[0]["MPN"]
        comment = (header_label(fp) if strip_length(mpn) else "") or mpn
        rows.append([comment, ",".join(p["Reference"] for p in ps), fp.split(":", 1)[-1], lcsc])
    for p in sorted(sockets, key=lambda p: refkey(p["Reference"])):
        mpn, _, lcsc = socket_of(p)
        rows.append([mpn, p["Reference"], p["Footprint"].split(":", 1)[-1], lcsc])
    n_tbom = write(os.path.join(th, "8051_DevBoard_V2-bom-jlcpcb-tht.csv"),
                   ["Comment", "Designator", "Footprint", "LCSC Part #"], rows)
    tht_bom_rows = rows

    rows, missing = [], []
    for p in sorted(tht_jlc + sockets, key=lambda p: refkey(p["Reference"])):
        r = pos[p["Reference"]]
        side = "T" if r["Side"].strip().lower() in ("top", "front") else "B"
        c = corr.get(p["LCSC"].strip() or socket_of(p)[2])
        if c is None or c["Footprint"] != p["Footprint"].split(":", 1)[-1]:
            missing.append("%s %s" % (p["Reference"], p["LCSC"] or socket_of(p)[2]))
            c = {"DX": 0, "DY": 0, "Offset": 0}
        x, y, rot = jlc_place(r, c)
        rows.append([r["Ref"], "%.4f" % x, "%.4f" % y, side, "%.1f" % rot])
    if missing:
        print("!! no JLCPCB rotation entry for a through-hole part "
              "(run gen/jlcrot.py): " + ", ".join(missing))
    n_tcpl = write(os.path.join(th, "8051_DevBoard_V2-cpl-jlcpcb-tht.csv"),
                   ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], rows)
    tht_cpl_rows = rows

    # ------------------------------------------ JLCPCB, both sides in one
    # The same lines as the two packages above, in one BOM and one CPL, for
    # an order where JLCPCB fits everything it can.  Nothing new is decided
    # here: a part is in this file exactly when it is in one of the two.
    fu = os.path.join(jl, "full")
    os.makedirs(fu, exist_ok=True)
    n_fbom = write(os.path.join(fu, "8051_DevBoard_V2-bom-jlcpcb-full.csv"),
                   ["Comment", "Designator", "Footprint", "LCSC Part #"], smd_bom_rows + tht_bom_rows)
    n_fcpl = write(os.path.join(fu, "8051_DevBoard_V2-cpl-jlcpcb-full.csv"),
                   ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"],
                   sorted(smd_cpl_rows + tht_cpl_rows, key=lambda r: refkey(r[0])))
    jlc_all = set(p["Reference"] for p in smd + tht_jlc + sockets)

    # --------------------------------------------------------------- DigiKey
    header = ["Quantity", "DigiKey Part Number", "Manufacturer Part Number",
              "Manufacturer", "Customer Reference", "Description"]

    def dk_rows(ps, n=1):
        rows = []
        for (mpn, dkpn), g in sorted(group(ps, lambda p: (p["MPN"], p["DigiKey"])).items(),
                                     key=lambda kv: refkey(kv[1][0]["Reference"])):
            p = g[0]
            desc = p["Description"]
            qty = len(g) * n
            alt_used = not dkpn.strip()
            if alt_used:
                alt, dkpn = alt_mpn(p)
                mpn = alt or mpn
                desc = "(LCSC-only part; DigiKey equivalent %s) %s" % (alt or "see MPN", desc)
            strip = strip_length(mpn)
            if strip and strip > max(header_rows(q["Footprint"]) for q in g):
                # Breakaway header strips: the schematic has one symbol per
                # header, but the order is in strips that get snapped to
                # length.  Count rows of pins across every board, divide by
                # the strip, add one spare for the cuts that go wrong.  A
                # strip spans boards, so this is not len(g) * n.
                need = sum(header_rows(q["Footprint"]) for q in g) * n
                qty = -(-need // strip) + 1
                desc = "%s - %d positions needed across %d headers%s, cut from %d-position strips" % (
                    desc, need, len(g) * n, " on %d boards" % n if n != 1 else "", strip)
            elif n != 1:
                desc = "%s - %d per board" % (desc, len(g))
            rows.append([qty, dkpn, mpn, "" if alt_used else p["Manufacturer"],
                         ",".join(q["Reference"] for q in g), desc])
        return rows

    smd_done = set(p["Reference"] for p in smd)
    tht = [p for p in parts if p["Reference"] not in smd_done]
    dk_sockets = [p for p in parts if p.get("Socket", "").strip()]
    # What is left when JLCPCB fits both sides: the parts no package covers.
    # U1 is in it as the MCU (its socket is JLCPCB's), U22 as the IMU.
    rest = [p for p in parts if p["Reference"] not in jlc_all or socket_of(p)[2]]

    def write_digikey(where, n):
        os.makedirs(where, exist_ok=True)
        suffix = "" if n == 1 else "-%dboards" % n
        sock = [[n, socket_of(p)[1], socket_of(p)[0], "", p["Reference"] + " socket",
                 "IC socket for %s (%s)" % (p["Reference"], p["Value"])] for p in dk_sockets]
        a = write(os.path.join(where, "8051_DevBoard_V2-digikey-handfit%s.csv" % suffix),
                  header, dk_rows(tht, n) + sock)
        b = write(os.path.join(where, "8051_DevBoard_V2-digikey-remainder%s.csv" % suffix),
                  header, dk_rows(rest, n))
        c = write(os.path.join(where, "8051_DevBoard_V2-digikey-full%s.csv" % suffix),
                  header, dk_rows(parts, n) + sock)
        return a, b, c

    n_hand, n_rest, n_full = write_digikey(dk, 1)
    boards_n = int(boards)
    if boards_n != 1:
        write_digikey(os.path.join(dk, "%d-boards" % boards_n), boards_n)

    print("jlcpcb     %d BOM lines, %d placements (%d parts with LCSC numbers)"
          % (n_bom, n_cpl, len(smd)))
    print("jlcpcb tht %d BOM lines, %d placements (%d through-hole parts + %d socket)"
          % (n_tbom, n_tcpl, len(tht_jlc), len(sockets)))
    print("jlcpcb full %d BOM lines, %d placements; digikey remainder %d lines (%d parts)"
          % (n_fbom, n_fcpl, n_rest, len(rest)))
    print("digikey    hand-fit list %d lines (%d through-hole parts + %d socket), "
          "full-board list %d lines" % (n_hand, len(tht), len(dk_sockets), n_full))
    if boards_n != 1:
        print("digikey    same three lists multiplied up for %d boards in digikey/%d-boards/"
              % (boards_n, boards_n))
    missing = [p["Reference"] for p in tht if not p["DigiKey"].strip()]
    if missing:
        print("  !! hand-fit parts without a DigiKey number:", " ".join(missing))
    nopos = [p["Reference"] for p in smd if p["Reference"] not in pos]
    if nopos:
        print("  !! LCSC parts missing from the position file:", " ".join(nopos))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:6]))
