"""One-off: make the whole JLCPCB assembly order Economic-eligible, and put
J4/J7 on a connector JLCPCB will actually place.

Two things came back from the first Economic quote:

  * J4/J7 were dropped from the placement list as unavailable, first on the
    GCT USB4105-GF-A listing (C3020560, oversold: canPresaleNumber is
    negative) and again on the HCTL listing (C2894897).  XKB
    U262-161N-4BVC11 (C319148) is the same land pattern - KiCad's XKB and
    GCT footprints put all 16 pads within 0.01 mm of each other and the
    shell slots within 0.03 mm - with 30 k in stock, so the board does not
    change.
  * U22 (LSM6DSOTR) is a JLCPCB "Standard only" part, and so is every other
    LGA IMU in their catalogue (LSM6DSL/DSM/DSR/DSOX/DS3TR-C, ISM330DLC,
    BMI160/270, ICM-42670, ICM-20600, QMI8658, MPU-6500, LSM6DSV16X - all
    checked).  There is no Economic-eligible drop-in, so U22 loses its LCSC
    field: it drops out of the JLCPCB BOM and placement file and moves to
    the DigiKey hand-fit list.

J4/J7 also stop carrying the GCT part number as their schematic Value, so
the BOM line cannot be matched back to the out-of-stock listing by comment.

    python3 gen/econfix.py      # patches gen/common.py, two sheets and *.kicad_sch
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
    # J4, J7: the connector JLCPCB can place, same land pattern
    ('- LCSC fits HCTL HC-TYPE-C-16P-01A, same land pattern',
     '- LCSC fits XKB U262-161N-4BVC11, identical land pattern'),
    ('lcsc="C2894897")', 'lcsc="C319148")'),
    # U22: off the assembly BOM, on to the hand-fit list
    ('     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V'
     ' - JLCPCB Standard-only part (all LGA IMUs are); untick for Economic assembly",\n'
     '     "https://www.st.com/resource/en/datasheet/lsm6dso.pdf",\n'
     '     lcsc="C2655100")',
     '     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V'
     ' - hand-fit: every LGA IMU at JLCPCB is a Standard-only part, so it is left off'
     ' the Economic assembly (fit LCSC C2655100 if you order Standard)",\n'
     '     "https://www.st.com/resource/en/datasheet/lsm6dso.pdf")'),
]

SHEET_SUBS = {
    "sheet_power.py": [('P["USBC2"]["MPN"], at=(53.34, 106.68),',
                        '"USB-C 16P", at=(53.34, 106.68),')],
    "sheet_usbprog.py": [('P["USBC"]["MPN"], at=(287.02, 59.69),',
                          '"USB-C 16P", at=(287.02, 59.69),')],
}

VALUE_OVERRIDE = {"J4": "USB-C 16P", "J7": "USB-C 16P"}

FIELDS = ("MPN", "Manufacturer", "DigiKey", "PartDesc", "Datasheet", "Order", "LCSC")
PROP = re.compile(r'\(property\s+"([^"]+)"\s+"([^"]*)"')
SYMBOL = re.compile(r'(?ms)^\t\(symbol\n.*?^\t\)')


def load_common(tag):
    spec = importlib.util.spec_from_file_location("common_" + tag, COMMON)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, HERE)
    spec.loader.exec_module(mod)
    return mod


def apply_subs(path, subs):
    src = open(path).read()
    for old, new in subs:
        n = src.count(old)
        if not n:
            raise SystemExit("%s: missing %r" % (os.path.basename(path), old[:70]))
        src = src.replace(old, new)
    open(path, "w").write(src)


def set_prop(block, name, val):
    pat = re.compile(r'(\(property\s+"%s"\s+)"[^"]*"' % re.escape(name))
    return pat.subn(lambda m: m.group(1) + '"' + val + '"', block, count=1)


def main():
    old = load_common("old")
    apply_subs(COMMON, SUBS)
    for name, subs in SHEET_SUBS.items():
        apply_subs(os.path.join(HERE, name), subs)
    new = load_common("new")

    bykey = {}
    for key, p in old.P.items():
        bykey.setdefault((p["MPN"], p["PartDesc"]), []).append(key)
    stats = {"fields": 0, "refs": set(), "ambiguous": set()}

    def fix(block):
        props = dict(PROP.findall(block))
        mpn, ref = props.get("MPN"), props.get("Reference")
        if not mpn:
            return block
        keys = bykey.get((mpn, props.get("PartDesc", "")))
        if not keys:
            return block
        if len(keys) > 1:
            stats["ambiguous"].add((ref, mpn))
            return block
        want = dict(new.P[keys[0]])
        if ref in VALUE_OVERRIDE:
            block, _ = set_prop(block, "Value", VALUE_OVERRIDE[ref])
            stats["fields"] += 1
            stats["refs"].add(ref)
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
        if out != txt:
            open(path, "w").write(out)
            touched.append(os.path.basename(path))
    print("sheets changed:", ", ".join(touched))
    print("fields rewritten: %d on %d symbols (%s)"
          % (stats["fields"], len(stats["refs"]), ", ".join(sorted(stats["refs"]))))
    if stats["ambiguous"]:
        print("ambiguous (left alone):", sorted(stats["ambiguous"]))


if __name__ == "__main__":
    main()
