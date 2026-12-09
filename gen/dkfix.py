"""One-off: correct the DigiKey part numbers in the part table and carry the
corrections into every schematic sheet.

The first DigiKey upload showed that a number of the "DigiKey" fields were
not real DigiKey numbers (resistors used a made-up 311-10KCRCT-ND form,
several cut-tape numbers belonged to other parts, one 100 uF 50 V can and
one 470 uF can are not stocked at all).  Every number was re-checked against
DigiKey's own product pages; the corrections live in gen/common.py as the
source of truth, and this script rewrites the same field strings inside the
*.kicad_sch files so the schematics are not regenerated (a rebuild would
churn UUIDs and board parity).

    python3 gen/dkfix.py          # patches gen/common.py and *.kicad_sch
"""
import glob
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
COMMON = os.path.join(HERE, "common.py")

# (old, new, min_count) exact substitutions in gen/common.py.
SUBS = [
    # wrong DigiKey numbers -> the number on the part's own DigiKey page
    ('"1080-1381-ND"', '"1080-1159-ND"', 1),               # PT334-6C
    ('"3296W-103LFCT-ND"', '"3296W-103LF-ND"', 1),         # 3296W-1-103LF
    ('35-PRPC003DAAN-RC-ND', 'S2011EC-03-ND', 2),          # PRPC003DAAN-RC
    ('"751-1795-5-ND"', '"751-1227-ND"', 1),               # TSOP38238
    ('"311-1860-1-ND"', '"311-4284-1-ND"', 1),             # CC0805JRX7R9BB822
    ('"F4916CT-ND"', '"F3486CT-ND"', 1),                   # 1812L110/33MR
    ('"1276-6471-1-ND"', '"1276-3387-1-ND"', 1),           # CL32B106KBJNNNE
    ('"1727-3022-1-ND"', '"1727-2917-1-ND"', 1),           # BC807-40,215
    ('"1727-2965-1-ND"', '"1727-2919-1-ND"', 1),           # BC817-40,215
    ('"568-4195-1-ND"', '"568-4688-1-ND"', 1),             # LM75BD,118
    ('"994-XAL6060-103MECCT-ND"', '"2457-XAL6060-103MEC-ND"', 1),
    ('"1276-1066-1-ND"', '"1276-1029-1-ND"', 1),           # CL21B105KBFNNNE
    ('"1276-1006-1-ND"', '"1276-1003-1-ND"', 1),           # CL21B104KBCNNNC
    ('"1276-2888-1-ND"', '"1276-3047-1-ND"', 1),           # CL31A226KAHNNNE
    ('"1276-1004-1-ND"', '"1276-1078-1-ND"', 1),           # CL21B103KBCNNNC
    ('"1276-2872-1-ND"', '"1276-2891-1-ND"', 1),           # CL21A106KAYNNNE
    ('"1276-1101-1-ND"', '"1276-1763-1-ND"', 1),           # CL21A225KAFNNNE
    ('"1276-1140-1-ND"', '"1276-1047-1-ND"', 1),           # CL21C220JBANNNC
    ('"BC2669CT-ND"', '"BC3395CT-ND"', 1),                 # NTCS0805E3103FHT
    ('"296-38623-1-ND"', '"296-35072-1-ND"', 1),           # TPS54340DDAR
    ('"296-35890-1-ND"', '"296-29434-1-ND"', 1),           # DRV8833PWPR
    ('"2156-CYPD3177-24LQXQ-ND"', '"448-CYPD3177-24LQXQ-ND"', 1),
    ('"497-LSM6DSOTRCT-ND"', '"497-18181-1-ND"', 1),       # LSM6DSOTR
    ('"DS3231MZ+TRLCT-ND"', '"175-DS3231MZ+TRLCT-ND"', 1),
    # 2x20 breakaway: DigiKey lists the PRPC (gold flash) strip, not PREC
    ('35-PREC020DAAN-RC-ND', 'S2011EC-20-ND', 2),
    ('"PREC020DAAN-RC"', '"PRPC020DAAN-RC"', 1),
    # 470 uF 25 V 8x11.5: YXJ not stocked, PX is (same can, same pitch)
    ('part("C470U", "25YXJ470M8X11.5", "Rubycon", "1189-3637-ND",',
     'part("C470U", "25PX470MEFC8X11.5", "Rubycon", "1189-25PX470MEFC8X11.5-ND",', 1),
    ('"470uF 25V radial electrolytic, 8x11.5mm - servo/motor rail bulk",\n'
     '     "https://www.rubycon.co.jp/en/catalog/e_pdfs/aluminum/e_yxj.pdf")',
     '"470uF 25V radial electrolytic, 8x11.5mm - servo/motor rail bulk",\n'
     '     "https://www.rubycon.co.jp/en/catalog/e_pdfs/aluminum/e_px.pdf")', 1),
    # 100 uF 50 V 10x12.5 P5: Rubycon's 10 mm YXJ is not on DigiKey; Vishay
    # 146 RTI is the stocked 10 mm / 5 mm-pitch can
    ('part("C100U50", "50YXJ100M10X12.5", "Rubycon", "1189-2249-ND",\n'
     '     "100uF 50V radial electrolytic - buck input bulk",\n'
     '     "https://www.rubycon.co.jp/en/catalog/e_pdfs/aluminum/e_yxj.pdf")',
     'part("C100U50", "MAL214651101E3", "Vishay", "4498PHBK-ND",\n'
     '     "100uF 50V radial electrolytic, 10x12.5mm 5mm pitch, 125C - buck input bulk",\n'
     '     "https://www.vishay.com/en/search/?q=MAL214651101E3")', 1),
    # LCSC-only ceramics: DigiKey does not list the J-tolerance Yageo or the
    # B-voltage Samsung code; name the stocked equivalent in the description
    ('part("C33P", "CC0805JRNPO9BN330", "Yageo", "311-1158-1-ND",\n'
     '     "33pF 50V C0G 0805 - crystal load, matched to a CL=20pF crystal",',
     'part("C33P", "CC0805JRNPO9BN330", "Yageo", "",\n'
     '     "33pF 50V C0G 0805 - crystal load, matched to a CL=20pF crystal'
     ' - DigiKey alt CC0805FRNPO9BN330 311-4175-1-ND",', 1),
    ('lcsc="C107115")', 'order="311-4175-1-ND", lcsc="C107115")', 1),
    ('part("C100P", "CL21C101JBANNNC", "Samsung", "1276-1143-1-ND",\n'
     '     "100pF 50V C0G 0805 - buck compensation pole",',
     'part("C100P", "CL21C101JBANNNC", "Samsung", "",\n'
     '     "100pF 50V C0G 0805 - buck compensation pole'
     ' - DigiKey alt CL21C101JCANNNC 1276-1261-1-ND",', 1),
    ('lcsc="C1790")', 'order="1276-1261-1-ND", lcsc="C1790")', 1),
    # crystals: carry the DigiKey number of the ECS equivalent
    ('DigiKey alt ECS-110.5-20-5PX-TR"', 'DigiKey alt ECS-110.5-20-5PX-TR XC1248CT-ND"', 1),
    ('order="ECS-110.5-20-5PX-TR"', 'order="XC1248CT-ND"', 1),
    ('DigiKey alt ECS-160-20-5PX-TR"', 'DigiKey alt ECS-160-20-5PX-TR XC1282CT-ND"', 1),
    ('order="ECS-160-20-5PX-TR"', 'order="XC1282CT-ND"', 1),
    # 2 A 33 V 1812 PPTC: Littelfuse 1812L200 is obsolete and nobody stocks
    # a 2 A 33 V 1812 at DigiKey; the 1.1 A sibling is the nearest fit
    ('DigiKey alt 1812L200/33MR"',
     'DigiKey alt 1812L110/33MR F3486CT-ND (1.1A hold; no 2A 33V 1812 PPTC is stocked at DigiKey)"', 1),
    ('order="1812L200/33MR"', 'order="F3486CT-ND"', 1),
    ('# 1812L200/33MR is the DigiKey-side equivalent.',
     '# 1812L200 is obsolete at Littelfuse; the 1.1 A 1812L110/33MR is the\n'
     '# nearest DigiKey-stocked part (JLC fits the LUTE 2 A part).', 1),
    # unused table entries, corrected so nobody orders them wrong later
    ('"B5819WS-7-F", "Diodes Inc", "B5819WS-FDICT-ND"',
     '"B5819WS", "SMC Diode Solutions", "1655-B5819WSTR-ND"', 1),
    ('part("C100N", "C315C104K5R5TA", "KEMET",  "399-4264-ND",\n'
     '     "100nF 50V X7R radial, 5.08mm lead spacing",',
     'part("C100N", "C320C104K5R5TA", "KEMET", "399-4264-ND",\n'
     '     "100nF 50V X7R radial, 2.54mm lead spacing",', 1),
]

