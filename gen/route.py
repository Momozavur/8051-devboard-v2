"""Route 8051_DevBoard_V2.kicad_pcb.

Second stage of the board build.  gen/mkpcb.py lays the board out, pours the
two inner planes and stitches every surface-mount power pad down to them;
this takes the result, hands the signal nets to Freerouting over a Specctra
.dsn, reads the session back, and finishes with ground pour on the two outer
layers.

    <kicad-python> gen/mkpcb.py          # placement + planes, no signal copper
    <kicad-python> gen/route.py [passes] [optimizer-passes]

The canonical board file is rewritten in place.  The version going in is
copied to backups/ first, and build/route/ keeps the .dsn and .ses so a run
can be inspected or repeated without re-exporting.

Freerouting is not part of KiCad.  Point FREEROUTING at the binary, or let
this script find freerouting-cli on PATH.
"""
import datetime
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pcbnew                                   # noqa: E402
from pcblib import Board, fill_zones            # noqa: E402

PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")
WORK = os.path.join(PROJ, "build", "route")
BACKUPS = os.path.join(PROJ, "backups")
DSN = os.path.join(WORK, "board.dsn")
SES = os.path.join(WORK, "board.ses")

PASSES = 12
OPT_PASSES = 2


def freerouting():
    exe = os.environ.get("FREEROUTING")
    if exe and os.path.exists(exe):
        return exe
    for cand in (shutil.which("freerouting-cli"), shutil.which("freerouting"),
                 "/tmp/frdl/x/freerouting-cli"):
        if cand and os.path.exists(cand):
            return cand
    raise SystemExit("freerouting not found - set $FREEROUTING to the binary")


# Rule areas come out of KiCad's Specctra writer as plain keepouts on every
# layer they cover, which would also stop the router laying the relay coil
# drive.  On the two signal layers they only ever meant "no copper pour", so
# they are taken back out of the .dsn; the zones themselves still carry the
# restriction inside KiCad.
KEEPOUT_RE = re.compile(
    r'^[ \t]*\(keepout ""[ \t]*\(polygon (?:F\.Cu|B\.Cu) [^\n]*\n'
    r'(?:[^\n]*\n)*?[^\n]*\)\)[ \t]*\n', re.M)


def strip_pour_keepouts(path):
    with open(path) as fh:
        txt = fh.read()
    out, n = KEEPOUT_RE.subn("", txt)
    if n:
        with open(path, "w") as fh:
            fh.write(out)
    return n


FR_SETTINGS = os.path.expanduser(
    "~/Library/Application Support/freerouting/freerouting.json")


def configure(opt_passes):
    """Freerouting's own settings file: telemetry off, optimizer bounded.

    Freerouting ships with analytics on by default.  This is somebody's
    unpublished hardware; it does not go to a third party because a tool's
    default said so.

    The optimizer is the expensive half of a run - it shortens and tidies
    traces the autorouter already placed, and left alone it will chew on a
    board this size for hours.  `opt_passes` caps it; 0 turns it off.
    """
    import json
    if not os.path.exists(FR_SETTINGS):
        return False
    with open(FR_SETTINGS) as fh:
        cfg = json.load(fh)
    prof = cfg.setdefault("profile", {})
    prof["allow_telemetry"] = False
    prof["allow_contact"] = False
    diag = cfg.setdefault("usage_and_diagnostic_data", {})
    diag["disable_analytics"] = True
    diag["track_window_changed"] = False
    diag["track_button_clicked"] = False
    opt = cfg.setdefault("router", {}).setdefault("optimizer", {})
    opt["enabled"] = bool(opt_passes)
    opt["max_passes"] = int(opt_passes)
    with open(FR_SETTINGS, "w") as fh:
        json.dump(cfg, fh, indent=2)
    return True


