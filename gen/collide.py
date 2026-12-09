#!/usr/bin/env python3
"""Text that lands on a symbol body, a box border, or another body.

`cosmetic.py` measures the exported PDF and catches text over a wire and text
over text, which is most of it.  What it cannot see is text over a *symbol*:
KiCad plots glyphs as stroked paths, so in the PDF a resistor outline and the
label drawn on top of it are the same colour and the same kind of object.

This one runs in the generator's own coordinate space, before KiCad is
involved, where every element still knows what it is.

Text extents are estimated from the KiCad stroke font: advance 0.98 x size
per character, ink height 1.0 x size, line pitch 1.6 x size.  Measured off the
exported PDF, good to a few percent, which is all a collision test needs.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ksch                                                  # noqa: E402
from build import SHEETS                                     # noqa: E402

# Per-character advances, in multiples of the text size, fitted by least
# squares to every text span in the exported PDF (19313 spans, 82 glyphs,
# mean residual 0.005 em).  KiCad's font is proportional: "W" is 1.14 and
# "i" is 0.48, so one average advance is 20% out either way on real text.
ADV = json.load(open(os.path.join(HERE, "fontwidths.json")))
ADV_DEFAULT = 0.95
INK = 1.15          # glyph box height, cap height plus a little
PITCH = 1.60        # line-to-line
MIN_OVERLAP = 0.15  # mm on both axes before it counts
MIN_AREA = 0.25     # mm^2


def run_mm(line, size):
    """Width of one line of text, in mm."""
    return sum(ADV.get(c, ADV_DEFAULT) for c in line) * size


def _s(x):
    return str(x)


def _find(form, tag):
    for it in form:
        if isinstance(it, list) and _s(it[0]) == tag:
            return it
    return None


def _findall(form, tag):
    return [it for it in form
            if isinstance(it, list) and _s(it[0]) == tag]


def _effects_of(form):
    """(size, justify tokens, hidden)."""
    eff = _find(form, "effects")
    size, just, hide = 1.27, [], False
    if eff is None:
        return size, just, hide
    font = _find(eff, "font")
    if font is not None:
        sz = _find(font, "size")
        if sz is not None:
            size = float(sz[2])
    j = _find(eff, "justify")
    if j is not None:
        just = [_s(t) for t in j[1:]]
    h = _find(eff, "hide")
    if h is not None and _s(h[1]) == "yes":
        hide = True
    return size, just, hide


def _hidden(form):
    """`hide` is a sibling of `effects` on a property, not a child of it."""
    h = _find(form, "hide")
    if h is not None and _s(h[1]) == "yes":
        return True
    return _effects_of(form)[2]


def text_box(txt, at, angle, size, just, pad=0.0):
    """Bounding box of a piece of schematic text, in sheet mm."""
    lines = str(txt).split("\n")
    run = max(run_mm(ln, size) for ln in lines)
    across = (len(lines) - 1) * size * PITCH + size * INK
    x, y = float(at[0]), float(at[1])
    vertical = int(angle) % 180 == 90
    if vertical:
        # reads bottom-to-top: "left" starts at the anchor and goes up
        if "left" in just:
            y0, y1 = y - run, y
        elif "right" in just:
            y0, y1 = y, y + run
        else:
            y0, y1 = y - run / 2.0, y + run / 2.0
        if "top" in just:
            x0, x1 = x, x + across
        elif "bottom" in just:
            x0, x1 = x - across, x
        else:
            x0, x1 = x - across / 2.0, x + across / 2.0
    else:
        if "left" in just:
            x0, x1 = x, x + run
        elif "right" in just:
            x0, x1 = x - run, x
        else:
            x0, x1 = x - run / 2.0, x + run / 2.0
        if "top" in just:
            y0, y1 = y, y + across
        elif "bottom" in just:
            y0, y1 = y - across, y
        else:
            y0, y1 = y - across / 2.0, y + across / 2.0
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


# A global label is a hexagon that starts at the anchor and runs along the
# text.  Measured off the plot (AUX6_O, 1.3 mm): the lettering starts
# 1.13 x size past the anchor, the flag is 2.81 x size longer than the
# lettering, and it is 2.0 x size tall.
LBL_LEAD, LBL_FLAG, LBL_HALF = 1.13, 2.81, 1.00


def flag_boxes(txt, at, angle, size):
    """(lettering, whole flag) for a global or hierarchical label."""
    run = run_mm(str(txt), size)
    x, y = float(at[0]), float(at[1])
    a = int(angle) % 360
    dx, dy = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}.get(a, (1, 0))
    lead, tail = LBL_LEAD * size, LBL_LEAD * size + run + LBL_FLAG * size
    half = LBL_HALF * size
    ink = size * INK / 2.0
    def span(d, a0, a1, h):
        return (min(a0 * d, a1 * d), max(a0 * d, a1 * d)) if d else (-h, h)
    ix0, ix1 = span(dx, lead, lead + run, ink)
    iy0, iy1 = span(dy, lead, lead + run, ink)
    ox0, ox1 = span(dx, 0.0, tail, half)
    oy0, oy1 = span(dy, 0.0, tail, half)
    return ((x + ix0, y + iy0, x + ix1, y + iy1),
            (x + ox0, y + oy0, x + ox1, y + oy1))


def flip_just(just, eff, mirror):
    """How KiCad actually renders a property at effective angle `eff`.

    KiCad normalises a text angle into [0, 180): an effective 180 or 270
    becomes 0 or 90 with both justifications reversed, so the lettering ends
    up on the other side of its anchor point.  Mirroring reverses again.
    Checked against the plot: D104 (symbol 90 + field 90 = 180) renders
    right-justified from a "left" token, while D102 (270 + 90 = 0) does not.
    """
    swap_h = eff in (180, 270)
    swap_v = eff in (180, 270)
    if mirror == "y":
        swap_h = not swap_h
    elif mirror == "x":
        swap_v = not swap_v
    out = []
    for t in just:
        if swap_h and t in ("left", "right"):
            out.append("right" if t == "left" else "left")
        elif swap_v and t in ("top", "bottom"):
            out.append("bottom" if t == "top" else "top")
        else:
            out.append(t)
    return out


# ------------------------------------------------------------------ symbols
GRAPHIC = ("rectangle", "polyline", "circle", "arc", "bezier")


def _lib_points(sym, unit):
    """Every graphic point of a library symbol, library coordinates."""
    pts = []
    for sub in _findall(sym, "symbol"):
        name = _s(sub[1])
        tail = name.rsplit("_", 2)
        try:
            u = int(tail[-2])
        except (ValueError, IndexError):
            u = 0
        if u not in (0, unit):
            continue
        for g in sub:
            if not isinstance(g, list) or _s(g[0]) not in GRAPHIC:
                continue
            tag = _s(g[0])
            if tag == "rectangle":
                a, b = _find(g, "start"), _find(g, "end")
                pts += [(float(a[1]), float(a[2])), (float(b[1]), float(b[2]))]
            elif tag == "circle":
                c, r = _find(g, "center"), _find(g, "radius")
                cx, cy, rr = float(c[1]), float(c[2]), float(r[1])
                pts += [(cx - rr, cy - rr), (cx + rr, cy + rr)]
            elif tag in ("arc", "bezier"):
                for key in ("start", "mid", "end"):
                    p = _find(g, key)
                    if p is not None:
                        pts.append((float(p[1]), float(p[2])))
            else:
                p = _find(g, "pts")
                if p is not None:
                    for xy in _findall(p, "xy"):
                        pts.append((float(xy[1]), float(xy[2])))
    return pts


LEAD = 0.25             # half-width given to a pin lead, mm


def _lib_pins(sym, unit):
    """Each pin lead as a pair of library-coordinate endpoints."""
    out = []
    for sub in _findall(sym, "symbol"):
        tail = _s(sub[1]).rsplit("_", 2)
        try:
            u = int(tail[-2])
        except (ValueError, IndexError):
            u = 0
        if u not in (0, unit):
            continue
        for g in sub:
            if not isinstance(g, list) or _s(g[0]) != "pin":
                continue
            at, ln = _find(g, "at"), _find(g, "length")
            if at is None or ln is None:
                continue
            x, y = float(at[1]), float(at[2])
            a = math.radians(float(at[3]) if len(at) > 3 else 0.0)
            L = float(ln[1])
            out.append(((x, y), (x + L * math.cos(a), y + L * math.sin(a))))
    return out


def body_rects(inst):
    """The symbol's drawn extent: its graphics, plus one box per pin lead.

    The leads matter.  A value string that just clears a capacitor's plates
    can still be struck through by the next part's pin, which is what the
    U4 decoupling row was doing.
    """
    def xy(lx, ly):
        dx, dy = ksch.transform(lx, -ly, inst.rot, inst.mirror)
        return inst.at[0] + dx, inst.at[1] + dy

    out = []
    pts = [xy(lx, ly) for lx, ly in _lib_points(inst.sym, inst.unit)]
    if pts:
        out.append((min(p[0] for p in pts), min(p[1] for p in pts),
                    max(p[0] for p in pts), max(p[1] for p in pts)))
    for a, b in _lib_pins(inst.sym, inst.unit):
        (x0, y0), (x1, y1) = xy(*a), xy(*b)
        out.append((min(x0, x1) - LEAD, min(y0, y1) - LEAD,
                    max(x0, x1) + LEAD, max(y0, y1) + LEAD))
    return out


# ------------------------------------------------------------------- checks
def overlap(a, b):
    ox = min(a[2], b[2]) - max(a[0], b[0])
    oy = min(a[3], b[3]) - max(a[1], b[1])
    if ox > MIN_OVERLAP and oy > MIN_OVERLAP and ox * oy > MIN_AREA:
        return (ox, oy)
    return None


def collect(sh):
    bodies, texts, borders = [], [], []
    # A multi-unit part writes one form per unit, all under the same
    # reference, so the key has to carry the unit or every unit but the last
    # gets checked against the wrong placement.
    byref = dict(((i.ref, i.unit), i) for i in sh.symbols)
    for it in sh.items:
        if not isinstance(it, list):
            continue
        tag = _s(it[0])
        if tag == "symbol":
            ref = None
            for p in _findall(it, "property"):
                if _s(p[1]) == "Reference":
                    ref = str(p[2])
            uf = _find(it, "unit")
            inst = byref.get((ref, int(uf[1]) if uf else 1))
            if inst is None:
                continue
            for k, bb in enumerate(body_rects(inst)):
                bodies.append((ref, bb, "graphic" if k == 0 else "lead"))
            at = _find(it, "at")
            srot = int(float(at[3])) if len(at) > 3 else 0
            for p in _findall(it, "property"):
                nm, val = _s(p[1]), str(p[2])
                size, just, _h = _effects_of(p)
                if (_hidden(p) or not val.strip()
                        or nm not in ("Reference", "Value")):
                    continue
                pat = _find(p, "at")
                eff = (int(float(pat[3])) + srot) % 360 if len(pat) > 3 else 0
                box = text_box(val, (pat[1], pat[2]), eff % 180, size,
                               flip_just(just, eff, inst.mirror))
                texts.append(("%s.%s" % (ref, nm[:3]), val, box, ref, box))
        elif tag in ("label", "global_label", "hierarchical_label"):
            val = str(it[1])
            size, just, _h = _effects_of(it)
            at = _find(it, "at")
            ang = int(float(at[3])) if len(at) > 3 else 0
            if tag == "label":
                inner = text_box(val, (at[1], at[2]), ang, size, just)
                box = inner
            else:
                inner, box = flag_boxes(val, (at[1], at[2]), ang, size)
            texts.append((tag.split("_")[0][:5], val, box, None, inner))
        elif tag == "text":
            val = str(it[1])
            size, just, _h = _effects_of(it)
            at = _find(it, "at")
            ang = int(float(at[3])) if len(at) > 3 else 0
            tb = text_box(val, (at[1], at[2]), ang, size, just)
            texts.append(("text", val, tb, None, tb))
        elif tag == "rectangle":
            a, b = _find(it, "start"), _find(it, "end")
            x0, x1 = sorted((float(a[1]), float(b[1])))
            y0, y1 = sorted((float(a[2]), float(b[2])))
            borders.append((x0, y0, x1, y1))
    return bodies, texts, borders


def on_border(box, rect, w=0.45):
    """Does `box` sit on one of the four edges of `rect`?  Names the edge."""
    x0, y0, x1, y1 = rect
    for name, edge in (("left", (x0 - w, y0 - w, x0 + w, y1 + w)),
                       ("right", (x1 - w, y0 - w, x1 + w, y1 + w)),
                       ("top", (x0 - w, y0 - w, x1 + w, y0 + w)),
                       ("bottom", (x0 - w, y1 - w, x1 + w, y1 + w))):
        o = overlap(box, edge)
        if o:
            return name, o
    return None


def check(sh):
    bodies, texts, borders = collect(sh)
    bad = []
    for kind, val, box, owner, inner in texts:
        for ref, bb, bkind in bodies:
            o = overlap(box, bb)
            # A label flag ends on the pin it names, so its tip grazing a
            # lead is normal; a lead crossing the lettering broadside is not.
            if o and bkind == "lead" and max(o) < 1.0:
                o = None
            if o:
                bad.append(("BODY", kind, val, box, "%s %.1fx%.1f"
                            % (ref, o[0], o[1])))
        for rect in borders:
            hit = on_border(inner, rect)
            if hit:
                side, o = hit
                bad.append(("BOX", kind, val, inner, "%s edge of (%.1f %.1f %.1f %.1f) by %.1fx%.1f"
                            % ((side,) + rect + o)))
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            if texts[i][3] and texts[i][3] == texts[j][3]:
                continue        # two fields of the same part
            o = overlap(texts[i][2], texts[j][2])
            # Two label flags in one 2.54 mm column share an edge; that is
            # what a dense bus stack looks like in KiCad and the lettering
            # itself stays clear.  Only a real crossing is worth reporting.
            if o and texts[i][0] == texts[j][0] == "globa" and min(o) < 0.5:
                o = None
            if o:
                bad.append(("TEXT", texts[i][0], texts[i][1], texts[i][2],
                            "%s %s %.1fx%.1f"
                            % (texts[j][0], str(texts[j][1])[:16], o[0], o[1])))
    graphic = [b for b in bodies if b[2] == "graphic"]
    for i in range(len(graphic)):
        for j in range(i + 1, len(graphic)):
            if graphic[i][0] == graphic[j][0]:
                continue
            o = overlap(graphic[i][1], graphic[j][1])
            if o:
                bad.append(("SYM", graphic[i][0], graphic[j][0], graphic[i][1],
                            "%.1fx%.1f" % o))
    return bad


def main():
    lib = ksch.Lib()
    total = 0
    for name, _fn, _title, _page in SHEETS:
        mod = __import__("sheet_" + name)
        sh = mod.build(lib)
        bad = check(sh)
        total += len(bad)
        for kind, a, b, box, how in bad:
            print("%-10s %-4s %-14s %-30s mm(%7.2f,%7.2f) %s"
                  % (name, kind, a, str(b).replace("\n", " / ")[:30],
                     box[0], box[1], how))
    print("--- collisions: %d" % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
