"""One-off: put J4/J7 on the Type-C listing JLCPCB is deepest in.

JLCPCB has now rejected three listings for these two connectors as
unavailable for assembly - C3020560 (GCT USB4105-GF-A, oversold: its
pre-sale count is negative), C2894897 (HCTL) and C319148 (XKB) - and none of
the fields their parts API exposes (library type, stock, pre-sale count,
minimum patch, preferred flag) separates a listing they will place from one
they will not.  Extended parts with 2 689 in stock were placed in the same
upload that rejected a connector showing 30 616, so their search stock is
not assembly stock and cannot be used to predict this.

So pick on the two things that can be checked from here: the recommended
land pattern, and the depth of the listing.  SHOU HAN TYPE-C 16PIN 2MD(073)
(C2765186, ~1 090 000 in stock) and SHOU HAN TYPE-C16PIN (C393939, ~411 000)
both publish the same recommended PCB layout, and it is pad-for-pad the
footprint already on the board: 12 pads spanning 4.17 to 5.32 mm from the
rear shell slot, eight 0.30 mm wide and four 0.60 mm, 2.10 x 1.70 mm front
shell slots, 1.80 x 1.40 mm rear slots and 0.65 mm locating posts at 3.68 mm.

    python3 gen/usbfix.py        # patches gen/common.py and *.kicad_sch
"""
import glob
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
COMMON = os.path.join(HERE, "common.py")

SUBS = [
    ('- LCSC fits XKB U262-161N-4BVC11, identical land pattern',
     '- LCSC fits SHOU HAN TYPE-C 16PIN 2MD(073), same recommended land'),
    ('lcsc="C319148")', 'lcsc="C2765186")'),
]

FIELDS = ("MPN", "Manufacturer", "DigiKey", "PartDesc", "Datasheet", "Order", "LCSC")
PROP = re.compile(r'\(property\s+"([^"]+)"\s+"([^"]*)"')
SYMBOL = re.compile(r'(?ms)^\t\(symbol\n.*?^\t\)')


def load_common(tag):
    spec = importlib.util.spec_from_file_location("common_" + tag, COMMON)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, HERE)
    spec.loader.exec_module(mod)
    return mod


def set_prop(block, name, val):
    pat = re.compile(r'(\(property\s+"%s"\s+)"[^"]*"' % re.escape(name))
    return pat.subn(lambda m: m.group(1) + '"' + val + '"', block, count=1)


def main():
    old = load_common("old")
    src = open(COMMON).read()
    for o, n in SUBS:
        if not src.count(o):
            raise SystemExit("common.py: missing %r" % o[:60])
        src = src.replace(o, n)
    open(COMMON, "w").write(src)
    new = load_common("new")

    bykey = {}
    for key, p in old.P.items():
        bykey.setdefault((p["MPN"], p["PartDesc"]), []).append(key)
    stats = {"fields": 0, "refs": set()}

    def fix(block):
        props = dict(PROP.findall(block))
        keys = bykey.get((props.get("MPN"), props.get("PartDesc", "")))
        if not keys or len(keys) > 1:
            return block
        want = new.P[keys[0]]
        for f in FIELDS:
            if f not in props or props[f] == want.get(f, ""):
                continue
            block, k = set_prop(block, f, want.get(f, ""))
            if k:
                stats["fields"] += 1
                stats["refs"].add(props.get("Reference"))
        return block

    touched = []
    for path in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        txt = open(path).read()
        out = SYMBOL.sub(lambda m: fix(m.group(0)), txt)
        if out != txt:
            open(path, "w").write(out)
            touched.append(os.path.basename(path))
    print("sheets changed:", ", ".join(touched))
    print("fields rewritten: %d on %s" % (stats["fields"], ", ".join(sorted(stats["refs"]))))


if __name__ == "__main__":
    main()
