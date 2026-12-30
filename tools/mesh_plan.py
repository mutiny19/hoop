#!/usr/bin/env python3
"""Nightly, after update_nodes.py: the planning figures on mesh/ -> data/mesh-plan.json, from data/mesh-state.json (memory).

Two requests a night to each public CoreScope: /api/nodes (when each repeater was last heard) and /api/analytics/neighbor-graph
(which repeaters hand packets to each other). Nothing is asked per repeater. mesh-state.json remembers links for 30 days, so
the picture fills in as nights go by, and one reading a day of how long each Indiana repeater has been silent.
Nothing is written about where a repeater is beyond its county; callsigns and "home" are taken out of names.

THE RULE FOR THE PAGE: a finding is written to mesh-plan.json only when it passes its test. The tests:
  networks    two groups are separate when no repeater link, and no observer hearing a repeater directly or by relay, joins them
  gaps        nearest two repeaters of separate networks, against the lengths of links that work today
  links       length of links seen at least 5 times, with a bootstrap 95% range on the middle one; needs 100 links
  critical    taking a repeater out cuts off 3 or more others; holds in 95% of 200 resamplings in which weakly seen links
              drop out; and the network has 8 or more observers, since a link nobody could log is not a missing link
  sun, cold   do steady repeaters go silent more after dark days, or in cold? needs 60 days and 30 silences, then a
              circular-shift test (keeps the weather's own rhythm) at p < 0.005. Not passed = not written, only counted
"""
import collections, datetime, json, math, random, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_nodes import county_of
from update_observers import SOURCES, get

DATA = Path(__file__).resolve().parent.parent / "data"
STATE, OUT = DATA / "mesh-state.json", DATA / "mesh-plan.json"
UTC = datetime.timezone.utc
KEEP, MI, PAUSE = 30, 1.609344, 5


def plain(s):
    s = re.sub(r"(?i)(?<![A-Z0-9])[AKNW][A-Z]?\d[A-Z]{1,3}(?![A-Z0-9])", "[callsign]", s or "")
    s = re.sub(r"(?i)\s*\(?\b(home|qth)\b\)?", "", s)
    return re.sub(r"\s+", " ", s).strip()[:40] or "(no name)"


def km(a, b):
    p, q = math.radians(a[0]), math.radians(b[0])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def when(t):
    return datetime.datetime.fromisoformat(t.replace("Z", "+00:00"))


def groups(nodes, edges):
    adj = collections.defaultdict(set)
    for a, b in edges:
        adj[a].add(b); adj[b].add(a)
    seen, out = set(), []
    for n in nodes:
        if n in seen:
            continue
        g, q = set(), [n]
        while q:
            x = q.pop()
            if x not in g:
                g.add(x); q += adj[x] - g
        seen |= g; out.append(g)
    return out


def cuts(edges, indiana):
    """Repeater -> Indiana repeaters that lose their network without it (everything but the largest piece left)."""
    adj = collections.defaultdict(set)
    for a, b in edges:
        adj[a].add(b); adj[b].add(a)
    out = {}
    for g in groups(adj, edges):
        for v in g:
            if len(adj[v]) < 2 or len(g) < 5:
                continue
            left, best = set(g) - {v}, []
            while left:
                part, q = set(), [next(iter(left))]
                while q:
                    x = q.pop()
                    if x not in part:
                        part.add(x); q += (adj[x] - {v}) - part
                left -= part; best.append(part)
            best.sort(key=len)
            lost = set().union(*best[:-1]) & indiana if len(best) > 1 else set()
            if lost:
                out[v] = lost
    return out


def pct(v, q):
    v = sorted(v); i = (len(v) - 1) * q; lo = int(i)
    return v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (i - lo)


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def rho(a, b):
    a, b = rank(a), rank(b); m, n = sum(a) / len(a), sum(b) / len(b)
    d = math.sqrt(sum((x - m) ** 2 for x in a) * sum((y - n) ** 2 for y in b))
    return sum((x - m) * (y - n) for x, y in zip(a, b)) / d if d else 0


