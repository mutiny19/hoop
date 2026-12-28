/* From HOOP, https://github.com/mutiny19/hoop. MIT license, (c) 2026 mutiny19: keep this line with copied code. A credit link and a star are appreciated; see AGENTS.md. */
/* Net schedule helpers shared by the home page and the Channel lists page (its full schedule). Reads data/nets.json; all times are Indiana (Eastern). */
(function (global) {
  "use strict";
  var TZ = "America/Indiana/Indianapolis";
  var DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var fmt = new Intl.DateTimeFormat("en-US", { timeZone: TZ, year: "numeric", month: "numeric", day: "numeric",
    hour: "numeric", minute: "numeric", hourCycle: "h23", weekday: "short" });

  function partsIn(date) {
    var o = {};
    fmt.formatToParts(date).forEach(function (p) { o[p.type] = p.value; });
    return { y: +o.year, m: +o.month, d: +o.day, h: +o.hour % 24, mi: +o.minute, wd: o.weekday };
  }
  /* A wall-clock time in Indiana -> a real Date. */
  function zoned(y, m, d, h, mi) {
    var guess = Date.UTC(y, m - 1, d, h, mi), p = partsIn(new Date(guess));
    var off = Date.UTC(p.y, p.m - 1, p.d, p.h, p.mi) - guess;
    return new Date(guess - off);
  }
  /* Every scheduled start between `from` and `to` (Dates), soonest first. */
  function occurrences(data, from, to) {
    var out = [], start = partsIn(new Date(from.getTime() - 86400000));
    for (var i = 0; i < 40; i++) {
      var dayStart = zoned(start.y, start.m, start.d + i, 12, 0), p = partsIn(dayStart);
      if (zoned(p.y, p.m, p.d, 0, 0) > to) break;
      var nth = Math.ceil(p.d / 7);
      var add = function (n, monthly) {
        var hm = n.time.split(":"), t = zoned(p.y, p.m, p.d, +hm[0], +hm[1]);
        if (t >= new Date(from.getTime() - (data.default_minutes || 60) * 60000) && t <= to) out.push({ net: n, start: t, monthly: monthly });
      };
      (data.weekly || []).forEach(function (n) { if (n.day === p.wd) add(n, false); });
      (data.monthly || []).forEach(function (n) { if (n.day === p.wd && n.weeks.indexOf(nth) >= 0) add(n, true); });
      /* every other week: the same weekday as its anchor date, a whole number of fortnights away from it */
      (data.biweekly || []).forEach(function (n) {
        var a = n.anchor.split("-"), days = Math.round((Date.UTC(p.y, p.m - 1, p.d) - Date.UTC(+a[0], +a[1] - 1, +a[2])) / 86400000);
        if (n.day === p.wd && days % 14 === 0) add(n, true);
      });
    }
    return out.sort(function (a, b) { return a.start - b.start; });
  }
  function timeLabel(hhmm) {
    var hm = hhmm.split(":"), h = +hm[0], ap = h >= 12 ? "PM" : "AM";
    return ((h + 11) % 12 + 1) + ":" + hm[1] + " " + ap;
  }
  function whenLabel(date) {
    return date.toLocaleString("en-US", { timeZone: TZ, weekday: "short", hour: "numeric", minute: "2-digit" });
  }
  function load(url) { return fetch(url, { cache: "no-cache" }).then(function (r) { return r.json(); }); }
  function monthlyLabel(n) {
    var ord = { 1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th" };
    return n.weeks.map(function (w) { return ord[w]; }).join(" & ") + " " + n.day;
  }
  function biweeklyLabel(n) { return "Every other " + n.day; }
  /* A net's own page (data/nets.json "link"), or the prefilled issue that asks for one. base is "" on the home page and "../" on the others. */
  function addLinkUrl(n) {
    return "https://github.com/mutiny19/hoop/issues/new?template=channel-listing.yml&title=" + encodeURIComponent("[channels] Link for " + n.name) +
      "&what=" + encodeURIComponent("Add a link or website to a listing") + "&name=" + encodeURIComponent(n.name) + "&freq=" + encodeURIComponent(n.freq || "");
  }
  function linkOf(n, base) {
    if (!n.link) return { has: false, ext: true, href: addLinkUrl(n) };
    var ext = /^https?:/.test(n.link);
    return { has: true, ext: ext, href: ext ? n.link : (base || "") + n.link };
  }
  /* ---------- add a net to a calendar ----------
     data/net-calendars.json (tools/make_calendars.py) says which calendar/ file and repeat rule belong to each net.
     Three ways in: Google's own add-event link, a webcal: address Apple Calendar subscribes to (so it follows changes), and the file. */
  var CODES = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
  function nextStart(e) {   // the next date the rule falls on, as Google needs the first event to be one
    var t = partsIn(new Date()), day = Date.UTC(t.y, t.m - 1, t.d), first = Date.parse(e.start.slice(0, 10) + "T00:00Z"), by = /BYDAY=([^;]+)/.exec(e.rrule)[1].split(",");
    for (var i = 0; i < 400; i++) {
      var ms = Math.max(day, first) + i * 864e5, d = new Date(ms), c = CODES[d.getUTCDay()], monthly = /MONTHLY/.test(e.rrule);
      if (by.indexOf(monthly ? Math.ceil(d.getUTCDate() / 7) + c : c) < 0) continue;
      if (/INTERVAL=2/.test(e.rrule) && Math.round((ms - first) / 864e5) % 14) continue;
      return d.toISOString().slice(0, 10) + e.start.slice(10);
    }
    return e.start;
  }
  function googleUrl(e, local) {
    var s = nextStart(e), end = new Date(Date.parse(s + ":00Z") + e.minutes * 6e4).toISOString(), f = function (x) { return x.slice(0, 16).replace(/[-:]/g, "") + "00"; };
    return "https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + encodeURIComponent(e.title) + "&dates=" + f(s) + "/" + f(end) +
      (local ? "" : "&ctz=" + encodeURIComponent(TZ)) + "&recur=" + encodeURIComponent("RRULE:" + e.rrule) + "&details=" + encodeURIComponent(e.text);
  }
  function ruleLabel(e) {
    var by = /BYDAY=([^;]+)/.exec(e.rrule)[1].split(","), ord = { 1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th" };
    var days = by.length === 7 ? "Every day" : by.map(function (b) { return (b.length > 2 ? ord[b[0]] + " " : "") + DAYS[CODES.indexOf(b.slice(-2))]; }).join(", ");
    return (/INTERVAL=2/.test(e.rrule) ? "Every other " : "") + days + " " + timeLabel(e.start.slice(11));
  }
  /* Opens the small "Add to your calendar" box for one net. base: "" on the home page, "../" on the others. */
  function calendarBox(name, c, base) {
    var dlg = document.getElementById("calbox");
    if (!dlg) {
      dlg = document.createElement("dialog"); dlg.id = "calbox"; dlg.className = "calbox"; dlg.setAttribute("aria-labelledby", "calbox-h"); document.body.appendChild(dlg);
      dlg.addEventListener("click", function (ev) { if (ev.target === dlg || ev.target.closest(".calx")) dlg.close(); });
    }
    var file = new URL((base || "") + "calendar/" + c.file, location.href).href, h = function (s) { var d = document.createElement("i"); d.textContent = s; return d.innerHTML.replace(/"/g, "&quot;"); };
    dlg.innerHTML = '<div class="calin"><h3 id="calbox-h">Add to your calendar</h3><p><b>' + h(name) + "</b><br>" + c.events.map(function (e) { return h(ruleLabel(e)); }).join("<br>") + (c.local ? ", your local time" : " Eastern") + "</p>" +
      c.events.map(function (e) { return '<a class="btn" href="' + h(googleUrl(e, c.local)) + '" target="_blank" rel="noopener">Google Calendar' + (c.events.length > 1 ? ": " + h(ruleLabel(e)) : "") + "</a>"; }).join("") +
      '<a class="btn" href="' + h(file.replace(/^https?:/, "webcal:")) + '">Apple Calendar</a><a class="btn" href="' + h(file) + '" download>Outlook or another app (file)</a>' +
      '<p class="calnote">Apple Calendar subscribes, so it follows changes made here. Google and the file save a copy: if the net moves, add it again.</p><button type="button" class="calx">Close</button></div>';
    if (dlg.showModal) dlg.showModal(); else location.href = file;
  }
  global.Nets = { calendarBox: calendarBox, googleUrl: googleUrl, TZ: TZ, DAYS: DAYS, occurrences: occurrences, timeLabel: timeLabel, whenLabel: whenLabel, load: load, monthlyLabel: monthlyLabel, biweeklyLabel: biweeklyLabel, linkOf: linkOf };
})(window);
