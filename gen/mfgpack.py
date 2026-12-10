#!/usr/bin/env python3
"""Split the KiCad exports into a JLCPCB assembly package and a DigiKey order.

    python3 -I gen/mfgpack.py <per-reference BOM csv> <position csv> <out dir>

Nothing here is typed in by hand: every number comes from the schematic's
fields (MPN, Manufacturer, DigiKey, LCSC, Socket) through kicad-cli's BOM
export, and every coordinate from the position export.

JLCPCB builds the surface-mount side: every line with an LCSC number.  Their
BOM and placement files list only those parts, so nothing unmatched shows up
in the order.  Their placement file wants each part's rotation and centre as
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


def main(bom_csv, pos_csv, out):
    parts = [p for p in read(bom_csv)
             if p.get("DNP", "") == "" and p.get("ExcludeFromBOM", "") == ""]
    pos = dict((r["Ref"], r) for r in read(pos_csv))
    corr = dict((r["LCSC"], r) for r in read(ROTATIONS))
    jl = os.path.join(out, "jlcpcb")
    dk = os.path.join(out, "digikey")
    os.makedirs(jl, exist_ok=True)
    os.makedirs(dk, exist_ok=True)

    # ---------------------------------------------------------------- JLCPCB
    smd = [p for p in parts if p["LCSC"].strip()]
    rows = []
    for (val, lcsc, fp), ps in sorted(group(smd, lambda p: (p["Value"], p["LCSC"], p["Footprint"])).items(),
                                      key=lambda kv: refkey(kv[1][0]["Reference"])):
        rows.append([val, ",".join(p["Reference"] for p in ps), fp.split(":", 1)[-1], lcsc])
    n_bom = write(os.path.join(jl, "8051_DevBoard_V2-bom-jlcpcb.csv"),
                  ["Comment", "Designator", "Footprint", "LCSC Part #"], rows)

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

    # --------------------------------------------------------------- DigiKey
    header = ["Quantity", "DigiKey Part Number", "Manufacturer Part Number",
              "Manufacturer", "Customer Reference", "Description"]

    def dk_rows(ps, note=""):
        rows = []
        for (mpn, dkpn), g in sorted(group(ps, lambda p: (p["MPN"], p["DigiKey"])).items(),
                                     key=lambda kv: refkey(kv[1][0]["Reference"])):
            p = g[0]
            desc = p["Description"]
            qty = len(g)
            alt_used = not dkpn.strip()
            if alt_used:
                alt, dkpn = alt_mpn(p)
                mpn = alt or mpn
                desc = "(LCSC-only part; DigiKey equivalent %s) %s" % (alt or "see MPN", desc)
            strip = strip_length(mpn)
            if strip and strip > max(header_rows(q["Footprint"]) for q in g):
                # Breakaway header strips: the schematic has one symbol per
                # header, but the order is in strips that get snapped to
                # length.  Count rows of pins, divide by the strip, add one
                # spare for the cuts that go wrong.
                need = sum(header_rows(q["Footprint"]) for q in g)
                qty = -(-need // strip) + 1
                desc = "%s - %d positions needed across %d headers, cut from %d-position strips" % (
                    desc, need, len(g), strip)
            rows.append([qty, dkpn, mpn, "" if alt_used else p["Manufacturer"],
                         ",".join(q["Reference"] for q in g), desc])
        return rows

    tht = [p for p in parts if not p["LCSC"].strip()]
    rows = dk_rows(tht)
    sockets = [p for p in parts if p.get("Socket", "").strip()]
    for p in sockets:
        m = re.match(r"(\S+)\s*\(DigiKey\s+(\S+)\)", p["Socket"])
        mpn, dkpn = (m.group(1), m.group(2)) if m else (p["Socket"], "")
        rows.append([1, dkpn, mpn, "", p["Reference"] + " socket",
                     "IC socket for %s (%s)" % (p["Reference"], p["Value"])])
    n_hand = write(os.path.join(dk, "8051_DevBoard_V2-digikey-handfit.csv"), header, rows)
    n_full = write(os.path.join(dk, "8051_DevBoard_V2-digikey-full.csv"), header,
                   dk_rows(parts) + rows[len(rows) - len(sockets):])

    print("jlcpcb     %d BOM lines, %d placements (%d parts with LCSC numbers)"
          % (n_bom, n_cpl, len(smd)))
    print("digikey    hand-fit list %d lines (%d through-hole parts + %d socket), "
          "full-board list %d lines" % (n_hand, len(tht), len(sockets), n_full))
    missing = [p["Reference"] for p in tht if not p["DigiKey"].strip()]
    if missing:
        print("  !! hand-fit parts without a DigiKey number:", " ".join(missing))
    nopos = [p["Reference"] for p in smd if p["Reference"] not in pos]
    if nopos:
        print("  !! LCSC parts missing from the position file:", " ".join(nopos))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
