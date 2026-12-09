"""Which placed components are missing a Datasheet or an order link?"""
import os, re, glob, collections

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WANT = ("Datasheet", "MPN", "Manufacturer", "DigiKey", "Order")


def parts():
    out = []
    for f in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        s = open(f, encoding="utf-8").read()
        for m in re.finditer(
                r'\(symbol\s*\n\s*\(lib_id "([^"]+)"\)(.*?)\n\t\)\n', s, re.S):
            body = m.group(2)
            props = dict(re.findall(
                r'\(property\s*\n\s*"([^"]+)"\s*\n\s*"([^"]*)"', body))
            ref = props.get("Reference", "")
            if not ref or ref.startswith("#"):
                continue
            out.append((os.path.basename(f)[:-10], ref, props))
    return out


if __name__ == "__main__":
    p = parts()
    print("placed components:", len(p))
    for key in WANT:
        miss = [(s, r) for s, r, pr in p if not pr.get(key, "").strip()]
        print("  %-13s present %3d   missing %3d  %s" % (
            key, len(p) - len(miss), len(miss),
            "" if not miss else " ".join(sorted({r for _, r in miss}))[:150]))
    print("\nsample of DigiKey values:")
    for s, r, pr in p[:4]:
        print("   %-5s %s" % (r, pr.get("DigiKey", "")))
