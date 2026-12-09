"""Apply gen/mkpcb.py's silkscreen changes to the already-routed board.

mkpcb.py draws the silkscreen when it builds a board from scratch, and a
rebuild would throw the routing away.  Everything here is silkscreen only -
no copper, no footprint, no pad is touched - so it can be replayed onto a
routed board instead.  Each step is idempotent: it checks for the old state
and does nothing if the board already matches the generator.

    <kicad-python> gen/silkpatch.py [old-logo-width-mm]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pcbnew                                   # noqa: E402
import logo_yale                                # noqa: E402
import mkpcb                                    # noqa: E402
from pcblib import fill_zones                   # noqa: E402

PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")
OX, OY = 30.0, 30.0
EPS = 1e-6


def vec(x, y):
    return pcbnew.VECTOR2I(int(round(x * 1e6)), int(round(y * 1e6)))


def loc(v):
    return pcbnew.ToMM(v) - OX


def find_logo(b, old_w):
    """The polygons of the logo drawn at the old width."""
    box = mkpcb.logo_box(mkpcb.LOGO_AT[0], mkpcb.LOGO_AT[1], old_w)
    lo = (OX + box[0] - 1.0, OY + box[1] - 1.0)
    hi = (OX + box[2] + 1.0, OY + box[3] + 1.0)

    doomed = []
    for d in b.GetDrawings():
        if not isinstance(d, pcbnew.PCB_SHAPE):
            continue
        if d.GetLayer() != pcbnew.F_SilkS or d.GetShape() != pcbnew.SHAPE_T_POLY:
            continue
        bb = d.GetBoundingBox()
        if (pcbnew.ToMM(bb.GetLeft()) >= lo[0]
                and pcbnew.ToMM(bb.GetTop()) >= lo[1]
                and pcbnew.ToMM(bb.GetRight()) <= hi[0]
                and pcbnew.ToMM(bb.GetBottom()) <= hi[1]):
            doomed.append(d)
    return doomed


def redraw_logo(b):
    x0, y0, _, _ = mkpcb.logo_box()
    for poly in logo_yale.POLYS:
        pts = pcbnew.VECTOR_VECTOR2I()
        for px, py in poly:
            pts.append(vec(OX + x0 + px * mkpcb.LOGO_W,
                           OY + y0 + py * mkpcb.LOGO_W))
        sh = pcbnew.PCB_SHAPE(b)
        sh.SetShape(pcbnew.SHAPE_T_POLY)
        sh.SetPolyPoints(pts)
        sh.SetLayer(pcbnew.F_SilkS)
        sh.SetFilled(True)
        sh.SetWidth(0)
        b.Add(sh)


def grow_text(b):
    """The servo pin names were under the board's minimum text height."""
    n = 0
    for t in b.GetDrawings():
        if not isinstance(t, pcbnew.PCB_TEXT) or t.GetLayer() != pcbnew.F_SilkS:
            continue
        if t.GetText() not in mkpcb._SRV:
            continue
        if pcbnew.ToMM(t.GetTextHeight()) >= mkpcb.SRV_SIZE - EPS:
            continue
        t.SetTextSize(vec(mkpcb.SRV_SIZE, mkpcb.SRV_SIZE))
        n += 1
    return ("text       %d servo pin names raised to %.2f mm"
            % (n, mkpcb.SRV_SIZE))


def centre_patch_titles(b):
    """Centre each patch block's caption on the block it names."""
    from sheet_patch import MATRIX

    want = {}
    for ref, kind, title, rows in MATRIX:
        x, y = mkpcb.PATCH_AT[ref]
        cols = list(rows) if kind == "pairwise" else [
            (n, c) for n, cands in rows for c in cands]
        txt = "%s  %s" % (ref, mkpcb.PATCH_TITLES.get(ref, title))
        want[txt] = (x - (len(cols) - 1) * 2.54 / 2.0, y - 13.0)

    n = 0
    for t in b.GetDrawings():
        if not isinstance(t, pcbnew.PCB_TEXT) or t.GetLayer() != pcbnew.F_SilkS:
            continue
        at = want.get(t.GetText())
        if at is None:
            continue
        if t.GetHorizJustify() == pcbnew.GR_TEXT_H_ALIGN_CENTER:
            continue
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetPosition(vec(OX + at[0], OY + at[1]))
        n += 1
    return "patch      %d block captions centred on their block" % n


def find_frame(b, key="act", side="R"):
    """The unbroken frame line the relay terminals cross."""
    box = dict((m[0], m[1:5]) for m in mkpcb.MODULES)[key]
    x0, y0, x1, y1 = box
    x = x1 if side == "R" else x0
    gaps = mkpcb.FRAME_GAPS.get((key, side), [])

    found = []
    for d in b.GetDrawings():
        if not isinstance(d, pcbnew.PCB_SHAPE) or d.GetLayer() != pcbnew.F_SilkS:
            continue
        if d.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            continue
        a, c = d.GetStart(), d.GetEnd()
        if (abs(loc(a.x) - x) < EPS and abs(loc(c.x) - x) < EPS
                and loc(a.y) >= y0 - EPS and loc(c.y) <= y1 + EPS):
            found.append(d)
    return found


def redraw_frame(b, w, key="act", side="R"):
    box = dict((m[0], m[1:5]) for m in mkpcb.MODULES)[key]
    x0, y0, x1, y1 = box
    x = x1 if side == "R" else x0
    gaps = mkpcb.FRAME_GAPS.get((key, side), [])
    cuts = mkpcb._cut([(y0, y1)],
                      list(gaps) + mkpcb._mount_gaps(y0, y1, x, False))
    for a, c in cuts:
        if c - a <= 0.4:
            continue
        sh = pcbnew.PCB_SHAPE(b)
        sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sh.SetStart(vec(OX + x, OY + a))
        sh.SetEnd(vec(OX + x, OY + c))
        sh.SetLayer(pcbnew.F_SilkS)
        sh.SetWidth(w)
        b.Add(sh)
    return len(cuts), len(gaps)


def main():
    old_w = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    b = pcbnew.LoadBoard(PCB)

    # Scan first, mutate second.  pcbnew hands out wrappers backed by the
    # board's own lists, and removing anything invalidates every one of them,
    # so every lookup has to happen before the first removal.
    print(grow_text(b))
    print(centre_patch_titles(b))
    doomed = find_logo(b, old_w)
    frame = find_frame(b)
    fw = frame[0].GetWidth() if frame else 0

    for d in doomed:
        b.Remove(d)
    for d in frame:
        b.Remove(d)

    if doomed:
        redraw_logo(b)
        print("logo       %d polygons redrawn %.1f -> %.1f mm wide"
              % (len(doomed), old_w, mkpcb.LOGO_W))
    else:
        print("logo       already drawn at %.1f mm" % mkpcb.LOGO_W)
    if frame:
        n, g = redraw_frame(b, fw)
        print("frame      act R line redrawn as %d pieces for %d gap(s), "
              "was %d" % (n, g, len(frame)))
    else:
        print("frame      act R line not found")

    pcbnew.SaveBoard(PCB, b)
    print("zones      %d refilled" % fill_zones(PCB, PRO))
    print("saved     ", PCB)


if __name__ == "__main__":
    main()
