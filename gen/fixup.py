#!/usr/bin/env python3
"""Post-autoroute repair pass.

Freerouting's session import replaces every track on the board, which throws
away the short stubs that tied each power pad to its plane via.  This pass
puts them back where there is still room, drops the vias that have nowhere to
go, widens the slivers the router left behind, and hand-routes whatever
connections the autorouter gave up on.  Run it after `route.py finish`; it
edits the canonical board in place and refills the zones afterwards.

Two modes, because they cannot share a process:

    <kicad-python> gen/fixup.py cut [--thin]   remove copper
    <kicad-python> gen/fixup.py          add copper (default)

Run `cut --thin` once straight after the autoroute, re-run DRC, then run the
default pass, re-run DRC, and repeat the default pass until it stops closing
connections.  Plain `cut` (no `--thin`) is the repeatable cleanup; `--thin`
also throws routed ground away in favour of the pour and is not idempotent.
"""
import json
import math
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew                                               # noqa: E402
import maze                                                 # noqa: E402
from pcblib import fill_zones                               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")
PRO = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pro")
BACKUPS = os.path.join(PROJ, "backups")

PLANE_NETS = {"GND": pcbnew.In1_Cu, "+5V": pcbnew.In2_Cu}
STUB_W = 0.5            # mm, pad-to-plane-via stub
STUB_MAX = 3.4          # mm, furthest a via may sit from the pad it serves
CLR = 0.22              # mm, clearance used when checking a hand-made track
MIN_W = 0.2             # mm, board minimum track width
MIN_CLR = 0.15          # mm, board minimum clearance


def mm(v):
    return pcbnew.FromMM(v)


def tomm(v):
    return v / 1e6


# ---------------------------------------------------------------- geometry
def seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    """Shortest distance between segments AB and CD, all in mm."""
    def pt_seg(px, py, x0, y0, x1, y1):
        vx, vy = x1 - x0, y1 - y0
        L = vx * vx + vy * vy
        if L <= 0:
            return math.hypot(px - x0, py - y0)
        t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / L))
        return math.hypot(px - x0 - t * vx, py - y0 - t * vy)
    d = min(pt_seg(ax, ay, cx, cy, dx, dy), pt_seg(bx, by, cx, cy, dx, dy),
            pt_seg(cx, cy, ax, ay, bx, by), pt_seg(dx, dy, ax, ay, bx, by))
    # Proper crossing?
    def cross(ox, oy, px, py, qx, qy):
        return (px - ox) * (qy - oy) - (py - oy) * (qx - ox)
    d1 = cross(ax, ay, bx, by, cx, cy)
    d2 = cross(ax, ay, bx, by, dx, dy)
    d3 = cross(cx, cy, dx, dy, ax, ay)
    d4 = cross(cx, cy, dx, dy, bx, by)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return d


def seg_box(ax, ay, bx, by, x0, y0, x1, y1):
    """Distance from segment AB to an axis-aligned box, 0 if it enters."""
    if (min(ax, bx) <= x1 and max(ax, bx) >= x0
            and min(ay, by) <= y1 and max(ay, by) >= y0):
        # Cheap and conservative: treat the box edges as four segments.
        edges = [(x0, y0, x1, y0), (x1, y0, x1, y1),
                 (x1, y1, x0, y1), (x0, y1, x0, y0)]
        if (x0 <= ax <= x1 and y0 <= ay <= y1) or \
           (x0 <= bx <= x1 and y0 <= by <= y1):
            return 0.0
        d = min(seg_dist(ax, ay, bx, by, *e) for e in edges)
        return d
    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1),
             (x1, y1, x0, y1), (x0, y1, x0, y0)]
    return min(seg_dist(ax, ay, bx, by, *e) for e in edges)


