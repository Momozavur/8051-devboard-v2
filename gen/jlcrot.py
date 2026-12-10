#!/usr/bin/env python3
"""Work out the JLCPCB rotation offset for every assembled part.

    <kicad-python> -I gen/jlcrot.py            # download, compare, write gen/jlc_rotations.csv
    <kicad-python> -I gen/jlcrot.py check      # compare against the table already in gen/

JLCPCB's zero-degree reference is whatever their own library footprint looks
like, and it is set per part, not per package (their FAQ: "zero orientation
... should match the component orientation in the packaging").  Their library
is the EasyEDA library, so for each LCSC number this script downloads the
EasyEDA footprint drawing, matches its pads by number against the KiCad
footprint on the board, and finds which quarter-turn maps one onto the other.
The CPL rotation is then the KiCad rotation plus that offset.  The same
record gives the point JLCPCB calls the part's centre (the EasyEDA footprint
origin), which is not always where KiCad puts it - on the USB-C it sits
toward the pin row - so the table also carries that point in the KiCad
footprint's own frame.  gen/mfgpack.py applies both and refuses any LCSC
number that is not in the table.

Downloads land in build/easyeda/ and are read as JSON only.  The board is
the one source of KiCad pad positions, so a footprint swap is picked up
automatically; a part swap needs this script re-run.
"""
import csv
import json
import math
import os
import re
import subprocess
import sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
TABLE = os.path.join(PROJ, "gen", "jlc_rotations.csv")
CACHE = os.path.join(PROJ, "build", "easyeda")
UNIT = 0.254  # EasyEDA canvas unit (10 mil) in mm
PAD = re.compile(r'<g c_partid="part_pad"[^>]*>')
ATTR = re.compile(r'(\w+)\s*=\s*"([^"]*)"')


def board_parts():
    """{(lcsc, footprint id): [refs]} and {footprint id: [(number, x, y)]},
    pad positions relative to the footprint origin with its rotation undone."""
    import pcbnew
    b = pcbnew.LoadBoard(BOARD)
    groups, fps = {}, {}
    for fp in b.GetFootprints():
        try:
            lcsc = fp.GetFieldText("LCSC").strip()
        except KeyError:
            lcsc = ""
        if not lcsc:
            # A socketed part is fitted as its socket, and the socket's code
            # rides on the Socket field because it has no symbol of its own.
            try:
                m = re.search(r"\(LCSC\s+(\S+?)\)", fp.GetFieldText("Socket"))
            except KeyError:
                m = None
            lcsc = m.group(1) if m else ""
        if not lcsc:
            continue
        fid = str(fp.GetFPID().GetLibItemName())
        groups.setdefault((lcsc, fid), []).append(fp.GetReference())
        if fid in fps:
            continue
        c = fp.GetPosition()
        a = math.radians(fp.GetOrientationDegrees())
        pads = []
        for p in fp.Pads():
            if not p.GetNumber():
                continue
            dx, dy = (p.GetPosition().x - c.x) / 1e6, (p.GetPosition().y - c.y) / 1e6
            pads.append((p.GetNumber(), dx * math.cos(a) - dy * math.sin(a),
                         dx * math.sin(a) + dy * math.cos(a)))
        fps[fid] = pads
    return groups, fps