def backup():
    if not os.path.exists(PCB):
        raise SystemExit("no board to route: " + PCB)
    if not os.path.isdir(BACKUPS):
        os.makedirs(BACKUPS)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(BACKUPS, "8051_DevBoard_V2-preroute-%s.kicad_pcb" % stamp)
    shutil.copy2(PCB, dst)
    return dst


def ratsnest(board):
    """How many pad-to-pad connections are still unrouted."""
    board.BuildConnectivity()
    return board.GetConnectivity().GetUnconnectedCount(True)


def finish():
    """Everything after Freerouting: session import, outer pour, refill.

    Split out so a run that was interrupted - or one driven by hand because
    Freerouting took longer than whatever is supervising this script - can be
    completed from the .ses that is already on disk.
    """
    if not os.path.exists(SES):
        raise SystemExit("no session file: " + SES)
    bak = backup()
    board = pcbnew.LoadBoard(PCB)
    before = ratsnest(board)
    if not pcbnew.ImportSpecctraSES(board, SES):
        raise SystemExit("session import failed")
    pcbnew.SaveBoard(PCB, board)

    n, nst = outer_pour()
    fill_zones(PCB, PRO)

    board = pcbnew.LoadBoard(PCB)
    after = ratsnest(board)
    tracks = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_TRACK")
    vias = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    print("routed     %d of %d connections (%d left), %d tracks, %d vias"
          % (before - after, before, after, tracks, vias))
    print("outer pour %d zones, %d ground stitching vias" % (n, nst))
    print("backup     %s" % os.path.relpath(bak, PROJ))
    print("saved      %s" % os.path.relpath(PCB, PROJ))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "finish":
        return finish()
    passes = int(sys.argv[1]) if len(sys.argv) > 1 else PASSES
    opt_passes = int(sys.argv[2]) if len(sys.argv) > 2 else OPT_PASSES
    if not os.path.isdir(WORK):
        os.makedirs(WORK)
    bak = backup()

    board = pcbnew.LoadBoard(PCB)
    before = ratsnest(board)
    if not pcbnew.ExportSpecctraDSN(board, DSN):
        raise SystemExit("Specctra export failed")
    nk = strip_pour_keepouts(DSN)
    print("exported %s  (%d pour keepouts dropped, %d connections to route)"
          % (os.path.relpath(DSN, PROJ), nk, before))

    configure(opt_passes)
    print("freerouting: telemetry off, optimizer passes %d" % opt_passes)
    cmd = [freerouting(), "-de", DSN, "-do", SES, "-mp", str(passes)]
    print(" ".join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0 or not os.path.exists(SES):
        raise SystemExit("freerouting failed (exit %s)" % rc)

    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ImportSpecctraSES(board, SES):
        raise SystemExit("session import failed")
    pcbnew.SaveBoard(PCB, board)

    n, nst = outer_pour()
    fill_zones(PCB, PRO)

    board = pcbnew.LoadBoard(PCB)
    after = ratsnest(board)
    tracks = sum(1 for t in board.GetTracks()
                 if t.GetClass() == "PCB_TRACK")
    vias = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    print("routed     %d of %d connections (%d left), %d tracks, %d vias"
          % (before - after, before, after, tracks, vias))
    print("outer pour %d zones, %d ground stitching vias" % (n, nst))
    print("backup     %s" % os.path.relpath(bak, PROJ))
    print("saved      %s" % os.path.relpath(PCB, PROJ))


STITCH_PITCH = 14.0          # mm between ground stitching vias
STITCH_DIA = 0.7
STITCH_DRILL = 0.35
STITCH_CLEAR = 0.3


def stitch(board):
    """A coarse grid of ground vias tying the outer pours to the plane.

    The pours already meet ground at every through-hole pin and every one of
    the 179 plane vias, so this is not what makes them connected - it is what
    keeps the return path under a track short when the track runs over a
    stretch of board with no ground pin in it.  A candidate is dropped unless
    it clears every pad, via and track by 0.3 mm.
    """
    import math
    import mkpcb
    gnd = board.FindNet(mkpcb.OUTER_POUR)
    if gnd is None:
        return 0

    pads, vias, segs = [], [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            pads.append((bb.GetLeft() / 1e6, bb.GetTop() / 1e6,
                         bb.GetRight() / 1e6, bb.GetBottom() / 1e6))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            vias.append((p.x / 1e6, p.y / 1e6, t.GetWidth() / 2e6))
        else:
            a, c = t.GetStart(), t.GetEnd()
            segs.append((a.x / 1e6, a.y / 1e6, c.x / 1e6, c.y / 1e6,
                         t.GetWidth() / 2e6))
    keep = [(x0 + 30.0, y0 + 30.0, x1 + 30.0, y1 + 30.0)
            for x0, y0, x1, y1 in mkpcb.RELAY_KEEPOUTS]

    half = STITCH_DIA / 2.0 + STITCH_CLEAR

    def ok(x, y):
        for kx0, ky0, kx1, ky1 in keep:
            if kx0 - half < x < kx1 + half and ky0 - half < y < ky1 + half:
                return False
        for x0, y0, x1, y1 in pads:
            if x0 - half < x < x1 + half and y0 - half < y < y1 + half:
                return False
        for vx, vy, vr in vias:
            if (vx - x) ** 2 + (vy - y) ** 2 < (vr + half) ** 2:
                return False
        for ax, ay, cx, cy, w in segs:
            dx, dy = cx - ax, cy - ay
            d2 = dx * dx + dy * dy
            t = 0.0 if d2 == 0 else max(0.0, min(1.0, ((x - ax) * dx +
                                                       (y - ay) * dy) / d2))
            px, py = ax + t * dx, ay + t * dy
            if (px - x) ** 2 + (py - y) ** 2 < (w + half) ** 2:
                return False
        return True

    n = 0
    y = 30.0 + STITCH_PITCH / 2.0
    while y < 30.0 + mkpcb.H - 4.0:
        x = 30.0 + STITCH_PITCH / 2.0
        while x < 30.0 + mkpcb.W - 4.0:
            if ok(x, y):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(int(x * 1e6), int(y * 1e6)))
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetWidth(pcbnew.FromMM(STITCH_DIA))
                v.SetDrill(pcbnew.FromMM(STITCH_DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNetCode(gnd.GetNetCode())
                board.Add(v)
                vias.append((x, y, STITCH_DIA / 2.0))
                n += 1
            x += STITCH_PITCH
        y += STITCH_PITCH
    return n


def outer_pour():
    """Ground pour on F.Cu and B.Cu, over whatever the router left.

    Poured last and at a low priority: during routing it would only read as
    an obstacle, and the inner ground plane is the one that actually carries
    return current.  What this adds is shielding between the signal layers
    and the outside world, and a short return for anything on B.Cu.
    """
    import mkpcb
    board = pcbnew.LoadBoard(PCB)
    bd = Board.__new__(Board)
    bd.b = board
    bd.w, bd.h = mkpcb.W, mkpcb.H
    bd.ox, bd.oy = 30.0, 30.0
    bd.fps = {}
    bd.nets = {n.GetNetname(): n for n in board.GetNetInfo().NetsByNetcode().values()}
    bd._cache = {}
    nst = stitch(board)
    have = {z.GetZoneName() for z in board.Zones()}
    poly = bd.rounded_rect_poly(0.6, 0.6, mkpcb.W - 0.6, mkpcb.H - 0.6, r=2.6)
    n = 0
    for layer, name in ((pcbnew.F_Cu, "F.Cu GND POUR"),
                        (pcbnew.B_Cu, "B.Cu GND POUR")):
        if name in have:
            continue
        bd.zone(mkpcb.OUTER_POUR, layer, poly, priority=0, name=name,
                clearance=0.3, min_width=0.3,
                thermal=True, thermal_gap=0.35, spoke=0.5)
        n += 1
    pcbnew.SaveBoard(PCB, board)
    return n, nst


if __name__ == "__main__":
    main()
