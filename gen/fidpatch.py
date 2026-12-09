"""Put gen/mkpcb.py's fiducials onto the already-routed board.

mkpcb.py adds them when it builds a board from scratch, and a rebuild would
throw the routing away.  The three marks are board-only footprints, so there
is no symbol or netlist to keep in step: this adds any that are missing and
moves any that have drifted from mkpcb.FIDUCIALS, then refills the pours so
the plane backs off the mask window.  Idempotent.

    <kicad-python> gen/fidpatch.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pcbnew                                   # noqa: E402
import mkpcb                                    # noqa: E402
from pcblib import fill_zones, libdir           # noqa: E402

PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")
OX, OY = 30.0, 30.0


def vec(x, y):
    return pcbnew.VECTOR2I(int(round(x * 1e6)), int(round(y * 1e6)))


def main():
    b = pcbnew.LoadBoard(PCB)
    have = dict((fp.GetReference(), fp) for fp in b.GetFootprints())
    lib, name = mkpcb.FIDUCIAL_FP.split(":", 1)
    added = moved = kept = 0
    for ref, x, y in mkpcb.FIDUCIALS:
        at = vec(OX + x, OY + y)
        fp = have.get(ref)
        if fp is None:
            fp = pcbnew.FootprintLoad(libdir(lib), name)
            if fp is None:
                raise IOError("footprint not found: " + mkpcb.FIDUCIAL_FP)
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetReference(ref)
            fp.SetValue("Fiducial")
            fp.SetPosition(at)
            b.Add(fp)
            added += 1
        elif fp.GetPosition() != at:
            fp.SetPosition(at)
            moved += 1
        else:
            kept += 1
        mkpcb.mark_fiducial(fp)
    print("fiducials  %d added, %d moved, %d already in place"
          % (added, moved, kept))
    for ref, x, y in mkpcb.FIDUCIALS:
        print("           %s at (%.1f, %.1f) board mm" % (ref, x, y))
    pcbnew.SaveBoard(PCB, b)
    print("zones      %d refilled" % fill_zones(PCB, PRO))
    print("saved     ", PCB)


if __name__ == "__main__":
    main()
