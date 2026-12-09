"""Bring the routed board's footprint bookkeeping into line with the schematic.

Two things DRC's schematic-parity check wants that the board did not have:
the full "lib:name" footprint id (FootprintLoad() hands back a bare name),
and every custom field the symbol carries, including the empty ones; a field
whose value changed in the schematic is updated too.  All of it is metadata.  No pad, track, position or net is touched, so this is safe on
a routed board; gen/mkpcb.py now does the same from scratch.

    <kicad-python> gen/paritypatch.py [netlist]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pcbnew                                   # noqa: E402
import netparse                                 # noqa: E402
from mkpcb import SKIP_FIELDS                   # noqa: E402
from pcblib import fill_zones                   # noqa: E402

PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")


def main():
    net = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, "build", "fresh.net")
    comps = netparse.components(net)
    b = pcbnew.LoadBoard(PCB)
    ids = fields = updated = missing = 0
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        c = comps.get(ref)
        if c is None:
            missing += 1
            continue
        if c.get("value") and fp.GetValue() != c["value"]:
            fp.SetValue(c["value"])                 # value changed in the schematic
            updated += 1
        want = c.get("footprint") or ""
        if ":" in want and fp.GetFPIDAsString() != want:
            lib, name = want.split(":", 1)
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            ids += 1
        have = fp.GetFieldsText()
        for name, val in sorted((c.get("fields") or {}).items()):
            if name in SKIP_FIELDS:
                continue
            if name in have:
                if have[name] != (val or ""):
                    fp.SetField(name, val or "")   # value changed in the schematic
                    updated += 1
                continue
            fp.SetField(name, val or "")
            fld = fp.GetField(name)
            if fld is not None:
                fld.SetVisible(False)
                fld.SetLayer(pcbnew.F_Fab)
                fld.SetPosition(fp.GetPosition())
            fields += 1
    print("footprint ids completed: %d   fields added: %d   fields updated: %d   not in netlist: %d"
          % (ids, fields, updated, missing))
    pcbnew.SaveBoard(PCB, b)
    print("zones refilled:", fill_zones(PCB, PRO))
    print("saved", PCB)


if __name__ == "__main__":
    main()