def fetch(name, url):
    """Download once into the cache (curl: KiCad's python has no CA bundle)."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        subprocess.run(["curl", "-sL", "-m", "30", "-A", "Mozilla/5.0 (Macintosh)", "-o", path, url], check=True)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        os.remove(path)   # an error page; do not keep it as a cache entry
        raise SystemExit("!! %s did not return JSON (%s)" % (url, name))


def easyeda_pads(lcsc):
    """([(number, x mm, y mm)], (origin x mm, origin y mm)) of the EasyEDA
    footprint for an LCSC number."""
    d = fetch("svg_%s.json" % lcsc, "https://easyeda.com/api/products/%s/svgs" % lcsc)
    fps = [r for r in d.get("result", []) if r.get("docType") == 4 and isinstance(r.get("svg"), str)]
    if not fps:
        return [], None
    pads = []
    for m in PAD.finditer(fps[0]["svg"]):
        a = dict(ATTR.findall(m.group(0)))
        x, y = (float(v) for v in a["c_origin"].split(","))
        pads.append((a.get("number", ""), x * UNIT, y * UNIT))
    c = fetch("comp_%s.json" % lcsc, "https://easyeda.com/api/components/%s" % fps[0]["component_uuid"])
    head = c["result"]["dataStr"]["head"]
    return pads, (float(head["x"]) * UNIT, float(head["y"]) * UNIT)


def expand(number):
    """EasyEDA names a shared USB-C pad A1B12; KiCad has A1 and B12."""
    t = re.findall(r"[AB]\d+", number)
    return t or [number]


def turn(x, y, th):
    """Rotate a point counter-clockwise by th degrees (y-down coordinates)."""
    a = math.radians(th)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def best_turn(kpads, epads, origin):
    """(offset to add to the KiCad rotation, JLCPCB's centre point in the KiCad
    footprint frame (dx, dy), rms of the fit, runner-up rms, pads matched)."""
    emap = {}
    for n, x, y in epads:
        for k in expand(n):
            emap.setdefault(k, (x, y))
    pairs = [((x, y), emap[n]) for n, x, y in kpads if n in emap]
    if len(pairs) < 2:
        return None, (0, 0), 0, 0, len(pairs)
    fits = []
    for th in (0, 90, 180, 270):
        rk = [turn(x, y, th) for (x, y), _ in pairs]
        ox = sum(e[0] - r[0] for r, (_, e) in zip(rk, pairs)) / len(pairs)
        oy = sum(e[1] - r[1] for r, (_, e) in zip(rk, pairs)) / len(pairs)
        rms = math.sqrt(sum((r[0] + ox - e[0]) ** 2 + (r[1] + oy - e[1]) ** 2
                            for r, (_, e) in zip(rk, pairs)) / len(pairs))
        fits.append((rms, th, ox, oy))
    fits.sort()
    rms, th, ox, oy = fits[0]
    # EasyEDA = turn(KiCad, th) + (ox, oy); bring their origin back into the
    # KiCad footprint frame.
    dx, dy = turn(origin[0] - ox, origin[1] - oy, -th)
    # JLCPCB's part at 0 degrees looks like KiCad's turned th counter-clockwise,
    # so a KiCad part at rotation r is their part at r - th.
    return (-th) % 360, (dx, dy), rms, fits[1][0], len(pairs)


def read_table():
    if not os.path.exists(TABLE):
        return {}
    with open(TABLE, newline="", encoding="utf-8") as f:
        return {r["LCSC"]: r for r in csv.DictReader(f)}


def main(argv):
    check = "check" in argv
    groups, fps = board_parts()
    old = read_table()
    rows, bad = [], 0
    print("%-10s %-44s %4s %6s %6s %6s %5s  %s" % ("LCSC", "KiCad footprint", "pads", "offset", "dx", "dy", "rms", "refs"))
    for (lcsc, fid), refs in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        epads, origin = easyeda_pads(lcsc)
        off, (dx, dy), rms, rms2, n = best_turn(fps[fid], epads, origin or (0, 0))
        flag = ""
        if off is None or origin is None:
            flag = "!! no footprint / pad match"
            bad += 1
        elif rms2 - rms < 0.2:
            flag = "!! ambiguous (runner-up rms %.2f)" % rms2
            bad += 1
        dx, dy = round(dx, 2) + 0.0, round(dy, 2) + 0.0
        row = [lcsc, fid, off, "%.2f" % dx, "%.2f" % dy, "%.2f" % rms, ",".join(refs)]
        was = old.get(lcsc)
        if check and (not was or [was["Offset"], was["DX"], was["DY"]] != [str(off), row[3], row[4]]):
            flag = "!! table says %s" % ((was["Offset"], was["DX"], was["DY"]) if was else "nothing")
            bad += 1
        print("%-10s %-44s %4d %6s %6s %6s %5.2f  %s %s" % (lcsc, fid[:44], n, off, row[3], row[4], rms, ",".join(refs[:5]), flag))
        rows.append(row)
    if not check:
        with open(TABLE, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["LCSC", "Footprint", "Offset", "DX", "DY", "FitRMS", "Refs"])
            w.writerows(rows)
        print("wrote %s (%d parts)" % (os.path.relpath(TABLE, PROJ), len(rows)))
    print("--- rotation problems: %d" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
