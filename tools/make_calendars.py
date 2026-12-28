#!/usr/bin/env python3
"""Calendar files for the nets: data/nets.json and data/ham-nets.json -> calendar/<net>.ics and data/net-calendars.json.

One .ics per net, at an address that does not change when the net's day or time does, so a calendar that subscribed to
it follows the change. net-calendars.json tells the pages which file belongs to which row, with each event's repeat rule
(assets/nets.js builds the Google Calendar links from it). Run after either nets file changes (changelog.yml after each
push, hamnets.yml weekly); files of nets that are gone are removed. Never edit the output by hand.

#meshnet is 8:00 PM wherever you are, so its events carry no time zone. Every other net is on Indiana (Eastern) time.
Nets without a clock time get no file. Output depends only on the two inputs, so an unchanged list makes no commit.
"""
import datetime as dt, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://mutiny19.github.io/hoop/"
TZ = "America/Indiana/Indianapolis"
SINCE = dt.date(2026, 12, 27)          # a fixed first day, so the files do not change from one run to the next
IC = {"Sun": "SU", "Mon": "MO", "Tue": "TU", "Wed": "WE", "Thu": "TH", "Fri": "FR", "Sat": "SA"}
ORDER = list(IC.values())
WORDS = [("sun(day)?s?", "SU"), ("mon(day)?s?", "MO"), ("tue(s|sdays?)?", "TU"), ("wed(nesdays?)?", "WE"), ("thu(rs|rsdays?)?", "TH"), ("fri(day)?s?", "FR"), ("sat(urdays?)?", "SA")]   # whole words: "month" is not Monday
VTZ = ["BEGIN:VTIMEZONE", "TZID:" + TZ,
       "BEGIN:DAYLIGHT", "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "TZNAME:EDT", "DTSTART:20070311T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU", "END:DAYLIGHT",
       "BEGIN:STANDARD", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "TZNAME:EST", "DTSTART:20071104T020000", "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU", "END:STANDARD",
       "END:VTIMEZONE"]


def rule_of_words(when):
    """'1st & 3rd Sundays, 8:00 PM' -> ('MONTHLY', ['1SU', '3SU']); None when the words are not understood."""
    w = re.sub(r",?\s*\d{1,2}:\d{2}\s*[AP]M$", "", when, flags=re.I).lower()
    if re.search(r"\d:\d\d", w):
        return None
    days = [ic for word, ic in WORDS if re.search(r"\b" + word + r"\b", w)]
    nth = re.findall(r"\b([1-5])(?:st|nd|rd|th)\b", w)
    if nth:
        return ("MONTHLY", [n + d for d in days for n in nth]) if len(days) == 1 else None
    if re.search(r"every other|last|odd|even|except", w):
        return None
    if w.strip() == "daily":
        return "WEEKLY", ORDER[:]
    if w.startswith("weekdays") or re.fullmatch(r"monday\s*[–-]\s*friday", w.strip()):
        return "WEEKLY", ORDER[1:6]
    if w.startswith("weekend"):
        return "WEEKLY", ["SU", "SA"]
    return ("WEEKLY", days) if days and not re.search(r"[–-]", w) else None


