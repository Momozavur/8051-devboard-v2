"""One-off: move the JLCPCB-assembled lines onto Basic-library parts where
one exists, re-source the USB-C receptacle, and carry it into the sheets.

JLCPCB charges a loading fee per Extended-library line.  The first order
quote had 49 of the 54 assembled lines Extended, and the GCT USB-C
receptacle showed no stock.  Every assembled line was checked against
JLCPCB's parts search (gen/jlcquery.py): a Basic part replaces the Extended
one wherever the value, package and pinout are the same.  The DigiKey-side
MPN stays as it was; `PartDesc` says which part LCSC fits instead.

    python3 gen/jlcfix.py          # patches gen/common.py, gen/sheet_power.py and *.kicad_sch
"""
import glob
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
COMMON = os.path.join(HERE, "common.py")

RES_TABLE_OLD = '''_RES_LCSC = {
    "0R": "C100045", "100R": "C105577", "150R": "C114523",
    "330R": "C105878", "680R": "C114549",
    "1K": "C95781", "2K2": "C114561", "2K4": "C114521", "4K7": "C60816",
    "5K1": "C84375", "8K2": "C114545", "10K": "C84376", "49K9": "C114540",
    "52K3": "C273887", "57K6": "C163405", "100K": "C96346",
    "240K": "C137564", "294K": "C483087",
}
'''
RES_TABLE_NEW = '''# JLCPCB Basic-library resistors (UNI-ROYAL 0805W8F, 1 %, 125 mW): no
# per-line loading fee.  Values JLCPCB has no Basic 0805 for stay on the
# Yageo RC0805 code in _RES_LCSC and are fitted as Extended parts.
_RES_BASIC = {
    "0R": ("C17477", "0805W8F0000T5E"), "100R": ("C17408", "0805W8F1000T5E"),
    "150R": ("C17471", "0805W8F1500T5E"), "330R": ("C17630", "0805W8F3300T5E"),
    "680R": ("C17798", "0805W8F6800T5E"), "1K": ("C17513", "0805W8F1001T5E"),
    "2K2": ("C17520", "0805W8F2201T5E"), "2K4": ("C17526", "0805W8F2401T5E"),
    "4K7": ("C17673", "0805W8F4701T5E"), "5K1": ("C27834", "0805W8F5101T5E"),
    "8K2": ("C17828", "0805W8F8201T5E"), "10K": ("C17414", "0805W8F1002T5E"),
    "51K": ("C17737", "0805W8F5102T5E"), "100K": ("C149504", "0805W8F1003T5E"),
}
_RES_LCSC = {
    "49K9": "C114540", "52K3": "C273887", "57K6": "C163405",
    "240K": "C137564", "294K": "C483087",
}
'''
RES_FN_OLD = '''    lcsc = _RES_LCSC.get(code)
    if lcsc:
        f["LCSC"] = lcsc
    else:                                    # a value nobody has ordered yet
'''
RES_FN_NEW = '''    basic = _RES_BASIC.get(code)
    lcsc = basic[0] if basic else _RES_LCSC.get(code)
    if basic:
        f["LCSC"] = lcsc
        f["PartDesc"] += " - LCSC fits UNI-ROYAL %s (JLCPCB Basic)" % basic[1]
    elif lcsc:
        f["LCSC"] = lcsc
    else:                                    # a value nobody has ordered yet
'''

