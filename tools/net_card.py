#!/usr/bin/env python3
"""The public copy of the printable net card: a private card PDF in, resources/indy-metro-net-card.pdf and its thumbnail out.

  pip install pymupdf
  python3 tools/net_card.py path/to/card.pdf
  python3 tools/net_card.py path/to/card.pdf --mine out.pdf    the same updates on the private card, which keeps its
                                                              owner, town, and map: for them alone, never the site

The card is made elsewhere for one person's radio, so it names who compiled it and is drawn around their town. This
takes that out (the text is removed from the file, not covered), puts HOOP's address in its place, swaps the map for a
plain one by town, and brings the MeshCore lines in step with the site. It stops without writing if anything personal
is left, or if a line it expects has moved, so read the message and look at every page before pushing.
"""
import json, re, sys
from pathlib import Path
import pymupdf as fitz

ROOT = Path(__file__).resolve().parent.parent
HEAD, HEADTXT, TEAL, INK, MUTE = (.086, .145, .235), (.725, .776, .839), (.059, .373, .42), (.145, .192, .239), (.42, .42, .42)
WHITE, PALE = (1, 1, 1), (.98, .985, .992)
TOWNS = {   # town-level only, as on the site's own map: never a tower or a home
    "Lebanon": (40.048, -86.469, ["147.105"]), "Michigantown": (40.326, -86.393, ["462.625"]), "Tipton": (40.282, -86.041, ["443.125"]),
    "Noblesville": (40.046, -86.009, ["145.170"]), "Hortonville": (40.100, -86.150, ["443.950"]), "Anderson": (40.105, -85.680, ["146.820", "145.390", "444.675"]),
    "New Castle": (39.929, -85.370, ["147.390", "441.400"]), "Greenfield": (39.785, -85.769, ["145.330", "444.450"]), "Danville": (39.761, -86.526, ["145.130"]),
    "Greenwood": (39.614, -86.107, ["146.835", "443.525"]), "Shelbyville": (39.521, -85.777, ["145.480"]), "Martinsville": (39.428, -86.428, ["147.060"]),
    "Indianapolis": (39.768, -86.158, ["146.700", "146.880", "146.970", "147.210", "146.745", "443.250"])}
COUNTIES = ["Boone", "Hamilton", "Madison", "Hendricks", "Marion", "Hancock", "Morgan", "Johnson", "Shelby", "Clinton", "Tipton", "Henry"]


def lines(page):
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            yield fitz.Rect(l["bbox"]), "".join(s["text"] for s in l["spans"]), l["spans"][0]


MESH = [   # Indiana Mesh Alliance's radio standards (docs.indianamesh.org) and data/settings/meshcore.json: change with them
    ("Settings: USA/Canada preset · 910.525 MHz · BW 62.5 · SF 7 · CR 5", 1),
    ("Path hash 2-byte · Region blank · Channels: Public and #meshnet", 1),
    ("Repeater: set radio 910.525,62.5,7,5 · set path.hash.mode 1", 0),
    ("Flash at flasher.meshcore.io: Companion = handheld, Repeater = fixed node", 0),
    ("Radio check: #meshnet, Sundays and Thursdays, 8:00 to 8:10 PM, your local time", 1),
    ("Send an airport code near you, your radio, and months on the mesh. Reply \"heard\" to others", 0),
    ("Guides: docs.indianamesh.org · live map: map.okimesh.org", 1)]