class Obstacles(object):
    """Every piece of copper on the board, bucketed by layer."""

    def __init__(self, board):
        self.board = board
        # Snapshot the footprint and pad handles once: removing a track
        # invalidates the swig iterators the board hands out.
        self.fp_pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
        self.rebuild()

    def rebuild(self, tracks=None):
        self.pads = []          # (netcode, layerset, x0, y0, x1, y1, item)
        self.segs = []          # (netcode, layer, x0, y0, x1, y1, halfwidth)
        self.vias = []          # (netcode, x, y, r, item)
        for pad in self.fp_pads:
            bb = pad.GetBoundingBox()
            self.pads.append((pad.GetNetCode(), pad,
                              tomm(bb.GetLeft()), tomm(bb.GetTop()),
                              tomm(bb.GetRight()), tomm(bb.GetBottom())))
        if tracks is None:
            tracks = list(self.board.GetTracks())
        for t in tracks:
            if t.Type() == pcbnew.PCB_VIA_T:
                self.vias.append((t.GetNetCode(), tomm(t.GetPosition().x),
                                  tomm(t.GetPosition().y),
                                  tomm(t.GetWidth()) / 2.0, t))
            else:
                self.segs.append((t.GetNetCode(), t.GetLayer(),
                                  tomm(t.GetStart().x), tomm(t.GetStart().y),
                                  tomm(t.GetEnd().x), tomm(t.GetEnd().y),
                                  tomm(t.GetWidth()) / 2.0))

    def clear(self, ax, ay, bx, by, layer, net, half, skip=()):
        """True if a track of half-width `half` on `layer` fits AB."""
        need = half + CLR
        for nc, pad, x0, y0, x1, y1 in self.pads:
            if nc == net or pad in skip:
                continue
            if not pad.IsOnLayer(layer):
                continue
            if seg_box(ax, ay, bx, by, x0, y0, x1, y1) < need:
                return False
        for nc, lay, x0, y0, x1, y1, hw in self.segs:
            if nc == net or lay != layer:
                continue
            if seg_dist(ax, ay, bx, by, x0, y0, x1, y1) < need + hw:
                return False
        for nc, x, y, r, item in self.vias:
            if nc == net or item in skip:
                continue
            if seg_dist(ax, ay, bx, by, x, y, x, y) < need + r:
                return False
        return True

    def via_clear(self, x, y, net, r, skip=()):
        need = r + CLR
        for nc, vx, vy, vr, item in self.vias:
            if item in skip:
                continue
            if math.hypot(vx - x, vy - y) < need + vr:
                return False
        for nc, pad, x0, y0, x1, y1 in self.pads:
            if nc == net or pad in skip:
                continue
            if seg_box(x, y, x, y, x0, y0, x1, y1) < need:
                return False
        for nc, lay, x0, y0, x1, y1, hw in self.segs:
            if nc == net:
                continue
            if seg_dist(x, y, x, y, x0, y0, x1, y1) < need + hw:
                return False
        for nc, vx, vy, vr, item in self.vias:
            if nc == net or item in skip:
                continue
            if math.hypot(vx - x, vy - y) < need + vr:
                return False
        return True

    def add_track(self, t):
        self.segs.append((t.GetNetCode(), t.GetLayer(),
                          tomm(t.GetStart().x), tomm(t.GetStart().y),
                          tomm(t.GetEnd().x), tomm(t.GetEnd().y),
                          tomm(t.GetWidth()) / 2.0))

    def drop_via(self, v):
        self.vias = [e for e in self.vias if e[4] is not v]

    def add_via(self, v):
        self.vias.append((v.GetNetCode(), tomm(v.GetPosition().x),
                          tomm(v.GetPosition().y),
                          tomm(v.GetWidth()) / 2.0, v))


# ------------------------------------------------------------------ edits
def new_track(board, p0, p1, layer, netcode, width):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(mm(p0[0]), mm(p0[1])))
    t.SetEnd(pcbnew.VECTOR2I(mm(p1[0]), mm(p1[1])))
    t.SetLayer(layer)
    t.SetWidth(mm(width))
    t.SetNetCode(netcode)
    board.Add(t)
    return t


def new_via(board, x, y, netcode, dia=0.7, drill=0.35):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    v.SetWidth(mm(dia))
    v.SetDrill(mm(drill))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNetCode(netcode)
    board.Add(v)
    return v