# (old, new) exact substitutions in gen/common.py
SUBS = [
    (RES_TABLE_OLD, RES_TABLE_NEW),
    (RES_FN_OLD, RES_FN_NEW),
    # ceramics with a Basic twin in the same 0805 land
    ('     "100nF 50V X7R 0805",\n'
     '     "https://product.samsungsem.com/mlcc/CL21B104KBCNNN.do",\n'
     '     lcsc="C1711")',
     '     "100nF 50V X7R 0805 - LCSC fits Yageo CC0805KRX7R9BB104 (JLCPCB Basic)",\n'
     '     "https://product.samsungsem.com/mlcc/CL21B104KBCNNN.do",\n'
     '     lcsc="C49678")'),
    ('     "2.2uF 25V X5R 0805 - DRV8833 VINT bypass, datasheet-specified",\n'
     '     "https://product.samsungsem.com/mlcc/CL21A225KAFNNN.do",\n'
     '     lcsc="C87994")',
     '     "2.2uF 25V X5R 0805 - DRV8833 VINT bypass, datasheet-specified'
     ' - LCSC fits Samsung CL21A225KBQNNNE 50V (JLCPCB Basic)",\n'
     '     "https://product.samsungsem.com/mlcc/CL21A225KAFNNN.do",\n'
     '     lcsc="C377773")'),
    ('     "10nF 50V X7R 0805 - DRV8833 charge-pump capacitor",\n'
     '     "https://product.samsungsem.com/mlcc/CL21B103KBCNNN.do",\n'
     '     lcsc="C84715")',
     '     "10nF 50V X7R 0805 - DRV8833 charge-pump capacitor'
     ' - LCSC fits Samsung CL21B103KBANNNC (JLCPCB Basic)",\n'
     '     "https://product.samsungsem.com/mlcc/CL21B103KBCNNN.do",\n'
     '     lcsc="C1710")'),
    # resistor array: same 1206-size 4x0603 convex body, 5 % instead of 1 %
    ('     "10k x4 ISOLATED resistor array, 1206 (3216) convex SMD - two per byte",\n'
     '     "https://bourns.com/docs/Product-Datasheets/catcay.pdf",\n'
     '     lcsc="C784821")',
     '     "10k x4 ISOLATED resistor array, 1206 (3216) convex SMD - two per byte'
     ' - LCSC fits UNI-ROYAL 4D03WGJ0103T5E 5% (JLCPCB Basic)",\n'
     '     "https://bourns.com/docs/Product-Datasheets/catcay.pdf",\n'
     '     lcsc="C29718")'),
    # SOT-23 transistors: same B-E-C / G-S-D pin order, checked on the
    # Changjiang datasheets
    ('     "PNP 45V 500mA, SOT-23 - digit driver / reset inverter",\n'
     '     "https://assets.nexperia.com/documents/data-sheet/BC807_BC807W_BC327.pdf",\n'
     '     lcsc="C57316")',
     '     "PNP 45V 500mA, SOT-23 - digit driver / reset inverter'
     ' - LCSC fits Changjiang SS8550 25V 1.5A (JLCPCB Basic)",\n'
     '     "https://assets.nexperia.com/documents/data-sheet/BC807_BC807W_BC327.pdf",\n'
     '     lcsc="C8542")'),
    ('     "NPN 45V 500mA, SOT-23 - buzzer driver",\n'
     '     "https://assets.nexperia.com/documents/data-sheet/BC817_BC817W_BC337.pdf",\n'
     '     lcsc="C52801")',
     '     "NPN 45V 500mA, SOT-23 - buzzer driver'
     ' - LCSC fits Changjiang SS8050 25V 1.5A (JLCPCB Basic)",\n'
     '     "https://assets.nexperia.com/documents/data-sheet/BC817_BC817W_BC337.pdf",\n'
     '     lcsc="C2150")'),
    ('     "N-MOSFET 50V 220mA logic-level, SOT-23 - I2C level shift / low-side switch",\n'
     '     "https://www.onsemi.com/pdf/datasheet/bss138-d.pdf",\n'
     '     lcsc="C78284")',
     '     "N-MOSFET 50V 220mA logic-level, SOT-23 - I2C level shift / low-side switch'
     ' - LCSC fits Changjiang 2N7002 (JLCPCB Basic)",\n'
     '     "https://www.onsemi.com/pdf/datasheet/bss138-d.pdf",\n'
     '     lcsc="C8545")'),
    # USB-C: GCT USB4105 is out of stock at JLCPCB; HCTL HC-TYPE-C-16P-01A
    # is the same 16-pin hybrid land pattern (KiCad carries both footprints,
    # pads within 0.07 mm, same shell slots)
    ('     "USB Type-C receptacle, USB2.0, SMT + THT shield legs",\n'
     '     "https://gct.co/files/specs/usb4105-spec.pdf",\n'
     '     lcsc="C3020560")',
     '     "USB Type-C receptacle, USB2.0, SMT + THT shield legs'
     ' - LCSC fits HCTL HC-TYPE-C-16P-01A, same land pattern",\n'
     '     "https://gct.co/files/specs/usb4105-spec.pdf",\n'
     '     lcsc="C2894897")'),
    ('     "USB Type-C receptacle, second position: PD power inlet",\n'
     '     "https://gct.co/files/specs/usb4105-spec.pdf",\n'
     '     lcsc="C3020560")',
     '     "USB Type-C receptacle, second position: PD power inlet'
     ' - LCSC fits HCTL HC-TYPE-C-16P-01A, same land pattern",\n'
     '     "https://gct.co/files/specs/usb4105-spec.pdf",\n'
     '     lcsc="C2894897")'),
    # IMU: every LGA IMU in JLCPCB's catalogue is a Standard-only part
    ('     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V",',
     '     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V'
     ' - JLCPCB Standard-only part (all LGA IMUs are); untick for Economic assembly",'),
]

