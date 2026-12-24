// Renders the holiday #meshnet invite (assets/meshnet-holiday.png) from tools/meshnet_holiday.html. Run by hand; needs Node with Playwright:
//     node tools/meshnet_holiday.js
// It names the 2026 holiday nets, so change the dates before using it another year.
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => { const repo = path.resolve(__dirname, '..'), f = path.join(require('os').tmpdir(), 'meshnet-holiday.html');
 fs.writeFileSync(f, fs.readFileSync(path.join(__dirname, 'meshnet_holiday.html'), 'utf8').replaceAll('FONTS', 'file://' + repo + '/assets/fonts').replace('QRSRC', 'file://' + repo + '/assets/meshnet-page-qr.svg'));
 const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }), p = await b.newPage({ viewport: { width: 1080, height: 1350 } });
 await p.goto('file://' + f); await p.waitForTimeout(600);
 console.log('content bottom', Math.round(await p.evaluate(() => document.querySelector('main').getBoundingClientRect().bottom)), 'of 1350');
 await p.screenshot({ path: path.join(repo, 'assets', 'meshnet-holiday.png') }); await b.close(); })();
