"""Board-building helpers on top of KiCad's pcbnew Python API.

Run with KiCad's bundled interpreter:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""
import os
import pcbnew

SHARE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mm(v):
    return pcbnew.FromMM(float(v))


def vec(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def tomm(v):
    return pcbnew.ToMM(v)


def libdir(lib):
    d = os.path.join(SHARE, lib + ".pretty")
    if os.path.isdir(d):
        return d
    return os.path.join(PROJ, "libs", lib + ".pretty")


class Board(object):
    """A board under construction, in board-relative millimetres.

    All public coordinates are relative to the board's top-left corner; the
    class adds the page offset so the outline sits sensibly on the sheet.
    """

    def __init__(self, width, height, origin=(30.0, 30.0)):
        self.w, self.h = float(width), float(height)
        self.ox, self.oy = origin
        self.b = pcbnew.CreateEmptyBoard()
        self.fps = {}          # ref -> FOOTPRINT
        self.nets = {}         # name -> NETINFO_ITEM
        self._cache = {}

    # ---------------------------------------------------------------- misc
    def abs(self, x, y):
        return vec(self.ox + x, self.oy + y)

    def _load(self, fpid):
        lib, name = fpid.split(":", 1)
        if fpid not in self._cache:
            fp = pcbnew.FootprintLoad(libdir(lib), name)
            if fp is None:
                raise IOError("footprint not found: " + fpid)
            self._cache[fpid] = fp
        dup = pcbnew.Cast_to_FOOTPRINT(self._cache[fpid].Duplicate(True))
        # FootprintLoad() returns the part with a bare item name; the symbol
        # names it "lib:name", and DRC's schematic-parity check compares the
        # two as strings.
        dup.SetFPID(pcbnew.LIB_ID(lib, name))
        return dup

    # ------------------------------------------------------------- footprints
    def add(self, ref, fpid, value="", path=""):
        fp = self._load(fpid)
        fp.SetReference(ref)
        if value:
            fp.SetValue(value)
        if path:
            fp.SetPath(pcbnew.KIID_PATH(path))
        self.b.Add(fp)
        self.fps[ref] = fp
        return fp

    def bbox(self, ref):
        """Courtyard bbox in board-relative mm as (x0, y0, x1, y1)."""
        fp = self.fps[ref]
        poly = fp.GetCourtyard(pcbnew.F_CrtYd)
        if poly.OutlineCount() == 0:
            poly = fp.GetCourtyard(pcbnew.B_CrtYd)
        bb = poly.BBox() if poly.OutlineCount() else fp.GetBoundingBox(False, False)
        return (tomm(bb.GetLeft()) - self.ox, tomm(bb.GetTop()) - self.oy,
                tomm(bb.GetRight()) - self.ox, tomm(bb.GetBottom()) - self.oy)

    def size(self, ref):
        x0, y0, x1, y1 = self.bbox(ref)
        return (x1 - x0, y1 - y0)

    def put(self, ref, x, y, rot=0):
        """Place by footprint origin."""
        fp = self.fps[ref]
        fp.SetOrientationDegrees(float(rot))
        fp.SetPosition(self.abs(x, y))
        return fp

    def put_c(self, ref, cx, cy, rot=0):
        """Place by courtyard centre - the useful one for tidy module layout."""
        fp = self.fps[ref]
        fp.SetOrientationDegrees(float(rot))
        fp.SetPosition(self.abs(0, 0))
        x0, y0, x1, y1 = self.bbox(ref)
        fp.SetPosition(self.abs(cx - (x0 + x1) / 2.0, cy - (y0 + y1) / 2.0))
        return fp

    def put_edge(self, ref, side, along, rot=0, inset=0.0):
        """Place flush against a board edge: side in 'LRTB', `along` is the
        courtyard centre on the other axis."""
        fp = self.fps[ref]
        fp.SetOrientationDegrees(float(rot))
        fp.SetPosition(self.abs(0, 0))
        x0, y0, x1, y1 = self.bbox(ref)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if side == "L":
            self.put_c(ref, (x1 - x0) / 2.0 + inset, along, rot)
        elif side == "R":
            self.put_c(ref, self.w - (x1 - x0) / 2.0 - inset, along, rot)
        elif side == "T":
            self.put_c(ref, along, (y1 - y0) / 2.0 + inset, rot)
        else:
            self.put_c(ref, along, self.h - (y1 - y0) / 2.0 - inset, rot)
        return fp

    def row(self, refs, x0, y, pitch, rot=0):
        for i, r in enumerate(refs):
            self.put_c(r, x0 + i * pitch, y, rot)

    def col(self, refs, x, y0, pitch, rot=0):
        for i, r in enumerate(refs):
            self.put_c(r, x, y0 + i * pitch, rot)

    # ------------------------------------------------------------------ nets
    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def connect(self, netmap):
        """netmap: {net name: [(ref, pad), ...]}."""
        missing = []
        for name, nodes in netmap.items():
            n = self.net(name)
            quiet = name.startswith("unconnected-")
            for ref, padname in nodes:
                fp = self.fps.get(ref)
                if fp is None:
                    missing.append("%s.%s (no footprint)" % (ref, padname))
                    continue
                # A thermal pad is several pads sharing one number (the
                # land plus its via array); every one of them has to carry
                # the net or DRC sees the untagged copies as a short.
                hit = 0
                for pad in fp.Pads():
                    if pad.GetNumber() == str(padname):
                        pad.SetNet(n)
                        hit += 1
                if not hit and not quiet:
                    missing.append("%s.%s (no pad)" % (ref, padname))
        return missing

    # -------------------------------------------------------------- graphics
    def seg(self, p0, p1, layer, width=0.15):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.abs(*p0))
        s.SetEnd(self.abs(*p1))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        self.b.Add(s)
        return s

    def rect(self, p0, p1, layer, width=0.15):
        (x0, y0), (x1, y1) = p0, p1
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                     ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.seg(a, b, layer, width)

    def circle(self, c, r, layer, width=0.15):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(self.abs(*c))
        s.SetEnd(self.abs(c[0] + r, c[1]))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        self.b.Add(s)
        return s

    def text(self, txt, p, layer=None, size=1.2, thick=0.2, rot=0,
             hjust=0, vjust=0, mirror=False, bold=False):
        layer = pcbnew.F_SilkS if layer is None else layer
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(txt)
        t.SetPosition(self.abs(*p))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(thick))
        t.SetTextAngleDegrees(float(rot))
        t.SetBold(bold)
        t.SetHorizJustify(hjust)    # -1 left, 0 centre, 1 right
        t.SetVertJustify(vjust)
        t.SetMirrored(mirror)
        self.b.Add(t)
        return t

    def outline(self, radius=3.0):
        """Rounded rectangle on Edge.Cuts."""
        w, h, r = self.w, self.h, radius
        self.seg((r, 0), (w - r, 0), pcbnew.Edge_Cuts, 0.1)
        self.seg((w, r), (w, h - r), pcbnew.Edge_Cuts, 0.1)
        self.seg((w - r, h), (r, h), pcbnew.Edge_Cuts, 0.1)
        self.seg((0, h - r), (0, r), pcbnew.Edge_Cuts, 0.1)
        for cx, cy, a0 in ((r, r, 180.0), (w - r, r, 270.0),
                           (w - r, h - r, 0.0), (r, h - r, 90.0)):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_ARC)
            import math
            a1 = a0 + 90.0
            s.SetCenter(self.abs(cx, cy))
            s.SetStart(self.abs(cx + r * math.cos(math.radians(a0)),
                                cy + r * math.sin(math.radians(a0))))
            s.SetEnd(self.abs(cx + r * math.cos(math.radians(a1)),
                              cy + r * math.sin(math.radians(a1))))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.1))
            self.b.Add(s)

    # ----------------------------------------------------------- stackup
    def four_layer(self):
        """Switch the board to F / In1 / In2 / B and name the inner pair.

        In1 is a solid ground plane and In2 a solid +5 V plane, so the two
        signal layers never have to carry a rail more than the length of a
        via.  A 300 x 265 mm board with 190 ground pads on it is not a
        two-layer board; the extra two laminations are the cheapest fix
        available and every fab quotes 4-layer 1.6 mm as a stock process.
        """
        ls = self.b.GetEnabledLayers()
        ls.AddLayer(pcbnew.In1_Cu)
        ls.AddLayer(pcbnew.In2_Cu)
        self.b.SetEnabledLayers(ls)
        self.b.SetCopperLayerCount(4)
        self.b.GetDesignSettings().SetCopperLayerCount(4)
        self.b.SetLayerName(pcbnew.In1_Cu, "In1.Cu")
        self.b.SetLayerName(pcbnew.In2_Cu, "In2.Cu")
        for lay in (pcbnew.In1_Cu, pcbnew.In2_Cu):
            self.b.SetLayerType(lay, pcbnew.LT_POWER)

    # -------------------------------------------------------------- zones
    def zone(self, netname, layer, poly, priority=0, name="",
             clearance=0.25, min_width=0.25, thermal=True,
             thermal_gap=0.3, spoke=0.4, hatch=False):
        """A copper zone from a list of (x, y) board-relative corners."""
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNetCode(self.net(netname).GetNetCode())
        z.SetAssignedPriority(priority)
        if name:
            z.SetZoneName(name)
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(min_width))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal
                           else pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(mm(thermal_gap))
        z.SetThermalReliefSpokeWidth(mm(spoke))
        # A plane island with nothing on it is not copper, it is an antenna.
        # KiCad removes them on every refill, so one that becomes useful once
        # the router has dropped a via into it comes back by itself.
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if hatch:
            z.SetBorderDisplayStyle(pcbnew.ZONE_BORDER_DISPLAY_STYLE_DIAGONAL_EDGE,
                                    mm(0.5), True)
        out = z.Outline()
        out.NewOutline()
        for x, y in poly:
            out.Append(int(mm(self.ox + x)), int(mm(self.oy + y)))
        z.SetIsFilled(False)
        self.b.Add(z)
        return z

    def rule_area(self, poly, layers, name="", no_pour=True,
                  no_tracks=False, no_vias=False):
        """A keepout / rule area over a list of copper layers."""
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        for lay in layers:
            ls.AddLayer(lay)
        z.SetLayerSet(ls)
        z.SetDoNotAllowZoneFills(no_pour)
        z.SetDoNotAllowTracks(no_tracks)
        z.SetDoNotAllowVias(no_vias)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        if name:
            z.SetZoneName(name)
        out = z.Outline()
        out.NewOutline()
        for x, y in poly:
            out.Append(int(mm(self.ox + x)), int(mm(self.oy + y)))
        self.b.Add(z)
        return z

    def rounded_rect_poly(self, x0, y0, x1, y1, r=3.0, seg=8):
        """Corner list for a rounded rectangle, same shape as the outline."""
        import math
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90.0), (x1 - r, y1 - r, 0.0),
                           (x0 + r, y1 - r, 90.0), (x0 + r, y0 + r, 180.0)):
            for i in range(seg + 1):
                a = math.radians(a0 + 90.0 * i / seg)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts



    def track(self, p0, p1, layer, netname, width=0.3):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(self.abs(*p0))
        t.SetEnd(self.abs(*p1))
        t.SetLayer(layer)
        t.SetWidth(mm(width))
        t.SetNetCode(self.net(netname).GetNetCode())
        self.b.Add(t)
        return t

    def via(self, x, y, netname, diameter=0.7, drill=0.35,
            top=None, bottom=None):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(self.abs(x, y))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetWidth(mm(diameter))
        v.SetDrill(mm(drill))
        v.SetLayerPair(top if top is not None else pcbnew.F_Cu,
                       bottom if bottom is not None else pcbnew.B_Cu)
        v.SetNetCode(self.net(netname).GetNetCode())
        self.b.Add(v)
        return v

    def enlarge_small_drills(self, minimum=0.3, ring=0.15):
        """Open up sub-0.3 mm holes (KiCad's thermal via arrays).

        0.2 mm drills are a surcharge at most fabs; 0.3 mm with a 0.15 mm
        annular ring is the cheap standard and the thermal path is the same.
        """
        n = 0
        for fp in self.fps.values():
            for pad in fp.Pads():
                d = pad.GetDrillSize()
                if d.x <= 0 or tomm(d.x) >= minimum:
                    continue
                want = mm(minimum)
                pad.SetDrillSize(pcbnew.VECTOR2I(want, want))
                need = mm(minimum + 2 * ring)
                sz = pad.GetSize()
                pad.SetSize(pcbnew.VECTOR2I(max(sz.x, need), max(sz.y, need)))
                n += 1
        return n

    def clear_silk(self, ref):
        """Drop a footprint's own silkscreen graphics."""
        fp = self.fps[ref]
        for it in list(fp.GraphicalItems()):
            if it.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                fp.Remove(it)

    def mounting_hole(self, x, y, drill=3.2, pad=6.0):
        fp = self._load("MountingHole:MountingHole_3.2mm_M3_Pad")
        fp.SetReference("")
        fp.SetPosition(self.abs(x, y))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        self.b.Add(fp)
        return fp

    # ------------------------------------------------------------------ save
    def save(self, path):
        self.b.SetFileName(path)
        pcbnew.SaveBoard(path, self.b)
        return path


def overlaps(bd, pad=0.0):
    """Every pair of footprints whose courtyards intersect."""
    boxes = {}
    for ref in bd.fps:
        if not ref:
            continue
        boxes[ref] = bd.bbox(ref)
    refs = sorted(boxes)
    out = []
    for i, a in enumerate(refs):
        ax0, ay0, ax1, ay1 = boxes[a]
        for b in refs[i + 1:]:
            bx0, by0, bx1, by1 = boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0) - pad
            oy = min(ay1, by1) - max(ay0, by0) - pad
            if ox > 0.001 and oy > 0.001:
                out.append((a, b, round(ox, 2), round(oy, 2)))
    return out


