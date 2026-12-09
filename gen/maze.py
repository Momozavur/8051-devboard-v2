#!/usr/bin/env python3
"""A small two-layer maze router.

The autorouter leaves a handful of connections behind - usually an escape out
of a fine-pitch package, or a pad it painted itself away from.  This closes
them the way a person would: rasterise everything that is already on the two
outer layers, then walk a grid from one end to the other, hopping sides
through a via where it has to.  Inner layers are solid planes, so the router
only ever works on F.Cu and B.Cu and lets the plane clearance look after
itself when the zones are refilled.
"""
import heapq
import math

import pcbnew

G = 0.1                 # mm, grid pitch
MARGIN = 9.0            # mm, how far outside the two ends we may wander
VIA_COST = 1.6          # mm of track a layer change is worth
DIAG = math.sqrt(2.0)


def tomm(v):
    return v / 1e6


def _mm(v):
    return pcbnew.FromMM(v)


class Grid(object):
    def __init__(self, board, net, x0, y0, x1, y1, width, clr,
                 via_dia=0.7, skip=(), pads=None, tracks=None):
        self.net = net
        self.w2 = width / 2.0
        # A hair more than the rule asks for: the grid is 0.1 mm and KiCad
        # measures against the polygonised pad, so a track sitting exactly
        # on the limit reports a micron short.
        self.clr = clr + 0.01
        self.via_r = via_dia / 2.0
        # Snap the grid to absolute 0.1 mm so pad centres land on a node;
        # fine-pitch escapes live or die by a few microns of slack.
        x0 = math.floor(x0 / G) * G
        y0 = math.floor(y0 / G) * G
        self.x0, self.y0 = x0, y0
        self.nx = int((x1 - x0) / G) + 1
        self.ny = int((y1 - y0) / G) + 1
        n = self.nx * self.ny
        self.block = {pcbnew.F_Cu: bytearray(n), pcbnew.B_Cu: bytearray(n)}
        self.viablock = bytearray(n)
        self._fill(board, skip, pads, tracks)

    # ---- raster helpers -------------------------------------------------
    def idx(self, ix, iy):
        return iy * self.nx + ix

    def cell(self, x, y):
        return (int(round((x - self.x0) / G)),
                int(round((y - self.y0) / G)))

    def pos(self, ix, iy):
        return (self.x0 + ix * G, self.y0 + iy * G)

    def _stamp_box(self, mask, x0, y0, x1, y1, grow):
        # A cell is blocked when its centre is inside the grown box - round
        # inwards, not outwards.  Rounding the other way quietly inflates
        # every pad by another 0.1 mm, which is the whole of the slack
        # between two pads on a 0.5 mm pitch.
        eps = 1e-9
        ix0 = max(0, int(math.ceil((x0 - grow - self.x0) / G - eps)))
        ix1 = min(self.nx - 1, int(math.floor((x1 + grow - self.x0) / G
                                              + eps)))
        iy0 = max(0, int(math.ceil((y0 - grow - self.y0) / G - eps)))
        iy1 = min(self.ny - 1, int(math.floor((y1 + grow - self.y0) / G
                                              + eps)))
        for iy in range(iy0, iy1 + 1):
            base = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                mask[base + ix] = 1

    def _stamp_pad(self, masks, pad, x0, y0, x1, y1, grow):
        """Block the cells a pad really covers, not the cells its bounding
        box covers.  A 2.54 mm header pad is round: the gap between two of
        them is 0.84 mm, which a 0.2 mm track clears, but the gap between
        their bounding boxes is nothing at all."""
        ix0 = max(0, int(math.ceil((x0 - grow - self.x0) / G)))
        ix1 = min(self.nx - 1, int(math.floor((x1 + grow - self.x0) / G)))
        iy0 = max(0, int(math.ceil((y0 - grow - self.y0) / G)))
        iy1 = min(self.ny - 1, int(math.floor((y1 + grow - self.y0) / G)))
        acc = int(round(grow * 1e6))
        for iy in range(iy0, iy1 + 1):
            py = int(round((self.y0 + iy * G) * 1e6))
            base = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                px = int(round((self.x0 + ix * G) * 1e6))
                if pad.HitTest(pcbnew.VECTOR2I(px, py), acc):
                    for m in masks:
                        m[base + ix] = 1

    def _stamp_seg(self, mask, ax, ay, bx, by, grow):
        ix0 = max(0, int(math.floor((min(ax, bx) - grow - self.x0) / G)))
        ix1 = min(self.nx - 1,
                  int(math.ceil((max(ax, bx) + grow - self.x0) / G)))
        iy0 = max(0, int(math.floor((min(ay, by) - grow - self.y0) / G)))
        iy1 = min(self.ny - 1,
                  int(math.ceil((max(ay, by) + grow - self.y0) / G)))
        vx, vy = bx - ax, by - ay
        L = vx * vx + vy * vy
        g2 = grow * grow
        for iy in range(iy0, iy1 + 1):
            py = self.y0 + iy * G
            base = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                px = self.x0 + ix * G
                if L <= 0:
                    d2 = (px - ax) ** 2 + (py - ay) ** 2
                else:
                    t = ((px - ax) * vx + (py - ay) * vy) / L
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                    d2 = (px - ax - t * vx) ** 2 + (py - ay - t * vy) ** 2
                if d2 <= g2:
                    mask[base + ix] = 1

    # ---- board -> raster ------------------------------------------------
    def _fill(self, board, skip, pads=None, tracks=None):
        X0, Y0 = self.x0, self.y0
        # Nothing may stray outside the board outline.
        eb = board.GetBoardEdgesBoundingBox()
        ex0, ey0 = tomm(eb.GetLeft()), tomm(eb.GetTop())
        ex1, ey1 = tomm(eb.GetRight()), tomm(eb.GetBottom())
        keep = self.w2 + 0.5
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
            m = self.block[lay]
            for iy in range(self.ny):
                y = self.y0 + iy * G
                base = iy * self.nx
                for ix in range(self.nx):
                    x = self.x0 + ix * G
                    if not (ex0 + keep < x < ex1 - keep
                            and ey0 + keep < y < ey1 - keep):
                        m[base + ix] = 1
                        self.viablock[base + ix] = 1
        X1 = X0 + (self.nx - 1) * G
        Y1 = Y0 + (self.ny - 1) * G

        def near(x0, y0, x1, y1, pad=4.0):
            return not (x1 < X0 - pad or x0 > X1 + pad
                        or y1 < Y0 - pad or y0 > Y1 + pad)

        if pads is None:
            pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
        if tracks is None:
            tracks = list(board.GetTracks())
        for p in pads:
            bb = p.GetBoundingBox()
            x0, y0 = tomm(bb.GetLeft()), tomm(bb.GetTop())
            x1, y1 = tomm(bb.GetRight()), tomm(bb.GetBottom())
            if not near(x0, y0, x1, y1):
                continue
            # A via cannot share a hole with a through-hole pad, whatever
            # the net - so this one is stamped before the same-net skip.
            if tomm(p.GetDrillSizeX()) > 0:
                self._stamp_pad([self.viablock], p, x0, y0, x1, y1,
                                self.via_r + self.clr)
            if True:
                if p.GetNetCode() == self.net or p in skip:
                    continue
                lays = [self.block[lay] for lay in
                        (pcbnew.F_Cu, pcbnew.B_Cu) if p.IsOnLayer(lay)]
                if lays:
                    self._stamp_pad(lays, p, x0, y0, x1, y1,
                                    self.w2 + self.clr)
                self._stamp_pad([self.viablock], p, x0, y0, x1, y1,
                                self.via_r + self.clr)

        for t in tracks:
            if t.Type() == pcbnew.PCB_VIA_T:
                # Two vias may not share a hole even on the same net, so
                # this test runs before the same-net short circuit below.
                q = t.GetPosition()
                self._stamp_seg(self.viablock, tomm(q.x), tomm(q.y),
                                tomm(q.x), tomm(q.y),
                                tomm(t.GetWidth(pcbnew.F_Cu)) / 2.0
                                + self.via_r + self.clr)
            if t.GetNetCode() == self.net or t in skip:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                x, y = tomm(p.x), tomm(p.y)
                r = tomm(t.GetWidth(pcbnew.F_Cu)) / 2.0
                if not near(x, y, x, y):
                    continue
                for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
                    self._stamp_seg(self.block[lay], x, y, x, y,
                                    r + self.w2 + self.clr)
                self._stamp_seg(self.viablock, x, y, x, y,
                                r + self.via_r + self.clr)
            else:
                lay = t.GetLayer()
                if lay not in self.block:
                    continue
                a, b = t.GetStart(), t.GetEnd()
                ax, ay, bx, by = tomm(a.x), tomm(a.y), tomm(b.x), tomm(b.y)
                if not near(min(ax, bx), min(ay, by),
                            max(ax, bx), max(ay, by)):
                    continue
                hw = tomm(t.GetWidth()) / 2.0
                self._stamp_seg(self.block[lay], ax, ay, bx, by,
                                hw + self.w2 + self.clr)
                self._stamp_seg(self.viablock, ax, ay, bx, by,
                                hw + self.via_r + self.clr)

    # ---- search ---------------------------------------------------------
    def search(self, starts, goals, goal_pts):
        """starts/goals are sets of (ix, iy, layer).  Returns a node path."""
        block = self.block
        nx, ny = self.nx, self.ny
        goal = set(goals)
        if not goal:
            return None
        dist = {}
        prev = {}
        heap = []

        def h(ix, iy):
            if not goal_pts:                 # plain Dijkstra: nearest goal
                return 0.0
            x, y = self.pos(ix, iy)
            return min(math.hypot(x - gx, y - gy) for gx, gy in goal_pts)

        for ix, iy, lay in starts:
            if not (0 <= ix < nx and 0 <= iy < ny):
                continue
            k = (ix, iy, lay)
            dist[k] = 0.0
            heapq.heappush(heap, (h(ix, iy), 0.0, k))
        steps = [(1, 0, G), (-1, 0, G), (0, 1, G), (0, -1, G),
                 (1, 1, G * DIAG), (1, -1, G * DIAG),
                 (-1, 1, G * DIAG), (-1, -1, G * DIAG)]
        other = {pcbnew.F_Cu: pcbnew.B_Cu, pcbnew.B_Cu: pcbnew.F_Cu}
        while heap:
            _f, g, k = heapq.heappop(heap)
            if g > dist.get(k, 1e18):
                continue
            if k in goal:
                path = [k]
                while k in prev:
                    k = prev[k]
                    path.append(k)
                path.reverse()
                return path
            ix, iy, lay = k
            m = block[lay]
            for dx, dy, cost in steps:
                jx, jy = ix + dx, iy + dy
                if not (0 <= jx < nx and 0 <= jy < ny):
                    continue
                j = (jx, jy, lay)
                if m[jy * nx + jx] and j not in goal:
                    continue
                ng = g + cost
                if ng < dist.get(j, 1e18) - 1e-9:
                    dist[j] = ng
                    prev[j] = k
                    heapq.heappush(heap, (ng + h(jx, jy), ng, j))
            if not self.viablock[iy * nx + ix]:
                j = (ix, iy, other[lay])
                ng = g + VIA_COST
                if ng < dist.get(j, 1e18) - 1e-9:
                    dist[j] = ng
                    prev[j] = k
                    heapq.heappush(heap, (ng + h(ix, iy), ng, j))
        return None


