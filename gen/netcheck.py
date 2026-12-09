#!/usr/bin/env python3
"""Export a netlist for one sheet (or the whole project) and summarise it."""
import os, re, subprocess, sys

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def netlist(sch, out=None):
    out = out or os.path.splitext(sch)[0] + ".net"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr",
                    "-o", out, sch], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def nets(path):
    txt = open(path).read()
    body = txt[txt.index("(nets"):]
    res = {}
    for m in re.finditer(r'\(net\s*\(code "\d+"\)\s*\(name "([^"]*)"\)(.*?)\n\t\t\)', body, re.S):
        name = m.group(1)
        nodes = re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', m.group(2))
        res[name] = ["%s.%s" % r for r in nodes]
    return res


def comps(path):
    txt = open(path).read()
    body = txt[txt.index("(components"):txt.index("(libparts")]
    out = {}
    for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)', body):
        out[m.group(1)] = m.group(2)
    return out


def pins_of(path):
    """ref -> set of pin numbers present in libparts for that component."""
    txt = open(path).read()
    return txt


if __name__ == "__main__":
    sch = sys.argv[1]
    n = netlist(sch)
    d = nets(n)
    c = comps(n)
    singles = {k: v for k, v in d.items() if len(v) < 2}
    for k in sorted(d):
        print("%-14s %s" % (k, " ".join(sorted(d[k]))))
    print("\n%d nets, %d components" % (len(d), len(c)))
    if singles:
        print("\n!! single-node nets:")
        for k, v in sorted(singles.items()):
            print("   ", k, v)
