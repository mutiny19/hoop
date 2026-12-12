/* Renders assets/dash-social.png (1200 by 630), the link-preview picture for dash/: a real view of the
   dashboard, taken from the published site with that moment's data. Nothing is drawn in or mocked.
   Run by hand:  node tools/dash_image.js   (then bump the ?v= on dash/index.html) */
const { chromium } = require("playwright");
const path = require("path");
const URL = process.env.DASH_URL || "https://mutiny19.github.io/hoop/?dash";
(async () => {
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const b = await chromium.launch(proxy ? { proxy: { server: proxy } } : {});
  /* a 1600 by 840 window, saved at three quarters size: the map gets the room it has on a desk screen */
  const p = await b.newPage({ viewport: { width: 1600, height: 840 }, deviceScaleFactor: 0.75, serviceWorkers: "block" });
  await p.goto(URL, { waitUntil: "networkidle", timeout: 90000 });
  await p.waitForTimeout(8000);   // alerts, then the ducting grid
  const state = await p.evaluate(() => ({
    dash: document.documentElement.classList.contains("dash"),
    src: [].map.call(document.querySelectorAll(".srcbadge"), (e) => e.hidden ? "" : e.textContent.trim()),
    alerts: (document.querySelector("#sidePanel") || {}).innerText.slice(0, 160)
  }));
  console.log(JSON.stringify(state, null, 1));
  if (!state.dash) throw new Error("not the dashboard view");
  await p.screenshot({ path: path.join(__dirname, "..", "assets", "dash-social.png") });
  await b.close();
})();
