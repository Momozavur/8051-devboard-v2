#!/usr/bin/env python3
"""Print the pins of a KiCad library symbol: gen/pins.py Lib:Symbol ..."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ksch


def main(args):
    lib = ksch.Lib()
    for lid in args:
        sym = lib.get(lid)
        print("==", lid)
        for unit in range(1, 6):
            pins = list(ksch._pins_of(sym, unit))
            if not pins:
                continue
            if unit > 1 or len(args) > 1:
                print("  unit", unit)
            for num, name, px, py, pang, et in pins:
                print("   %-5s %-14s at (%7.2f,%7.2f) %3d  %s"
                      % (num, name, px, py, pang, et))


if __name__ == "__main__":
    main(sys.argv[1:])
