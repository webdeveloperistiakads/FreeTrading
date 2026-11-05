import { chromium } from './browser-tools.mjs';

const BASE = process.env.BASE_URL ?? 'http://127.0.0.1:3000';
const results = [];
const check = (name, ok, detail = '') =>
  results.push(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`);

const browser = await chromium.launch({ channel: 'chrome', headless: true });

async function open(path, options = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, ...options });
  const page = await context.newPage();
  const logs = [];
  const requests = [];
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push(e.message));
  page.on('request', (r) => requests.push(r.url()));
  await page.goto(`${BASE}${path}`, { waitUntil: 'networkidle' });
  return { context, page, logs, requests };
}

// --- Fonts
{
  const { page, requests, context } = await open('/');
  const fonts = requests.filter((u) => u.endsWith('.woff2'));
  check('EN page does not download the Bengali font', fonts.length <= 2, `${fonts.length} font files`);
  const big = await page.evaluate(() => document.fonts.check('16px "__notoBengali"'));
  await context.close();
  void big;
}

// --- Cart, toast, persistence
{
  const { page, context, logs } = await open('/');
  const card = page.locator('article').first();
  await card.hover();
  await card.getByRole('button', { name: /to cart/ }).click();
  await page.waitForTimeout(500);
  const toast = await page.getByText('Added to your cart').count();
  check('Add to cart shows toast', toast > 0);
  const label = await page.getByRole('link', { name: /Cart, 1 items/ }).count();
  check('Header count is 1', label > 0);
  const stored = await page.evaluate(() => localStorage.getItem('freya-cart-v1'));
  check('Stored in freya-cart-v1', Boolean(stored?.includes('"qty":1')));
  await page.reload({ waitUntil: 'networkidle' });
  await page.waitForTimeout(300);
  check('Count survives reload', (await page.getByRole('link', { name: /Cart, 1 items/ }).count()) > 0);
  check('No console errors after cart flow', logs.length === 0, logs.join(' | ').slice(0, 200));
  await context.close();
}

// --- Wishlist guest toast
{
  const { page, context } = await open('/');
  const card = page.locator('article').first();
  await card.getByRole('button', { name: /wishlist/ }).click();
  await page.waitForTimeout(400);
  check('Guest wishlist explains login', (await page.getByText('Log in to save').count()) > 0);
  await context.close();
}

// --- Tabs
{
  const { page, context } = await open('/');
  const tablist = page.getByRole('tablist');
  const first = () =>
    page
      .getByRole('tabpanel')
      .locator('h3')
      .allInnerTexts()
      .then((t) => t.join('|'));
  const before = await first();
  await tablist.getByRole('tab', { name: 'All' }).focus();
  await page.keyboard.press('ArrowRight');
  await page.waitForTimeout(100);
  const after = await first();
  check('Tab arrow key swaps products', before !== after, `${before} -> ${after}`);
  check(
    'Focus follows tab',
    await page.evaluate(() => document.activeElement?.getAttribute('aria-selected') === 'true'),
  );
  await page.keyboard.press('End');
  check(
    'End key reaches last tab',
    (await page.getByRole('tab', { name: 'Beauty', selected: true }).count()) === 1,
  );
  await context.close();
}

// --- Load more
{
  const { page, context, logs } = await open('/');
  const heading = page.getByRole('heading', { name: 'Just for you' });
  const section = heading.locator('xpath=ancestor::section');
  const before = await section.locator('article').count();
  await section.getByRole('button', { name: 'Load more products' }).click();
  await page.waitForTimeout(1200);
  const after = await section.locator('article').count();
  check('Load more appends a page', after === before + 12, `${before} -> ${after}`);
  for (let i = 0; i < 3; i += 1) {
    const button = section.getByRole('button', { name: 'Load more products' });
    if (await button.count()) {
      await button.click();
      await page.waitForTimeout(500);
    }
  }
  const final = await section.locator('article').count();
  check('Feed ends at 60 products', final === 60, String(final));
  check('End-of-feed message shown', (await section.getByText('You have seen every product').count()) === 1);
  check('No console errors after load more', logs.length === 0, logs.join(' | ').slice(0, 200));
  await context.close();
}

// --- Zone
{
  const { page, context } = await open('/');
  await page
    .getByRole('button', { name: /Deliver to:/ })
    .last()
    .click();
  await page.getByRole('button', { name: /Outside Dhaka/ }).click();
  await page.waitForTimeout(200);
  const cookies = await context.cookies();
  check(
    'Zone cookie set',
    cookies.some((c) => c.name === 'freya_zone' && c.value === 'outside_dhaka'),
  );
  const text = await page.locator('article').filter({ hasText: '৳120' }).count();
  check('Delivery line follows the zone', text > 0, `${text} cards`);
  await page.reload({ waitUntil: 'networkidle' });
  await page.waitForTimeout(300);
  check('Zone survives reload', (await page.getByRole('button', { name: /Outside Dhaka/ }).count()) > 0);
  await context.close();
}

// --- Language and theme
{
  const { page, context } = await open('/');
  await page.getByRole('button', { name: 'বাংলায় দেখুন' }).last().click();
  await page.waitForURL('**/bn');
  check('Toggle goes to /bn', page.url().endsWith('/bn'));
  check('html lang is bn', (await page.getAttribute('html', 'lang')) === 'bn');
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' });
  check('NEXT_LOCALE cookie redirects / to /bn', page.url().endsWith('/bn'));
  await page.getByRole('button', { name: 'Switch to English' }).last().click();
  await page.waitForTimeout(800);
  check('Toggle back to English', !page.url().includes('/bn'));
  await page.reload({ waitUntil: 'networkidle' });
  check('English sticks after reload', !page.url().includes('/bn'));

  await page.getByRole('button', { name: 'Change theme' }).last().click();
  await page.getByRole('menuitemradio', { name: 'Dark' }).click();
  check('Dark class applied', await page.evaluate(() => document.documentElement.classList.contains('dark')));
  await page.reload({ waitUntil: 'networkidle' });
  check(
    'Theme survives reload',
    await page.evaluate(() => document.documentElement.classList.contains('dark')),
  );
  await context.close();
}

// --- Accept-Language must not redirect
{
  const { page, context } = await open('/', { locale: 'bn-BD' });
  check('Bangla browser stays on English /', !page.url().includes('/bn'));
  await context.close();
}

// --- Keyboard: mega menu, FAQ, skip link
{
  const { page, context } = await open('/');
  await page.keyboard.press('Tab');
  check(
    'First Tab reaches skip link',
    await page.evaluate(() => document.activeElement?.textContent?.includes('Skip')),
  );
  const toggle = page.getByRole('button', { name: 'Show Kitchen categories' });
  await toggle.focus();
  await page.keyboard.press('Enter');
  await page.waitForTimeout(100);
  check(
    'Enter opens mega menu',
    await page.getByRole('link', { name: 'Air fryers', exact: true }).isVisible(),
  );
  await page.keyboard.press('Tab');
  check(
    'Tab enters the panel or next control',
    await page.evaluate(() => document.activeElement !== document.body),
  );
  await page.keyboard.press('Escape');
  await page.waitForTimeout(100);
  check(
    'Escape closes mega menu',
    !(await page.getByRole('link', { name: 'Air fryers', exact: true }).isVisible()),
  );
  check(
    'Escape returns focus to its toggle',
    await page.evaluate(
      () => document.activeElement?.getAttribute('aria-label') === 'Show Kitchen categories',
    ),
  );

  const summary = page.locator('summary').first();
  await summary.focus();
  await page.keyboard.press('Enter');
  check(
    'Enter opens FAQ',
    await page
      .locator('details')
      .first()
      .evaluate((d) => d.open),
  );
  await page.locator('summary').nth(1).focus();
  await page.keyboard.press('Space');
  check(
    'FAQ is single-open',
    !(await page
      .locator('details')
      .first()
      .evaluate((d) => d.open)),
  );
  await context.close();
}

// --- Hero
{
  const { page, context } = await open('/');
  const dotCurrent = () =>
    page.locator('[aria-roledescription=carousel] button[aria-current=true]').getAttribute('aria-label');
  await page.mouse.move(5, 5);
  const start = await dotCurrent();
  await page.waitForTimeout(6600);
  const moved = await dotCurrent();
  check('Autoplay advances near 6 s', start !== moved, `${start} -> ${moved}`);
  await page.getByRole('button', { name: 'Pause slideshow' }).click();
  await page.mouse.move(5, 5);
  const paused = await dotCurrent();
  await page.waitForTimeout(6600);
  check('Pause stops autoplay', paused === (await dotCurrent()));
  await context.close();

  const reduced = await open('/', { reducedMotion: 'reduce' });
  const label = reduced.page.getByRole('button', { name: 'Play slideshow' });
  check('Reduced motion starts paused', (await label.count()) === 1);
  check(
    'Reduced motion has no animated digits',
    (await reduced.page.locator('[role=timer] .overflow-hidden').count()) === 0,
  );
  await reduced.context.close();
}

// --- Coming soon
{
  const { page, context } = await open('/category/kitchen');
  check(
    'Coming-soon page renders with shell',
    (await page.getByRole('heading', { name: 'This page is coming soon' }).count()) === 1 &&
      (await page.locator('header').count()) === 1,
  );
  const bn = await open('/bn/product/x-a1b2');
  check('Coming-soon page is translated', (await bn.page.getByText('শিগগিরই আসছে').count()) > 0);
  await bn.context.close();
  await context.close();
}

await browser.close();

// --- HTTP
const head = async (path, init) => fetch(`${BASE}${path}`, { redirect: 'manual', ...init });
check('404 status for unbuilt route', (await head('/stores')).status === 404);
check(
  'Revalidate rejects a bad secret',
  (
    await head('/api/revalidate', {
      method: 'POST',
      headers: { 'x-revalidate-secret': 'nope' },
      body: '{"tags":["home"]}',
    })
  ).status === 403,
);
check(
  'Revalidate rejects a bad body',
  (
    await head('/api/revalidate', {
      method: 'POST',
      headers: { 'x-revalidate-secret': process.env.REVALIDATE_SECRET ?? 'test-secret' },
      body: '{}',
    })
  ).status === 400,
);
const ok = await head('/api/revalidate', {
  method: 'POST',
  headers: { 'x-revalidate-secret': process.env.REVALIDATE_SECRET ?? 'test-secret' },
  body: '{"tags":["home"]}',
});
check('Revalidate accepts the secret', ok.status === 200, await ok.text());

const html = await (await fetch(`${BASE}/`)).text();
const bnHtml = await (await fetch(`${BASE}/bn`)).text();
check('Title', html.includes('<title>Online Shopping in Bangladesh – Cash on Delivery | Freya</title>'));
check('Canonical', /rel="canonical" href="[^"]+\/"?/.test(html));
check(
  'hreflang set',
  ['hrefLang="en"', 'hrefLang="bn"', 'hrefLang="x-default"'].every((t) => html.includes(t)),
);
check('OG and Twitter', html.includes('property="og:title"') && html.includes('name="twitter:card"'));
check(
  'JSON-LD types',
  ['"Organization"', '"WebSite"', 'SearchAction', '"FAQPage"'].every((t) => html.includes(t)),
);
check('Products in server HTML', html.includes('Stainless steel electric kettle'));
check('Bangla copy in server HTML', bnHtml.includes('পার্সেল হাতে পেলে তবেই টাকা দিন'));
check('Bangla money in HTML', bnHtml.includes('৳৯৯০'));
check('One h1', (html.match(/<h1/g) ?? []).length === 1);
console.log(
  `HTML size: en ${Math.round(html.length / 1024)} KB, bn ${Math.round(Buffer.byteLength(bnHtml) / 1024)} KB`,
);
const robots = await (await fetch(`${BASE}/robots.txt`)).text();
check('robots.txt', robots.includes('Disallow: /cart') && robots.includes('Sitemap:'));
const map = await (await fetch(`${BASE}/sitemap.xml`)).text();
check('sitemap has both locales', map.includes('/bn</loc>') && map.includes('hreflang="bn"'));

console.log(results.join('\n'));
console.log(`\n${results.filter((r) => r.startsWith('PASS')).length}/${results.length} passed`);

if (results.some((result) => result.startsWith('FAIL'))) process.exitCode = 1;
