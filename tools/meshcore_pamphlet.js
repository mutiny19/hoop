// Renders resources/meshcore-pamphlet.pdf, the two-sided "What is MeshCore" handout (US Letter), from
// tools/meshcore_pamphlet.html. Run by hand; needs Node with Playwright installed:
//     node tools/meshcore_pamphlet.js
// Raise VERSION when the wording changes, and set DATE to the day the settings were last checked against
// MeshCore's own preset list and the home page's MeshCore card. The QR code is assets/hoop-qr.svg.
const VERSION = 'v1.11', DATE = 'Dec 18, 2026';
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const repo = path.resolve(__dirname, '..'), tmp = path.join(require('os').tmpdir(), 'hoop-meshcore-pamphlet.html');
  fs.writeFileSync(tmp, fs.readFileSync(path.join(__dirname, 'meshcore_pamphlet.html'), 'utf8')
    .replaceAll('FONTS', 'file://' + repo + '/assets/fonts').replace('"QR"', '"file://' + repo + '/assets/hoop-qr.svg"')
    .replaceAll('VERSION', VERSION).replaceAll('DATE', DATE));
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  // The band's background is the site's own decoration (assets/chirps.js: the receiver waterfall and the node
  // constellation), drawn once as a still frame, the way the site draws it for visitors who ask for less motion.
  const d = await b.newPage({ viewport: { width: 816, height: 240 }, deviceScaleFactor: 2, reducedMotion: 'reduce' });
  await d.setContent('<body style="margin:0;background:#16223C"><div id="s" style="position:relative;width:816px;height:240px;overflow:hidden"><canvas id="bgChirps" style="position:absolute;inset:0;width:100%;height:100%;opacity:.5;image-rendering:pixelated"></canvas><canvas id="bgMesh" style="position:absolute;inset:0;width:100%;height:100%"></canvas></div></body>');
  await d.addScriptTag({ path: path.join(repo, 'assets', 'chirps.js') }); await d.waitForTimeout(2500);
  const band = 'data:image/png;base64,' + (await d.locator('#s').screenshot()).toString('base64'); await d.close();
  fs.writeFileSync(tmp, fs.readFileSync(tmp, 'utf8').replaceAll('BANDIMG', band).replaceAll('MARK', 'file://' + repo + '/assets/mark.svg'));
  const p = await b.newPage();
  await p.goto('file://' + tmp); await p.waitForTimeout(700);
  const over = await p.evaluate(() => [...document.querySelectorAll('.page')].map(s => { const b = s.querySelector('.bottom'); return Math.round(b.getBoundingClientRect().top - b.previousElementSibling.getBoundingClientRect().bottom) + ' spare, ' + (s.scrollHeight - s.clientHeight) + ' over'; }));
  console.log('per side, px (anything over 0 "over" does not fit the sheet):', over.join(' | '));
  await p.pdf({ path: path.join(repo, 'resources', 'meshcore-pamphlet.pdf'), width: '8.5in', height: '11in', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await b.close();
})();
