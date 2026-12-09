"""Find text/wire and text/text collisions in the exported schematic PDF.

Works on the rendered PDF, so it measures what KiCad actually draws rather than
an estimate of glyph widths.  Wires are isolated from symbol graphics by their
stroke colour (the schematic wire green).
"""
import math
import subprocess
import sys

import fitz  # pymupdf

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PAD = 0.3          # pt of slack around a text box before we call it a hit
WIRE_RGB = None    # discovered per document


def export(sch, pdf):
    subprocess.run([CLI, "sch", "export", "pdf", "-o", pdf, sch],
                   check=True, capture_output=True)
    return pdf


def _rect(b, pad=PAD):
    return fitz.Rect(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)


def _seg_hits_rect(p0, p1, r):
    """True if segment p0-p1 passes through rect r (not merely touching a corner)."""
    if not r.intersects(fitz.Rect(min(p0[0], p1[0]) - 0.01, min(p0[1], p1[1]) - 0.01,
                                  max(p0[0], p1[0]) + 0.01, max(p0[1], p1[1]) + 0.01)):
        return False
    # Liang-Barsky
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, p0[0] - r.x0), (dx, r.x1 - p0[0]),
                 (-dy, p0[1] - r.y0), (dy, r.y1 - p0[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False
    return (t1 - t0) * math.hypot(dx, dy) > 0.5


def segments(page, rgb_filter):
    out = []
    for d in page.get_drawings():
        col = d.get("color")
        if col is None:
            continue
        key = tuple(round(c, 3) for c in col)
        if rgb_filter is not None and key != rgb_filter:
            continue
        for item in d["items"]:
            if item[0] == "l":
                out.append(((item[1].x, item[1].y), (item[2].x, item[2].y), key))
            elif item[0] == "re":
                r = item[1]
                cs = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]
                for i in range(4):
                    out.append((cs[i], cs[(i + 1) % 4], key))
    return out


def stroke_palette(doc):
    tally = {}
    for page in doc:
        for d in page.get_drawings():
            c = d.get("color")
            if c is None:
                continue
            k = tuple(round(x, 3) for x in c)
            n = sum(1 for it in d["items"] if it[0] == "l")
            tally[k] = tally.get(k, 0) + n
    return sorted(tally.items(), key=lambda kv: -kv[1])


def spans(page):
    out = []
    for blk in page.get_text("dict")["blocks"]:
        for line in blk.get("lines", []):
            for sp in line["spans"]:
                t = sp["text"]
                if t.strip():
                    out.append((t, fitz.Rect(sp["bbox"]), tuple(line.get("dir", (1, 0)))))
    return out


def check(pdf, wire_rgb, names, frame=None):
    doc = fitz.open(pdf)
    bad = []
    for pno, page in enumerate(doc):
        name = names[pno] if pno < len(names) else "page%d" % (pno + 1)
        segs = segments(page, wire_rgb)
        sps = spans(page)
        for txt, bb, dirv in sps:
            for p0, p1, _ in segs:
                if _seg_hits_rect(p0, p1, _rect(bb)):
                    bad.append((name, "WIRE", txt, bb, None))
                    break
        for i in range(len(sps)):
            for j in range(i + 1, len(sps)):
                a, b = sps[i], sps[j]
                if a[1].intersects(_rect(b[1], 0.0)):
                    inter = fitz.Rect(a[1]) & b[1]
                    if inter.width > 0.6 and inter.height > 0.6:
                        bad.append((name, "TEXT", a[0], a[1], b[0]))
        if frame:
            for txt, bb, _ in sps:
                if (bb.x0 < frame[0] or bb.y0 < frame[1]
                        or bb.x1 > frame[2] or bb.y1 > frame[3]):
                    bad.append((name, "MARGIN", txt, bb, None))
        # text orientation
        for txt, bb, dirv in sps:
            d = (round(dirv[0], 2), round(dirv[1], 2))
            if d not in ((1.0, 0.0), (0.0, -1.0)):
                bad.append((name, "ANGLE", txt, bb, str(d)))
    return bad


if __name__ == "__main__":
    pdf = sys.argv[1]
    doc = fitz.open(pdf)
    print("stroke palette (colour -> line count):")
    for c, n in stroke_palette(doc)[:12]:
        print("   ", c, n)
