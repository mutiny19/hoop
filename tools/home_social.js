// Renders assets/home-social.png, the picture link previews show for the home page: the headline, what the map
// shows, and a real picture of the map taken from the published site at that moment (nothing drawn in or mocked).
// Run by hand:  node tools/home_social.js   then bump the ?v= on og:image and twitter:image in index.html, and
// update the date in their alt text. Needs network; the ducting layer shows only if Open-Meteo answers.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const URL = process.env.HOME_URL || 'https://mutiny19.github.io/hoop/';
(async () => {
  const repo = path.resolve(__dirname, '..'), tmp = require('os').tmpdir();
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'], ...(proxy ? { proxy: { server: proxy } } : {}) });
  const p = await b.newPage({ viewport: { width: 1400, height: 1500 }, serviceWorkers: 'block' });
  await p.goto(URL, { waitUntil: 'networkidle', timeout: 90000 });
  await p.waitForTimeout(8000);
  const info = await p.evaluate(() => ({
    count: ((((document.getElementById('pillCount') || {}).textContent || '').match(/\d+/)) || [''])[0],   // the first number: the count, before its date
    ducting: [].some.call(document.querySelectorAll('.srcbadge'), (e) => !e.hidden && /ducting/i.test(e.textContent) && !/not available/i.test(e.textContent))
  }));
  console.log(JSON.stringify(info));
  await p.addStyleTag({ content: '#dashBtn{display:none!important}' });   // a button, not part of the map
  const shot = path.join(tmp, 'hoop-home-map.png');
  await (await p.$('#mapsvg')).screenshot({ path: shot });
  const asof = new Date().toLocaleDateString('en-US', { timeZone: 'America/Indiana/Indianapolis', month: 'long', day: 'numeric', year: 'numeric' });
  const html = fs.readFileSync(path.join(__dirname, 'home_social.html'), 'utf8').replaceAll('FONTS', 'file://' + repo + '/assets/fonts')
    .replace('MARK', 'file://' + repo + '/assets/mark.svg').replace('MAPIMG', 'file://' + shot).replace('ASOF', asof)
    .replace('<span>COUNT</span>', info.count ? '<span>' + info.count + ' in Indiana</span>' : '');
  const f = path.join(tmp, 'hoop-home-social.html'); fs.writeFileSync(f, html);
  const q = await b.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await q.goto('file://' + f); await q.waitForTimeout(700);
  await q.screenshot({ path: path.join(repo, 'assets', 'home-social.png') }); await b.close();
  console.log('as of', asof);
})();