def _pad_cells(grid, pad, layers):
    """Grid cells that actually sit on a pad's copper, per layer."""
    out, pts = [], []
    bb = pad.GetBoundingBox()
    x0, y0 = tomm(bb.GetLeft()), tomm(bb.GetTop())
    x1, y1 = tomm(bb.GetRight()), tomm(bb.GetBottom())
    ix0, iy0 = grid.cell(x0, y0)
    ix1, iy1 = grid.cell(x1, y1)
    inside = []
    for iy in range(min(iy0, iy1), max(iy0, iy1) + 1):
        for ix in range(min(ix0, ix1), max(ix0, ix1) + 1):
            if not (0 <= ix < grid.nx and 0 <= iy < grid.ny):
                continue
            x, y = grid.pos(ix, iy)
            if pad.HitTest(pcbnew.VECTOR2I(int(round(x * 1e6)),
                                           int(round(y * 1e6))), 0):
                inside.append((ix, iy))
    if not inside:
        p = pad.GetPosition()
        ix, iy = grid.cell(tomm(p.x), tomm(p.y))
        if 0 <= ix < grid.nx and 0 <= iy < grid.ny:
            inside.append((ix, iy))
    for lay in layers:
        if not pad.IsOnLayer(lay):
            continue
        for ix, iy in inside:
            out.append((ix, iy, lay))
            pts.append(grid.pos(ix, iy))
    return out, pts


