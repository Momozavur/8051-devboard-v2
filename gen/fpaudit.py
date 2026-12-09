"""Audit every footprint the schematic asks for: does it exist, and does it
carry a 3D model file that is actually on disk?"""
import os, re, sys, glob, collections

SHARE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
FP_DIR = os.path.join(SHARE, "footprints")
M3_DIR = os.path.join(SHARE, "3dmodels")
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def used():
    """footprint -> [refs]"""
    out = collections.defaultdict(list)
    for f in glob.glob(os.path.join(PROJ, "*.kicad_sch")):
        s = open(f, encoding="utf-8").read()
        for m in re.finditer(
                r'\(symbol\s*\n\s*\(lib_id "([^"]+)"\)(.*?)\n\t\)\n', s, re.S):
            body = m.group(2)
            ref = re.search(r'\(property\s*\n\s*"Reference"\s*\n\s*"([^"]*)"', body)
            fp = re.search(r'\(property\s*\n\s*"Footprint"\s*\n\s*"([^"]*)"', body)
            if ref and fp and fp.group(1) and not ref.group(1).startswith("#"):
                out[fp.group(1)].append(ref.group(1))
    return out


def project_libs():
    """lib name -> .pretty dir, from the project fp-lib-table."""
    out = {}
    tbl = os.path.join(PROJ, "fp-lib-table")
    if not os.path.exists(tbl):
        return out
    txt = open(tbl).read()
    for name, uri in re.findall(r'\(name "([^"]+)"\).*?\(uri "([^"]+)"\)',
                                txt, re.S):
        out[name] = uri.replace("${KIPRJMOD}", PROJ)
    return out


PROJ_LIBS = project_libs()


def fp_path(fpid):
    lib, name = fpid.split(":", 1)
    for d in (PROJ_LIBS.get(lib), os.path.join(FP_DIR, lib + ".pretty")):
        if not d:
            continue
        p = os.path.join(d, name + ".kicad_mod")
        if os.path.exists(p):
            return p
    return None


def models(path):
    s = open(path, encoding="utf-8").read()
    return re.findall(r'\(model\s+"([^"]+)"', s)


def resolve(mp):
    mp = mp.replace("${KICAD9_3DMODEL_DIR}", M3_DIR)
    mp = mp.replace("${KICAD10_3DMODEL_DIR}", M3_DIR)
    mp = mp.replace("${KICAD8_3DMODEL_DIR}", M3_DIR)
    mp = mp.replace("${KIPRJMOD}", PROJ)
    for cand in (mp, mp[:-4] + ".step", mp[:-4] + ".stp", mp[:-4] + ".wrl"):
        if os.path.exists(cand):
            return cand
    return None


if __name__ == "__main__":
    u = used()
    missing_fp, no_model, broken = [], [], []
    print("%-62s %-5s %s" % ("FOOTPRINT", "QTY", "3D MODEL"))
    for fpid in sorted(u):
        refs = u[fpid]
        p = fp_path(fpid)
        if p is None:
            missing_fp.append((fpid, refs)); state = "FOOTPRINT NOT FOUND"
        else:
            ms = models(p)
            if not ms:
                no_model.append((fpid, refs)); state = "-- no model entry --"
            else:
                got = [resolve(m) for m in ms]
                if all(g is None for g in got):
                    broken.append((fpid, refs, ms)); state = "MODEL FILE MISSING: " + ms[0]
                else:
                    state = "ok  " + os.path.basename([g for g in got if g][0])
        print("%-62s %-5d %s" % (fpid, len(refs), state))
    print()
    print("footprints used: %d   instances: %d" % (len(u), sum(len(v) for v in u.values())))
    for title, lst in (("MISSING FOOTPRINT", missing_fp), ("NO MODEL ENTRY", no_model),
                       ("MODEL FILE MISSING", broken)):
        if lst:
            print("\n%s:" % title)
            for item in lst:
                print("   %s   %s" % (item[0], ",".join(item[1])))
