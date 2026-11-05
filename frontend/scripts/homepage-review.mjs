import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium, axePath } from './browser-tools.mjs';

const base = process.env.BASE_URL ?? 'http://127.0.0.1:3000';
const output = resolve(import.meta.dirname, '../../doc/assets/homepage-release');
const bengaliHash = createHash('sha256')
  .update(
    readFileSync(new URL('../public/fonts/noto-sans-bengali-bengali-wght-normal.woff2', import.meta.url)),
  )
  .digest('hex');
const heights = { 360: 640, 768: 1024, 1024: 768, 1440: 900 };
mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', headless: true });
const report = [];

try {
  for (const width of [360, 768, 1024, 1440]) {
    for (const theme of ['light', 'dark']) {
      for (const locale of ['en', 'bn']) {
        const name = `${width}-${theme}-${locale}`;
        const context = await browser.newContext({
          viewport: { width, height: heights[width] },
          deviceScaleFactor: 1,
          hasTouch: width < 1024,
          isMobile: width < 1024,
          colorScheme: theme,
          reducedMotion: 'reduce',
        });
        const page = await context.newPage();
        const errors = [];
        const fontResponses = [];
        page.on('pageerror', (error) => errors.push(error.message));
        page.on('console', (message) => {
          if (message.type() === 'error') errors.push(message.text());
        });
        page.on('response', (response) => {
          if (response.url().endsWith('.woff2')) fontResponses.push(response);
          if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`);
        });
        const response = await page.goto(`${base}${locale === 'bn' ? '/bn' : '/'}`, {
          waitUntil: 'networkidle',
        });
        assert.equal(response.status(), 200, `${name}: HTTP status`);
        await page.evaluate(() => document.fonts.ready);

        const fonts = await Promise.all(
          fontResponses.map(async (font) => {
            const bytes = await font.body();
            return {
              url: new URL(font.url()).pathname,
              bytes: bytes.length,
              bengali: createHash('sha256').update(bytes).digest('hex') === bengaliHash,
            };
          }),
        );
        assert.equal(
          fonts.some((font) => font.bengali),
          locale === 'bn',
          `${name}: Bengali font request`,
        );
        const toggle = page.locator('button[lang]').filter({ visible: true });
        const accessibleToggle = await toggle.ariaSnapshot();
        assert.match(accessibleToggle, locale === 'en' ? /বাংলায় দেখুন/ : /Switch to English/);
        // The mock banner's rounded rectangle is its CTA; check the artwork's actual painted bounds.
        const heroCta = await page.evaluate(async () => {
          const hero = document.querySelector('[aria-roledescription="carousel"]');
          const image = hero.querySelector('img');
          const svg = new DOMParser().parseFromString(
            await (await fetch(image.currentSrc)).text(),
            'image/svg+xml',
          );
          const viewBox = svg.documentElement.viewBox.baseVal;
          const cta = svg.querySelector('rect[rx]');
          const bounds = image.getBoundingClientRect();
          const scale = Math.max(bounds.width / viewBox.width, bounds.height / viewBox.height);
          const left =
            bounds.left + (bounds.width - viewBox.width * scale) / 2 + Number(cta.getAttribute('x')) * scale;
          const top =
            bounds.top + (bounds.height - viewBox.height * scale) / 2 + Number(cta.getAttribute('y')) * scale;
          const right = left + Number(cta.getAttribute('width')) * scale;
          const bottom = top + Number(cta.getAttribute('height')) * scale;
          return [...hero.querySelectorAll('button')]
            .filter((button) => {
              const box = button.getBoundingClientRect();
              return (
                box.width > 0 &&
                box.height > 0 &&
                box.left < right &&
                box.right > left &&
                box.top < bottom &&
                box.bottom > top
              );
            })
            .map((button) => button.getAttribute('aria-label'));
        });
        assert.deepEqual(heroCta, [], `${name}: slideshow controls must not overlap the banner CTA`);
        await page.screenshot({ path: resolve(output, `${name}-fold.png`) });

        // Render every lazy section before capturing the full document and checking accessibility.
        const height = await page.evaluate(() => document.documentElement.scrollHeight);
        for (let y = 0; y < height; y += 500) {
          await page.evaluate((top) => window.scrollTo(0, top), y);
          await page.waitForTimeout(40);
        }
        await page.evaluate(() => {
          document.querySelectorAll('.offscreen-section').forEach((section) => {
            section.style.contentVisibility = 'visible';
          });
          window.scrollTo(0, 0);
        });
        await page.waitForTimeout(200);
        await page.screenshot({ path: resolve(output, `${name}-full.png`), fullPage: true });
        const layout = await page.evaluate(() => ({
          viewport: document.documentElement.clientWidth,
          document: document.documentElement.scrollWidth,
          theme: document.documentElement.classList.contains('dark') ? 'dark' : 'light',
          headline: document.querySelector('h1').getBoundingClientRect().toJSON(),
        }));
        await page.addScriptTag({ path: axePath() });
        const accessibility = await page.evaluate(async () => {
          const results = await window.axe.run(document, {
            runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
          });
          return results.violations.map(({ id, impact, description, nodes }) => ({
            id,
            impact,
            description,
            nodes: nodes.map(({ target, failureSummary }) => ({ target, failureSummary })),
          }));
        });
        const result = { name, fonts, accessibleToggle, layout, errors, accessibility };
        report.push(result);
        console.log(JSON.stringify(result));
        await context.close();
      }
    }
  }
} finally {
  await browser.close();
  writeFileSync(resolve(output, 'review.json'), `${JSON.stringify(report, null, 2)}\n`);
}

assert.equal(report.length, 16);
assert.ok(
  report.every((item) => item.layout.document <= item.layout.viewport),
  'No document overflow',
);
assert.ok(
  report.every((item) => item.layout.theme === item.name.split('-')[1]),
  'Correct themes',
);
assert.ok(
  report.every((item) => item.errors.length === 0),
  'No browser or network errors',
);
assert.ok(
  report.every((item) => item.accessibility.length === 0),
  'No WCAG A/AA violations',
);
console.log('PASS: 16 locale/theme/viewport combinations; font requests, labels, layout and accessibility.');