# -------------------------------------------------------------- the passes
def track_endpoints(tracks):
    """Every track end on the board, as raw nm coordinates."""
    pts = {}
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        for p in (t.GetStart(), t.GetEnd()):
            pts[(p.x, p.y)] = True
    return pts


def restub(board, obs, tracks, dangling):
    """Re-tie power pads to the plane vias the session import orphaned.

    Only vias DRC called out as dangling are candidates.  A ground stitching
    via has no track on it either, but it is doing its job - it ties the two
    outer pours to the inner plane - so it has to be left alone.
    """
    ends = track_endpoints(tracks)
    orphans = [t for t in tracks
               if t.Type() == pcbnew.PCB_VIA_T
               and t.m_Uuid.AsString() in dangling
               and (t.GetPosition().x, t.GetPosition().y) not in ends]

    pads = [p for p in obs.fp_pads
            if p.GetNetname() in PLANE_NETS
            and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]

    fixed = 0
    drop = []
    for v in orphans:
        vx, vy = tomm(v.GetPosition().x), tomm(v.GetPosition().y)
        net = v.GetNetCode()
        best, bd_ = None, STUB_MAX
        for pad in pads:
            if pad.GetNetCode() != net:
                continue
            pp = pad.GetPosition()
            d = math.hypot(tomm(pp.x) - vx, tomm(pp.y) - vy)
            if d < bd_:
                best, bd_ = pad, d
        if best is not None:
            pp = best.GetPosition()
            px, py = tomm(pp.x), tomm(pp.y)
            if obs.clear(px, py, vx, vy, pcbnew.F_Cu, net,
                         STUB_W / 2.0, skip=(best, v)):
                t = new_track(board, (px, py), (vx, vy),
                              pcbnew.F_Cu, net, STUB_W)
                tracks.append(t)
                obs.add_track(t)
                fixed += 1
                continue
        drop.append(v)
    return fixed, drop


def thin_ground(board, tracks):
    """Throw away routed ground on the two outer layers.

    Once F.Cu and B.Cu are poured with ground, a ground *track* on either of
    them is copper spent for nothing: the pad already touches the pour, and
    the pour reaches the In1 plane through the stitching vias.  What the
    tracks do cost is room - several of the escapes the autorouter gave up on
    are fenced in by ground staircases.  The vias stay; so does anything
    inside a no-pour rule area, where there is no pour to fall back on.
    """
    keep = []
    for z in ZONES:
        if z.GetIsRuleArea():
            bb = z.GetBoundingBox()
            keep.append((tomm(bb.GetLeft()) - 1.0, tomm(bb.GetTop()) - 1.0,
                         tomm(bb.GetRight()) + 1.0,
                         tomm(bb.GetBottom()) + 1.0))
    vias = [(tomm(t.GetPosition().x), tomm(t.GetPosition().y),
             tomm(t.GetWidth(pcbnew.F_Cu)) / 2.0)
            for t in tracks
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]

    def on_via(x, y):
        return any(math.hypot(vx - x, vy - y) < vr + 0.05
                   for vx, vy, vr in vias)

    n = 0.0
    drop = []
    for t in list(tracks):
        if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != "GND":
            continue
        if t.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        a, b = t.GetStart(), t.GetEnd()
        ax, ay, bx, by = tomm(a.x), tomm(a.y), tomm(b.x), tomm(b.y)
        if any(not (max(ax, bx) < x0 or min(ax, bx) > x1
                    or max(ay, by) < y0 or min(ay, by) > y1)
               for x0, y0, x1, y1 in keep):
            continue
        # A stub that lands on a ground via is a plane tap, not routing:
        # it is the only thing holding a pad the pour cannot reach.
        if on_via(ax, ay) or on_via(bx, by):
            continue
        n += math.hypot(bx - ax, by - ay)
        drop.append(t)
    return drop, n


TRIM_MIN = 0.15             # a trimmed tail shorter than this is just a nub


