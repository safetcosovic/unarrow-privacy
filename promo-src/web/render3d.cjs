// usage: node render3d.cjs <page relative to web/> <outdir> [t1,t2,...]   (no times → full 20 s @30fps)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [page_, out, times] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 540, height: 960 }, deviceScaleFactor: 2 });
  page.on('console', m => { if (m.type() === 'error') console.log('PAGE:', m.text()); });
  page.on('pageerror', e => console.log('PAGEERR:', e.message));
  await page.goto('http://localhost:8811/' + page_);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 60000 });
  const DUR = parseFloat(process.env.DUR || '20'), FPS = 30;
  const list = times ? times.split(',').map(Number) : Array.from({ length: Math.round(DUR * FPS) }, (_, i) => i / FPS);
  const t0 = Date.now();
  for (let i = 0; i < list.length; i++) {
    await page.evaluate(t => window.renderFrame(t), list[i]);
    const name = times ? `t_${list[i]}.jpg` : `f_${String(i).padStart(5, '0')}.jpg`;
    await page.screenshot({ path: path.join(out, name), type: 'jpeg', quality: 92 });
    if (i % 60 === 0) console.log(`frame ${i}/${list.length} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await browser.close();
})();