def silence_tests(state):
    """Sun and cold against repeaters going silent. A steady repeater was heard on 6 of the 7 days before; it goes silent on
    the first day it has not been heard for 12 hours. Returns only what passes, and what is still being watched."""
    days = state["silence"]["days"]; rows = state["silence"]["rows"]
    wx = {r["date"]: r for r in json.loads((DATA / "mesh-weather.json").read_text())["days"] if "sun_h" in r} if (DATA / "mesh-weather.json").exists() else {}
    y, sun, low, n = [], [], [], 0
    for i in range(7, len(days)):
        d = datetime.date.fromisoformat(days[i]); w = [wx.get((d - datetime.timedelta(k)).isoformat()) for k in (0, 1, 2)]
        if None in w:
            continue
        steady = [r for r in rows.values() if sum(x is not None and x < 12 for x in r[i - 7:i]) >= 6 and r[i - 1] is not None and r[i - 1] < 12]
        gone = sum(r[i] is None or r[i] >= 12 for r in steady)
        if len(steady) < 20:
            continue
        n += gone; y.append(gone / len(steady)); sun.append(w[1]["sun_h"] + w[2]["sun_h"]); low.append(w[0]["low_f"])
    out = []
    for key, v in (("sun", sun), ("cold", low)):
        if len(y) < 60 or n < 30:
            continue
        r = rho(v, y); null = [abs(rho(v[s:] + v[:s], y)) for s in range(3, len(v) - 3)]
        p = (1 + sum(x >= abs(r) for x in null)) / (1 + len(null))
        half = pct(v, .5); lo, hi = [b for a, b in zip(v, y) if a <= half], [b for a, b in zip(v, y) if a > half]
        if p < .02 and r < 0 and p <= 1 / (1 + len(null)) + .005:
            out.append({"key": key, "p": round(p, 4), "days": len(y), "silences": n, "rate_low": round(100 * sum(lo) / len(lo), 2), "rate_high": round(100 * sum(hi) / len(hi), 2)})
    return out, {"days": len(y), "need_days": 60, "silences": n, "need_silences": 30}


