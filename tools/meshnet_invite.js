// Renders the #meshnet link-preview picture (assets/meshnet-social.png) and the #meshnet invite image (assets/meshnet-invite.png, every time zone on one picture) from tools/meshnet_invite.html,
// and copies it to meshnet-invite-utc.png, a filename from when there were two.
// Run by hand when the wording, time, or colors change; needs Node with Playwright installed:
//     node tools/meshnet_invite.js
// Keep the filenames, then bump the ?v= on the images in meshnet/index.html.
const { chromium } = require('playwright'); const fs=require('fs'); const path=require('path');
(async () => { const repo=path.resolve(__dirname,'..'), S=require('os').tmpdir(); const tpl=fs.readFileSync(path.join(__dirname,'meshnet_invite.html'),'utf8').replaceAll('FONTS','file://'+repo+'/assets/fonts').replace('MARK','file://'+repo+'/assets/mark.svg');
 const WHEN = '<p>6:00–6:10 Central · 5:00–5:10 Mountain<br>4:00–4:10 Pacific · 3:00–3:10 Alaska<br><span class="u">UTC</span> 00:00–00:10 Mon/Fri · 23:00–23:10 Sun/Thu summer</p>';
 const b = await chromium.launch({args:['--allow-file-access-from-files']});
 // The top of the picture is the site's own decoration (assets/chirps.js: the receiver waterfall and the node constellation),
 // drawn once as a still frame, the same way the MeshCore handout's band is made. It differs a little on each render.
 const d = await b.newPage({ viewport:{width:1080,height:450}, deviceScaleFactor:1, reducedMotion:'reduce' });
 await d.setContent('<body style="margin:0;background:#16223C"><div id="s" style="position:relative;width:1080px;height:450px;overflow:hidden"><canvas id="bgChirps" style="position:absolute;inset:0;width:100%;height:100%;opacity:.5;image-rendering:pixelated"></canvas><canvas id="bgMesh" style="position:absolute;inset:0;width:100%;height:100%"></canvas></div></body>');
 await d.addScriptTag({ path: path.join(repo,'assets','chirps.js') }); await d.waitForTimeout(2500);
 const band = 'data:image/png;base64,' + (await d.locator('#s').screenshot()).toString('base64'); await d.close();
 const p = await b.newPage({ viewport:{width:1080,height:1350}, deviceScaleFactor:1 });
 // QRSRC: assets/meshnet-page-qr.svg, a code that opens the #meshnet page (made with segno from the page's address)
 const f=path.join(S,'meshnet-invite.html'); fs.writeFileSync(f, tpl.replace('WHENLINES', WHEN).replace('BANDIMG', band).replace('QRSRC', 'file://'+repo+'/assets/meshnet-page-qr.svg')); await p.goto('file://'+f); await p.waitForTimeout(700);
 const h = await p.evaluate(()=>document.querySelector('main').getBoundingClientRect().bottom); console.log('content bottom',Math.round(h),'of 1350');
 const out=path.join(repo,'assets','meshnet-invite.png'); await p.screenshot({path:out});
 fs.copyFileSync(out, path.join(repo,'assets','meshnet-invite-utc.png'));   // the old second filename, kept so links already shared still open
 // The kit copy for mirrors (assets/meshnet-invite-kit.png): the same picture with no web address and an empty square where a group pastes its own QR code.
 await p.evaluate(()=>{ document.querySelector('.url').remove(); const q=document.querySelector('.qr'); q.innerHTML='<div class="blank">YOUR<br>QR CODE<br>HERE</div><span>MORE DETAILS</span>'; });
 await p.screenshot({path:path.join(repo,'assets','meshnet-invite-kit.png')});
 // The page's link-preview picture (1200 by 630), from tools/meshnet_social.html, with the same band. Bump the ?v= on og:image and twitter:image in meshnet/index.html after a re-render.
 const q = await b.newPage({ viewport:{width:1200,height:630}, deviceScaleFactor:1 });
 const g=path.join(S,'meshnet-social.html'); fs.writeFileSync(g, fs.readFileSync(path.join(__dirname,'meshnet_social.html'),'utf8').replaceAll('FONTS','file://'+repo+'/assets/fonts').replace('BANDIMG', band)); await q.goto('file://'+g); await q.waitForTimeout(700);
 await q.screenshot({path:path.join(repo,'assets','meshnet-social.png')});
 await b.close(); })();