RES_OLD = '''    f["DigiKey"] = "311-%sCRCT-ND" % code
'''
RES_NEW = '''    f["DigiKey"] = "311-%sCRCT-ND" % _dk_rcode(code)
'''
RCODE_ANCHOR = '''def res_fields(value):'''
DK_RCODE = '''def _dk_rcode(code):
    """The value as DigiKey writes it inside a Yageo RC number: three
    significant digits, so 10K -> 10.0K, 2K2 -> 2.20K, 150R -> 150,
    0R -> 0.0 (311-10.0KCRCT-ND, 311-0.0CRCT-ND)."""
    i = 0
    while i < len(code) and code[i].isdigit():
        i += 1
    whole, suf, frac = code[:i], code[i:i + 1], code[i + 1:]
    if suf == "R" and whole == "0":
        return "0.0"
    v = float(whole + "." + frac) if frac else float(whole)
    s = "%d" % v if v >= 100 else ("%.1f" % v if v >= 10 else "%.2f" % v)
    return s + ("" if suf == "R" else suf)


'''

# Fields a symbol carries from the part table, in the order they appear.
FIELDS = ("MPN", "Manufacturer", "DigiKey", "PartDesc", "Datasheet", "Order", "LCSC")
PROP = re.compile(r'\(property\s+"([^"]+)"\s+"([^"]*)"')
SYMBOL = re.compile(r'(?ms)^\t\(symbol\n.*?^\t\)')


