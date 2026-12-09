"""What the routed board actually came out as.

    <kicad-python> gen/pcbreport.py

Prints the stackup, copper area per layer, track and via counts, the track
length per net class, and every connection still unrouted - grouped by net,
because a net with four pads left over is one problem, not four.
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pcbnew                                   # noqa: E402

PROJ = os.path.dirname(HERE)
PCB = os.path.join(PROJ, "8051_DevBoard_V2.kicad_pcb")


def main():
    b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else PCB)
    b.BuildConnectivity()
    cu = [l for l in b.GetEnabledLayers().CuStack()]
    print("stackup   %s" % ", ".join(b.GetLayerName(l) for l in cu))

    zones = collections.defaultdict(float)
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for lay in z.GetLayerSet().CuStack():
            ps = z.GetFilledPolysList(lay)
            if ps is not None:
                zones[(b.GetLayerName(lay), z.GetNetname())] += ps.Area() / 1e12
    for (lay, net), a in sorted(zones.items()):
        print("pour      %-8s %-6s %8.0f mm2" % (lay, net, a))

    tracks = collections.Counter()
    length = collections.defaultdict(float)
    vias = 0
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias += 1
            continue
        lay = b.GetLayerName(t.GetLayer())
        tracks[lay] += 1
        length[lay] += pcbnew.ToMM(t.GetLength())
    for lay in sorted(tracks):
        print("tracks    %-8s %5d segments, %8.0f mm" % (lay, tracks[lay],
                                                         length[lay]))
    print("vias      %d" % vias)

    left = collections.Counter()
    conn = b.GetConnectivity()
    total = conn.GetUnconnectedCount(True)
    for i in range(1, b.GetNetInfo().GetNetCount()):
        net = b.GetNetInfo().GetNetItem(i)
        n = conn.GetRatsnestForNet(i)
        if n:
            try:
                k = len(n.GetUnconnected())
            except Exception:
                k = 0
            if k:
                left[net.GetNetname()] = k
    print("unrouted  %d connection(s)" % total)
    for net, n in left.most_common():
        print("          %-22s %d" % (net, n))


if __name__ == "__main__":
    main()
