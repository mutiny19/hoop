#!/usr/bin/env python3
"""Log #meshnet check-ins from the MeshCore #meshnet hashtag channel.

#meshnet runs Sundays and Thursdays at 8:00 PM local time for ten minutes. Indiana has two clocks, so this script reads two
windows a night, 8:00 PM US Eastern and 8:00 PM US Central (an hour later), and merges them into one net: someone near the
zone line who checks in at both is still one check-in per radio. Each window is read with a 3-minute buffer each side
(7:57:00 through 8:12:59), and nothing outside the two is read, from CoreScope instances that store packets uploaded by community
observers (OKI Mesh's map.okimesh.org by default; more can be listed in SOURCES), decrypts the public #meshnet channel itself, and keeps
one check-in per radio (a person may check in from several).

What is written to data/meshnet/log.json: time, airport code (and that airport's public location), device
model, months on the mesh, hop count and how many observers heard it. What is never written: sender
names, callsigns, observer names, chatter text. Names are used in memory only, to count each person once.

Hashtag channels are public by construction: the key is the first 16 bytes of SHA-256 of the channel name,
which is what every MeshCore app does when you join #meshnet.

  python3 tools/meshnet_log.py                 # log the net that ended most recently, if any (the workflow)
  python3 tools/meshnet_log.py --date 2026-10-25   # log one net by date, while the source still holds it
"""
import argparse, hashlib, hmac, json, os, re, struct, sys, urllib.parse, urllib.request
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:  # pragma: no cover
    sys.exit("needs the 'cryptography' package: pip install cryptography")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "meshnet", "log.json")
AIRPORTS = os.path.join(ROOT, "tools", "meshnet_airports.json")
# Any CoreScope instance (same /api/packets) can be listed; check-ins are merged, one per sender across all of them.
# OKI Mesh (Ohio, Kentucky, Indiana), Chicagoland Mesh (reaches Northwest Indiana), FWA Mesh (the Fort Wayne area),
# EVVmesh (the Evansville area), NashMesh (the Nashville area, on Central time), and NWI Mesh Net (Lake, Porter, and LaPorte counties, on Central time) run open ones. Where a CoreScope lists #meshnet as a channel (OKI's does), a net
# night costs it a channel list, a page or two of that channel, and one small lookup per check-in kept; elsewhere,
# two to four requests for the windows' group-text packets, which are decrypted here.
# LetsMesh and Waev publish no public API, so they are not read.
SOURCES = ["https://map.okimesh.org", "https://corescope.chicagolandmesh.org", "https://map.fwamesh.net", "https://scope.evvmesh.org", "https://analyzer.nashme.sh",
           "https://corescope.nwimesh.net"]
CHANNEL = "#meshnet"
TZ = ZoneInfo("America/Indiana/Indianapolis")
ZONES = [("Eastern", TZ), ("Central", ZoneInfo("America/Chicago"))]   # one window each, in this order; times in the log stay Eastern
NET_DAYS = {6: "Sun", 3: "Thu"}          # Python weekday numbers
START, MINUTES = (19, 57), 16            # 7:57:00 up to, not including, 8:13:00: the 8:00-8:10 net plus 3 minutes each side
MAX_PAGES = 6                             # a net window is ~50-500 packets; never more than 3,000 per source
SETTLE = timedelta(minutes=8)            # observers upload within seconds; a read this long after the window is final
WAIT_MAX = timedelta(hours=5)             # --wait: the longest a run that started early sits until tonight's window is final
LOOKBACK_HOURS = 30                      # scheduled runs log a net that ended in the last 30 hours (GitHub often starts them 5-7 h late)
UA = "HOOP-meshnet-log/1.0 (+https://github.com/mutiny19/hoop)"


# ---------- MeshCore group text ----------
KEY = hashlib.sha256(CHANNEL.encode()).digest()[:16]
CHAN_BYTE = hashlib.sha256(KEY).digest()[0]