def trim_dangling(board, tracks, flagged):
    """Shorten a track back to the last thing it actually touches.

    Ripping a pocket out and re-routing it leaves tails: the far end of a
    long run that used to reach a via which is no longer there.  The run is
    still carrying the net at its other end, so it must not be deleted -
    only cut back to the last pad, via or track end that sits on it.
    """
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    trimmed = []
    drop = []
    for t in flagged:
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        net = t.GetNetCode()
        a, b = t.GetStart(), t.GetEnd()
        ends = [(tomm(a.x), tomm(a.y)), (tomm(b.x), tomm(b.y))]
        hw = tomm(t.GetWidth()) / 2.0
        lay = t.GetLayer()

        def touches(x, y):
            for o in tracks:
                if o is t or o.GetNetCode() != net:
                    continue
                if o.Type() == pcbnew.PCB_VIA_T:
                    q = o.GetPosition()
                    if math.hypot(tomm(q.x) - x, tomm(q.y) - y) < \
                            tomm(o.GetWidth(pcbnew.F_Cu)) / 2.0 + hw:
                        return True
                    continue
                if o.GetLayer() != lay:
                    continue
                for q in (o.GetStart(), o.GetEnd()):
                    if math.hypot(tomm(q.x) - x, tomm(q.y) - y) < hw + 0.01:
                        return True
            for p in pads:
                if p.GetNetCode() != net or not p.IsOnLayer(lay):
                    continue
                if p.HitTest(pcbnew.VECTOR2I(mm(x), mm(y)), 0):
                    return True
            return False

        loose = [i for i, (x, y) in enumerate(ends) if not touches(x, y)]
        if not loose:
            continue
        i = loose[0]
        lx, ly = ends[i]
        ox, oy = ends[1 - i]
        L = math.hypot(ox - lx, oy - ly)
        if L <= 0:
            drop.append(t)
            continue
        ux, uy = (ox - lx) / L, (oy - ly) / L
        # Walk in from the loose end until something touches the track.
        step = 0.05
        n = int(L / step)
        hit = None
        for k in range(1, n + 1):
            x, y = lx + ux * step * k, ly + uy * step * k
            if touches(x, y):
                hit = (x, y)
                break
        if hit is None:
            drop.append(t)
            continue
        # What is left can be a nub shorter than the track is wide: the walk
        # stopped on something that sits on the track without the router
        # counting it as a landing.  A nub carries nothing, so it goes.
        if L - math.hypot(hit[0] - lx, hit[1] - ly) < TRIM_MIN:
            drop.append(t)
            continue
        if i == 0:
            t.SetStart(pcbnew.VECTOR2I(mm(hit[0]), mm(hit[1])))
        else:
            t.SetEnd(pcbnew.VECTOR2I(mm(hit[0]), mm(hit[1])))
        trimmed.append(round(math.hypot(hit[0] - lx, hit[1] - ly), 2))
    return trimmed, drop


def widen_slivers(tracks):
    """Anything under the board minimum gets pushed up to it."""
    n = 0
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        if tomm(t.GetWidth()) < MIN_W - 1e-6:
            t.SetWidth(mm(MIN_W))
            n += 1
    return n


PADS = []
ZONES = []


def find_item(board, tracks, uuid):
    for t in tracks:
        if t.m_Uuid.AsString() == uuid:
            return t
    for pad in PADS:
        if pad.m_Uuid.AsString() == uuid:
            return pad
    for z in ZONES:
        if z.m_Uuid.AsString() == uuid:
            return z
    return None


def anchors(item):
    """Candidate (x, y, layer) attachment points for a pad or a track."""
    out = []
    if isinstance(item, pcbnew.PAD):
        p = item.GetPosition()
        for lay in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            if item.IsOnLayer(lay) and lay in (pcbnew.F_Cu, pcbnew.B_Cu):
                out.append((tomm(p.x), tomm(p.y), lay))
    elif isinstance(item, pcbnew.PCB_VIA):
        p = item.GetPosition()
        out.append((tomm(p.x), tomm(p.y), pcbnew.F_Cu))
        out.append((tomm(p.x), tomm(p.y), pcbnew.B_Cu))
    elif isinstance(item, pcbnew.PCB_TRACK):
        lay = item.GetLayer()
        for p in (item.GetStart(), item.GetEnd()):
            out.append((tomm(p.x), tomm(p.y), lay))
    return out