def main(src, mine=None):
    doc, todo = fitz.open(src), []

    def swap(page, match, new, fill=None, color=None, bold=None, size=None, right=False):
        """Remove each line that matches and write the new words in its place."""
        hit = [(r, t, s) for r, t, s in lines(page) if re.search(match, t)]
        if not hit:
            sys.exit("page %d: no line matches %r; the card's layout changed" % (page.number + 1, match))
        for r, t, s in hit:
            page.add_redact_annot(r, fill=fill or False)
            text = new(t) if callable(new) else new
            b = ("Bold" in s["font"]) if bold is None else bold
            c = color or tuple(((s["color"] >> k) & 255) / 255 for k in (16, 8, 0))
            todo.append((page.number, r, text, "hebo" if b else "helv", size or s["size"], c, s["origin"][1], right))

    a, d = doc[0], doc[3]
    if not mine:
        for page in doc:
            swap(page, r"^Indianapolis Metro · ", "Indianapolis Metro", right=True)
            swap(page, r"Compiled by", lambda t: re.sub(r"Compiled by.*", "HOOP · mutiny19.github.io/hoop", t), right=True)
        swap(a, r"\(home\)", lambda t: t.replace(" (home)", ""))
    table = net_table(a)
    if not any(t.startswith("Indiana preset") for _, t, _ in lines(a)):
        sys.exit("page 1: the MeshCore box is not where it was")
    a.add_redact_annot(fitz.Rect(505, 383.5, 770, 420.9), fill=WHITE)
    swap(d, r"^RADIO \(Indiana", "RADIO: USA/Canada preset, 910.525 · BW 62.5 · SF 7 · CR 5")
    swap(d, r"^CHANNELS: #public", "Path hash 2-byte · Region blank · Channels: Public and #meshnet", bold=True, color=TEAL)
    swap(d, r"also: #emergency", "Guides: docs.indianamesh.org · live map: map.okimesh.org")
    swap(d, r"^LOCAL: CIMN", "RADIO CHECK: #meshnet, Sun + Thu, 8:00 to 8:10 PM local time")
    swap(d, r"^okimesh\.org · cimesh", "Everyone checks in. How: mutiny19.github.io/hoop/meshnet")
    if any("5 chans" in t for _, t, _ in lines(d)):     # the FCC changed 60 m on February 13, 2026
        swap(d, r"^5 chans", "5.33 - 5.41"); swap(d, r"^General\+ \(shared federal\)", "General+ (4 channels + 5.3515-5.3665)")

    imgs = a.get_images()
    if len(imgs) != 1:
        sys.exit("page 1: expected one picture (the map), found %d" % len(imgs))
    box = a.get_image_rects(imgs[0][0])[0]
    own_map = doc.extract_image(imgs[0][0])["image"] if mine else None
    a.add_redact_annot(box, fill=WHITE)
    for page in doc:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    for n, r, text, font, size, color, base, right in todo:
        text = text.replace(" — ", ": ")                            # the built-in font has no long dash
        w = fitz.get_text_length(text, font, size)
        doc[n].insert_text((770 - w if right else r.x0, base), text, fontname=font, fontsize=size, color=color)
    table()
    for i, (text, bold) in enumerate(MESH):
        a.insert_text((510, 390.4 + i * 6.7), text, fontname="hebo" if bold else "helv", fontsize=5.8, color=TEAL if bold else INK)
    if mine:
        a.insert_image(fitz.Rect(505, 434, 675, 604), stream=own_map)
        doc.save(mine, garbage=4, deflate=True)
        print("wrote %s for its owner; never put this one on the site" % mine)
        return
    town_map(a, fitz.Rect(505, 435, 770, 604))

    doc.set_metadata({"title": "Indianapolis metro channel and net reference card", "author": "HOOP", "subject": "mutiny19.github.io/hoop"})
    doc.del_xml_metadata()
    out = ROOT / "resources/indy-metro-net-card.pdf"
    data = doc.tobytes(garbage=4, deflate=True, clean=True)
    check = fitz.open("pdf", data)
    words = "\n".join(p.get_text() for p in check)
    bad = re.findall(r"Compiled by.*|\(home\)|\(4[67]\d{3}\)|distance from.*", words)
    if bad:
        sys.exit("still in the file: %s; nothing written" % bad)
    out.write_bytes(data)
    pix = check[0].get_pixmap(matrix=fitz.Matrix(480 / 792, 480 / 792), alpha=False)
    pix.save(ROOT / "assets/net-card-thumb.png")
    print("wrote %s, %d pages, %d KB, and the thumbnail" % (out.name, len(check), len(data) // 1024))


ADD = [   # nets HOOP lists that belong on the card even when the private one leaves them out: day, 24-hour time, name, channel, frequency, access
    ("Sun", "20:00", "#meshnet, radio check for the mesh  [MESH]", "-", "MeshCore", "#meshnet, 8p local"),
    ("Thu", "19:00", "West Lafayette 650 Round Table  [GMRS]", "130", "462.650", "D664"),
    ("Thu", "20:00", "#meshnet, radio check for the mesh  [MESH]", "-", "MeshCore", "#meshnet, 8p local")]


def net_table(page):
    """Take the weekly schedule's rows off the page and return the step that draws them back, with ADD worked in."""
    xs, order = (26, 50, 84, 300, 325, 370), ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    edge = {k: next((r for r, t, _ in lines(page) if t.startswith(k)), None) for k in ("WEEKLY NET", "MONTHLY")}
    if not all(edge.values()):
        sys.exit("page 1: the weekly or monthly heading is gone; the card's layout changed")
    top, end = 73.6, 339.4
    rows = {}
    for r, t, s in lines(page):
        if r.x0 < 490 and top < s["origin"][1] < end:
            rows.setdefault(round(s["origin"][1], 1), {})[min(xs, key=lambda x: abs(x - r.x0))] = (t, s)
    got = []
    for y in sorted(rows):
        c = rows[y]
        if len(c) != 6 or c[26][0] not in order:
            sys.exit("page 1: could not read the schedule row %s" % [v[0] for v in c.values()])
        h, m, ap = re.match(r"(\d+):(\d\d)([ap])", c[50][0]).groups()
        got.append((order.index(c[26][0]), "%02d:%s" % (int(h) % 12 + (12 if ap == "p" else 0), m), [(c[x][0], "hebo" if "Bold" in c[x][1]["font"] else "helv", c[x][1]["color"]) for x in xs]))
    for day, tm, name, ch, freq, acc in ADD:
        key = name.split("  [")[0].split(",")[0]
        if any(g[0] == order.index(day) and key in g[2][2][0] for g in got):
            continue                                                # the private card has it now
        h, m = int(tm[:2]), tm[3:]
        green, teal = 0x2E7D32, 0x0F5F6B
        got.append((order.index(day), tm, [(day, "hebo", 0), ("%d:%s%s" % (h % 12 or 12, m, "p" if h > 11 else "a"), "helv", 0), (name, "helv" if "GMRS" in name else "hebo", green if "GMRS" in name else teal),
                                          (ch, "helv", 0x6B6B6B), (freq, "helv", 0x6B6B6B), (acc, "helv", 0x6B6B6B)]))
    got.sort(key=lambda g: g[:2])
    page.add_redact_annot(fitz.Rect(22, top, 492, end), fill=WHITE)

    def draw():
        step = (end - top) / len(got); size = min(6.5, step * .9)
        for i, (_, _, cells) in enumerate(got):
            y = top + i * step
            if i % 2 == 0:
                page.draw_rect(fitz.Rect(22, y, 492, y + step), color=None, fill=(.949, .957, .969))
            for x, (t, font, c) in zip(xs, cells):
                page.insert_text((x, y + step * .77), t, fontname=font, fontsize=size, color=tuple(((c >> k) & 255) / 255 for k in (16, 8, 0)))
        print("schedule: %d rows" % len(got))
    return draw


def town_map(page, box):
    geo = json.loads((ROOT / "data/in-counties.json").read_text())
    shapes = county_rings(geo)
    page.insert_text((box.x0 + 2, box.y0 + 6), "Net repeaters by town (town centers, not towers)", fontname="hebo", fontsize=6, color=INK)
    area = fitz.Rect(box.x0, box.y0 + 10, box.x1, box.y1)
    pts = [p for c in COUNTIES for p in shapes[c]]
    x0, x1, y0, y1 = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    k = .7673                                                        # cos(39.9 N)
    s = min(area.width / ((x1 - x0) * k), area.height / (y1 - y0))
    ox = area.x0 + (area.width - (x1 - x0) * k * s) / 2
    f = lambda lon, lat: fitz.Point(ox + (lon - x0) * k * s, area.y0 + (y1 - lat) * s)
    for c in COUNTIES:
        ring = [f(*p) for p in shapes[c]]
        page.draw_polyline(ring + ring[:1], color=(.75, .79, .85), fill=PALE, width=.5)
    for town, (lat, lon, freqs) in TOWNS.items():
        p = f(lon, lat); left = town in ("Hortonville",)
        gm = all(x.startswith("46") for x in freqs)
        page.draw_circle(p, 1.7, color=None, fill=(.17, .5, .2) if gm else (.12, .3, .48))
        if left:                                                    # one line, clear of the town to its west
            freqs, town = [], town + " " + " · ".join(freqs)
        rows = [(town, "hebo", INK)] + [(" · ".join(freqs[i:i + 2]), "helv", MUTE) for i in range(0, len(freqs), 2)]
        for i, (t, font, col) in enumerate(rows):
            w = fitz.get_text_length(t, font, 5)
            x = p.x - 3 - w if left else p.x + 3
            page.insert_text((x, p.y + 1.6 + i * 5.4), t, fontname=font, fontsize=5, color=col)


def county_rings(geo):
    return {name: c["rings"][0] for name, c in geo["counties"].items()}


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[2] == "--mine":
        main(sys.argv[1], sys.argv[3])
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit(__doc__)