def payload(raw_hex):
    b = bytes.fromhex(raw_hex)
    route, ptype, i = b[0] & 0x03, (b[0] >> 2) & 0x0F, 1
    if route in (0, 3):                  # transport routes carry 4 bytes of transport codes first
        i += 4
    plen = b[i]; i += 1
    size, hops = (plen >> 6) + 1, plen & 0x3F
    return ptype, hops, b[i + size * hops:]


def decrypt(raw_hex):
    """Return (sender, text, hops) for a #meshnet packet, else None. MAC-checked, so other channels never pass."""
    try:
        ptype, hops, p = payload(raw_hex)
    except (ValueError, IndexError):
        return None
    if ptype != 5 or len(p) < 19 or p[0] != CHAN_BYTE:
        return None
    mac, ct = p[1:3], p[3:]
    if len(ct) % 16 or hmac.new(KEY + bytes(16), ct, hashlib.sha256).digest()[:2] != mac:
        return None
    d = Cipher(algorithms.AES(KEY), modes.ECB()).decryptor()
    pt = d.update(ct) + d.finalize()
    body = pt[5:].split(b"\0", 1)[0].decode("utf-8", "replace")
    sender, sep, text = body.partition(": ")
    if not sep:
        return None
    return sender.strip(), text.strip(), hops


# ---------- check-in format: airport, device model, time on the mesh ----------
DUR = re.compile(r"^(?:about\s+|~\s*)?(\d+(?:\.\d+)?)\+?\s*(months?|mos?|m|years?|yrs?|yr|y|weeks?|wks?|wk|w|days?|d)\.?$", re.I)
UNIT = {"m": 1, "y": 12, "w": 12 / 52, "d": 12 / 365}


DEVICE_HINT = re.compile(r"\d|heltec|t-?deck|t-?beam|t-?echo|wio|seeed|xiao|rak|lilygo|cardputer|station|sensecap|"
                         r"tracker|ikoka|nano|solar|repeater|companion|pager|phone|radio|node", re.I)


def _months(s):
    s = s.strip()
    if re.fullmatch(r"(?:brand\s+)?new|first\s+(?:net|time|day)", s, re.I):
        return 0.0
    m = DUR.match(s)
    return round(float(m.group(1)) * UNIT[m.group(2)[0].lower()], 1) if m else None


# People mark a bot's check-in so a newcomer knows why it does not answer: "(bot) KFWA, ...", "[bot]", "bot:", or a
# robot emoji, at the start or the end. The mark is taken off before the check-in is read, and kept as "bot": true.
_BOT = r"(?:[\(\[]\s*bot\s*[\)\]]|\U0001F916)"
BOT_MARK = re.compile(rf"^\s*(?:{_BOT}|bot\b\s*[:\-–]?)\s*[:,\-–]?\s*|\s*{_BOT}\s*$|\s*{_BOT}(?=\s*[,·|;/])", re.I)


def unmark_bot(text):
    """('KFWA, T-Deck, 5 months', True) for '(bot) KFWA, T-Deck, 5 months'; the text unchanged and False when unmarked."""
    out, n = BOT_MARK.subn("", text)
    return (out.strip(), True) if n else (text, False)


def parse_checkin(text, airports=None):
    """'KUMP, Wio L1 E-ink, 2 months' or 'IND · Heltec V3 · 4 mo' -> (code, device, months), else None.
    Without separators ('Ind Heltec 3 months') it is accepted only when the first word is a known airport code,
    so ordinary chatter that happens to end in a duration is never logged.
    Lenient on purpose, because the format trips people up: when the message starts with a known airport code,
    the device and the months are optional and can come in any order ('KUMP', 'KUMP Heltec V3', 'KUMP, 4 months').
    A missing device is stored as "" and missing months as None."""
    parts = [x.strip(" .") for x in re.split(r"\s*[,·|;/]\s*|\s+[-–]\s+", text.strip()) if x.strip(" .")]
    if len(parts) < 3 and airports is not None:
        sp = re.fullmatch(r"\s*([A-Za-z]{3,4})\s+(.+?)\s+((?:about\s+|~\s*)?\d+(?:\.\d+)?\+?\s*[A-Za-z]+\.?|(?:brand\s+)?new)\s*", text, re.I)
        if sp and place(sp.group(1).upper(), airports)[1]:
            parts = [sp.group(1), sp.group(2).strip(" ,;-–"), sp.group(3)]
    if len(parts) >= 3 and re.fullmatch(r"[A-Za-z]{3,4}", parts[0]):
        months = _months(parts[-1])
        device = " ".join(parts[1:-1]).strip()
        if months is not None and device and len(device) <= 40 and "@[" not in device:
            return parts[0].upper(), device, months
    return _lenient(text, airports)