def connect(board, obs, a, b, netcode, width, skip, a_is_track, b_is_track):
    """Try increasingly elaborate ways of joining two anchors."""
    ax, ay, al = a
    bx, by, bl = b
    half = width / 2.0

    def seg(p0, p1, lay):
        return obs.clear(p0[0], p0[1], p1[0], p1[1], lay, netcode, half, skip)

    def lay_track(p0, p1, lay):
        obs.add_track(new_track(board, p0, p1, lay, netcode, width))

    if al == bl:
        if seg((ax, ay), (bx, by), al):
            lay_track((ax, ay), (bx, by), al)
            return "direct"
        for cx, cy in ((bx, ay), (ax, by)):
            if seg((ax, ay), (cx, cy), al) and seg((cx, cy), (bx, by), al):
                lay_track((ax, ay), (cx, cy), al)
                lay_track((cx, cy), (bx, by), al)
                return "corner"
        return ""

    # Opposite sides of the board: one via, placed at whichever end is a
    # track endpoint by preference, and the run made on the other end's layer.
    ends = [((ax, ay), al, a_is_track, (bx, by), bl),
            ((bx, by), bl, b_is_track, (ax, ay), al)]
    ends.sort(key=lambda e: 0 if e[2] else 1)
    for vp, vlay, _trk, sp, slay in ends:
        if not obs.via_clear(vp[0], vp[1], netcode, 0.35, skip):
            continue
        if seg(sp, vp, slay):
            obs.add_via(new_via(board, vp[0], vp[1], netcode))
            lay_track(sp, vp, slay)
            return "via at end"
        for cx, cy in ((vp[0], sp[1]), (sp[0], vp[1])):
            if seg(sp, (cx, cy), slay) and seg((cx, cy), vp, slay):
                obs.add_via(new_via(board, vp[0], vp[1], netcode))
                lay_track(sp, (cx, cy), slay)
                lay_track((cx, cy), vp, slay)
                return "via at end, one corner"
    return ""


def plane_tap(board, obs, pad, tracks):
    """Drop a via beside a power pad so it reaches its plane."""
    net = pad.GetNetCode()
    p = pad.GetPosition()
    px, py = tomm(p.x), tomm(p.y)
    for r in (1.05, 1.35, 1.7, 2.1, 2.6, 3.2):
        for k in range(24):
            a = math.radians(15.0 * k)
            x, y = px + r * math.cos(a), py + r * math.sin(a)
            if not obs.via_clear(x, y, net, 0.35, (pad,)):
                continue
            if not obs.clear(px, py, x, y, pcbnew.F_Cu, net,
                             STUB_W / 2.0, (pad,)):
                continue
            v = new_via(board, x, y, net)
            obs.add_via(v)
            t = new_track(board, (px, py), (x, y), pcbnew.F_Cu, net, STUB_W)
            obs.add_track(t)
            tracks.extend([v, t])
            return True
    return False


def plane_side(items):
    """True when this connection is just a pad wanting its plane."""
    return (any(isinstance(i, pcbnew.ZONE) for i in items)
            or any(isinstance(i, pcbnew.PAD) and i.GetNetname() in PLANE_NETS
                   for i in items))


def unrouted(board, drc):
    with open(drc) as fh:
        d = json.load(fh)
    return d.get("unconnected_items", [])


def net_width(board, netcode):
    net = board.FindNet(netcode)
    try:
        w = tomm(net.GetNetClass().GetTrackWidth())
    except Exception:
        w = 0.0
    return max(0.3, w)


