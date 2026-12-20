// Rendert static/logo/hyperstead.svg in alle PNG-Groessen (Favicon, Seitenleiste, App-Symbole).
// Aufruf aus dem Hauptordner: node docs/logo/logo_png.js   (braucht Playwright mit Chromium)
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const dir = path.join(__dirname, '..', '..', 'static', 'logo');
const svg = fs.readFileSync(path.join(dir, 'hyperstead.svg'), 'utf8');
const url = 'data:image/svg+xml;base64,' + Buffer.from(svg).toString('base64');
// [Groesse, Hintergrund]: 180 = iPhone/iPad (rechnet Transparenz zu Schwarz), darum dunkle Flaeche mit Rand.
const SIZES = [[32, null], [192, null], [512, null], [1024, null], [180, '#0b1220']];
(async () => {
  const b = await chromium.launch();
  for (const [n, bg] of SIZES) {
    const pad = bg ? Math.round(n * 0.14) : 0;
    const p = await b.newPage({viewport: {width: n, height: n}, deviceScaleFactor: 1});
    await p.setContent(`<html><body style="margin:0;background:${bg || 'transparent'}"><img src="${url}" style="display:block;margin:${pad}px;width:${n - 2 * pad}px;height:${n - 2 * pad}px"></body></html>`);
    await p.screenshot({path: path.join(dir, `hyperstead-${n}.png`), omitBackground: !bg});
    await p.close();
  }
  await b.close();
})();
