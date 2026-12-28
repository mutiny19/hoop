#!/usr/bin/env python3
"""The public copy of the printable net card: a private card PDF in, resources/indy-metro-net-card.pdf and its thumbnail out.

  pip install pymupdf
  python3 tools/net_card.py path/to/card.pdf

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


def main(src):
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

    for page in doc:
        swap(page, r"^Indianapolis Metro · ", "Indianapolis Metro", right=True)
        swap(page, r"Compiled by", lambda t: re.sub(r"Compiled by.*", "HOOP · mutiny19.github.io/hoop", t), right=True)
    a, d = doc[0], doc[3]
    swap(a, r"\(home\)", lambda t: t.replace(" (home)", ""))
    swap(a, r"^#public ", "Radio check: #meshnet, Sundays and Thursdays, 8:00 to 8:10 PM, your local time", bold=True, color=TEAL)
    swap(a, r"^#weather ", "Send an airport code near you, your radio, and months on the mesh. Reply \"heard\" to others", )
    swap(a, r"^CIMN ", "Indiana guides: docs.indianamesh.org · live map: map.okimesh.org")
    swap(d, r"^CHANNELS: #public", "GUIDES: docs.indianamesh.org (Indiana Mesh Alliance)")
    swap(d, r"also: #emergency", "Live map: map.okimesh.org")
    swap(d, r"^LOCAL: CIMN", "RADIO CHECK: #meshnet, Sun + Thu, 8:00 to 8:10 PM local time")
    swap(d, r"^okimesh\.org · cimesh", "Everyone checks in. How: mutiny19.github.io/hoop/meshnet")
    if any("5 chans" in t for _, t, _ in lines(d)):     # the FCC changed 60 m on February 13, 2026
        swap(d, r"^5 chans", "5.33 - 5.41"); swap(d, r"^General\+ \(shared federal\)", "General+ (4 channels + 5.3515-5.3665)")

    imgs = a.get_images()
    if len(imgs) != 1:
        sys.exit("page 1: expected one picture (the map), found %d" % len(imgs))
    box = a.get_image_rects(imgs[0][0])[0]
    a.add_redact_annot(box, fill=WHITE)
    for page in doc:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    for n, r, text, font, size, color, base, right in todo:
        text = text.replace(" — ", ": ")                            # the built-in font has no long dash
        w = fitz.get_text_length(text, font, size)
        doc[n].insert_text((770 - w if right else r.x0, base), text, fontname=font, fontsize=size, color=color)
    town_map(a, fitz.Rect(505, 424, 770, 604))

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
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
