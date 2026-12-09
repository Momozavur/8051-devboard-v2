#!/usr/bin/env python3
"""For every diagonal wire, name the symbol instance that owns each endpoint."""
import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ksch
from build import SHEETS
from schcheck import collect, EPS


def main(only=None):
    lib = ksch.Lib()
    for mod, name, title, page in SHEETS:
        if only and mod != only:
            continue
        sh = importlib.import_module("sheet_" + mod).build(lib)
        owners = {}
        for inst in sh.symbols:
            for num in inst.pins():
                owners.setdefault(tuple(round(v, 4) for v in inst.pin(num)),
                                  []).append("%s.%s@%s%s" % (inst.ref, num,
                                                             inst.rot, ""))
        wires, _ = collect(sh)
        rows = []
        for a, b in wires:
            if abs(a[0] - b[0]) > EPS and abs(a[1] - b[1]) > EPS:
                rows.append("  %-22s %-22s  A=%-18s B=%s" % (
                    a, b, ",".join(owners.get(a, ["-"])),
                    ",".join(owners.get(b, ["-"]))))
        if rows:
            print("== %s (%d)" % (mod, len(rows)))
            print("\n".join(rows))


main(sys.argv[1] if len(sys.argv) > 1 else None)
