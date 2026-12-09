"""runcheck, minus the hits that are a net label sitting on its own wire."""
import os, re, subprocess, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)

labels = set()
for f in glob.glob(os.path.join(PROJ, "*.kicad_sch")):
    s = open(f, encoding="utf-8").read()
    for m in re.finditer(r'\((?:global_)?label\n\t+"([^"]+)"', s):
        labels.add(m.group(1))

out = subprocess.run([sys.argv[1], os.path.join(HERE, "runcheck.py"),
                      os.path.join(PROJ, "build/sch.pdf")] + sys.argv[2:],
                     capture_output=True, text=True).stdout
rows = []
for line in out.split("\n"):
    m = re.match(r"(\S+)\s+(WIRE|TEXT|TITLE)\s+'(.*?)'\s+mm\(\s*([-\d.]+),\s*([-\d.]+)\)\s*(.*)", line)
    if not m:
        continue
    sheet, kind, txt, x, y, rest = m.groups()
    if kind == "WIRE" and txt in labels:
        continue          # a label flag drawn over the wire it labels
    rows.append((sheet, kind, txt, x, y, rest))
for r in rows:
    print("%-9s %-5s %-22s mm(%7s,%7s) %s" % r)
print("--- %d" % len(rows))
