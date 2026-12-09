"""Nothing may be drawn in the A3 title-block corner.

KiCad plots the worksheet under the schematic, so a filled box or a note
placed there simply hides the title block - silently, and only in the PDF.
The block measures x >= 300 mm, y >= 252.4 mm on A3.
"""
import glob
import os
import re
import sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X0, Y0 = 299.5, 252.0

num = r"(-?\d+(?:\.\d+)?)"
AT = re.compile(r"\(at %s %s" % (num, num))
XY = re.compile(r"\(xy %s %s\)" % (num, num))
END = re.compile(r"\((?:start|end|mid) %s %s\)" % (num, num))


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    bad = 0
    for path in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        name = os.path.basename(path)[:-10]
        if only and name != only:
            continue
        src = open(path, encoding="utf-8").read()
        # the lib_symbols block holds library-relative coordinates: skip it
        i = src.find("(lib_symbols")
        if i < 0:
            body = src
        else:
            depth, j = 0, i
            while j < len(src):
                if src[j] == "(":
                    depth += 1
                elif src[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            body = src[:i] + src[j:]
        for rx in (AT, XY, END):
            for m in rx.finditer(body):
                x, y = float(m.group(1)), float(m.group(2))
                if x >= X0 and y >= Y0:
                    line = body.count("\n", 0, m.start()) + 1
                    ctx = body[max(0, m.start() - 160):m.start()]
                    ctx = ctx.rsplit("(", 2)[-1][:40].strip()
                    print("%-10s %7.2f %7.2f  %s" % (name, x, y, ctx))
                    bad += 1
    print("--- title-block intrusions:", bad)


main()
