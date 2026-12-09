"""Placement helpers used by mkpcb.py.

The board is laid out as a grid of module frames.  Inside a frame the parts
that have to be somewhere specific - connectors on an edge, an IC with its
decoupling, a relay beside its terminal block - are placed by hand.  Everything
left over (0805s, mostly) is flowed into free rectangles declared per module,
which is deterministic, never overlaps, and reports anything that did not fit.
"""
import pcbnew

GAP = 2.4          # mm of clear space left around every flowed part
                   # - enough for the reference designator above each part


class Placer(object):
    def __init__(self, bd):
        self.bd = bd
        self.placed = set()
        self.leftover = []
        self.blocked = []      # rectangles reserved for silkscreen labels

    def keepout(self, rect):
        """Reserve a rectangle so nothing flows into it.

        Silkscreen is drawn after placement, so every label that is not
        inside its own part's courtyard has to claim its space up front.
        """
        self.blocked.append(tuple(rect))

    # ---------------------------------------------------------- explicit
    def at(self, ref, x, y, rot=0):
        """Place by courtyard centre."""
        if ref not in self.bd.fps:
            return None
        self.bd.put_c(ref, x, y, rot)
        self.placed.add(ref)
        return ref

    def pad(self, ref, padnum, x, y, rot=0):
        """Place so that pad `padnum` lands exactly on (x, y).

        The only way to get two stock headers onto one continuous 0.1 in
        grid, which is what makes a jumper field readable.
        """
        if ref not in self.bd.fps:
            return None
        fp = self.bd.fps[ref]
        fp.SetOrientationDegrees(float(rot))
        fp.SetPosition(self.bd.abs(0, 0))
        p = fp.FindPadByNumber(str(padnum))
        want = self.bd.abs(x, y)
        here = p.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(fp.GetPosition().x + want.x - here.x,
                                       fp.GetPosition().y + want.y - here.y))
        self.placed.add(ref)
        return ref

    def edge(self, ref, side, along, rot=0, inset=0.0):
        if ref not in self.bd.fps:
            return None
        self.bd.put_edge(ref, side, along, rot, inset)
        self.placed.add(ref)
        return ref

    def row(self, refs, x0, y, pitch, rot=0):
        for i, r in enumerate(refs):
            self.at(r, x0 + i * pitch, y, rot)

    def col(self, refs, x, y0, pitch, rot=0):
        for i, r in enumerate(refs):
            self.at(r, x, y0 + i * pitch, rot)

    # -------------------------------------------------------------- flow
    def _obstacles(self, box, grow):
        x0, y0, x1, y1 = box
        out = []
        for ref in self.bd.fps:
            if not ref:
                continue
            ax0, ay0, ax1, ay1 = self.bd.bbox(ref)
            if ax1 + grow < x0 or ax0 - grow > x1:
                continue
            if ay1 + grow < y0 or ay0 - grow > y1:
                continue
            out.append((ax0 - grow, ay0 - grow, ax1 + grow, ay1 + grow))
        for bx0, by0, bx1, by1 in self.blocked:
            if bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1:
                continue
            out.append((bx0, by0, bx1, by1))
        return out

    def flow(self, refs, boxes, rot=0, step=0.5, target=None):
        """Drop `refs` into the free space inside `boxes`.

        `target(ref)` returns the point the part wants to be near - the
        board position of whatever it is drawn next to on the schematic.
        Candidate slots are tried nearest-first, so a decoupling cap lands
        beside its IC instead of in a row at the top of the module.
        """
        if boxes and not isinstance(boxes[0], (tuple, list)):
            boxes = [boxes]
        obs = [self._obstacles(box, GAP / 2.0) for box in boxes]
        left = []
        for ref in refs:
            if ref not in self.bd.fps or ref in self.placed:
                continue
            self.bd.put_c(ref, 0, 0, rot)              # orient to measure
            w, h = self.bd.size(ref)
            want = target(ref) if target else None
            spot = None
            for i, (bx0, by0, bx1, by1) in enumerate(boxes):
                nx = int((bx1 - bx0 - w) / step) + 1
                ny = int((by1 - by0 - h) / step) + 1
                if nx < 1 or ny < 1:
                    continue
                cand = [(bx0 + a * step, by0 + b * step)
                        for b in range(ny) for a in range(nx)]
                if want:
                    cand.sort(key=lambda p: (p[0] + w / 2.0 - want[0]) ** 2 +
                                            (p[1] + h / 2.0 - want[1]) ** 2)
                for x, y in cand:
                    if not any(x + w > ox0 and x < ox1 and
                               y + h > oy0 and y < oy1
                               for ox0, oy0, ox1, oy1 in obs[i]):
                        spot = (x + w / 2.0, y + h / 2.0)
                        break
                if spot:
                    break
            if spot is None:
                left.append(ref)
                continue
            self.bd.put_c(ref, spot[0], spot[1], rot)
            self.placed.add(ref)
            g = GAP / 2.0
            x0, y0, x1, y1 = self.bd.bbox(ref)
            for o in obs:
                o.append((x0 - g, y0 - g, x1 + g, y1 + g))
        self.leftover.extend(left)
        return left