def main():
    """`fixup.py cut` deletes copper; `fixup.py` (default) adds it.

    They have to be separate runs.  `pcbnew`'s python bindings stop handing
    out usable wrappers once anything has been removed from the board in the
    same process, so a pass that removes has to end at the save.
    """
    mode = sys.argv[1] if len(sys.argv) > 1 else "route"
    drc = os.path.join(PROJ, "build", "drc.json")
    board = pcbnew.LoadBoard(PCB)
    obs = Obstacles(board)
    tracks = [t for t in board.GetTracks()]
    PADS[:] = obs.fp_pads
    ZONES[:] = list(board.Zones())

    if mode == "rip":
        ref = sys.argv[2]
        rad = float(sys.argv[3]) if len(sys.argv) > 3 else 2.6
        only = set(sys.argv[4:])
        fp = board.FindFootprintByReference(ref)
        nets = set(p.GetNetCode() for p in fp.Pads()
                   if not only or p.GetNetname() in only)
        c = fp.GetPosition()
        cx, cy = tomm(c.x), tomm(c.y)

        def inside(x, y):
            return abs(x - cx) <= rad and abs(y - cy) <= rad

        drop = []
        for t in tracks:
            if t.GetNetCode() not in nets:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                q = t.GetPosition()
                if inside(tomm(q.x), tomm(q.y)):
                    drop.append(t)
                continue
            a, b = t.GetStart(), t.GetEnd()
            if inside(tomm(a.x), tomm(a.y)) and inside(tomm(b.x),
                                                       tomm(b.y)):
                drop.append(t)
        print("rip        %d tracks and vias of %s removed within %.1f mm"
              % (len(drop), ref, rad))
        for t in drop:
            board.Remove(t)
    elif mode == "cut":
        dangling = set()
        with open(drc) as fh:
            for v in json.load(fh).get("violations", []):
                if v["type"] == "via_dangling":
                    dangling.update(i["uuid"] for i in v["items"])
        fixed, drop_vias = restub(board, obs, tracks, dangling)
        print("stubs      %d power pads re-tied to their plane via, "
              "%d stranded vias to remove" % (fixed, len(drop_vias)))
        junk = set()
        with open(drc) as fh:
            rep = json.load(fh)
        for v in rep.get("violations", []):
            if v["type"] in ("holes_co_located", "hole_to_hole"):
                # Keep the first item - it is the pad, or the via that was
                # there first - and drop whatever landed on top of it.
                junk.update(i["uuid"] for i in v["items"][1:])
        # A track too short to be anything but a missed landing.
        for v in rep.get("unconnected_items", []):
            for i in v["items"]:
                d = i.get("description", "")
                if d.startswith("Track ") and ", length " in d:
                    try:
                        n = float(d.rsplit(", length ", 1)[1].split()[0])
                    except ValueError:
                        continue
                    if n < 0.6:
                        junk.add(i["uuid"])
        flagged = set()
        for v in rep.get("violations", []):
            if v["type"] == "track_dangling":
                flagged.update(i["uuid"] for i in v["items"])
        dang = [t for t in tracks if t.m_Uuid.AsString() in flagged]
        trimmed, drop_tails = trim_dangling(board, tracks, dang)
        print("tails      %d dangling ends trimmed back (%s mm), %d dropped"
              % (len(trimmed), ", ".join(str(x) for x in trimmed) or "-",
                 len(drop_tails)))
        junk -= flagged
        drop_junk = [t for t in tracks if t.m_Uuid.AsString() in junk]
        drop_junk += drop_tails
        print("junk       %d dangling stubs and duplicate vias removed"
              % len(drop_junk))
        for t in drop_junk:
            tracks.remove(t)
        drop_gnd = []
        if "--thin" in sys.argv:
            # One-shot, and only straight after an autoroute: it cannot tell
            # a plane tap it should keep from routing it should drop, so a
            # second run would start eating the taps the route pass made.
            drop_gnd, mm_ = thin_ground(board, tracks)
            print("ground     %d routed ground segments dropped for the "
                  "pour (%.0f mm of track)" % (len(drop_gnd), mm_))
        n = widen_slivers(tracks)
        print("slivers    %d track%s widened to the %.2f mm minimum"
              % (n, "" if n == 1 else "s", MIN_W))
        for item in drop_vias + drop_gnd + drop_junk:
            board.Remove(item)
    else:
        done = failed = 0
        pending = []
        for u in unrouted(board, drc):
            items = [find_item(board, tracks, it["uuid"])
                     for it in u["items"]]
            items = [i for i in items if i is not None]
            if len(items) != 2:
                failed += 1
                continue
            pending.append((u, items))
        # Signals first.  A ground pad only ever needs a via, and it will
        # take whatever room is left; a signal escaping a fine-pitch package
        # has one corridor and loses it to the first ground stub that lands
        # in the way.
        first = 0 if os.environ.get("PLANE_FIRST") else 1
        urgent = set(n for n in os.environ.get("ROUTE_FIRST", "").split(",")
                     if n)

        def order(p):
            nets = set(i.GetNetname() for i in p[1])
            return (0 if nets & urgent else 1,
                    first if plane_side(p[1]) else 1 - first)

        pending.sort(key=order)
        for u, items in pending:
            # A plane net is repaired by giving the stranded side a via,
            # never by routing it across the board to another pad on the
            # same net.  Try the track end first: when one side is a track
            # it is the island - a couple of pads bridged to each other and
            # to nothing else - and the pad on the other side is usually
            # already connected, so tapping that would change nothing.
            cands = [i for i in items
                     if i.GetNetname() in PLANE_NETS
                     and isinstance(i, (pcbnew.PAD, pcbnew.PCB_TRACK))]
            cands.sort(key=lambda i: 0 if isinstance(i, pcbnew.PCB_TRACK)
                       else 1)
            if cands and isinstance(cands[0], pcbnew.PCB_TRACK):
                cands = cands[:1]
            if cands:
                hit = False
                for q in cands:
                    made = []
                    for w, clr, vd, vdr in ((MIN_W, CLR, 0.7, 0.35),
                                            (MIN_W, MIN_CLR, 0.6, 0.3)):
                        made = maze.route_to_via(board, q, w, clr, 8.0,
                                                 vd, vdr, obs.fp_pads,
                                                 tracks)
                        if made:
                            break
                    if made:
                        tracks.extend(made)
                        obs.rebuild(tracks)
                        hit = True
                        break
                    if isinstance(q, pcbnew.PAD) and \
                            plane_tap(board, obs, q, tracks):
                        obs.rebuild(tracks)
                        hit = True
                        break
                if hit:
                    done += 1
                    continue
                # No room for a via anywhere near either end.  If both ends
                # are pads - two ground pins side by side on a fine-pitch
                # package - a direct hop between them is still legal, and
                # it is all that is missing.
            if any(isinstance(i, pcbnew.ZONE) for i in items):
                failed += 1
                print("   !! still open: %s <-> %s"
                      % (u["items"][0]["description"],
                         u["items"][1]["description"]))
                continue
            a_item, b_item = items
            netcode = a_item.GetNetCode()
            width = net_width(board, netcode)
            placed = ""
            # Loosen one notch at a time: full width first, then the board
            # minimum, then the board minimum clearance and a small via,
            # which is what it takes to escape a 0.5 mm pitch package.
            for w, clr, margin, vd, vdr in (
                    (width, CLR, 9.0, 0.7, 0.35),
                    (width, CLR, 20.0, 0.7, 0.35),
                    (MIN_W, CLR, 20.0, 0.7, 0.35),
                    (MIN_W, MIN_CLR, 20.0, 0.6, 0.3),
                    (MIN_W, MIN_CLR, 45.0, 0.6, 0.3)):
                made = maze.route(board, a_item, b_item, w, clr, margin,
                                  vd, vdr, obs.fp_pads, tracks)
                if made:
                    tracks.extend(made)
                    placed = "maze %.2f mm" % w
                    break
            if placed:
                obs.rebuild(tracks)
                done += 1
            else:
                failed += 1
                print("   !! still open: %s <-> %s"
                      % (u["items"][0]["description"],
                         u["items"][1]["description"]))
        print("hand route %d connection%s closed, %d left for the router"
              % (done, "" if done == 1 else "s", failed))

    stamp = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(PCB, os.path.join(
        BACKUPS, "8051_DevBoard_V2-prefixup-%s.kicad_pcb" % stamp))
    pcbnew.SaveBoard(PCB, board)
    nz = fill_zones(PCB, PRO)
    print("zones      %d refilled" % nz)
    print("saved      8051_DevBoard_V2.kicad_pcb")


if __name__ == "__main__":
    main()
