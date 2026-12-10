#!/usr/bin/env python3
"""Check that a candidate JLCPCB part's land pattern fits the board's footprint.

    <kicad-python> -I gen/jlcfit.py [<footprint id> <LCSC> ...]

A part number is only usable if JLCPCB's own library drawing of it lands on
the same holes as the footprint on our board.  For each pair this downloads
JLCPCB's footprint (the EasyEDA drawing, cached in build/easyeda/), lines it
up with ours by centroid for each quarter turn, pairs the pads off nearest
first, and reports the worst distance between a pad of theirs and the pad of
ours it was matched to.  Under about 0.2 mm the parts are interchangeable;
anything larger means the leads do not line up with the holes.

With no arguments it checks gen/jlc_tht.csv, the through-hole candidate list.
That file keeps the rejected candidates too, marked `rejected` in its Expect
column, so the reason a part is hand-soldered stays on the record and is
re-tested on every run.
"""
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from jlcrot import board_parts, easyeda_pads, turn   # noqa: E402

PROJ = os.path.dirname(HERE)
CANDIDATES = os.path.join(HERE, "jlc_tht.csv")


def footprint_pads():
    """{footprint id: [(number, x, y)]} for every footprint on the board."""
    import pcbnew
    b = pcbnew.LoadBoard(os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb"))
    out = {}
    for fp in b.GetFootprints():
        fid = str(fp.GetFPID().GetLibItemName())
        if fid in out:
            continue
        c = fp.GetPosition()
        a = math.radians(fp.GetOrientationDegrees())
        pads = []
        for p in fp.Pads():
            if not p.GetNumber():
                continue
            dx, dy = (p.GetPosition().x - c.x) / 1e6, (p.GetPosition().y - c.y) / 1e6
            pads.append((p.GetNumber(),
                         dx * math.cos(a) - dy * math.sin(a),
                         dx * math.sin(a) + dy * math.cos(a)))
        out[fid] = pads
    return out


def centroid(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def worst_gap(ours, theirs):
    """(worst pad-to-pad distance over the best quarter turn, that turn)."""
    a = [(x, y) for _, x, y in ours]
    b = [(x, y) for _, x, y in theirs]
    ca = centroid(a)
    best = None
    for th in (0, 90, 180, 270):
        rb = [turn(x, y, th) for x, y in b]
        cb = centroid(rb)
        rb = [(x - cb[0] + ca[0], y - cb[1] + ca[1]) for x, y in rb]
        free = list(rb)
        gap = 0.0
        for px, py in a:
            if not free:
                break
            j = min(range(len(free)), key=lambda k: (free[k][0] - px) ** 2 + (free[k][1] - py) ** 2)
            qx, qy = free.pop(j)
            gap = max(gap, math.hypot(qx - px, qy - py))
        if best is None or gap < best[0]:
            best = (gap, th)
    return best


def main(argv):
    pads = footprint_pads()
    if argv:
        pairs = [(argv[i], argv[i + 1], "", "fits") for i in range(0, len(argv) - 1, 2)]
    else:
        with open(CANDIDATES, newline="", encoding="utf-8") as f:
            pairs = [(r["Footprint"], r["LCSC"], r["MPN"], r["Expect"]) for r in csv.DictReader(f)]
    print("%-50s %-11s %5s %5s %7s  %s" % ("footprint", "LCSC", "ours", "their", "worst", "verdict"))
    bad = 0
    for fid, lcsc, mpn, expect in pairs:
        ours = pads.get(fid)
        if ours is None:
            print("%-50s %-11s  not on the board" % (fid[:50], lcsc))
            bad += 1
            continue
        theirs, _ = easyeda_pads(lcsc)
        if not theirs:
            print("%-50s %-11s  no JLCPCB footprint drawing" % (fid[:50], lcsc))
            bad += 1
            continue
        gap, th = worst_gap(ours, theirs)
        ok = len(ours) == len(theirs) and gap <= 0.2
        got = "fits" if ok else ("%d pads vs %d" % (len(ours), len(theirs))
                                 if len(ours) != len(theirs) else "does not fit")
        agrees = ok == (expect == "fits")
        if not agrees:
            bad += 1
        print("%-50s %-11s %5d %5d %6.2fmm  %-14s %s %s" % (
            fid[:50], lcsc, len(ours), len(theirs), gap, got,
            "" if agrees else "!! expected %s" % expect, mpn))
    print("--- rows disagreeing with the Expect column: %d" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