def first_day(freq, by, anchor):
    if anchor:                                       # every other week, counted from the date the net met
        d = dt.date.fromisoformat(anchor)
        while d < SINCE:
            d += dt.timedelta(14)
        return d
    d = SINCE
    while True:
        ic = ORDER[(d.weekday() + 1) % 7]
        if (freq == "WEEKLY" and ic in by) or (freq == "MONTHLY" and "%d%s" % ((d.day + 6) // 7, ic) in by):
            return d
        d += dt.timedelta(1)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    out, b = [], line.encode()
    while len(b) > 74:                               # 75 bytes a line at most, never cutting a character in two
        cut = 74
        while b[cut] & 0xC0 == 0x80:
            cut -= 1
        out.append(b[:cut].decode()); b = b" " + b[cut:]
    return "\r\n".join(out + [b.decode()])


def main():
    mine = json.loads((ROOT / "data/nets.json").read_text())
    ham = json.loads((ROOT / "data/ham-nets.json").read_text())
    nets, skipped = {}, []

    def add(src, n, freq, by, anchor=None):
        key = "%s|%s|%s" % (src, n["name"], n.get("county", "") if src == "ham" else "")
        net = nets.setdefault(key, {"n": n, "src": src, "events": []})
        for e in net["events"]:                      # the same net at the same time on another day: one event, two days
            if e["time"] == n["time"] and e["freq"] == freq == "WEEKLY" and e["n"]["freq"] == n["freq"] and not anchor and not e["anchor"]:
                e["by"] = sorted(set(e["by"] + by), key=ORDER.index); return
        net["events"].append({"n": n, "time": n["time"], "freq": freq, "by": by, "anchor": anchor})

    for n in mine.get("weekly", []): add("hoop", n, "WEEKLY", [IC[n["day"]]])
    for n in mine.get("biweekly", []): add("hoop", n, "WEEKLY", [IC[n["day"]]], n["anchor"])
    for n in mine.get("monthly", []): add("hoop", n, "MONTHLY", ["%d%s" % (w, IC[n["day"]]) for w in n["weeks"]])
    skipped += [n["name"] for n in mine.get("daily", []) if not n.get("time")]
    for n in ham.get("weekly", []): add("ham", n, "WEEKLY", [IC[n["day"]]])
    for n in ham.get("other", []):
        r = rule_of_words(n["when"])
        add("ham", n, *r) if r else skipped.append(n["name"] + " (" + n["when"] + ")")

    out, files, taken = {}, {}, set()
    for key in nets:
        net = nets[key]; n = net["n"]; local = n["name"] == "#meshnet"
        base = name = slug(n["name"] + (" " + n.get("county", "") if net["src"] == "ham" else ""))
        i = 2
        while name in taken:
            name = "%s-%d" % (base, i); i += 1
        taken.add(name)
        ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HOOP//Indiana nets//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
               "X-WR-CALNAME:" + esc(n["name"]), "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D"] + ([] if local else VTZ)
        rows = []
        for k, e in enumerate(net["events"]):
            m = e["n"]; mins = m.get("minutes", mine.get("default_minutes", 30))
            start = dt.datetime.combine(first_day(e["freq"], e["by"], e["anchor"]), dt.time.fromisoformat(m["time"]))
            rrule = "FREQ=%s;%sBYDAY=%s" % (e["freq"], "INTERVAL=2;" if e["anchor"] else "", ",".join(e["by"]))
            if local:
                title = "#meshnet: a radio check for the mesh"
                text = ["8:00 to 8:10 PM, your local time, on the #meshnet channel. Check in with an airport code near you, your radio, and how long you've been on: KUMP, Heltec V3, 4 months",
                        "Reply \"heard\" to each check-in you hear.", "Postponed if there is severe weather or emergency traffic.", SITE + "meshnet/"]
            else:
                where = ", ".join(x for x in (m["freq"], m.get("access", "")) if x)
                title = m["name"] + (" (" + m["freq"] + ")" if m["freq"] else "")
                text = [where, "Times can change, and the length shown is a placeholder. Check with the net."]
                if m.get("unverified"): text.append("Listed, but not yet confirmed on air.")
                if net["src"] == "hoop" and m["name"] in ham.get("differs", {}): text.append("Indiana Ham Radio lists it as: " + ham["differs"][m["name"]])
                if "holiday" in m.get("when", ""): text.append("Also meets on holidays.")
                if str(m.get("link", "")).startswith("http"): text.append(m["link"])
                text += ["From " + ("Indiana Ham Radio's list" if net["src"] == "ham" else "HOOP's list") + ": " + SITE + "channels/#nets"]
            fmt = "%Y%m%dT%H%M%S"; z = ":" if local else ";TZID=%s:" % TZ
            ics += ["BEGIN:VEVENT", "UID:%s-%d@hoop.nets" % (name, k + 1), "DTSTAMP:%sT000000Z" % SINCE.strftime("%Y%m%d"),
                    "DTSTART" + z + start.strftime(fmt), "DTEND" + z + (start + dt.timedelta(minutes=mins)).strftime(fmt), "RRULE:" + rrule,
                    "SUMMARY:" + esc(title), "DESCRIPTION:" + esc("\n".join(text)), "TRANSP:TRANSPARENT", "END:VEVENT"]
            rows.append({"start": start.strftime("%Y-%m-%dT%H:%M"), "minutes": mins, "rrule": rrule, "title": title, "text": "\n".join(text)})
        files[name + ".ics"] = "\r\n".join(fold(x) for x in ics + ["END:VCALENDAR"]) + "\r\n"
        out[key] = dict({"file": name + ".ics", "events": rows}, **({"local": True} if local else {}))

    if len(files) < 20:
        print("Only %d nets: not writing." % len(files)); return 1
    d = ROOT / "calendar"; d.mkdir(exist_ok=True)
    for p in d.glob("*.ics"):
        if p.name not in files: p.unlink()
    for name, body in files.items():
        (d / name).write_bytes(body.encode())
    (ROOT / "data/net-calendars.json").write_text(json.dumps({
        "note": "Which calendar/ file belongs to which net, and its repeat rules. Keys: list (hoop or ham) | net name | county. Written by tools/make_calendars.py; do not edit by hand.",
        "timezone": TZ, "nets": out}, indent=1, ensure_ascii=False) + "\n")
    print("%d calendar files; no clock time or rule for: %s" % (len(files), "; ".join(skipped) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
