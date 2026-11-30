// Responsive check for the static site: sideways scroll + overlapping floating UI at 7 viewports, plus screenshots.
// Needs Playwright:  npm i -D playwright && npx playwright install chromium
// Usage: node scripts/layout_check.mjs http://127.0.0.1:8790 [outDir]
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const base = process.argv[2] || 'http://127.0.0.1:8790';
const out = process.argv[3] || 'layout-shots';
mkdirSync(out, { recursive: true });
const sizes = [[390, 844], [820, 1180], [1180, 820], [1280, 800], [1366, 768], [1440, 900], [1920, 1080]];
const pages = ['', '3d/', 'nasa/', 'battery/', 'sim/'];
const browser = await chromium.launch();
let bad = 0;
for (const [w, h] of sizes) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: w < 800 });
  const page = await ctx.newPage();
  for (const p of pages) {
    await page.goto(base + '/' + p, { waitUntil: 'networkidle' });
    await page.waitForTimeout(1200);
    const r = await page.evaluate(() => {
      const ov = (a, b) => a.right > b.left + 1 && a.left < b.right - 1 && a.bottom > b.top + 1 && a.top < b.bottom - 1;
      const phone = innerWidth <= 700;   // on phones the 3D cards are a scrolling sheet that passes under the bottom nav
      const sel = phone ? '.month-strip,.stage-top>div,#solar-nav,.compass' : '.stage-card,.month-strip,.stage-top>div,#solar-nav,.compass';
      const boxes = [...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect()).filter(b => b.width);
      let overlaps = 0;
      for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) if (ov(boxes[i], boxes[j])) overlaps++;
      const nav = document.getElementById('solar-nav')?.getBoundingClientRect();   // fixed, so it never causes sideways scroll
      return { sideways: document.documentElement.scrollWidth > innerWidth, overlaps, navOut: !!nav && (nav.left < 0 || nav.right > innerWidth) };
    });
    const tag = `${w}x${h}-${(p || 'home').replace('/', '')}`;
    await page.screenshot({ path: `${out}/${tag}.png` });
    if (r.sideways || r.overlaps || r.navOut) bad++;
    console.log(tag.padEnd(22), r.sideways ? 'SIDEWAYS-SCROLL' : 'ok', 'overlaps', r.overlaps, r.navOut ? 'MENU-OFF-SCREEN' : '');
  }
  // charts must not grow when tabs are clicked
  await page.goto(base + '/battery/', { waitUntil: 'networkidle' });
  const grow = await page.evaluate(async () => {
    const c = document.getElementById('profile'); if (!c) return 'n/a';
    const h0 = c.getBoundingClientRect().height;
    for (const b of [...document.querySelectorAll('#season button')].concat([...document.querySelectorAll('#season button')])) { b.click(); await new Promise(r => setTimeout(r, 80)); }
    return Math.abs(c.getBoundingClientRect().height - h0) < 1 ? 'stable' : 'GROWS';
  });
  if (grow === 'GROWS') bad++;
  console.log(`${w}x${h} battery chart height:`, grow);
  await ctx.close();
}
await browser.close();
console.log(bad ? `${bad} problem(s)` : 'all clear');
process.exit(bad ? 1 : 0);