def _lenient(text, airports):
    if airports is None or "@[" in text:
        return None
    t = text.strip(" .!")
    m = re.match(r"([A-Za-z]{3,4})\b[\s,·|;/:-]*(.*)$", t, re.S)
    if not m or not place(m.group(1).upper(), airports)[1]:
        return None
    code, rest = m.group(1).upper(), m.group(2).strip(" .")
    if len(rest) > 60:
        return None
    bits = [b.strip(" .") for b in re.split(r"\s*[,·|;/]\s*|\s+[-–]\s+", rest) if b.strip(" .")] if rest else []
    if len(bits) == 1 and _months(bits[0]) is None:          # 'Heltec V3 4 months' with no commas
        d = re.match(r"(.+?)\s+((?:about\s+|~\s*)?\d+(?:\.\d+)?\+?\s*[A-Za-z]+\.?|(?:brand\s+)?new)$", bits[0], re.I)
        if d and _months(d.group(2)) is not None:
            bits = [d.group(1), d.group(2)]
        else:                                                  # '1 year Heltec V4': months first
            d = re.match(r"((?:about\s+|~\s*)?\d+(?:\.\d+)?\+?\s*[A-Za-z]+\.?)\s+(.+)$", bits[0], re.I)
            if d and _months(d.group(1)) is not None:
                bits = [d.group(1), d.group(2)]
    months, device = None, []
    for b in bits:
        mo = _months(b)
        if mo is not None and months is None:
            months = mo
        else:
            device.append(b)
    device = " ".join(device).strip(" ,;-–")
    if device and (len(device) > 40 or not DEVICE_HINT.search(device)):
        device = ""                                            # chatter after the code, not a radio: keep the code only
        if months is None and len(rest.split()) > 2:
            return None                                        # 'IND is busy tonight' is not a check-in
    return code, device, months


def place(code, airports):
    lid = code[1:] if len(code) == 4 and code[0] == "K" else code
    a = airports.get(lid) if len(lid) == 3 else None
    return lid, a


# ---------- source ----------
def get(url, timeout=60, tries=2):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(1, tries + 1):                        # one more try, a minute later, if a source is slow to answer
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except OSError:
            if attempt == tries:
                raise
            time.sleep(60)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def windows_for(day):
    """Each zone's window on that date: [(name, start, end)], earliest first."""
    out = []
    for name, tz in ZONES:
        start = datetime(day.year, day.month, day.day, *START, tzinfo=tz)
        out.append((name, start, start + timedelta(minutes=MINUTES)))
    return out


def window_for(day):
    """The whole net night: from the first window's start to the last window's end."""
    w = windows_for(day)
    return w[0][1].astimezone(TZ), w[-1][2].astimezone(TZ)


def latest_window(now):
    for back in range(0, 4):
        day = (now - timedelta(days=back)).date()
        if day.weekday() in NET_DAYS:
            start, end = window_for(day)
            if end <= now:
                return (start, end) if now - end <= timedelta(hours=LOOKBACK_HOURS) else None
    return None


_CHANNEL = {}   # per source: (messages newest first, how far back they reach), so two windows cost one read


