"""Validate ksch's pin-position math against schematics KiCad itself wrote."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, findall, Sym          # noqa: E402
import ksch                                          # noqa: E402


def check(path):
    forms = parse(open(path).read())
    root = forms[0]
    libsyms = find(root, "lib_symbols")
    bylib = {}
    for s in findall(libsyms, "symbol"):
        bylib[str(s[1])] = s

    anchors = set()
    for w in findall(root, "wire") + findall(root, "bus"):
        for xy in findall(find(w, "pts"), "xy"):
            anchors.add((round(float(xy[1]), 3), round(float(xy[2]), 3)))
    for j in findall(root, "junction"):
        a = find(j, "at")
        anchors.add((round(float(a[1]), 3), round(float(a[2]), 3)))
    for k in ("label", "global_label", "hierarchical_label", "no_connect"):
        for l in findall(root, k):
            a = find(l, "at")
            anchors.add((round(float(a[1]), 3), round(float(a[2]), 3)))

    hit = miss = 0
    bad = []
    for s in findall(root, "symbol"):
        lid = find(s, "lib_id")
        if lid is None:
            continue
        lib_id = str(lid[1])
        if lib_id.startswith("power:"):
            continue
        sym = bylib.get(lib_id)
        if sym is None:
            continue
        at = find(s, "at")
        x, y, rot = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        mir = find(s, "mirror")
        mirror = str(mir[1]) if mir else None
        unit = int(find(s, "unit")[1]) if find(s, "unit") else 1
        ref = "?"
        for p in findall(s, "property"):
            if str(p[1]) == "Reference":
                ref = str(p[2])
        for num, name, px, py, pang, et in ksch._pins_of(sym, unit):
            pos = ksch.pin_xy(sym, num, (x, y), rot, mirror, unit)
            key = (round(pos[0], 3), round(pos[1], 3))
            if key in anchors:
                hit += 1
            else:
                miss += 1
                bad.append((ref, lib_id, num, rot, mirror, pos))
    return hit, miss, bad


if __name__ == "__main__":
    total_h = total_m = 0
    for p in sys.argv[1:]:
        h, m, bad = check(p)
        total_h += h
        total_m += m
        print("%-28s hit=%3d miss=%3d" % (os.path.basename(p), h, m))
        for b in bad[:6]:
            print("     unattached:", b)
    print("TOTAL hit=%d miss=%d  (misses are usually genuinely unwired pins)"
          % (total_h, total_m))
