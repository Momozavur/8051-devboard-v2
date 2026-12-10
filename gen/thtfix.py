#!/usr/bin/env python3
"""Write the through-hole LCSC order codes into the schematics.

    python3 -I gen/thtfix.py [--dry-run]

The schematics are not regenerated (that would churn every UUID), so the new
purchase fields from gen/common.py are patched into the existing sheets in
place, the same way gen/dkfix.py and gen/jlcfix.py did.  Nothing about the
design moves: only the LCSC field is added, and only on parts whose land was
checked against JLCPCB's own drawing with gen/jlcfit.py.

Codes come from two places.  Most are on the part itself in common.py.  The
0.1 in headers share one part entry across every size, so theirs are keyed by
footprint in common.HDR_LCSC - and that table is only applied when
common.HDR_ON_JLC is on, which it is not: JLCPCB has no assembly stock of
0.1 in headers.  U1's socket code rides on its Socket field, since the
socket has no symbol of its own.

A part that should no longer go to JLCPCB has its LCSC field blanked rather
than deleted, because the schematic-parity check wants the field to exist on
both the symbol and the footprint.  Idempotent.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import common                                        # noqa: E402

PROJ = os.path.dirname(HERE)
SYMBOL = re.compile(r"(?ms)^\t\(symbol\n.*?^\t\)")


def prop(block, name):
    m = re.search(r'\(property\s+"%s"\s+"([^"]*)"' % re.escape(name), block)
    return m.group(1) if m else None


def set_prop(block, name, value):
    pat = re.compile(r'(\(property\s+"%s"\s+)"[^"]*"' % re.escape(name))
    return pat.sub(lambda m: m.group(1) + '"' + value + '"', block, count=1)


def add_prop(block, name, value, after="PartDesc"):
    """Clone a hidden property block and rename it, so the syntax is right."""
    m = re.search(r'(?ms)(\t\t\(property\n\t\t\t"%s"\n.*?^\t\t\))\n' % re.escape(after), block)
    if m is None:
        return None
    clone = m.group(1)
    clone = re.sub(r'(\t\t\(property\n\t\t\t)"%s"\n\t\t\t"[^"]*"' % re.escape(after),
                   lambda mm: mm.group(1) + '"%s"\n\t\t\t"%s"' % (name, value), clone, count=1)
    return block[:m.end(1)] + "\n" + clone + block[m.end(1):]


def main(argv):
    dry = "--dry-run" in argv
    by_mpn = {}
    for key, p in common.P.items():
        if p.get("LCSC"):
            by_mpn.setdefault(p["MPN"], set()).add(p["LCSC"])
    clash = {m: c for m, c in by_mpn.items() if len(c) > 1}
    assert not clash, "one MPN with two LCSC codes: %s" % clash
    by_mpn = {m: c.pop() for m, c in by_mpn.items()}
    socket = common.P["SOCKET40"]

    added = changed = kept = cleared = 0
    for path in sorted(glob.glob(os.path.join(PROJ, "*.kicad_sch"))):
        s = open(path, encoding="utf-8").read()
        out, last = [], 0
        for m in SYMBOL.finditer(s):
            b = m.group(0)
            mpn = prop(b, "MPN") or ""
            fp = (prop(b, "Footprint") or "").split(":", 1)[-1]
            want = by_mpn.get(mpn)
            if not want and common.HDR_ON_JLC:
                want = common.HDR_LCSC.get(fp)
            nb = b
            have = prop(b, "LCSC")
            if want:
                if have is None:
                    r = add_prop(nb, "LCSC", want)
                    if r is None:
                        print("!! %s %s: no PartDesc field to clone" % (os.path.basename(path), prop(b, "Reference")))
                    else:
                        nb, _ = r, None
                        added += 1
                elif have != want:
                    nb = set_prop(nb, "LCSC", want)
                    changed += 1
                else:
                    kept += 1
            elif have and fp in common.HDR_LCSC:
                # A header, and headers are off JLCPCB: blank the code, do
                # not delete the field.  Only headers are cleared - every
                # other code is set elsewhere (resistor and capacitor values
                # build their fields outside the part table) and clearing on
                # "not found here" would wipe those.
                nb = set_prop(nb, "LCSC", "")
                cleared += 1
            if prop(b, "Socket") and socket.get("LCSC") and "LCSC" not in (prop(b, "Socket") or ""):
                nb = set_prop(nb, "Socket", "%s  (DigiKey %s) (LCSC %s)"
                              % (socket["MPN"], socket["DigiKey"], socket["LCSC"]))
                changed += 1
            if nb != b:
                out.append((m.start(), m.end(), nb))
        if out and not dry:
            parts = []
            for start, end, nb in out:
                parts.append(s[last:start]); parts.append(nb); last = end
            parts.append(s[last:])
            open(path, "w", encoding="utf-8").write("".join(parts))
        print("%-26s %d symbol(s) updated" % (os.path.basename(path), len(out)))
    print("--- LCSC fields added: %d   changed: %d   cleared: %d   already right: %d%s"
          % (added, changed, cleared, kept, "  (dry run)" if dry else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
