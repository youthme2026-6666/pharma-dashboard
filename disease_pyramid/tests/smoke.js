// 可选的浏览器冒烟测试：node tests/smoke.js [宽] [高] [截图目录]
// 需要 Node 与 playwright（npm i playwright 后 npx playwright install chromium）。没有也不影响 Python 工具。
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const [W = '1440', H = '900', OUT = path.join(__dirname, '..', 'dist', 'shots')] = process.argv.slice(2);
const FILE = 'file://' + path.resolve(__dirname, '..', 'dist', 'disease_pyramid.html');
const steps = [
  ['01_overview', ''],
  ['02_disease_nsclc', "select('d', IDX.d.get('nsclc'))"],
  ['03_drug_osimertinib', "select('r', IDX.r.get('osimertinib'))"],
  ['04_target_egfr', "select('g', IDX.g.get('egfr'))"],
  ['05_node_pcr', "select('t', IDX.t.get('pcr'))"],
  ['06_disease_ad', "select('d', IDX.d.get('ad'))"],
  ['07_journey', "select(null,null,{reset:true}); startJourney(IDX.j.get('imatinib')); S.journey.playing=false; goStep(4)"],
  ['08_year_1985', "stopJourney(); setYear(1985)"],
  ['09_catalog', "setYear(2026); select('x', 0)"],
];
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: +W, height: +H } });
  const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push(m.text()); });
  await p.goto(FILE); await p.waitForTimeout(2500);
  for (const [name, js] of steps) {
    if (js) { try { await p.evaluate(js); } catch (e) { errs.push(name + ': ' + e.message); } }
    await p.waitForTimeout(1500);
    await p.screenshot({ path: path.join(OUT, `${name}_${W}.png`) });
  }
  const docW = await p.evaluate(() => document.documentElement.scrollWidth);
  console.log('ready', await p.evaluate(() => window.__ready), 'docWidth', docW, 'errors', errs.length ? errs : 'none');
  await b.close();
  if (errs.length) process.exit(1);
})();
