#!/usr/bin/env python3
"""Geometry checks on the generated sheets, run before KiCad ever sees them.

Catches the three mistakes a coordinate-driven schematic generator actually
makes: a wire that is neither horizontal nor vertical, an endpoint off the
1.27 mm connection grid, and an endpoint that lands on nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ksch                                                  # noqa: E402
from build import SHEETS                                     # noqa: E402

GRID = 1.27
EPS = 1e-6


def _xy(form):
    return (round(float(form[1]), 4), round(float(form[2]), 4))


def collect_j(sh):
    """Junction positions only."""
    out = set()
    for it in sh.items:
        if isinstance(it, list) and str(it[0]) == "junction":
            at = next(x for x in it if isinstance(x, list) and str(x[0]) == "at")
            out.add((round(float(at[1]), 4), round(float(at[2]), 4)))
    return out


def collect(sh):
    wires, nodes = [], set()
    for it in sh.items:
        if not isinstance(it, list):
            continue
        tag = str(it[0])
        if tag in ("wire", "bus"):
            pts = [p for p in it[1][1:]]
            a, b = _xy(pts[0]), _xy(pts[1])
            wires.append((a, b))
        elif tag in ("label", "global_label", "hierarchical_label",
                     "junction", "no_connect"):
            at = next(x for x in it if isinstance(x, list) and str(x[0]) == "at")
            nodes.add((round(float(at[1]), 4), round(float(at[2]), 4)))
    for inst in sh.symbols:
        for num in inst.pins():
            nodes.add(tuple(round(v, 4) for v in inst.pin(num)))
    return wires, nodes


def on_segment(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    if abs(ax - bx) < EPS:
        return abs(px - ax) < 0.01 and min(ay, by) - 0.01 <= py <= max(ay, by) + 0.01
    if abs(ay - by) < EPS:
        return abs(py - ay) < 0.01 and min(ax, bx) - 0.01 <= px <= max(ax, bx) + 0.01
    return False


def check(sh):
    wires, nodes = collect(sh)
    out = []
    ends = {}
    for a, b in wires:
        if abs(a[0] - b[0]) > EPS and abs(a[1] - b[1]) > EPS:
            out.append(("DIAGONAL", a, "to %s" % (b,)))
        for p in (a, b):
            ends[p] = ends.get(p, 0) + 1
    for p in sorted(set(list(ends) + list(nodes))):
        for v in p:
            if abs(round(v / GRID) * GRID - v) > 0.005:
                out.append(("OFFGRID", p, ""))
                break
    juncs = collect_j(sh)
    for p, n in sorted(ends.items()):
        if p in nodes or n > 1:
            continue
        if any(on_segment(p, a, b) and p not in (a, b) for a, b in wires):
            continue
        out.append(("DANGLING", p, ""))
    # KiCad only joins a wire end that lands mid-span of another wire when an
    # explicit junction sits there.  Without one the two nets stay apart -
    # sometimes luck, never intent.
    for p in sorted(ends):
        if p in juncs:
            continue
        hit = [w for w in wires if on_segment(p, w[0], w[1]) and p not in w]
        if hit:
            out.append(("TAP", p, "wire end on a wire span, no junction"))
    pins = set()
    for inst in sh.symbols:
        for num in inst.pins():
            pins.add(tuple(round(v, 4) for v in inst.pin(num)))
    for p in sorted(pins):
        if p in juncs or p in ends:
            continue
        if any(on_segment(p, a, b) and p not in (a, b) for a, b in wires):
            out.append(("PINTAP", p, "pin mid-span of a wire, no junction"))
    return out


def main(only=None):
    lib = ksch.Lib()
    total = 0
    import importlib
    for mod, _, _, _ in SHEETS:
        if only and mod != only:
            continue
        sh = importlib.import_module("sheet_" + mod).build(lib)
        rows = check(sh)
        total += len(rows)
        if rows:
            print("== %s  (%d)" % (mod, len(rows)))
            for kind, p, extra in rows:
                print("   %-9s (%7.2f,%7.2f) %s" % (kind, p[0], p[1], extra))
    print("--- total", total)
    return total


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1] if len(sys.argv) > 1 else None) else 0)
