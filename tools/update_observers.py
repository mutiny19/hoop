#!/usr/bin/env python3
"""Weekly: observers, and repeaters heard, in each Indiana county -> data/observers.json.

Two requests a week to each CoreScope, /api/observers and /api/nodes (the same instances tools/meshnet_log.py reads).
The repeater count is there because the official MeshCore Map misses some: a county with none on the map can still have
several on the air, and mesh/ must not call that a gap. Observers heard
in the last 30 days are placed in a county and COUNTED. Nothing else is stored: no names, no IDs, no coordinates,
so the page can show where the log is blind without placing anyone's equipment. Counties are Census boundaries
(data/in-counties.json). An observer outside Indiana is not counted.
"""
import datetime, json, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_nodes import county_of   # same point-in-county test the map uses

DATA = Path(__file__).resolve().parent.parent / "data"
SOURCES = ["https://map.okimesh.org", "https://corescope.chicagolandmesh.org", "https://map.fwamesh.net", "https://scope.evvmesh.org",
           "https://analyzer.nashme.sh", "https://corescope.nwimesh.net"]
UA = "HOOP-observers/1.0 (+https://github.com/mutiny19/hoop)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for last in (False, True):                  # one retry: a CoreScope is often slow the first time
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception:
            if last:
                raise


def recent(stamp, now):
    try:
        t = datetime.datetime.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return False
    return (now - t).days < 30


def count(places, counties):
    per = {}
    for lat, lon in places:
        c = county_of(lat, lon, counties)
        if c:
            per[c] = per.get(c, 0) + 1
    return per


def main():
    counties = json.loads((DATA / "in-counties.json").read_text())["counties"]
    now = datetime.datetime.now(datetime.timezone.utc)
    seen, heard, ok, missed = {}, {}, 0, 0
    for s in SOURCES:
        try:
            obs = get(s + "/api/observers")["observers"]
            nodes = get(s + "/api/nodes?limit=10000&role=repeater")["nodes"]
        except Exception as e:
            print(f"{s}: {type(e).__name__}; skipped")
            missed += 1
            continue
        ok += 1
        for o in obs:
            if not recent(o.get("last_seen"), now) or o.get("lat") in (None, 0) or o.get("lon") in (None, 0):
                continue
            seen[o["id"]] = (o["lat"], o["lon"])          # one per observer, even if two CoreScopes list it
        for n in nodes:
            if n.get("role") == "repeater" and n.get("lat") and n.get("lon") and recent(n.get("last_heard") or n.get("last_seen"), now):
                heard[n["public_key"]] = (n["lat"], n["lon"])
    if not ok:
        sys.exit("no CoreScope answered; keeping the existing file")
    per, rep = count(seen.values(), counties), count(heard.values(), counties)
    if missed:                                  # a CoreScope that did not answer must not turn its counties into gaps
        try:
            old = json.loads((DATA / "observers.json").read_text())
        except Exception:
            old = {}
        for new, was in ((per, old.get("counties", {})), (rep, old.get("repeaters_heard", {}))):
            for c, n in was.items():
                new[c] = max(n, new.get(c, 0))
    out = {"generated": now.strftime("%Y-%m-%dT%H:%MZ"),
           "note": "Observers (counties), and repeaters CoreScopes heard (repeaters_heard), in the last 30 days, counted by Indiana county. No names, IDs, or positions are stored.",
           "total": sum(per.values()), "counties": dict(sorted(per.items())),
           "repeaters_heard": dict(sorted(rep.items()))}
    (DATA / "observers.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(f"{out['total']} observers in {len(per)} Indiana counties; {sum(rep.values())} repeaters heard in {len(rep)}")


if __name__ == "__main__":
    main()
