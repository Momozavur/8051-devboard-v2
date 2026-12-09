"""Every silkscreen item against every other one.

place_refs() already keeps reference designators off their neighbours, but
the pin legends and captions are drawn before it and are only checked
against each other by eye.  This does it by machine: text against text,
and text against the courtyards it is supposed to sit beside.

  <kicad-python> gen/silkcheck.py [min_overlap_mm2]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew                                   # noqa: E402

PCB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "8051_DevBoard_V2.kicad_pcb")


def mm(v):
    return v / 1e6


def box(item, grow=0.0):
    b = item.GetBoundingBox()
    return (mm(b.GetLeft()) - grow, mm(b.GetTop()) - grow,
            mm(b.GetRight()) + grow, mm(b.GetBottom()) + grow)


def area(a, b):
    ox = min(a[2], b[2]) - max(a[0], b[0])
    oy = min(a[3], b[3]) - max(a[1], b[1])
    return ox * oy if ox > 0 and oy > 0 else 0.0


def main():
    least = float(sys.argv[1]) if len(sys.argv) > 1 else 0.3
    bd = pcbnew.LoadBoard(PCB)
    texts = []
    for d in bd.GetDrawings():
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
            texts.append(("silk %r" % d.GetText(), box(d)))
    bodies = []
    for f in bd.GetFootprints():
        ref = f.GetReference()
        poly = f.GetCourtyard(pcbnew.F_CrtYd)
        if poly.OutlineCount():
            b = poly.BBox()
            bodies.append(("body %s" % ref,
                           (mm(b.GetLeft()), mm(b.GetTop()),
                            mm(b.GetRight()), mm(b.GetBottom()))))
        t = f.Reference()
        if t.IsVisible():
            texts.append(("ref %s" % ref, box(t)))

    hits = []
    for i, (na, a) in enumerate(texts):
        for nb, b in texts[i + 1:]:
            v = area(a, b)
            if v >= least:
                hits.append((v, na, nb))
        for nb, b in bodies:
            if nb[5:] == na.split()[-1]:
                continue
            v = area(a, b)
            if v >= least:
                hits.append((v, na, nb))
    for v, na, nb in sorted(hits, reverse=True):
        print("  %6.2f mm2  %-44s %s" % (v, na, nb))
    print("--- silk overlaps: %d" % len(hits))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
