import sys, collections
sys.path.insert(0, "gen")
import pymupdf as fitz
import pdfcheck as pc


def ink(bb):
    """Glyph bbox minus the font's ascender/descender padding.

    KiCad's stroke font reports a box ~1.6x the nominal text size, so a wire
    that merely runs along a label's baseline looks like a hit unless the
    empty band above and below the ink is trimmed off.
    """
    dx, dy = bb.width * 0.04, bb.height * 0.19
    return fitz.Rect(bb.x0 + dx, bb.y0 + dy, bb.x1 - dx, bb.y1 - dy)

WIRE = (0.0, 0.588, 0.0)
MM = 1190.52 / 420.0
NAMES = ["root", "power", "rails", "usbprog", "mcu", "bus", "patch", "display",
         "userio", "keypad", "analog", "dac", "sensors", "actuators", "extio"]

doc = fitz.open(sys.argv[1])
only = sys.argv[2] if len(sys.argv) > 2 else None
rows = []
for pno, page in enumerate(doc):
    name = NAMES[pno]
    if only and name != only:
        continue
    segs = [s for s in pc.segments(page, WIRE)]
    raw = pc.spans(page)
    seen = set(); sps = []
    for txt, bb, dv in raw:
        k = (txt, round(bb.x0, 1), round(bb.y0, 1))
        if k in seen:
            continue
        seen.add(k)
        # skip page-frame furniture: border ruler + title block
        if (bb.x0 < 14 * MM or bb.x1 > 406 * MM or bb.y0 < 14 * MM
                or bb.y1 > 283 * MM or (bb.x0 > 296 * MM and bb.y0 > 258 * MM)):
            continue
        sps.append((txt, bb, dv))
    hit = set()
    for idx, (txt, bb, dv) in enumerate(sps):
        for p0, p1, _ in segs:
            if pc._seg_hits_rect(p0, p1, ink(bb)):
                rows.append((name, "WIRE ", txt, bb, ""))
                hit.add(idx)
                break
    for i in range(len(sps)):
        for j in range(i + 1, len(sps)):
            a, b = sps[i], sps[j]
            inter = ink(a[1]) & ink(b[1])
            if inter.width > 0.8 and inter.height > 0.8:
                rows.append((name, "TEXT ", a[0], a[1], "x " + b[0]))
    for txt, bb, dv in sps:
        d = (round(dv[0], 2), round(dv[1], 2))
        if d not in ((1.0, 0.0), (0.0, -1.0)):
            rows.append((name, "ANGLE", txt, bb, str(d)))
    for txt, bb, dv in sps:
        if (bb.x0 < 15 * MM or bb.y0 < 15 * MM or bb.x1 > 405 * MM
                or bb.y1 > 281 * MM):
            rows.append((name, "MARG ", txt, bb, ""))
        elif bb.x1 > 296 * MM and bb.y1 > 258 * MM:
            rows.append((name, "TITLE", txt, bb, ""))

c = collections.Counter(r[1] for r in rows)
for name, kind, txt, bb, extra in rows:
    print("%-8s %s %-34s mm(%6.1f,%6.1f) %s" % (
        name, kind, repr(txt)[:34], bb.x0 / MM, bb.y0 / MM, extra))
print("---", dict(c), "total", len(rows))