def _track_cells(grid, t):
    out, pts = [], []
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        ix, iy = grid.cell(tomm(p.x), tomm(p.y))
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
            out.append((ix, iy, lay))
        pts.append(grid.pos(ix, iy))
        return out, pts
    lay = t.GetLayer()
    a, b = t.GetStart(), t.GetEnd()
    ax, ay, bx, by = tomm(a.x), tomm(a.y), tomm(b.x), tomm(b.y)
    L = math.hypot(bx - ax, by - ay)
    n = max(1, int(L / G))
    for i in range(n + 1):
        u = float(i) / n
        x, y = ax + (bx - ax) * u, ay + (by - ay) * u
        ix, iy = grid.cell(x, y)
        if 0 <= ix < grid.nx and 0 <= iy < grid.ny:
            out.append((ix, iy, lay))
            pts.append((x, y))
    return out, pts


def _bbox(item):
    if isinstance(item, pcbnew.PAD):
        bb = item.GetBoundingBox()
        return (tomm(bb.GetLeft()), tomm(bb.GetTop()),
                tomm(bb.GetRight()), tomm(bb.GetBottom()))
    if isinstance(item, pcbnew.PCB_VIA):
        p = item.GetPosition()
        return (tomm(p.x), tomm(p.y), tomm(p.x), tomm(p.y))
    a, b = item.GetStart(), item.GetEnd()
    return (min(tomm(a.x), tomm(b.x)), min(tomm(a.y), tomm(b.y)),
            max(tomm(a.x), tomm(b.x)), max(tomm(a.y), tomm(b.y)))