def channel_rows(source, start):
    """The #meshnet messages a CoreScope already holds under that channel's name, back to `start`, or None if it
    does not list the channel (then the caller reads the window's packets and decrypts them itself).
    Far lighter for the source than the packet read: one channel, already decoded, about a second to answer.
    The endpoint has no time filter, so pages run back from the newest until one reaches before the window."""
    if source in _CHANNEL and _CHANNEL[source][1] <= iso(start):
        return _CHANNEL[source][0]
    names = [c.get("hash") for c in get(f"{source}/api/channels").get("channels", []) if (c.get("name") or "").lower() == CHANNEL]
    if not names:
        return None
    rows, off, oldest = [], 0, "9"
    for _ in range(MAX_PAGES):
        page = get(f"{source}/api/channels/{urllib.parse.quote(names[0], safe='')}/messages?limit=500&offset={off}").get("messages") or []
        rows += page
        off += len(page)
        if not page:
            oldest = ""                                         # the whole channel was read
            break
        oldest = min(m.get("first_seen") or m.get("timestamp") or "9" for m in page)
        if oldest < iso(start):
            break
    _CHANNEL[source] = (rows, oldest)
    return rows if oldest < iso(start) or not oldest else None  # could not reach back to the window: use the packet read


def heard_by(source, packet_hash):
    """How many observers heard one packet, and their region codes: one small lookup per kept check-in."""
    for pause in (5, 20, 0):                                    # three tries: these sources are slow some evenings
        try:
            obs = get(f"{source}/api/packets/{packet_hash}", timeout=30, tries=1).get("observations") or []
            time.sleep(0.2)
            return max(1, len({o.get("observer_id") for o in obs})), sorted({o["observer_iata"] for o in obs if o.get("observer_iata")})
        except (OSError, ValueError):
            time.sleep(pause)
    return None, []                                             # not known: written as null, never guessed


def collect(source, start, end, airports, check_oldest=False, zone=None):
    """A source that lists #meshnet as a channel is read by channel (see channel_rows). Otherwise: one request per
    page of the 16-minute window (normally a single page). check_oldest is only for hand-run
    backfills of an old date; it asks the source for its oldest packet, which is a heavier query."""
    by_channel = None
    try:
        by_channel = channel_rows(source, start)
    except (OSError, ValueError, LookupError) as e:
        print(f"{source}: channel read failed ({e}); reading the window's packets instead")
    if by_channel is not None:
        rows = [{"first_seen": m.get("first_seen") or m.get("timestamp"), "_msg": (str(m.get("sender") or "").strip(), str(m.get("text") or "").strip(), m.get("hops") or 0),
                 "_hash": m.get("packetHash")} for m in by_channel if m.get("sender") and (m.get("first_seen") or m.get("timestamp"))]
        return tally(source, rows, start, end, airports, zone)
    if check_oldest:
        oldest = get(f"{source}/api/packets?type=5&limit=1&order=asc&sort=timestamp")["packets"]
        if not oldest or oldest[0]["timestamp"] > iso(start):
            raise LookupError(f"{source} no longer holds packets from {iso(start)}")
    rows, off = [], 0
    for _ in range(MAX_PAGES):
        d = get(f"{source}/api/packets?type=5&groupByHash=true&limit=500&offset={off}&since={iso(start)}&until={iso(end)}")
        page = d["packets"]
        rows += page
        off += len(page)
        if not page or off >= d.get("total", 0):
            break
        # since/until are honoured but not in CoreScope's published spec. If a source ever ignores them, its pages run
        # past the window: stop as soon as a page reaches back before it, rather than walking the whole store.
        if any((x.get("first_seen") or x.get("timestamp") or "9") < iso(start) for x in page):
            break
    else:
        print(f"{source}: stopped after {MAX_PAGES} pages; the window may be incomplete")
    return tally(source, rows, start, end, airports, zone)


def most(a, b):
    """The larger observer count; None (a lookup that got no answer) gives way to a number."""
    return b if a is None else a if b is None else max(a, b)