# R110: the CYPD3177 FLIP pull-up only has to be about 50 k; 51 k is a
# Basic part, 49.9 k is not.
POWER_SUBS = [
    ('r110 = res_s(sh, "R110", "49.9k", (241.30, 101.60), rot=90)',
     'r110 = res_s(sh, "R110", "51k", (241.30, 101.60), rot=90)'),
    ('note(sh, "49.9k, not 4.7k:\\nthis port is not\\ndata capable.",',
     'note(sh, "51k, not 4.7k:\\nthis port is not\\ndata capable.",'),
]
SHEET_TEXT_SUBS = {
    "power.kicad_sch": [('"49.9k, not 4.7k:\\nthis port is not\\ndata capable."',
                         '"51k, not 4.7k:\\nthis port is not\\ndata capable."')],
}

FIELDS = ("MPN", "Manufacturer", "DigiKey", "PartDesc", "Datasheet", "Order", "LCSC")
PROP = re.compile(r'\(property\s+"([^"]+)"\s+"([^"]*)"')
SYMBOL = re.compile(r'(?ms)^\t\(symbol\n.*?^\t\)')
RES_PFX = "RC0805FR-07"


def load_common(tag):
    spec = importlib.util.spec_from_file_location("common_" + tag, COMMON)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, HERE)
    spec.loader.exec_module(mod)
    return mod


def apply_subs(path, subs):
    src = open(path).read()
    for old, new in subs:
        if src.count(old) != 1:
            raise SystemExit("%s: expected exactly one %r" % (os.path.basename(path), old[:70]))
        src = src.replace(old, new)
    open(path, "w").write(src)


def set_prop(block, name, val):
    pat = re.compile(r'(\(property\s+"%s"\s+)"[^"]*"' % re.escape(name))
    return pat.subn(lambda m: m.group(1) + '"' + val + '"', block, count=1)


def main():
    old = load_common("old")
    apply_subs(COMMON, SUBS)
    apply_subs(os.path.join(HERE, "sheet_power.py"), POWER_SUBS)
    new = load_common("new")

    # (MPN, PartDesc) of the old table -> key, so the two keys that share an
    # MPN (USBC/USBC2, SEGDRV/SEGDRV_SMD) land on the right one
    bykey = {}
    for key, p in old.P.items():
        bykey.setdefault((p["MPN"], p["PartDesc"]), []).append(key)
    stats = {"fields": 0, "refs": set(), "unknown": set(), "ambiguous": set()}

    def fix(block):
        props = dict(PROP.findall(block))
        mpn, ref = props.get("MPN"), props.get("Reference")
        if not mpn:
            return block
        if mpn.startswith(RES_PFX) and mpn.endswith("L"):
            value = props.get("Value", "")
            if ref == "R110":
                value = "51k"
                block, _ = set_prop(block, "Value", value)
            want = new.res_fields(value)
        else:
            keys = bykey.get((mpn, props.get("PartDesc", "")))
            if not keys:
                stats["unknown"].add((ref, mpn))
                return block
            if len(keys) > 1:
                stats["ambiguous"].add((ref, mpn))
                return block
            want = new.P[keys[0]]
        for f in FIELDS:
            if f not in props or props[f] == want.get(f, ""):
                continue
            block, k = set_prop(block, f, want.get(f, ""))
            if k:
                stats["fields"] += 1
                stats["refs"].add(ref)
        return block

    touched = []
    for path in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        txt = open(path).read()
        out = SYMBOL.sub(lambda m: fix(m.group(0)), txt)
        for o, n in SHEET_TEXT_SUBS.get(os.path.basename(path), []):
            if out.count(o) != 1:
                raise SystemExit("%s: expected one %r" % (path, o[:50]))
            out = out.replace(o, n)
        if out != txt:
            open(path, "w").write(out)
            touched.append(os.path.basename(path))
    print("sheets changed:", ", ".join(touched))
    print("fields rewritten: %d on %d symbols" % (stats["fields"], len(stats["refs"])))
    if stats["unknown"]:
        print("not in the part table (left alone):", sorted(stats["unknown"]))
    if stats["ambiguous"]:
        print("ambiguous (left alone):", sorted(stats["ambiguous"]))


if __name__ == "__main__":
    main()
