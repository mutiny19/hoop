/* Home page: statewide map band (repeaters, NWS alerts, nets, Kp), dashboard, settings accordion, report form. */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  window.HOOP = window.HOOP || {};
  var P = function (lat, lon) { return [191.3 * lon + 16854, -250 * lat + 10440]; };
  HOOP.project = P;
  var $ = function (id) { return document.getElementById(id); };
  var el = function (tag, attrs, parent) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var ago = function (iso) {
    var d = (Date.now() - Date.parse(iso)) / 86400000;
    if (d < 1) return Math.max(1, Math.round(d * 24)) + " h";
    if (d < 60) return Math.round(d) + " d";
    return Math.round(d / 30) + " mo";
  };
  var stats = {}, alertCount = null, lastNet = null, obs = null, netsOnAir = null, netsSoon = null;

  /* ---------- MeshCore repeaters (nightly inventory) ---------- */
  fetch("data/meshcore-nodes.json", { cache: "no-cache" }).then(function (r) { return r.json(); }).then(function (d) {
    stats = d.stats || {};
    var g = $("lyr-meshcore"), quiet = el("g", { fill: "none", stroke: "#F2B500", "stroke-opacity": "0.55", "stroke-width": "1.5" }, g),
        live = el("g", { fill: "#F2B500", stroke: "#0D1320", "stroke-width": "1.5" }, g);
    d.repeaters.forEach(function (r) {
      var xy = P(r.lat, r.lon), fresh = (Date.now() - Date.parse(r.seen)) < 30 * 86400000;
      var c = el("circle", { cx: xy[0].toFixed(1), cy: xy[1].toFixed(1), r: fresh ? 4 : 3.5 }, fresh ? live : quiet);
      el("title", {}, c).textContent = r.name + " · last advert " + ago(r.seen) + " ago";
    });
    var date = d.generated.slice(0, 10);
    $("pillCount").textContent = " (" + stats.in_repeaters_30d + " in Indiana, map feed " + date + ")";
    var stale = Date.now() - Date.parse(d.generated) > 3 * 86400000;   // the nightly job should never be this far behind
    $("srcbadge").textContent = "REPEATERS: MAP.MESHCORE.IO, " + date + (stale ? " (STALE: NIGHTLY UPDATE HAS STOPPED)" : "") + " · ALERTS: NWS, LIVE";
    if (stale) { $("srcbadge").style.background = "#FFA8A8"; $("srcbadge").innerHTML += ' · <a href="https://github.com/mutiny19/hoop/actions" target="_blank" rel="noopener" style="color:#16223C">check the nightly job</a>'; }
    $("healthDate").textContent = "MAP FEED " + date;
    /* newest first: "added" is the day the official map first listed the repeater */
    var newest = d.repeaters.filter(function (r) { return r.in && r.added && Date.now() - Date.parse(r.seen) < 30 * 86400000; })   /* heard lately too: the map sometimes lists an old advert as a new entry */.sort(function (a, b) { return a.added < b.added ? 1 : a.added > b.added ? -1 : 0; }).slice(0, 6);
    $("health").innerHTML = newest.map(function (r) {
      var days = (Date.now() - Date.parse(r.seen)) / 86400000, c = days < 2 ? "#40C057" : days < 30 ? "#FAB005" : "#FA5252";
      return '<div><span><span class="dot" style="background:' + c + '"></span>' + esc(r.name || "(no name)") + (r.county ? ' <small style="color:var(--map-muted)">' + esc(r.county) + " Co</small>" : "") + "</span><span>added " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][+r.added.slice(5, 7) - 1] + " " + +r.added.slice(8, 10) + "</span></div>";
    }).join("") || '<div class="empty">The list fills in after tonight\'s update.</div>';
    renderCoverage(d);
    renderTiles();
    HOOP.repeaters = d.repeaters; HOOP.counties = d.counties; HOOP.project = P; window.dispatchEvent(new Event("hoop:repeaters"));
  }).catch(function () {
    $("pillCount").textContent = " (map data unavailable right now)";
  });

  /* ---------- NWS alerts, live (map: Indiana + neighbors; list: Indiana) ---------- */
  var ALERTS_URL = "https://api.weather.gov/alerts/active?area=IN,IL,OH,KY,MI";
  var COLORS = [[/tornado/i, "#FF6B6B", "#2A1414", "#FFA8A8"], [/severe thunderstorm/i, "#FFA94D", "#2A1E10", "#FFC078"],
                [/flood/i, "#40C057", "#12241A", "#8CE99A"], [/winter|ice|snow|blizzard|freeze|frost|chill/i, "#74C0FC", "#10202C", "#A5D8FF"],
                [/.*/, "#B197FC", "#1D1830", "#D0BFFF"]];
  var colorFor = function (ev) { for (var i = 0; i < COLORS.length; i++) if (COLORS[i][0].test(ev)) return COLORS[i]; };
  var rank = function (e) { return /warning/i.test(e) ? 0 : /watch/i.test(e) ? 1 : 2; };
  /* Most watches and advisories cover zones and carry no polygon of their own: draw those zones from data/nws-zones.json
     (written weekly by tools/update_zones.py), so a visit makes no per-zone requests. A zone missing from the file
     (the NWS added one since) is fetched singly if it is Indiana's, at most 10 per refresh. */
  var zonesFile = fetch("data/nws-zones.json").then(function (r) { return r.ok ? r.json() : { zones: {} }; })
    .then(function (d) { return d.zones || {}; }).catch(function () { return {}; });
  var zoneCache = {};
  function zoneGeom(url, known, budget) {
    var id = url.split("/").pop();
    if (known[id]) return Promise.resolve({ type: "MultiPolygon", coordinates: known[id] });
    if (!/^INZ/.test(id) || budget.left-- <= 0) return Promise.resolve(null);   // only Indiana zones are worth a single fetch
    if (!zoneCache[url]) zoneCache[url] = fetch(url, { headers: { Accept: "application/geo+json" } })
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { return d && d.geometry; }).catch(function () { return null; });
    return zoneCache[url];
  }
  function geomPath(geom) {
    var polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? geom.coordinates : [];
    return polys.map(function (poly) {
      return poly.map(function (ring) { return "M" + ring.map(function (p) { var xy = P(p[1], p[0]); return xy[0].toFixed(1) + " " + xy[1].toFixed(1); }).join("L") + "Z"; }).join("");
    }).join("");
  }
  var isIndiana = function (f) { return ((f.properties.geocode || {}).UGC || []).some(function (u) { return u.indexOf("IN") === 0; }); };
  function loadAlerts() {
    Promise.all([fetch(ALERTS_URL, { headers: { Accept: "application/geo+json" } }).then(function (r) {
      if (!r.ok) throw new Error(r.status); return r.json();
    }), zonesFile]).then(function (res) {
      var d = res[0], known = res[1], budget = { left: 10 };
      var feats = (d.features || []).filter(function (f) { return f.properties && f.properties.status === "Actual"; });
      feats.sort(function (a, b) { return rank(b.properties.event) - rank(a.properties.event); });   // advisories first, warnings on top
      var jobs = feats.map(function (f) {
        if (f.geometry) return Promise.resolve([{ g: f.geometry, storm: true }]);
        return Promise.all((f.properties.affectedZones || []).slice(0, 60).map(function (u) { return zoneGeom(u, known, budget); })).then(function (gs) {
          return gs.filter(Boolean).map(function (g) { return { g: g, storm: false }; });
        });
      });
      return Promise.all(jobs).then(function (shapes) {
        var layer = $("lyr-weather"), frag = document.createDocumentFragment();
        feats.forEach(function (f, i) {
          var c = colorFor(f.properties.event), warn = /warning/i.test(f.properties.event);
          shapes[i].forEach(function (s) {
            var path = el("path", { d: geomPath(s.g), fill: c[1], "fill-opacity": s.storm ? "0.22" : "0.14",
              stroke: s.storm ? c[1] : "none", "stroke-width": s.storm ? "3" : "0", "stroke-linejoin": "round" }, frag);
            if (warn && s.storm) path.setAttribute("class", "pulse");
            el("title", {}, path).textContent = f.properties.event + ": " + f.properties.areaDesc;
          });
        });
        layer.textContent = ""; layer.appendChild(frag);
        renderAlertList(feats.filter(isIndiana));
      });
    }).catch(function () {
      $("alerts").innerHTML = '<div class="empty">Couldn\'t reach the National Weather Service. Check <a href="https://www.weather.gov/" target="_blank" rel="noopener">weather.gov</a>.</div>';
    });
  }
  /* Where to read an alert in full: the Weather Service's own page of active statements for one zone and county the alert covers.
     (An alert has no readable page of its own; its "web" field is only weather.gov.) Zone alerts name their zones; a storm-based
     warning names counties, so its zone is the one its outline starts in. Falls back to weather.gov when neither can be worked out. */
  var ZONES = {};
  zonesFile.then(function (z) { ZONES = z || {}; });
  function inRing(pt, ring) {
    var x = pt[0], y = pt[1], inside = false;
    for (var i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      var a = ring[i], b = ring[j];
      if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) inside = !inside;
    }
    return inside;
  }
  function zoneAt(pt) {
    for (var id in ZONES) if (id.indexOf("INZ") === 0 && ZONES[id].some(function (poly) { return inRing(pt, poly[0]); })) return id;
    return null;
  }
  function alertUrl(f) {
    var g = f.properties.geocode || {}, ugc = (g.UGC || []).filter(function (u) { return u.indexOf("IN") === 0; });
    var zone = ugc.filter(function (u) { return u.charAt(2) === "Z"; })[0], county = ugc.filter(function (u) { return u.charAt(2) === "C"; })[0];
    var same = (g.SAME || []).filter(function (s) { return s.indexOf("018") === 0; })[0];
    if (!county && same) county = "INC" + same.slice(3);
    if (!zone && f.geometry) {
      var c = f.geometry.coordinates, ring = f.geometry.type === "Polygon" ? c[0] : f.geometry.type === "MultiPolygon" ? c[0][0] : null;
      if (ring) for (var i = 0; i < ring.length && !zone; i++) zone = zoneAt(ring[i]);
    }
    return zone && county ? "https://forecast.weather.gov/showsigwx.php?warnzone=" + zone + "&warncounty=" + county : "https://www.weather.gov/";
  }
  function renderAlertList(feats) {
    alertCount = feats.length;
    var box = $("alerts");
    if (!feats.length) box.innerHTML = '<div class="empty">No active National Weather Service alerts for Indiana right now.</div>';
    else {
      feats = feats.slice().sort(function (a, b) { return rank(a.properties.event) - rank(b.properties.event); });
      box.innerHTML = feats.slice(0, 6).map(function (f) {
        var p = f.properties, c = colorFor(p.event), until = p.ends || p.expires;
        var t = until ? new Date(until).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" }) : "";
        var areas = p.areaDesc.split("; ");
        return '<div class="alert" style="background:' + c[2] + ";border-color:" + c[1] + '"><div class="t" style="color:' + c[3] + '">' + esc(p.event) +
          '</div><div class="a">' + esc(areas.slice(0, 4).join(", ") + (areas.length > 4 ? "…" : "")) +
          '</div><div class="w">' + (t ? "until " + esc(t) : "") + '</div><a class="alink" href="' + alertUrl(f) + '" target="_blank" rel="noopener">Read it on weather.gov</a></div>';
      }).join("") + (feats.length > 6 ? '<div class="empty">' + (feats.length - 6) + ' more at <a href="https://www.weather.gov/" target="_blank" rel="noopener">weather.gov</a></div>' : "");
    }
    $("alertsTime").textContent = "Checked " + new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + " · refreshes every 3 min";
    renderTiles();
  }
  loadAlerts();
  setInterval(loadAlerts, 3 * 60 * 1000);

  /* ---------- last #meshnet, from the check-in log ---------- */
  fetch("data/meshnet/log.json").then(function (r) { return r.json(); }).then(function (d) {
    var n = (d.nets || [])[0]; if (n) { lastNet = { n: (n.checkins || []).length, date: n.date }; renderTiles(); }
  }).catch(function () {});

  /* ---------- nets (data/nets.json, US Eastern): 3-4 live or upcoming ---------- */
  var netData = null, netSel = null, netShown = {};
  /* Click a net: draw its repeater (town-level) and a dashed circle of typical reach for its band. */
  function bandOf(freq) {
    var f = parseFloat(freq);
    return f >= 144 && f <= 148 ? "2m" : f >= 420 && f <= 450 ? "70cm" : f >= 462 && f <= 468 ? "GMRS" : f >= 50 && f <= 54 ? "6m" : null;
  }
  var centers = {};
  function placeOf(n) {
    var s = n.site && netData.sites[n.site];
    if (s) return { lat: s.lat, lon: s.lon, label: s.name, rough: false };
    var c = n.county && centers[n.county];
    return c && bandOf(n.freq) ? { lat: c[0], lon: c[1], label: n.county + " County", rough: true } : null;
  }
  function drawNet(o) {
    var g = $("lyr-nets"); g.textContent = "";
    if (!o) return;
    var n = o.net;
    if (n.scope === "statewide") {
      /* a net that is everywhere on the mesh: light up the whole state */
      var live0 = o.start <= new Date(), col0 = "#F2B500";
      var st = el("path", { d: "M110 15 L173 35 L245 0 L630 0 L628 665 L613 745 L517 757 L507 815 L440 870 L402 940 L326 890 L249 952 L191 990 L96 960 L29 995 L10 965 L38 865 L96 770 L115 690 L109 602 Z", fill: col0, "fill-opacity": "0.14", stroke: col0, "stroke-width": "4", "stroke-dasharray": live0 ? "none" : "14 10" }, g);
      if (live0) st.setAttribute("class", "pulse");
      var lines = [n.name + "  ·  " + n.freq + (n.minutes ? "  ·  " + n.minutes + " min" : ""), "Open to anyone on the mesh · a radio check: who is on, who replies", "Check in with: " + (n.checkin || ""), "Postponed if weather or another emergency is on the mesh"];
      var w0 = Math.max.apply(null, lines.map(function (t, i) { return t.length * (i ? 9.6 : 10.5); })) + 24, lx0 = 890 - w0, ly0 = -45;
      el("rect", { x: lx0, y: ly0, width: w0, height: 98, rx: 8, fill: "#0D1320", stroke: col0, "stroke-width": "1.5" }, g);
      lines.forEach(function (t, i) {
        var tx = el("text", { x: lx0 + 12, y: ly0 + 21 + i * 22, fill: i ? "#B4BDD0" : "#F4F2EC", "font-family": i ? "IBM Plex Mono, monospace" : "Archivo, sans-serif", "font-size": i ? "15" : "18", "font-weight": i ? "400" : "700" }, g); tx.textContent = t;
      });
      return;
    }
    var s = placeOf(n); if (!s) return;
    var band = bandOf(n.freq), mi = (netData.reach_miles || {})[band] || 25;
    var xy = P(s.lat, s.lon), r = mi * 3.61, live = o.start <= new Date(), col = n.type === "GMRS" ? "#FFFFFF" : "#B197FC";
    /* a county-middle circle is dotted: the repeater is somewhere in the county, not necessarily here */
    var c = el("circle", { cx: xy[0].toFixed(1), cy: xy[1].toFixed(1), r: r.toFixed(1), fill: col, "fill-opacity": "0.07", stroke: col, "stroke-width": "3", "stroke-dasharray": s.rough ? "3 9" : live ? "none" : "12 8" }, g);
    if (live) c.setAttribute("class", "pulse");
    el("path", { d: "M" + xy[0] + " " + (xy[1] - 11) + "l10 18h-20z", fill: col, stroke: "#0D1320", "stroke-width": "2" }, g);
    var l1 = n.name, l2 = s.label + (s.rough ? " (site not known)" : "") + " · " + n.freq + " · ~" + mi + " mi rough reach";
    var w = Math.max(l1.length * 10.5, l2.length * 9.6) + 24, ly = xy[1] - r - 62;
    if (ly < -125) ly = xy[1] + r + 12;
    var lx = Math.min(Math.max(xy[0] - w / 2, -240), 900 - w);
    el("rect", { x: lx, y: ly, width: w, height: 52, rx: 8, fill: "#0D1320", stroke: col, "stroke-width": "1.5" }, g);
    var t1 = el("text", { x: lx + 12, y: ly + 21, fill: "#F4F2EC", "font-family": "Archivo, sans-serif", "font-size": "18", "font-weight": "700" }, g); t1.textContent = l1;
    var t2 = el("text", { x: lx + 12, y: ly + 42, fill: "#B4BDD0", "font-family": "IBM Plex Mono, monospace", "font-size": "15" }, g); t2.textContent = l2;
  }
  function pickNet(key) {
    netSel = netSel === key ? null : key;
    drawNet(netSel ? netShown[netSel] : null);
    renderNets();
  }
  $("netlist").addEventListener("click", function (e) { var it = e.target.closest(".netb"); if (it) pickNet(it.dataset.key); });
  $("netlist").addEventListener("keydown", function (e) {
    var it = e.target.closest(".netb"); if (it && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pickNet(it.dataset.key); }
  });
  /* HOOP's own list plus the statewide ham nets from Indiana Ham Radio's open data (data/ham-nets.json); if that file is missing the list is HOOP's alone */
  Promise.all([Nets.load("data/nets.json"), Nets.load("data/ham-nets.json").catch(function () { return null; })]).then(function (x) {
    var d = x[0], ham = x[1];
    if (ham) {
      centers = ham.centers || {};
      d = Object.assign({}, d, { weekly: (d.weekly || []).concat((ham.weekly || []).map(function (n) { return Object.assign({ theirs: 1 }, n); })) });
    }
    netData = d; renderNets(); setInterval(renderNets, 1000);
  })
    .catch(function () { $("netlist").innerHTML = '<div class="empty">Net schedule unavailable right now.</div>'; });
  function renderNets() {
    var now = new Date(), len = (netData.default_minutes || 30) * 60000;
    var occ = Nets.occurrences(netData, now, new Date(now.getTime() + 8 * 86400000));
    var pad = function (n) { return String(n).padStart(2, "0"); };
    var live = occ.filter(function (o) { return o.start <= now && now - o.start < (o.net.minutes ? o.net.minutes * 60000 : len); });
    var next = occ.filter(function (o) { return o.start > now; });
    var shown = live.concat(next).slice(0, 6);
    var focusKey = document.activeElement && document.activeElement.closest && document.activeElement.closest("#netlist") ? document.activeElement.dataset.key : null;
    /* each net's own page, or a prefilled issue so its operators can add one (Nets.linkOf is the one place this is decided) */
    function netLink(n) {
      if (!Nets.linkOf) return "";   // an older saved copy of nets.js: the list still shows, without the link line
      if (n.theirs) return n.link ? '<a class="nlink" href="' + esc(n.link) + '" target="_blank" rel="noopener">Net\'s website</a>' : "";   // their nets: corrections go to them, so no "add one"
      var l = Nets.linkOf(n, ""), x = l.ext ? ' target="_blank" rel="noopener"' : "";
      return '<a class="nlink' + (l.has ? "" : " add") + '" href="' + esc(l.href) + '"' + x + ">" + (!l.has ? "No link yet: add one" : l.ext ? "Net's website" : "About this net") + "</a>";
    }
    $("netlist").innerHTML = shown.map(function (o) {
      var n = o.net, st, color;
      if (o.start <= now) { st = "● ON AIR"; color = "#FF6B6B"; }
      else if (o.start - now <= 3600000) { var s = Math.round((o.start - now) / 1000); st = "T-" + Math.floor(s / 60) + ":" + pad(s % 60); color = "#FFD43B"; }
      else { st = Nets.whenLabel(o.start); color = "#B4BDD0"; }
      var place = placeOf(n), key = n.name + "|" + o.start.toISOString(), pick = !!place || n.scope === "statewide";
      var where = n.county && n.county !== "Statewide" ? n.county + " Co" : n.site && netData.sites[n.site] && netData.sites[n.site].county ? netData.sites[n.site].county + " Co" : n.county === "Statewide" ? "Statewide" : "";
      return '<div class="net' + (pick ? " pick" : "") + (key === netSel ? " sel" : "") + '"' + (pick ? "" : ' title="No single repeater (network, app, HF or simplex)"') + ">" +
        (pick ? '<div class="netb" role="button" tabindex="0" aria-pressed="' + (key === netSel) + '" data-key="' + esc(key) + '" title="' + (n.scope === "statewide" ? esc(n.note || "Open to all across Indiana") : place && place.rough ? "Show a rough reach circle from the middle of the county" : "Show the repeater and its rough reach on the map") + '">' : "<div>") +
        "<div class=\"hd\"><b>" + esc(n.name) + (n.unverified ? " *" : "") + "</b><span class=\"st\" style=\"color:" + color + "\">" + st + "</span></div><small>" + esc((n.freq.indexOf(n.type) >= 0 ? "" : n.type + " · ") + n.freq + (n.access ? " · " + n.access : "") + (where ? " · " + where : "") + (n.minutes ? " · " + n.minutes + " min" : "")) + (n.checkin ? "<br>Check in: " + esc(n.checkin) : "") + (n.brief ? "<br>" + esc(n.brief) : "") +
        '</small></div>' + netLink(n) + "</div>";
    }).join("") || '<div class="empty">No nets on the schedule this week.</div>';
    if (focusKey) { var f = $("netlist").querySelector('[data-key="' + focusKey.replace(/"/g, '\\"') + '"]'); if (f) f.focus({ preventScroll: true }); }   // the list is rebuilt every second: keep keyboard focus on the picked net without scrolling the page back to it
    netShown = {}; shown.forEach(function (o) { netShown[o.net.name + "|" + o.start.toISOString()] = o; });
    if (netSel && !netShown[netSel]) { netSel = null; drawNet(null); }   // its slot ended: clear the circle
    var a = live.length, b = next.filter(function (o) { return o.start - now <= 3600000; }).length;
    if (a !== netsOnAir || b !== netsSoon) { netsOnAir = a; netsSoon = b; renderTiles(); }
  }

  /* ---------- dashboard ---------- */
  fetch("data/observers.json").then(function (r) { return r.json(); }).then(function (d) { obs = d; renderTiles(); }).catch(function () {});
  function renderTiles() {
    var T = [
      ["Indiana repeaters, heard 30 d", stats.in_repeaters_30d, "of " + (stats.in_repeaters || "?") + " on the map", "#F4F2EC"],
      ["Neighbor-state repeaters", stats.neighbor_repeaters_30d, "heard in 30 days, on this map", "#F4F2EC"],
      ["Active NWS alerts", alertCount, "Indiana, live", alertCount ? "#FFA94D" : "#F4F2EC"],
      ["Nets on air", netsOnAir, "plus starting within 1 h: " + (netsSoon == null ? "…" : netsSoon), netsOnAir ? "#FF6B6B" : "#F4F2EC"],
      ["Indiana observers, 30 d", obs ? obs.total : null, obs ? "in " + Object.keys(obs.counties || {}).length + ' counties · <a href="live/#obs-h">add one</a>' : "feeding the live views", "#F4F2EC"],
      ["Last #meshnet check-ins", lastNet ? lastNet.n : null, lastNet ? "net of " + lastNet.date : "from the log", "#F4F2EC"]
    ];
    function html(rows) {
      return rows.map(function (t) {
        return '<div class="tile"><div class="k">' + t[0] + '</div><div class="v" style="color:' + t[3] + '">' + (t[1] == null ? "…" : esc(t[1])) + '</div><div class="s">' + t[2] + "</div></div>";
      }).join("");
    }
    $("mctiles").innerHTML = html([T[0], T[1], T[4], T[5]]);
  }
  renderTiles();

  /* ---------- phones: the panel under the map shows alerts and the next two nets, then a button for the rest ---------- */
  (function () {
    var side = document.getElementById("sidePanel"), btn = document.getElementById("sideMore");
    if (!side || !btn || !window.matchMedia) return;
    var opened = false; try { opened = localStorage.getItem("hoop-side") === "open"; } catch (e) {}
    if (opened || !window.matchMedia("(max-width: 860px)").matches) return;   // wide screens have the panel beside the map
    side.classList.add("peek"); btn.hidden = false;
    btn.addEventListener("click", function () {
      side.classList.remove("peek"); btn.hidden = true;
      try { localStorage.setItem("hoop-side", "open"); } catch (e) {}
    });
  })();

  /* ---------- dashboard view: the map and its panel fill the window (address: ?dash) ---------- */
  (function () {
    var btn = document.getElementById("dashBtn"), root = document.documentElement;
    if (!btn) return;
    function sync() { var on = root.classList.contains("dash"); btn.textContent = on ? "Exit full screen" : "Full screen"; btn.setAttribute("aria-pressed", String(on)); }
    function set(on) {
      root.classList.toggle("dash", on); sync();
      try { history.replaceState(null, "", on ? "?dash" : location.pathname); } catch (e) {}
      if (!on) { var m = document.getElementById("map"); if (m) m.scrollIntoView(); } else window.scrollTo(0, 0);
    }
    btn.addEventListener("click", function () { set(!root.classList.contains("dash")); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && root.classList.contains("dash")) set(false); });
    setInterval(function () { if (root.classList.contains("dash") && navigator.onLine !== false) location.reload(); }, 60 * 60 * 1000);   // a screen left open picks up the hour's ducting read and the night's repeater list
    sync();
  })();

  /* ---------- layers ---------- */
  document.querySelectorAll(".layer[data-layer]").forEach(function (b) {
    b.addEventListener("click", function () {
      var on = b.getAttribute("aria-pressed") !== "true", id = b.getAttribute("data-layer");
      b.setAttribute("aria-pressed", String(on));
      b.textContent = (on ? "✓ " : "") + b.textContent.replace(/^✓ /, "");
      $("lyr-" + id).style.display = on ? "" : "none";
      if (id === "tropo") { tropo(on, b); try { localStorage.setItem("hoop-tropo", on ? "on" : "off"); } catch (e) {} }
    });
  });

  /* ---------- ducting estimate: loaded only when its layer is switched on ----------
     NOAA model air temperature and humidity at the surface and six heights, from Open-Meteo (one request for a grid of
     points over the map). For each point: radio refractivity N at each height, then the steepest drop in N per km in the
     lowest 1.5 km. Past -79 N/km signals bend further than usual; past -157 N/km they are trapped, which is ducting.
     An estimate of conditions, not a report of contacts; the Hepburn maps linked beside the map are the reference. */
  /* On by default. It loads when the map first scrolls into view, so a visit that never reaches the map asks Open-Meteo
     for nothing; a visitor who switches it off stays switched off on this device. */
  (function () {
    var btn = document.querySelector('.layer[data-layer="tropo"]'), off = false;
    try { off = localStorage.getItem("hoop-tropo") === "off"; } catch (e) {}
    if (off) { btn.setAttribute("aria-pressed", "false"); btn.textContent = btn.textContent.replace(/^✓ /, ""); $("lyr-tropo").style.display = "none"; return; }
    var go = function () { if (btn.getAttribute("aria-pressed") === "true") tropo(true, btn); };
    if (!("IntersectionObserver" in window)) { setTimeout(go, 1500); return; }
    var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); go(); } }, { rootMargin: "300px" });
    io.observe($("mapsvg"));
  })();
  var TROPO = { lons: [-89.25, -88.75, -88.25, -87.75, -87.25, -86.75, -86.25, -85.75, -85.25, -84.75, -84.25, -83.75, -83.25], lats: [37.5, 38, 38.5, 39, 39.5, 40, 40.5, 41, 41.5, 42], hpa: [1000, 975, 950, 925, 900, 850], drawn: false };
  function tropoNote(html) {
    $("srcTropo").hidden = !html; $("srcTropo").innerHTML = html || "";
    var lg = $("lgdTropo");
    if (!lg) { lg = document.createElement("div"); lg.id = "lgdTropo"; document.querySelector(".legend").appendChild(lg); }
    lg.hidden = !html;
    lg.innerHTML = 'Ducting estimate · <span style="color:#4DABF7">■</span><span style="color:#51CF66">■</span> blue to green: extended range · <span style="color:#FFE066">■</span> yellow: ducting likely · <span style="color:#FF922B">■</span><span style="color:#FA5252">■</span> orange to red: strong ducting, signals can carry hundreds of miles · worked out here from NOAA model air data by <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a>; an estimate, not a report of contacts';
  }
  /* the ramp hams know from tropo forecast maps: cool colors for a little lift, warm for a duct. N-units per km -> color */
  var RAMP = [[-79, [77, 171, 247]], [-115, [81, 207, 102]], [-157, [255, 224, 102]], [-210, [255, 146, 43]], [-280, [250, 82, 82]]];
  function rampColor(v) {
    if (v >= RAMP[0][0]) return RAMP[0][1]; if (v <= RAMP[4][0]) return RAMP[4][1];
    for (var k = 1; k < RAMP.length; k++) if (v >= RAMP[k][0]) { var a = RAMP[k - 1], b = RAMP[k], f = (a[0] - v) / (a[0] - b[0]); return a[1].map(function (c, n) { return Math.round(c + (b[1][n] - c) * f); }); }
  }
  function refract(tC, rh, hPa) { var T = tC + 273.15, e = rh / 100 * 6.112 * Math.exp(17.62 * tC / (243.12 + tC)); return 77.6 / T * (hPa + 4810 * e / T); }
  function tropo(on, btn) {
    if (!on) { tropoNote(""); return; }
    if (TROPO.drawn) { tropoNote(TROPO.note); return; }
    tropoNote("DUCTING ESTIMATE: LOADING…");
    var pts = []; TROPO.lats.forEach(function (la) { TROPO.lons.forEach(function (lo) { pts.push([la, lo]); }); });
    var vars = ["temperature_2m", "relative_humidity_2m", "surface_pressure"];
    TROPO.hpa.forEach(function (l) { vars.push("temperature_" + l + "hPa", "relative_humidity_" + l + "hPa", "geopotential_height_" + l + "hPa"); });
    fetch("https://api.open-meteo.com/v1/forecast?latitude=" + pts.map(function (p) { return p[0]; }).join(",") + "&longitude=" + pts.map(function (p) { return p[1]; }).join(",") + "&hourly=" + vars.join(",") + "&forecast_hours=1&timezone=GMT")
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        if (!Array.isArray(d) || d.length !== pts.length) throw new Error("shape");
        var g = $("lyr-tropo"), frag = document.createDocumentFragment(), w = 191.3 * (TROPO.lons[1] - TROPO.lons[0]), h = 250 * (TROPO.lats[1] - TROPO.lats[0]), worst = 0, n = 0, IN = { Northern: [0, 0], Central: [0, 0], Southern: [0, 0] };
        d.forEach(function (loc, i) {
          var hr = loc.hourly, ground = loc.elevation || 0, lev = [[ground + 2, refract(hr.temperature_2m[0], hr.relative_humidity_2m[0], hr.surface_pressure[0])]];
          TROPO.hpa.forEach(function (l) {
            var z = hr["geopotential_height_" + l + "hPa"][0], t = hr["temperature_" + l + "hPa"][0], rh = hr["relative_humidity_" + l + "hPa"][0];
            if (z == null || t == null || rh == null || z < ground + 50) return;      // a pressure level under the ground is not real air
            lev.push([z, refract(t, rh, l)]);
          });
          var steep = 0;
          for (var k = 1; k < lev.length; k++) { var dz = lev[k][0] - lev[k - 1][0]; if (dz >= 50) steep = Math.min(steep, (lev[k][1] - lev[k - 1][1]) / dz * 1000); }
          if (!isFinite(steep) || steep > -79) return;
          var duct = steep <= -157, xy = P(pts[i][0], pts[i][1]);
          var r = el("rect", { x: (xy[0] - w / 2).toFixed(0), y: (xy[1] - h / 2).toFixed(0), width: w.toFixed(0), height: h.toFixed(0), fill: "rgb(" + rampColor(steep).join(",") + ")", "fill-opacity": duct ? "0.8" : "0.6" }, frag);
          el("title", {}, r).textContent = duct ? "Ducting likely: signals can carry far beyond the horizon" : "Extended range: signals reach somewhat past their usual limit";
          if (pts[i][1] > -88.1 && pts[i][1] < -84.8 && pts[i][0] > 37.8 && pts[i][0] < 41.8) IN[pts[i][0] > 40.6 ? "Northern" : pts[i][0] > 39.2 ? "Central" : "Southern"][duct ? 0 : 1]++;
          n++; if (duct) worst++;
        });
        g.textContent = ""; g.appendChild(frag); TROPO.drawn = true;
        var when = new Date(d[0].hourly.time[0] + "Z").toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
        var parts = Object.keys(IN), ducts = parts.filter(function (k) { return IN[k][0]; }), ext = parts.filter(function (k) { return !IN[k][0] && IN[k][1]; });
        var read = (ducts.length ? "DUCTING LIKELY: " + ducts.join(", ") + " INDIANA" : "") + (ducts.length && ext.length ? " · " : "") + (ext.length ? "EXTENDED RANGE: " + ext.join(", ") + " INDIANA" : "");
        TROPO.note = "DUCTING ESTIMATE, " + when.toUpperCase() + " (NOAA MODEL VIA OPEN-METEO) · " + (read ? read.toUpperCase() : worst || n ? "NOTHING UNUSUAL OVER INDIANA; SEE THE MAP FOR NEIGHBORING STATES" : "NOTHING UNUSUAL RIGHT NOW");
        if (btn.getAttribute("aria-pressed") === "true") tropoNote(TROPO.note);
      })
      .catch(function () {
        tropoNote("DUCTING ESTIMATE: NOT AVAILABLE RIGHT NOW");
        btn.setAttribute("aria-pressed", "false"); btn.textContent = btn.textContent.replace(/^✓ /, ""); $("lyr-tropo").style.display = "none";
      });
  }

  /* ---------- interstate coverage + people per active repeater: nightly from the MeshCore Map and Census data ---------- */
  var ROADS = [["I-64", ["Posey", "Vanderburgh", "Gibson", "Warrick", "Spencer", "Dubois", "Perry", "Crawford", "Harrison", "Floyd"]], ["I-65", ["Lake", "Jasper", "Newton", "White", "Tippecanoe", "Clinton", "Boone", "Marion", "Hendricks", "Shelby", "Johnson", "Bartholomew", "Jackson", "Scott", "Clark"]], ["I-69", ["Steuben", "DeKalb", "Allen", "Huntington", "Wells", "Grant", "Delaware", "Madison", "Hamilton", "Marion", "Monroe", "Greene", "Daviess", "Pike", "Gibson", "Warrick", "Vanderburgh"]], ["I-70", ["Vigo", "Clay", "Putnam", "Hendricks", "Morgan", "Marion", "Hancock", "Henry", "Wayne"]], ["I-74", ["Vermillion", "Fountain", "Montgomery", "Hendricks", "Boone", "Marion", "Shelby", "Decatur", "Rush", "Ripley", "Franklin", "Dearborn"]], ["I-80/90", ["Lake", "Porter", "LaPorte", "St. Joseph", "Elkhart", "LaGrange", "Steuben"]], ["I-94", ["Lake", "Porter", "LaPorte"]]];   // Indiana counties each interstate passes through (geography)
  function renderCoverage(d) {
    var C = d.counties || {}, cls = function (c) { var v = C[c]; return !v || !v[0] ? ["c-need", "no repeater heard"] : v[1] ? ["c-ok", "covered"] : ["c-quiet", "repeater quiet 30+ days"]; };
    $("cov").innerHTML = ROADS.map(function (r) {
      return '<div class="road"><span>' + r[0] + '</span><div class="cty">' + r[1].map(function (c) {
        var k = cls(c), v = C[c] || [0, 0];
        return '<span class="' + k[0] + '" title="' + c + ": " + k[1] + " (" + v[0] + " repeaters, " + v[1] + ' heard in 30 days)">' + c + "</span>";
      }).join("") + "</div></div>";
    }).join("");
    var roadsOf = {};
    ROADS.forEach(function (r) { r[1].forEach(function (c) { (roadsOf[c] = roadsOf[c] || []).push(r[0]); }); });
    var rank = Object.keys(C).filter(function (k) { return C[k][2]; }).sort(function (a, b) {
      return C[b][2] / Math.max(C[b][1], 0.5) - C[a][2] / Math.max(C[a][1], 0.5);
    }).slice(0, 5);
    $("needs").innerHTML = rank.map(function (k) {
      var v = C[k];
      return '<div class="county"><b>' + esc(k) + '</b><span class="w">' + (roadsOf[k] ? roadsOf[k].join(", ") : "No interstate") + '</span><span class="p">' +
        v[2].toLocaleString() + " people<em>" + v[0] + " repeater" + (v[0] === 1 ? "" : "s") + ", " + v[1] + " active</em></span></div>";
    }).join("");
    renderProgress(Object.keys(C).length || 92, d.stats.in_counties_with_active);
    $("covDate").textContent = $("needsDate").textContent = "MeshCore Map " + d.generated.slice(0, 10) + " · Census population";
  }

  /* counties with an active repeater; the change since last month shows only once the nightly history holds a day at least 28 days back */
  function renderProgress(total, n) {
    $("progFill").style.width = Math.round(100 * n / total) + "%";
    var bar = $("progFill").parentNode; bar.setAttribute("aria-valuemax", total); bar.setAttribute("aria-valuenow", n);
    var txt = "<b>" + n + " of " + total + "</b> Indiana counties have a repeater heard in the last 30 days.";
    $("progText").innerHTML = txt;
    fetch("data/meshcore-history.json").then(function (r) { return r.json(); }).then(function (h) {
      var cut = new Date(Date.now() - 28 * 86400000).toISOString().slice(0, 10);
      var old = h.filter(function (x) { return x.date <= cut; }).pop();
      if (!old) return;
      var dlt = n - old.counties;
      $("progText").innerHTML = txt + " " + (dlt > 0 ? "+" + dlt + " since " + old.date + "." : dlt < 0 ? dlt + " since " + old.date + "." : "No change since " + old.date + ".");
    }).catch(function () {});
  }


  /* ---------- settings accordion ---------- */
  var PROTOS = [
    { id: "gmrs", netcard: true, name: "GMRS", tagline: "Thirty-five dollars, no exam, and a repeater on a hill: the quickest legal way to talk across a county.", meta: "$35 license, no exam · Voice", status: "Quick reference · reviewed 2026-10-15",
      note: "The calling channel and tone are community conventions, not FCC rules.",
      rows: [["Calling / travel", "Ch 20 · 141.3 Hz"], ["Repeater channels", "15 to 22"], ["Station ID", "Every 15 min and at the end"]],
      links: [["FCC: GMRS and licensing", "fcc.gov", "https://www.fcc.gov/general-mobile-radio-service-gmrs"], ["The rules", "47 CFR Part 95, Subpart E", "https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-95/subpart-E"], ["Repeater directory", "myGMRS", "https://mygmrs.com"], ["Project LongHaul", "A nationwide effort to connect GMRS operators, on the same Ch 20 · 141.3 Hz", "https://projectlonghaul.com/"]] },
    { id: "ham", netcard: true, name: "Ham radio", tagline: "One exam opens VHF, UHF, satellites, and every net on the card; two more open the planet.", meta: "FCC exam · Voice, data", status: "Links only",
      note: "National calling frequencies. Local practice comes from Indiana clubs.",
      rows: [["2 m simplex calling", "146.520 MHz"], ["70 cm simplex calling", "446.000 MHz"], ["Repeater coordination", "Indiana Repeater Council"], ["Emergency service", "ARES, ARRL Indiana Section"]],
      links: [["ARRL: getting licensed", "arrl.org", "https://www.arrl.org/getting-licensed"], ["Indiana Ham Radio", "Made in Indiana: clubs, repeaters, nets, exams, and hamfests in all 92 counties", "https://indianahamradio.com/"], ["Find an Indiana club", "ARRL club search", "https://www.arrl.org/find-a-club"], ["ARRL Indiana Section", "arrl.org", "https://www.arrl.org/sections/view/indiana"], ["Repeater directory", "RepeaterBook", "https://www.repeaterbook.com"], ["APRS live map", "aprs.fi: packet stations on 2 m, as they report", "https://aprs.fi/#!lat=39.8&lng=-86.2&z=8"]] },
    { id: "meshcore", name: "MeshCore", then: 'Then <a href="meshcore/">where to start in Indiana</a>: step-by-step guides and the groups near you.',
      tagline: "Texts that hop repeater to repeater with no carrier, no account, no bill. The repeaters are the network.", meta: "No license · Text · 915 MHz", status: "Radio: MeshCore's own {PN} preset, unmodified",
      views: {
        companion: {
          label: "Companion",
          note: "Companions are set up in the MeshCore app; there's nothing to type in a CLI. Tap a channel to copy its name, then add it in the app.",
          rows: [
            ["Firmware", "Companion (Bluetooth), from the web flasher"],
            ["Radio preset", "{PN}: {R}"],
            ["Path hash size", "2 bytes on most Indiana repeaters; match the repeaters near you. The MeshCore FAQ shows how to change it"],
            ["Region / scope", "Rarely used; ask your local group before setting one"],
            ["Channels", "Public is built in. Add:", null, ["#meshnet", "#porchlight", "#emergency", "#meshcore", "#skywarn", "#weather", "#wx", "#test"]],
            ["Area channels", "By area, named for the nearest airport (#nwi is northwest Indiana). Only #nei is confirmed, by NEIMesh for northeast Indiana; the rest are unconfirmed until a local group says so. Your local group's own list wins:", null, ["#ind", "#nei", "#sbn", "#evv", "#laf", "#bmg", "#huf", "#mie", "#nwi", "#sdf", "#cvg"]],
            ["First thing to send", "A flood advert, so people and repeaters learn about you"]
          ]
        },
        repeater: {
          label: "Repeater",
          note: "Radio: MeshCore's official {PN} preset, read live. The other values are a common starting point; the MeshCore CLI reference explains each one, and your local group may differ. Regions: rarely used; ask others in your area whether they use them on repeaters or companions before setting one.",
          copyAll: "set radio {RC}\nset path.hash.mode 1\nset advert.interval 0\nset flood.advert.interval 47",
          copyAllNote: "Copy all is for firmware 1.16 and newer; it sets no region, matching the advice above. Copy multi.acks and your name separately; edit the name first. Regions are opt-in \u2014 use an alternative below only once you\u2019ve checked with your area.",
          alts: [
            ["Radio on openHop", "Spaces instead of commas, then restart openHop.", "set radio {RS}"],
            ["Path hash mode", "Firmware 1.14 or newer. Older firmware doesn't have this setting; leave it."],
            ["Regions on firmware 1.15 and openHop", "No region def: add one region per line. Put us first (openHop matches the parent by its first letters).", "region put us\nregion put us-in us\nregion put us-oh us\nregion put us-ky us\nregion put us-mi us\nregion put us-il us"],
            ["Regions on firmware 1.14 and older", "Same region put lines, then turn flooding on for each one.", "region allowf us\nregion allowf us-in\nregion allowf us-oh\nregion allowf us-ky\nregion allowf us-mi\nregion allowf us-il"]
          ],
          rows: [
            ["Radio ({PN} preset)", "{R}", "set radio {RC}", null, true],
            ["Path hash mode", "1 (2-byte)", "set path.hash.mode 1", null, true],
            ["Zero-hop advert", "0 (off)", "set advert.interval 0"],
            ["Flood advert", "every 47 h", "set flood.advert.interval 47"],
            ["multi.acks", "1 rural · 0 urban", "set multi.acks 1"],
            ["Regions", "Nothing required. Neighboring groups publish their own region names; the MeshCore CLI reference covers the commands"]
          ]
        },
        observer: {
          label: "Observer",
          note: "An observer uploads the packets it hears, so Indiana shows up on the live maps and the #meshnet log. It doesn't change how messages route.",
          rows: [
            ["Radio preset", "{PN}: {R}, the same as everyone"],
            ["Setup and networks", "On the Live page, under Help fill the live views"]
          ]
        }
      },
      links: [["Official docs and FAQ", "docs.meshcore.io", "https://docs.meshcore.io/"], ["Web flasher", "flasher.meshcore.io", "https://flasher.meshcore.io/"], ["Setup walkthrough", "Indiana Mesh Alliance docs", "https://docs.indianamesh.org/books/getting-started/page/setting-up-your-companion-for-the-first-time"], ["Repeater checklist and naming", "Indiana Mesh Alliance docs", "https://docs.indianamesh.org/books/repeater-hosting/page/repeater-operator-checklist"], ["MeshCore Map", "map.meshcore.io", "https://map.meshcore.io"], ["Printable handout", "What MeshCore is, on two sides (PDF)", "resources/meshcore-pamphlet.pdf"]] },
    { id: "meshtastic", name: "Meshtastic", tagline: "Every radio relays, so the network exists wherever a few people are standing.", meta: "No license · Text · 915 MHz · Few Indiana users today", status: "Defaults · few Indiana users",
      note: "Few active users in Indiana right now. The stock defaults work here; if you run it, the report link below is how it gets listed here.",
      rows: [["Region", "US"], ["Modem preset", "LongFast (default)"], ["Primary channel", "LongFast (default)"], ["#meshnet channel", "A secondary channel with this name (no #) and the default key. Separate from MeshCore's #meshnet, and not logged yet:", null, ["meshnet", "AQ=="]], ["MQTT", "Off by default"]],
      links: [["Official site and docs", "meshtastic.org", "https://meshtastic.org"], ["Source", "github.com/meshtastic", "https://github.com/meshtastic"]] },
    { id: "reticulum", name: "Reticulum", tagline: "Encrypted end to end over anything that moves bits: LoRa, Wi-Fi, packet, or the internet.", meta: "Advanced · depends on link · Text, files", status: "What early users run · no statewide network yet",
      note: "There's no statewide Reticulum network yet. These match what Indiana's early users run. RNodes only hear each other when frequency, bandwidth, spreading factor and coding rate all match.",
      copyAll: "[[RNode LoRa]]\n  type = RNodeInterface\n  interface_enabled = True\n  port = /dev/ttyACM0\n  frequency = 915000000\n  bandwidth = 125000\n  spreadingfactor = 9\n  codingrate = 5\n  txpower = 17",
      copyAllLabel: "Copy RNode interface",
      copyAllNote: "Paste into the [interfaces] section of ~/.reticulum/config. Change port to your RNode, and set txpower for your hardware.",
      rows: [["RNode frequency", "915.000 MHz"], ["Bandwidth", "125 kHz"], ["Spreading factor", "SF9"], ["Coding rate", "CR5"], ["TX power", "Set for your hardware"]],
      links: [["Official site and manual", "reticulum.network", "https://reticulum.network"], ["Source", "Reticulum on GitHub", "https://github.com/markqvist/Reticulum"], ["Sideband app", "Sideband on GitHub", "https://github.com/markqvist/Sideband"], ["Report a change", "GitHub", "https://github.com/mutiny19/hoop/issues/new?template=settings-change.yml"]] }
  ];
  var open = {}, view = { meshcore: "companion" }, clips = [];
  function clip(text) { clips.push(text); return clips.length - 1; }
  var PRESET = { title: "USA", frequency: "910.525", bandwidth: "62.5", spreading_factor: "7", coding_rate: "5" };
  function fillP(s) {
    if (s == null) return s;
    var P_ = PRESET;
    return String(s).replace(/\{PN\}/g, P_.title).replace(/\{R\}/g, P_.frequency + " · " + P_.bandwidth + " · SF" + P_.spreading_factor + " · CR" + P_.coding_rate)
      .replace(/\{RC\}/g, [P_.frequency, P_.bandwidth, P_.spreading_factor, P_.coding_rate].join(",")).replace(/\{RS\}/g, [P_.frequency, P_.bandwidth, P_.spreading_factor, P_.coding_rate].join(" "));
  }
  /* The USA preset is read live from MeshCore's own preset list (the same one the app shows); if that fails, the values above stay. */
  fetch("https://api.meshcore.nz/api/v1/config").then(function (r) { return r.json(); }).then(function (d) {
    var e = (d.config && d.config.suggested_radio_settings && d.config.suggested_radio_settings.entries || []).filter(function (x) { return x.title === "USA"; })[0];
    if (e && e.frequency) { PRESET = e; renderAcc(); }
  }).catch(function () {});
  function settingsCard(p) {
    var v = p.views ? p.views[view[p.id]] : null, rows = (v ? v.rows : p.rows).map(function (r) { return r.map(function (x, i) { return i < 3 ? fillP(x) : x; }); }), note = fillP(v ? v.note : p.note);
    var seg = !p.views ? "" : '<div class="seg" role="group" aria-label="Show settings for">' + Object.keys(p.views).map(function (k) {
      return '<button type="button" data-view="' + p.id + ":" + k + '" aria-pressed="' + (view[p.id] === k) + '">' + p.views[k].label + "</button>";
    }).join("") + "</div>";
    var body = rows.map(function (r) {
      var val = esc(r[1]);
      if (r[3]) val += '<span class="chips">' + r[3].map(function (c) { return '<button type="button" class="chipcopy" data-clip="' + clip(c) + '" title="Copy ' + esc(c) + '">' + esc(c) + "</button>"; }).join("") + "</span>";
      if (r[2]) val += '<span class="cmd"><code>' + esc(r[2]) + '</code><button type="button" class="mini" data-clip="' + clip(r[2]) + '" aria-label="Copy ' + esc(r[2]) + '">Copy</button></span>';
      var mark = r[4] ? ' <span class="diff" title="Different on older firmware or openHop" aria-label="Different on older firmware or openHop">◆</span>' : "";
      return "<div" + (r[2] ? ' class="has-cmd"' : "") + "><span>" + esc(r[0]) + mark + "</span><span>" + val + "</span></div>";
    }).join("");
    var alts = v && v.alts ? '<div class="alts"><b><span class="diff" aria-hidden="true">◆</span> Different on older firmware or openHop</b>' + v.alts.map(function (a) {
        var cmd = fillP(a[2]);
        return "<div><span>" + esc(a[0]) + "</span><span>" + esc(a[1]) + (cmd ? '<span class="cmd"><code>' + esc(cmd).replace(/\n/g, "<br>") + '</code><button type="button" class="mini" data-clip="' + clip(cmd) + '">Copy</button></span>' : "") + "</span></div>";
      }).join("") + "</div>" : "";
    var src = v && v.copyAll ? v : p.copyAll ? p : null, lbl = (src && src.copyAllLabel) || "Copy all repeater CLI";
    var all = src ? '<button type="button" class="btn copy" data-clip="' + clip(fillP(src.copyAll)) + '" data-label="' + lbl + '">' + lbl + '</button><div class="note">' + esc(src.copyAllNote) + "</div>" : "";
    return '<div class="card-set"><div class="top"><b>Quick-glance settings</b><span>' + esc(fillP(p.status)) + "</span></div>" + seg +
      '<div class="rows">' + body + "</div>" + all + alts + '<div class="note">' + esc(note) + "</div></div>";
  }
  /* A link to the Channel lists page (which also carries the printable net card), shown at the top of the expanded GMRS and Ham cards. */
  var NETCARD = '<div class="net-card-box"> <div class="nc-body"> <h3>Channel lists, the net schedule, and the printable card</h3> <p>Download a listen-only channel file for CHIRP (repeaters, GMRS, MURS, weather, and more), and find the printable Indianapolis metro net card, all on one page.</p> <a class="btn ghost" href="channels/">Open Channels and nets</a> </div> </div>';
  function renderAcc() {
    clips = [];
    var X = $("mcExtras"); if (X) $("mcHold").appendChild(X);   // park the MeshCore extras so the redraw keeps them and their state
    $("acc").innerHTML = PROTOS.map(function (p) {
      var o = !!open[p.id];
      var card = p.netcard ? NETCARD : "";
      var intro = p.intro ? '<div class="intro"><div><b>' + esc(p.intro[0]) + "</b><p>" + esc(p.intro[1]) + '</p></div><a class="btn" href="' + p.intro[3] + '">' + esc(p.intro[2]) + "</a></div>" : "";
      var st = p.links[0], start = '<a class="startlink" href="' + st[2] + '" target="_blank" rel="noopener"><span>Start with the official guide</span><small>' + esc(st[0]) + " · " + esc(st[1]) + ' <span aria-hidden="true">↗</span></small></a>' +
        (p.then ? '<p class="thenlink">' + p.then + "</p>" : "");
      var body = !o ? "" : '<div class="body" id="pb-' + p.id + '">' + start + intro + card + settingsCard(p) +
        '<div class="links">' + p.links.slice(1).map(function (l) {
          var ext = /^https?:/.test(l[2]);
          return '<a href="' + l[2] + '"' + (ext ? ' target="_blank" rel="noopener"' : "") + "><span><b>" + esc(l[0]) + "</b><small>" + esc(l[1]) + "</small></span><span aria-hidden=\"true\">" + (ext ? "↗" : "→") + "</span></a>";
        }).join("") + "</div></div>";
      return '<div class="proto proto-' + p.id + '"><button type="button" aria-expanded="' + o + '" aria-controls="pb-' + p.id + '" data-p="' + p.id + '"><span class="nm">' + p.name +
        '</span><span class="tl"><span class="tg">' + esc(p.tagline) + "</span><small>" + esc(p.meta) + '</small></span><span class="chev" aria-hidden="true">' + (o ? "−" : "+") + "</span></button>" + body + "</div>";
    }).join("");
    if (X && open.meshcore) $("pb-meshcore").appendChild(X);
  }
  $("acc").addEventListener("click", function (e) {
    var b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.p) { open[b.dataset.p] = !open[b.dataset.p]; renderAcc(); return; }
    if (b.dataset.view) { var pv = b.dataset.view.split(":"); view[pv[0]] = pv[1]; renderAcc(); return; }
    if (b.dataset.clip != null) {
      var text = clips[+b.dataset.clip], label = b.dataset.label || b.textContent;
      var done = function (msg) { b.textContent = msg; setTimeout(function () { b.textContent = label; }, 1500); };
      try { navigator.clipboard.writeText(text).then(function () { done("Copied"); }, function () { done("Copy failed"); }); }
      catch (err) { done("Copy failed"); }
    }
  });
  /* a link to something inside the MeshCore extras (#support, #yourcounty) opens the MeshCore card; site.js then opens the fold */
  function openForHash() {
    var el = null; try { el = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch (e) {}
    if (el && $("mcExtras").contains(el) && !open.meshcore) { open.meshcore = true; renderAcc(); }
  }
  window.addEventListener("hashchange", openForHash);
  renderAcc(); openForHash();

  /* the 92 counties, for "Your county" */
  var COUNTIES = ["Adams", "Allen", "Bartholomew", "Benton", "Blackford", "Boone", "Brown", "Carroll", "Cass", "Clark", "Clay", "Clinton", "Crawford", "Daviess", "Dearborn", "Decatur", "DeKalb", "Delaware", "Dubois", "Elkhart", "Fayette", "Floyd", "Fountain", "Franklin", "Fulton", "Gibson", "Grant", "Greene", "Hamilton", "Hancock", "Harrison", "Hendricks", "Henry", "Howard", "Huntington", "Jackson", "Jasper", "Jay", "Jefferson", "Jennings", "Johnson", "Knox", "Kosciusko", "LaGrange", "Lake", "LaPorte", "Lawrence", "Madison", "Marion", "Marshall", "Martin", "Miami", "Monroe", "Montgomery", "Morgan", "Newton", "Noble", "Ohio", "Orange", "Owen", "Parke", "Perry", "Pike", "Porter", "Posey", "Pulaski", "Putnam", "Randolph", "Ripley", "Rush", "St. Joseph", "Scott", "Shelby", "Spencer", "Starke", "Steuben", "Sullivan", "Switzerland", "Tippecanoe", "Tipton", "Union", "Vanderburgh", "Vermillion", "Vigo", "Wabash", "Warren", "Warrick", "Washington", "Wayne", "Wells", "White", "Whitley"];
  /* ---------- "Your county": the choice stays in this browser; the numbers come from the nightly files ---------- */
  (function () {
    var sel = $("myCounty"), out = $("myCountyOut"); if (!sel) return;
    sel.insertAdjacentHTML("beforeend", COUNTIES.filter(function (c) { return c !== "Other"; }).map(function (c) { return "<option>" + c + "</option>"; }).join(""));
    var extra = null;
    function load() { return extra || (extra = Promise.all([fetch("data/observers.json").then(function (r) { return r.json(); }), fetch("data/county-airports.json").then(function (r) { return r.json(); })]).catch(function () { return [{ counties: {} }, {}]; })); }
    function draw() {
      var name = sel.value; if (!name) { out.hidden = true; return; }
      var C = HOOP.counties; if (!C || !C[name]) { out.hidden = false; out.innerHTML = '<div class="wide"><span>Loading the repeater counts…</span></div>'; return; }
      load().then(function (x) {
        var v = C[name], obs = (x[0].counties || {})[name] || 0, ap = x[1][name], per = v[1] ? Math.round(v[2] / v[1]).toLocaleString() : null;
        out.hidden = false;
        out.innerHTML = "<div><b>" + v[0] + "</b><span>repeaters on the MeshCore Map</span></div><div><b>" + v[1] + "</b><span>heard in the last 30 days</span></div>" +
          "<div><b>" + obs + "</b><span>observer" + (obs === 1 ? "" : "s") + " uploading what they hear</span></div>" +
          "<div><b>" + (per || "none") + "</b><span>" + (per ? "people per active repeater" : "active repeater yet, and " + v[2].toLocaleString() + " people") + "</span></div>" +
          (ap ? '<div class="wide"><span>Start your #meshnet check-in with <b style="display:inline;font-size:1em">' + esc(ap[0]) + "</b>, the closest public airfield code to the middle of " + esc(name) + " County (" + esc(ap[1]) + ", about " + ap[2] + " mi). Your own closest one may differ.</span></div>" : "");
      });
    }
    var saved = null; try { saved = localStorage.getItem("hoop-county"); } catch (e) {}
    if (saved) sel.value = saved;
    sel.addEventListener("change", function () { try { localStorage.setItem("hoop-county", sel.value); } catch (e) {} draw(); });
    window.addEventListener("hoop:repeaters", draw);
    if (HOOP.counties) draw();
  })();
})();