def tally(source, rows, start, end, airports, zone):
    """Rows (packets, or channel messages carrying "_msg") inside the window -> one check-in per radio, and the message count."""
    first, messages = {}, 0
    for p in sorted(rows, key=lambda r: r.get("first_seen") or r["timestamp"]):
        seen = datetime.strptime(p.get("first_seen") or p["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if not (start <= seen < end):
            continue
        r = p.get("_msg") or decrypt(p.get("raw_hex") or "")
        if not r:
            continue
        sender, text, hops = r
        messages += 1
        text, bot = unmark_bot(text)
        c = parse_checkin(text, airports)
        if not c:
            continue
        code, device, months = c
        score = bool(device) + (months is not None)
        key = (sender, device.lower())                         # one check-in per radio: a person may test several
        bot = bot or bool(first.get(key, {}).get("bot"))        # marked once, marked for the net
        if key in first and first[key]["_score"] >= score:
            if bot:
                first[key]["bot"] = True
            continue                                            # keep each radio's most complete check-in
        lid, a = place(code, airports)
        first[key] = {
            "time": first[key]["time"] if key in first else seen.astimezone(TZ).strftime("%H:%M"),
            "code": (a.get("icao") or lid) if a else code,      # shown as people type it, e.g. KUMP
            **({"place": a["name"], "city": a["city"], "state": a["state"], "lat": a["lat"], "lon": a["lon"]} if a else {}),
            "device": device,
            "months": months,
            "hops": hops,
            "observers": p.get("observer_count") or 1,
            "regions": sorted(set(p.get("distinct_iatas") or ([p["observer_iata"]] if p.get("observer_iata") else []))),
            **({"window": zone} if zone else {}),               # set only for a window after the first (Central)
            **({"bot": True} if bot else {}),                   # the sender marked it as a bot's
            "_score": score,
            "_hash": p.get("_hash"),
        }
    for c in first.values():
        c.pop("_score", None)
        h = c.pop("_hash", None)
        if h:                                                   # channel messages do not say who heard them
            c["observers"], c["regions"] = heard_by(source, h)
    return fold(first), messages


def fold(d):
    """A bare check-in with no device ('KUMP') from someone who also named a device is the same radio: drop it."""
    named = {s for (s, dev) in d if dev}
    return {k: v for k, v in d.items() if k[1] or k[0] not in named}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="net date in Indiana, YYYY-MM-DD (a Sunday or Thursday)")
    ap.add_argument("--so-far", action="store_true", help="during tonight's net: save the check-ins heard so far, marked in progress")
    ap.add_argument("--wait", action="store_true", help="on a net night, if the window closes within %d hours, wait for it and then log" % (WAIT_MAX.seconds // 3600))
    ap.add_argument("--force", action="store_true", help="replace a logged net even if the new read has fewer check-ins")
    ap.add_argument("--source", action="append", help="CoreScope base URL; repeat for several (default: %s)" % ", ".join(SOURCES))
    a = ap.parse_args()
    partial = False
    if a.so_far:
        # A mid-net snapshot: tonight's window up to now, saved as in progress. The normal run after the window
        # closes replaces it (its read covers everything the snapshot had), and the skip check below never treats
        # a snapshot as final because it was logged before the window ended.
        now = datetime.now(TZ)
        if now.weekday() not in NET_DAYS:
            sys.exit("--so-far only works on a net night")
        start, end = window_for(now.date())
        if not (start <= now < end):
            sys.exit("--so-far only works on a net night between 7:58 PM Eastern and 8:13 PM Central")
        end, partial = now.replace(second=0, microsecond=0), True
    elif a.date:
        day = datetime.strptime(a.date, "%Y-%m-%d").date()
        if day.weekday() not in NET_DAYS:
            sys.exit(f"{a.date} is not a Sunday or Thursday")
        start, end = window_for(day)
        if end > datetime.now(TZ):
            sys.exit("that net has not finished yet")
    else:
        if a.wait:
            # GitHub starts this repo's scheduled runs hours late and drops some, so the schedule begins well before
            # the net. A run that lands in the hours before the window closes waits here, so the log is written
            # minutes after the net and not whenever a late run happens to start.
            now = datetime.now(TZ)
            if now.weekday() in NET_DAYS:
                due = window_for(now.date())[1] + SETTLE + timedelta(minutes=1)
                if timedelta(0) < due - now <= WAIT_MAX:
                    print(f"Waiting {int((due - now).total_seconds() // 60)} minutes for tonight's window to close.", flush=True)
                    time.sleep((due - now).total_seconds())
        w = latest_window(datetime.now(TZ))
        if not w:
            print("No #meshnet window ended in the last few hours; nothing to log.")
            return
        start, end = w
    sources = [u.rstrip("/") for u in (a.source or SOURCES)]
    log = {"nets": []}
    if os.path.exists(OUT):
        log = json.load(open(OUT, encoding="utf-8"))
    old = next((n for n in log.get("nets", []) if n["date"] == start.date().isoformat()), None)
    if old and old.get("partial") and not partial:
        old = dict(old, checkins=[])          # a snapshot never blocks or shrinks the final read
    # Light on the CoreScopes: once a net is logged from every source after its window closed, later runs that
    # night stop here without sending a single request. A source that failed the first time is still retried.
    if old and not a.force and set(sources) <= set(old.get("sources", [])) and \
            old.get("logged", "") >= iso(end + SETTLE):
        print(f"#meshnet {old['date']}: already logged from every source; not re-reading")
        return
    airports = json.load(open(AIRPORTS, encoding="utf-8"))["airports"]
    merged, messages, used = {}, 0, []
    spans = [(None if i == 0 else name, max(ws, start), min(we, end)) for i, (name, ws, we) in enumerate(windows_for(start.date()))]
    spans = [x for x in spans if x[1] < x[2]]                  # a mid-net snapshot may end before the second window opens
    for src in sources:
        try:
            got, n = {}, 0
            for i, (zone, ws, we) in enumerate(spans):
                g, k = collect(src, ws, we, airports, check_oldest=bool(a.date) and i == 0, zone=zone)
                n += k
                for key, c in g.items():
                    got.setdefault(key, c)                      # heard in both windows: the first one stands
            got = fold(got)
        except (LookupError, OSError, ValueError) as e:
            print(f"skipping {src}: {e}")
            continue
        used.append(src); messages = max(messages, n)
        for sender, c in got.items():
            m = merged.get(sender)
            if not m or c["time"] < m["time"]:
                if m:
                    c["observers"] = most(c["observers"], m["observers"]); c["regions"] = sorted(set(c["regions"]) | set(m["regions"]))
                merged[sender] = c
            else:
                m["observers"] = most(m["observers"], c["observers"]); m["regions"] = sorted(set(m["regions"]) | set(c["regions"]))
    if not used:
        sys.exit("no source could provide that window; not writing a partial log")
    checkins = sorted(fold(merged).values(), key=lambda c: c["time"])

    entry = {
        "date": start.date().isoformat(),
        "day": NET_DAYS[start.weekday()],
        "start": start.isoformat(),
        "end": (end - timedelta(seconds=1)).isoformat(),
        "logged": iso(datetime.now(timezone.utc)),
        "messages": messages,
        "sources": used,
        **({"partial": True} if partial else {}),
        "checkins": checkins,
    }
    if old and {k: v for k, v in old.items() if k != "logged"} == {k: v for k, v in entry.items() if k != "logged"}:
        print(f"#meshnet {entry['date']}: unchanged ({len(checkins)} check-ins)")
        return
    if old and len(entry["checkins"]) < len(old["checkins"]) and not a.force:
        # A source can drop old packets; a late re-read must not shrink a good log.
        print(f"#meshnet {entry['date']}: keeping the logged {len(old['checkins'])} check-ins; this read found only {len(entry['checkins'])} (use --force to replace)")
        return
    nets = [n for n in log.get("nets", []) if n["date"] != entry["date"]] + [entry]
    log = {
        "channel": CHANNEL,
        "sources": used,
        "about": "One check-in per radio heard by community observers between 7:57 and 8:13 PM on net nights, in two windows: "
                 "US Eastern time, then US Central time. Times are US Eastern; a check-in from the second window carries "
                 "\"window\": \"Central\", and one its sender marked as a bot's carries \"bot\": true. \"observers\" is null where the source did not answer how many heard it. "
                 "No names, callsigns or message text are stored.",
        "nets": sorted(nets, key=lambda n: n["date"], reverse=True),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"#meshnet {entry['date']}: {len(checkins)} check-ins from {messages} channel messages")


if __name__ == "__main__":
    main()
