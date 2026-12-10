"""One-off: move U22 from the LSM6DSO to the LSM6DSL.

DigiKey put 497-18181-1-ND (LSM6DSOTR) on backorder with one piece due
2027-02-05, and U22 is hand-fitted, so a backordered part blocks the build.
Every LSM6D* variant shares the LGA-14 2.5x3 land, the pinout and the I2C
address strap, so this is a part-number change only - the board, the symbol
(it is already the stock LSM6DSL symbol) and the wiring are untouched.
Stock when this was chosen: DigiKey ~6.5 k, LCSC 20 k.

    python3 gen/imufix.py        # patches gen/common.py and *.kicad_sch
"""
import glob
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
COMMON = os.path.join(HERE, "common.py")

OLD_ENTRY = '''# LSM6DSO is pin-for-pin compatible with the LSM6DSL/LSM6DSM it replaces
# (ST AN5192), so the stock LSM6DSL symbol is the right one to draw it with.
part("IMU", "LSM6DSOTR", "STMicroelectronics", "497-18181-1-ND",
     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V - hand-fit: every LGA IMU at JLCPCB is a Standard-only part, so it is left off the Economic assembly (fit LCSC C2655100 if you order Standard)",
     "https://www.st.com/resource/en/datasheet/lsm6dso.pdf")'''

NEW_ENTRY = '''# The whole LSM6D* family shares this land, this pinout and this symbol
# (ST AN5192), so U22 takes whichever one is in stock.  The LSM6DSO was
# backordered at DigiKey into 2027, hence the LSM6DSL.
part("IMU", "LSM6DSLTR", "STMicroelectronics", "497-16705-1-ND",
     "6-axis IMU, 3-axis accel + 3-axis gyro, I2C/SPI, LGA-14 2.5x3mm, 1.71-3.6V - hand-fit: every LGA IMU at JLCPCB is a Standard-only part, so it is left off the Economic assembly (fit LCSC C126672 if you order Standard). Same land and pinout, swap for whichever is stocked: LSM6DSM 497-16696-1-ND, LSM6DSOTR 497-18181-1-ND, LSM6DS3TR-C - only WHO_AM_I changes",
     "https://www.st.com/resource/en/datasheet/lsm6dsl.pdf")'''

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
    if src.count(OLD_ENTRY) != 1:
        raise SystemExit("common.py: IMU entry not as expected")
    open(COMMON, "w").write(src.replace(OLD_ENTRY, NEW_ENTRY))
    new = load_common("new")
    o, n = old.P["IMU"], new.P["IMU"]
    stats = {"fields": 0, "refs": set()}

    def fix(block):
        props = dict(PROP.findall(block))
        if props.get("MPN") != o["MPN"] or props.get("PartDesc") != o["PartDesc"]:
            return block
        ref = props.get("Reference")
        block, _ = set_prop(block, "Value", n["MPN"])
        stats["fields"] += 1
        for f in FIELDS:
            if f not in props or props[f] == n.get(f, ""):
                continue
            block, k = set_prop(block, f, n.get(f, ""))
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
    print("fields rewritten: %d on %s" % (stats["fields"], ", ".join(sorted(stats["refs"]))))


if __name__ == "__main__":
    main()
