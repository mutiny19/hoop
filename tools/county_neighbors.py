#!/usr/bin/env python3
"""By hand, once: which Indiana counties share a border -> data/county-neighbors.json (read by mesh/).

Worked out from the outlines in data/in-counties.json, which were simplified one county at a time and so do not share
exact points: two counties are neighbors when more than 5 km of one's edge runs within 1.5 km of the other's.
"""
import json, math
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
G = json.loads((DATA / "in-counties.json").read_text())["counties"]
K = math.cos(math.radians(39.8)) * 111.3
S = {}
for c, g in G.items():
    S[c] = []
    for ring in g["rings"]:
        r = [(x * K, y * 111.2) for x, y in ring]
        S[c] += [(a, b) for a, b in zip(r, r[1:] + r[:1]) if a != b]


def dist(p, seg):
    (ax, ay), (bx, by) = seg
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def shared(a, b):
    km = 0
    for p, q in S[a]:
        length = math.dist(p, q)
        n = max(1, int(length))
        for i in range(n):
            m = (p[0] + (q[0] - p[0]) * (i + .5) / n, p[1] + (q[1] - p[1]) * (i + .5) / n)
            if min(dist(m, s) for s in S[b]) < 1.5:
                km += length / n
    return km


near = {c: sorted(d for d in S if d != c and (shared(c, d) > 5 or shared(d, c) > 5)) for c in sorted(S)}
(DATA / "county-neighbors.json").write_text(json.dumps(near, separators=(",", ":")) + "\n")
print(len(near), "counties,", sum(map(len, near.values())) // 2, "shared borders")