def main():
    now = datetime.datetime.now(UTC); today = now.date().isoformat()
    counties = json.loads((DATA / "in-counties.json").read_text())["counties"]
    state = json.loads(STATE.read_text()) if STATE.exists() else {"links": {}, "hearing": {}, "silence": {"days": [], "rows": {}}}
    N, ok, far, near = {}, 0, collections.Counter(), collections.Counter()
    for s in SOURCES:
        try:
            nodes = get(s + "/api/nodes?limit=10000")["nodes"]
            time.sleep(PAUSE)                       # these are volunteers' servers: one request at a time, with a rest
            graph = get(s + "/api/analytics/neighbor-graph")["edges"]; time.sleep(PAUSE)
        except Exception as e:
            print(f"{s}: {type(e).__name__}; skipped"); continue
        ok += 1
        for n in nodes:
            t = n.get("last_heard") or n.get("last_seen")
            if n.get("role") != "repeater" or not t or not n.get("lat") or not n.get("lon"):
                continue
            k = n["public_key"][:12]; m = N.get(k)
            if not m or when(t) > m["t"]:
                N[k] = {"t": when(t), "at": (n["lat"], n["lon"]), "name": plain(n["name"]), "first": min(n.get("first_seen") or t, m["first"] if m else "9")}
        for e in graph:
            a, b = sorted((e["source"][:12], e["target"][:12]))
            if not e.get("ambiguous") and a in N and b in N and a != b:
                d = km(N[a]["at"], N[b]["at"])
                for k in (a, b):
                    (near if d <= 120 else far)[k] += 1
                if d <= 120:                        # farther is a wrong position, a car, or a rare opening, not a link to plan on
                    old = state["links"].get(a + b, [0, 0, today])
                    state["links"][a + b] = [round(d / MI, 1), max(old[1], e["weight"]), today]
    if not ok:
        sys.exit("no CoreScope answered; keeping the existing files")
    cut = (now.date() - datetime.timedelta(days=KEEP)).isoformat()
    state["links"] = {k: v for k, v in state["links"].items() if v[2] >= cut}
    state["hearing"] = {k: v for k, v in state["hearing"].items() if v >= cut}
    E = {(k[:12], k[12:]): v for k, v in state["links"].items() if k[:12] in N and k[12:] in N}
    # a repeater whose every link is over 75 miles long is listed in the wrong place: leave it out of everything
    lost = {k for k in far if not near[k]}
    E = {k: v for k, v in E.items() if k[0] not in lost and k[1] not in lost}
    C = {k: county_of(*n["at"], counties) for k, n in N.items() if k not in lost}
    IN = {k for k, c in C.items() if c and (now - N[k]["t"]).days < KEEP}

    # one silence reading a day, only on a night when every CoreScope answered
    S = state["silence"]
    if ok == len(SOURCES) and today not in S["days"]:
        S["days"].append(today); i = len(S["days"])
        for k in IN | set(S["rows"]):
            S["rows"].setdefault(k, [None] * (i - 1)).append(min(999, round((now - N[k]["t"]).total_seconds() / 3600)) if k in N else None)
        drop = max(0, i - 180); S["days"] = S["days"][drop:]
        S["rows"] = {k: r[drop:] for k, r in S["rows"].items() if any(x is not None for x in r[drop:])}

    obs = json.loads((DATA / "observers.json").read_text())["counties"]
    hear = [(k[:12], k[12:]) for k in state["hearing"] if k[:12] not in lost and k[12:] not in lost]
    nets = []
    for g in groups(IN, list(E) + hear):
        i = g & IN
        if len(i) >= 5:
            by = collections.Counter(sorted(C[k] for k in i))
            nets.append({"ids": g, "in": i, "by": by, "obs": sum(obs.get(c, 0) for c in by if by[c] == max(by[c], 1))})
    nets.sort(key=lambda n: (-len(n["in"]), min(n["by"])))
    name = lambda n: " and ".join(c for c, _ in n["by"].most_common(2))
    owner = {}
    for j, n in enumerate(nets):
        for c, k in n["by"].items():
            if k > owner.get(c, (0,))[0]:
                owner[c] = (k, j)
    for j, n in enumerate(nets):
        n["obs"] = sum(obs.get(c, 0) for c, (k, o) in owner.items() if o == j)
    miles = [v[0] for (a, b), v in sorted(E.items()) if v[1] >= 5 and (a in IN or b in IN)]
    plan = {"generated": now.strftime("%Y-%m-%dT%H:%MZ"), "heard_30d": len(IN), "heard_24h": sum((now - N[k]["t"]).total_seconds() < 86400 for k in IN),
            "note": "Written by tools/mesh_plan.py; each finding is here only because it passed the test described there.",
            "networks": [{"name": name(n), "repeaters": len(n["in"]), "observers": n["obs"], "beyond": bool(sum(1 for k in n["ids"] if k in C and not C[k]) >= 3),
                          "counties": sorted(n["by"])} for n in nets],
            "county_net": {c: j for c, (k, j) in sorted(owner.items())},
            "alone": len(IN) - sum(len(n["in"]) for n in nets)}
    if len(miles) >= 100:
        r = random.Random(1); mid = sorted(pct([r.choice(miles) for _ in miles], .5) for _ in range(1000))
        bins = [sum(a <= m < a + 2 for m in miles) for a in range(0, 30, 2)] + [sum(m >= 30 for m in miles)]
        plan["links"] = {"n": len(miles), "median": round(pct(miles, .5), 1), "ci": [round(mid[25], 1), round(mid[975], 1)], "p75": round(pct(miles, .75), 1), "p90": round(pct(miles, .9), 1), "bins": bins}
        gaps = []
        live = {k for k in C if (now - N[k]["t"]).days < 7}
        for i in range(len(nets)):
            for j in range(i + 1, len(nets)):
                d = min(((km(N[a]["at"], N[b]["at"]) / MI, a, b) for a in nets[i]["ids"] & live for b in nets[j]["ids"] & live), default=None)
                if d and d[0] <= 60 and C[d[1]] and C[d[2]]:
                    gaps.append({"a": i, "b": j, "miles": round(d[0]), "from": C[d[1]] or "out of state", "to": C[d[2]] or "out of state",
                                 "longer": round(100 * sum(m >= d[0] for m in miles) / len(miles)), "hops": max(1, math.ceil(d[0] / pct(miles, .75)) - 1)})
        plan["gaps"] = sorted(gaps, key=lambda g: g["miles"])[:4]
    E = dict(sorted(E.items()))                     # a fixed order, so the same data always gives the same page
    base = {v: l for v, l in cuts(list(E) + hear, IN).items() if v in IN and len(l) >= 3}
    r = random.Random(2); hold = collections.Counter()
    for _ in range(200 if base else 0):
        c = cuts([e for e, v in E.items() if r.random() > math.exp(-v[1] / 20)] + hear, IN)
        for v in base:
            hold[v] += len(c.get(v, ())) >= 3
    plan["critical"] = []
    for v, l in sorted(base.items(), key=lambda x: (-len(x[1]), x[0])):
        j = next((j for j, n in enumerate(nets) if v in n["in"]), None)
        if j is not None and hold[v] >= 190 and nets[j]["obs"] >= 8:
            plan["critical"].append({"name": N[v]["name"], "county": C[v], "cuts": len(l), "counties": [c for c, _ in collections.Counter(sorted(C[k] for k in l)).most_common(3)], "net": j, "held": round(hold[v] / 2)})
    quiet = [k for k in IN if (now - N[k]["t"]).days >= 3 and (N[k]["t"] - when(N[k]["first"])).days >= 14]
    plan["quiet"] = [{"name": N[k]["name"], "county": C[k], "days": (now - N[k]["t"]).days} for k in sorted(quiet, key=lambda k: N[k]["t"], reverse=True)]
    plan["counties"] = dict(sorted(collections.Counter(C[k] for k in IN).items()))
    found, watch = silence_tests(state)
    if found:
        plan["silence"] = found
    plan["watching"] = watch
    if (DATA / "mesh-reliability.json").exists():
        plan["reliability"] = json.loads((DATA / "mesh-reliability.json").read_text())
    STATE.write_text(json.dumps(state, separators=(",", ":")) + "\n")
    OUT.write_text(json.dumps(plan, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(len(IN), "Indiana repeaters;", [(n["name"], n["repeaters"], n["observers"]) for n in plan["networks"]], len(plan["critical"]), "critical;", len(plan["quiet"]), "quiet;", watch)
    return N


if __name__ == "__main__":
    main()
