"""Trace a two-tone image into silkscreen polygons.

    build/venv/bin/python gen/mklogo.py <image.png> <out.py> <NAME>

Writes a module holding one list of closed polygons in a unit box: x runs
0..1, y runs 0..aspect, y down, which is how pcbnew measures too.  The board
generator imports that and never looks at the image again, so the build does
not need numpy or an image library.

The outline follows the boundary between ink and paper exactly - every unit
edge of the pixel grid that has ink on one side and paper on the other -
and is then simplified with Douglas-Peucker.  That keeps the serifs, which
a contour drawn through pixel centres rounds off.

The art is thresholded after being bilinearly upsampled, because a boundary
traced straight off the source pixels is a staircase: on a diagonal it steps
half a pixel either side of the true edge, which no tolerance can tell from
a real corner.  Upsampling resolves the anti-aliased edge the artwork
already has, so the tolerance can be set well below a source pixel and the
long straight runs come out straight.
"""
import sys
from collections import deque

import numpy as np
import pymupdf

THRESH = 130.0      # luminance; the art is navy on light grey
MIN_PX = 50         # ignore specks
UPSCALE = 4         # resolve the anti-aliased edge before tracing
EPS = 1.5           # Douglas-Peucker tolerance, in source pixels


def load(path):
    pix = pymupdf.Pixmap(path)
    a = np.frombuffer(pix.samples, dtype=np.uint8)
    a = a.reshape(pix.height, pix.width, pix.n)
    return a[:, :, :3].astype(np.float32).mean(axis=2)


def upsample(a, k):
    """Bilinear, matching pixel centres - no half-pixel drift."""
    h, w = a.shape
    y = (np.arange(h * k) + 0.5) / k - 0.5
    x = (np.arange(w * k) + 0.5) / k - 0.5
    y0 = np.clip(np.floor(y), 0, h - 1).astype(np.int64)
    x0 = np.clip(np.floor(x), 0, w - 1).astype(np.int64)
    y1 = np.clip(y0 + 1, 0, h - 1)
    x1 = np.clip(x0 + 1, 0, w - 1)
    wy = (y - y0).astype(np.float32)[:, None]
    wx = (x - x0).astype(np.float32)[None, :]
    top = a[y0][:, x0] * (1 - wx) + a[y0][:, x1] * wx
    bot = a[y1][:, x0] * (1 - wx) + a[y1][:, x1] * wx
    return top * (1 - wy) + bot * wy


def components(ink):
    h, w = ink.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    for y in range(h):
        for x in range(w):
            if not ink[y, x] or lab[y, x]:
                continue
            n += 1
            q = deque([(y, x)])
            lab[y, x] = n
            while q:
                cy, cx = q.popleft()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and ink[ny, nx] \
                            and not lab[ny, nx]:
                        lab[ny, nx] = n
                        q.append((ny, nx))
    return lab, n


def loops(mask):
    """Closed boundary loops of one component, on the pixel lattice."""
    h, w = mask.shape
    out = {}
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs):
        if y == 0 or not mask[y - 1, x]:
            out.setdefault((x + 1, y), []).append((x, y))
        if y == h - 1 or not mask[y + 1, x]:
            out.setdefault((x, y + 1), []).append((x + 1, y + 1))
        if x == 0 or not mask[y, x - 1]:
            out.setdefault((x, y), []).append((x, y + 1))
        if x == w - 1 or not mask[y, x + 1]:
            out.setdefault((x + 1, y + 1), []).append((x + 1, y))
    rings = []
    while out:
        start = next(iter(out))
        ring = [start]
        here = start
        while True:
            nxt = out[here].pop()
            if not out[here]:
                del out[here]
            if nxt == start:
                break
            ring.append(nxt)
            here = nxt
        if len(ring) > 7:
            rings.append(ring)
    return rings


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    n = (dx * dx + dy * dy) ** 0.5
    worst, at = 0.0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        d = (abs(dy * x - dx * y + x1 * y0 - y1 * x0) / n if n
             else ((x - x0) ** 2 + (y - y0) ** 2) ** 0.5)
        if d > worst:
            worst, at = d, i
    if worst <= eps:
        return [pts[0], pts[-1]]
    return rdp(pts[:at + 1], eps)[:-1] + rdp(pts[at:], eps)


def main():
    src, dst, name = sys.argv[1], sys.argv[2], sys.argv[3]
    k = UPSCALE
    lum = load(src)
    ink = lum < THRESH
    lab, n = components(ink)
    fine = upsample(lum, k) < THRESH
    coarse = np.repeat(np.repeat(lab, k, axis=0), k, axis=1)
    ys, xs = np.nonzero(fine)
    x0, y0 = xs.min(), ys.min()
    w = float(xs.max() + 1 - x0)
    polys = []
    for i in range(1, n + 1):
        if (lab == i).sum() < MIN_PX:
            continue
        mask = fine & (coarse == i)
        for ring in loops(mask):
            # close it, simplify, then drop the repeated last point
            s = rdp(ring + [ring[0]], EPS * k)[:-1]
            polys.append([((px - x0) / w, (py - y0) / w) for px, py in s])
    polys.sort(key=len, reverse=True)
    hi = max(p[1] for poly in polys for p in poly)
    with open(dst, "w") as f:
        f.write('"""%s, traced from artwork by gen/mklogo.py.\n\n'
                'Closed silkscreen polygons in a unit box: x 0..1, y 0..%.4f,\n'
                'y down.  Do not edit by hand - re-run the tracer.\n"""\n'
                % (name, hi))
        f.write("ASPECT = %.6f\n\nPOLYS = [\n" % hi)
        for poly in polys:
            f.write("    [\n")
            for j in range(0, len(poly), 4):
                f.write("        " + " ".join(
                    "(%.5f, %.5f)," % p for p in poly[j:j + 4]) + "\n")
            f.write("    ],\n")
        f.write("]\n")
    print("%s: %d polygons, %d points, aspect %.4f"
          % (dst, len(polys), sum(len(p) for p in polys), hi))


if __name__ == "__main__":
    sys.setrecursionlimit(10000)
    main()
