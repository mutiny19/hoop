// Renders assets/meshcore-card.png, the "What is MeshCore" share image, from tools/meshcore_card.html.
// Run by hand when the wording changes; needs Node with Playwright installed:
//     node tools/meshcore_card.js
// The QR code is assets/hoop-qr.svg (the site's address). To remake it: pip install segno, then
//     python3 -c "import segno; segno.make('https://mutiny19.github.io/hoop/', error='m').save('assets/hoop-qr.svg', border=2, dark='#0D1320', light='#F6F4EE', xmldecl=False, nl=False)"
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const repo = path.resolve(__dirname, '..'), tmp = path.join(require('os').tmpdir(), 'hoop-meshcore-card.html');
  fs.writeFileSync(tmp, fs.readFileSync(path.join(__dirname, 'meshcore_card.html'), 'utf8').replaceAll('FONTS', 'file://' + repo + '/assets/fonts').replace('QR', 'file://' + repo + '/assets/hoop-qr.svg'));
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }); const p = await b.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  await p.goto('file://' + tmp); await p.waitForTimeout(700);
  const m = await p.evaluate(() => [document.querySelector('main').getBoundingClientRect().bottom, document.querySelector('.foot').getBoundingClientRect().top]);
  console.log('content ends', Math.round(m[0]), 'footer starts', Math.round(m[1]));
  await p.screenshot({ path: path.join(repo, 'assets', 'meshcore-card.png') }); await b.close();
})();