def _cells(grid, item):
    if isinstance(item, pcbnew.PAD):
        return _pad_cells(grid, item, (pcbnew.F_Cu, pcbnew.B_Cu))
    return _track_cells(grid, item)


def emit(board, grid, path, net, width, made, via_dia=0.7,
         via_drill=0.35):
    """Turn a node path into tracks and vias, merging collinear runs."""
    runs = []
    cur = [path[0]]
    for k in path[1:]:
        if k[2] != cur[-1][2]:
            runs.append(cur)
            cur = [k]
        else:
            cur.append(k)
    runs.append(cur)
    for i, run in enumerate(runs):
        if i:
            ix, iy, _ = run[0]
            x, y = grid.pos(ix, iy)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(_mm(x), _mm(y)))
            v.SetWidth(_mm(via_dia))
            v.SetDrill(_mm(via_drill))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNetCode(net)
            board.Add(v)
            made.append(v)
        pts = [run[0]]
        for j in range(1, len(run) - 1):
            ax, ay, _ = run[j - 1]
            bx, by, _ = run[j]
            cx, cy, _ = run[j + 1]
            if (bx - ax, by - ay) != (cx - bx, cy - by):
                pts.append(run[j])
        if len(run) > 1:
            pts.append(run[-1])
        lay = run[0][2]
        for a, b in zip(pts, pts[1:]):
            p0 = grid.pos(a[0], a[1])
            p1 = grid.pos(b[0], b[1])
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(_mm(p0[0]), _mm(p0[1])))
            t.SetEnd(pcbnew.VECTOR2I(_mm(p1[0]), _mm(p1[1])))
            t.SetLayer(lay)
            t.SetWidth(_mm(width))
            t.SetNetCode(net)
            board.Add(t)
            made.append(t)


def route_to_via(board, pad, width=0.3, clr=0.2, margin=6.0,
                 via_dia=0.7, via_drill=0.35, pads=None, tracks=None):
    """Walk a pad out to the nearest spot that will take a via.

    This is the repair for a pad on a plane net that the pour cannot reach.
    Routing it to some distant via of the same net would work electrically,
    but the track then lies across the escape corridor of everything else in
    the package - which is exactly how the fine-pitch parts got fenced in the
    first time.  The shortest hop to a legal via site is what a person would
    draw, and it is what the plane is for.
    """
    net = pad.GetNetCode()
    x0, y0, x1, y1 = _bbox(pad)
    grid = Grid(board, net, x0 - margin, y0 - margin, x1 + margin,
                y1 + margin, width, clr, via_dia=via_dia, skip=(pad,),
                pads=pads, tracks=tracks)
    starts, _sp = _cells(grid, pad)
    if not starts:
        return []
    own = set((ix, iy) for ix, iy, _l in starts)
    goals = []
    for iy in range(grid.ny):
        for ix in range(grid.nx):
            if grid.viablock[iy * grid.nx + ix] or (ix, iy) in own:
                continue
            for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
                if not grid.block[lay][iy * grid.nx + ix]:
                    goals.append((ix, iy, lay))
    if not goals:
        return []
    path = grid.search(starts, goals, None)
    if not path:
        return []
    made = []
    emit(board, grid, path, net, width, made, via_dia, via_drill)
    ix, iy, _lay = path[-1]
    x, y = grid.pos(ix, iy)
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(_mm(x), _mm(y)))
    v.SetWidth(_mm(via_dia))
    v.SetDrill(_mm(via_drill))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNetCode(net)
    board.Add(v)
    made.append(v)
    return made


def route(board, a_item, b_item, width=0.3, clr=0.2, margin=MARGIN,
          via_dia=0.7, via_drill=0.35, pads=None, tracks=None):
    """Route a_item to b_item.  Returns a list of new board items, or []."""
    net = a_item.GetNetCode()
    ax0, ay0, ax1, ay1 = _bbox(a_item)
    bx0, by0, bx1, by1 = _bbox(b_item)
    x0 = min(ax0, bx0) - margin
    y0 = min(ay0, by0) - margin
    x1 = max(ax1, bx1) + margin
    y1 = max(ay1, by1) + margin
    grid = Grid(board, net, x0, y0, x1, y1, width, clr,
                via_dia=via_dia, skip=(a_item, b_item),
                pads=pads, tracks=tracks)
    starts, _sp = _cells(grid, a_item)
    goals, gpts = _cells(grid, b_item)
    if not starts or not goals:
        return []
    path = grid.search(starts, goals, gpts or [(x1, y1)])
    if not path:
        return []
    made = []
    emit(board, grid, path, net, width, made, via_dia, via_drill)
    return made