def outside(bd, margin=1.0):
    """Footprints whose courtyard leaves the board outline."""
    out = []
    for ref in sorted(bd.fps):
        if not ref:
            continue
        x0, y0, x1, y1 = bd.bbox(ref)
        if x0 < -0.01 or y0 < -0.01 or x1 > bd.w + 0.01 or y1 > bd.h + 0.01:
            out.append((ref, round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)))
    return out


def fill_zones(path, project=None):
    """Pour every zone on a saved board and write it back.

    ZONE_FILLER segfaults on a board built with CreateEmptyBoard() - it wants
    the project and design settings that only LoadBoard() attaches - so the
    fill is a separate pass over the file rather than part of the build.

    SaveBoard writes the .kicad_pro back out as a side effect, from whatever
    the freshly loaded board thinks the project is, which throws away the net
    classes.  Hand in the project path and it is put back verbatim.
    """
    saved = None
    if project and os.path.exists(project):
        with open(project) as fh:
            saved = fh.read()
    b = pcbnew.LoadBoard(path)
    zs = pcbnew.ZONES()
    for z in b.Zones():
        zs.append(z)
    if len(zs):
        pcbnew.ZONE_FILLER(b).Fill(zs)
        pcbnew.SaveBoard(path, b)
    if saved is not None:
        with open(project, "w") as fh:
            fh.write(saved)
    return len(zs)
