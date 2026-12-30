#!/usr/bin/env python3
"""Nightly, after update_nodes.py: repeaters heard each day beside that day's weather -> data/mesh-weather.json (mesh/).

For the question "do repeaters drop off with little sun, cold, or wind?" One row a day:
  heard      Indiana repeaters on the official MeshCore Map whose last advert was in the 24 hours before the nightly read
  corescope  Indiana repeaters any public CoreScope heard in the same 24 hours (counts only; from the day this began)
  weather    mean of three points (north, central, and south Indiana) from Open-Meteo, for that calendar day
A day is the date at the middle of the 24-hour window, Indianapolis time. Counts are written once and never changed;
weather for the last week is refreshed, because the first figures for a day are a forecast.
Usage: update_mesh_weather.py [--backfill]  (--backfill reads older nightly files out of git, by hand, once)
"""
import datetime, json, subprocess, sys, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_nodes import county_of
from update_observers import SOURCES, get

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "mesh-weather.json"
POINTS = [(41.1, -86.2), (39.8, -86.2), (38.3, -86.9)]
UTC, HERE = datetime.timezone.utc, ZoneInfo("America/Indiana/Indianapolis")


def when(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def day_of(end):
    return (end - datetime.timedelta(hours=12)).astimezone(HERE).date().isoformat()


def heard(nodes):
    end = when(nodes["generated"])
    return day_of(end), sum(0 <= (end - when(r["seen"])).total_seconds() < 86400 for r in nodes["repeaters"] if r["in"])


def corescope(now):
    """Distinct Indiana repeaters heard in 24 hours; None unless every CoreScope answered, so an outage is not a dip."""
    counties, keys = json.loads((DATA / "in-counties.json").read_text())["counties"], set()
    for s in SOURCES:
        try:
            nodes = get(s + "/api/nodes?limit=10000&role=repeater")["nodes"]
        except Exception as e:
            print(f"{s}: {type(e).__name__}; no CoreScope count today")
            return None
        for n in nodes:
            t = n.get("last_heard") or n.get("last_seen")
            if n.get("role") == "repeater" and n.get("lat") and n.get("lon") and t and (now - when(t)).total_seconds() < 86400 \
                    and county_of(n["lat"], n["lon"], counties):
                keys.add(n["public_key"])
    return len(keys)


def weather(first):
    days = min(92, (datetime.datetime.now(HERE).date() - datetime.date.fromisoformat(first)).days + 1)
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(p[0]) for p in POINTS) + "&longitude=" + ",".join(str(p[1]) for p in POINTS)
           + "&daily=sunshine_duration,daylight_duration,temperature_2m_min,wind_gusts_10m_max,snowfall_sum&temperature_unit=fahrenheit"
           + f"&wind_speed_unit=mph&precipitation_unit=inch&timezone=America%2FNew_York&forecast_days=1&past_days={days}")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HOOP (github.com/mutiny19/hoop)"}), timeout=60) as r:
        spots = json.load(r)
    out = {}
    for i, d in enumerate(spots[0]["daily"]["time"]):
        def mean(k):
            v = [s["daily"][k][i] for s in spots if s["daily"][k][i] is not None]
            return sum(v) / len(v) if v else None
        w = {"sun_h": mean("sunshine_duration"), "daylight_h": mean("daylight_duration"), "low_f": mean("temperature_2m_min"),
             "gust_mph": mean("wind_gusts_10m_max"), "snow_in": mean("snowfall_sum")}
        if None not in w.values():
            w["sun_h"] /= 3600; w["daylight_h"] /= 3600
            out[d] = {k: round(v, 1) for k, v in w.items()}
    return out


def main():
    rows = {r["date"]: r for r in json.loads(OUT.read_text())["days"]} if OUT.exists() else {}
    if "--backfill" in sys.argv:
        for h in subprocess.run(["git", "log", "--format=%H", "--", "data/meshcore-nodes.json"], capture_output=True, text=True, cwd=DATA.parent).stdout.split():
            try:
                d, n = heard(json.loads(subprocess.run(["git", "show", h + ":data/meshcore-nodes.json"], capture_output=True, text=True, cwd=DATA.parent).stdout))
            except Exception:
                continue
            rows.setdefault(d, {"date": d, "heard": n})
    now = datetime.datetime.now(UTC)
    d, n = heard(json.loads((DATA / "meshcore-nodes.json").read_text()))
    row = rows.setdefault(d, {"date": d, "heard": n})
    if "corescope" not in row and (now - when(json.loads((DATA / "meshcore-nodes.json").read_text())["generated"])).total_seconds() < 6 * 3600:
        c = corescope(now)
        if c is not None:
            row["corescope"] = c
    week = (now - datetime.timedelta(days=8)).date().isoformat()
    try:
        w = weather(min(rows))
    except Exception as e:                       # the counts are what cannot be fetched again: keep them, fill weather in next time
        print(f"Open-Meteo: {type(e).__name__}; weather left for the next run"); w = {}
    for d, r in rows.items():
        if d in w and ("sun_h" not in r or d >= week):
            r.update(w[d])
    OUT.write_text(json.dumps({"generated": now.strftime("%Y-%m-%dT%H:%MZ"),
        "note": "Indiana repeaters heard in 24 hours, beside that day's weather. Counts only. Weather: Open-Meteo, mean of north, central, and south Indiana.",
        "days": [rows[k] for k in sorted(rows)][-800:]}, separators=(",", ":")) + "\n")
    print(len(rows), "days; latest", rows[max(rows)])


if __name__ == "__main__":
    main()