def load_common(tag):
    spec = importlib.util.spec_from_file_location("common_" + tag, COMMON)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, HERE)
    spec.loader.exec_module(mod)
    return mod


def patch_common():
    src = open(COMMON).read()
    for old, new, n in SUBS:
        c = src.count(old)
        if c < n:
            raise SystemExit("common.py: expected %d of %r, found %d" % (n, old[:60], c))
        src = src.replace(old, new)
    if RES_OLD not in src or DK_RCODE in src:
        raise SystemExit("common.py: resistor DigiKey line not as expected")
    src = src.replace(RES_OLD, RES_NEW)
    src = src.replace(RCODE_ANCHOR, DK_RCODE + RCODE_ANCHOR, 1)
    open(COMMON, "w").write(src)


def by_mpn(mod):
    out = {}
    for key, p in mod.P.items():
        out.setdefault(p["MPN"], []).append(key)
    return out


def patch_sheet(path, old, new, old_by, new_by, changed_mpn, stats):
    txt = open(path).read()
    res_pfx = "RC0805FR-07"

    def fix(block):
        props = dict(PROP.findall(block))
        mpn = props.get("MPN")
        if not mpn:
            return block
        if mpn.startswith(res_pfx) and mpn.endswith("L"):
            code = mpn[len(res_pfx):-1]
            want = {"DigiKey": "311-%sCRCT-ND" % new._dk_rcode(code)}
        else:
            key = changed_mpn.get(mpn) or (old_by.get(mpn) or [None])[0]
            if key is None:
                stats["unknown"].add(mpn)
                return block
            o, n = old.P[key], new.P[key]
            want = {}
            for f in FIELDS:
                if f not in props:
                    continue
                if props[f] == n.get(f, ""):
                    continue
                if props[f] != o.get(f, ""):
                    stats["custom"].add((props.get("Reference"), f))
                    continue
                want[f] = n.get(f, "")
        for f, val in want.items():
            if props.get(f) == val:
                continue
            pat = re.compile(r'(\(property\s+"%s"\s+)"[^"]*"' % re.escape(f))
            block, k = pat.subn(lambda m: m.group(1) + '"' + val + '"', block, count=1)
            if k:
                stats["fields"] += 1
                stats["refs"].add(props.get("Reference"))
        return block

    out = SYMBOL.sub(lambda m: fix(m.group(0)), txt)
    if out != txt:
        open(path, "w").write(out)
        return True
    return False


def main():
    old = load_common("old")
    patch_common()
    new = load_common("new")
    old_by = by_mpn(old)
    changed_mpn = {"PREC020DAAN-RC": "HDR2X20", "25YXJ470M8X11.5": "C470U",
                   "50YXJ100M10X12.5": "C100U50"}
    for mpn, keys in old_by.items():
        if len(keys) > 1:
            same = all(old.P[k] == old.P[keys[0]] for k in keys)
            if not same:
                print("note: MPN %s shared by %s with differing fields" % (mpn, keys))
    stats = {"fields": 0, "refs": set(), "unknown": set(), "custom": set()}
    touched = []
    for path in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        if patch_sheet(path, old, new, old_by, new_by=None, changed_mpn=changed_mpn, stats=stats):
            touched.append(os.path.basename(path))
    print("sheets changed:", ", ".join(touched))
    print("fields rewritten: %d on %d symbols" % (stats["fields"], len(stats["refs"])))
    if stats["unknown"]:
        print("MPNs not in the part table (left alone):", sorted(stats["unknown"]))
    if stats["custom"]:
        print("per-symbol custom values left alone:", sorted(stats["custom"]))


if __name__ == "__main__":
    main()
