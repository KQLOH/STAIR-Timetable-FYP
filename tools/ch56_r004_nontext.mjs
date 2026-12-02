import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';

const require = createRequire(path.join(process.env.STAIR_ARTIFACT_MODULES, '../package.json'));
const { chromium } = require('playwright');
const [origin, output] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.STAIR_CHROME });
const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1 });
const result = { browser: browser.version(), viewport: [1280, 900], scope: 'Local synthetic fixture',
  successCriterion: 'WCAG 2.2 1.4.11', checks: [], offOriginRequests: 0, pageErrors: [] };
await context.route('**/*', route => {
  const url = new URL(route.request().url());
  if (url.origin === origin && !/^\/api\/(intranet|student\/google)\//.test(url.pathname)) return route.continue();
  result.offOriginRequests++;
  return route.abort();
});
const page = await context.newPage();
page.setDefaultTimeout(5000);
page.on('pageerror', error => result.pageErrors.push(error.message));

async function keyboardTo(locator) {
  await locator.waitFor({ state: 'visible' });
  for (let i = 0; i < 120; i++) {
    if (await locator.evaluate(element => element.matches(':focus-visible'))) return;
    await page.keyboard.press('Tab');
  }
  throw new Error('Keyboard focus could not reach a sampled control');
}

async function measure(id, selector, state) {
  const element = page.locator(selector);
  if (state === 'focus') await keyboardTo(element);
  const before = state === 'focus' ? result.checks.find(row => row.id === id && row.state === 'default') : null;
  const values = await element.evaluate((target, [state, before]) => {
    const css = getComputedStyle(target);
    if (target.disabled) throw new Error('Inactive controls are outside this sample');
    const rgba = value => {
      if (!/^rgba?\(/.test(value)) throw new Error('Unsupported browser color');
      const parts = value.match(/[\d.]+/g).map(Number);
      return [...parts.slice(0, 3), parts[3] ?? 1];
    };
    const over = (fg, bg) => fg.slice(0, 3).map((value, i) => value * fg[3] + bg[i] * (1 - fg[3]));
    const ancestors = [];
    for (let node = target.parentElement; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.backgroundImage !== 'none' || style.opacity !== '1') throw new Error('Non-flat background');
      ancestors.push(rgba(style.backgroundColor));
      if (ancestors.at(-1)[3] === 1) break;
    }
    const surrounding = ancestors.reverse().reduce((bottom, layer) => over(layer, bottom), [255, 255, 255]);
    const fill = over(rgba(css.backgroundColor), surrounding);
    const border = over(rgba(css.borderTopColor), css.backgroundClip === 'padding-box' ? surrounding : fill);
    const luminance = color => color.map(v => v / 255).map(v => v <= .04045 ? v / 12.92 :
      ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
    const ratio = (a, b) => (Math.max(luminance(a), luminance(b)) + .05) /
      (Math.min(luminance(a), luminance(b)) + .05);
    if (state === 'focus') {
      const keyboardFocus = target.matches(':focus-visible');
      const outline = keyboardFocus && css.outlineStyle !== 'none' &&
          parseFloat(css.outlineWidth) > 0 && parseFloat(css.outlineOffset) > 0;
      if (outline) {
        const marker = over(rgba(css.outlineColor), surrounding);
        return { cue: 'offset outline', visible: true, surrounding, indicator: marker, ratio: ratio(marker, surrounding) };
      }
      const borderIndicator = keyboardFocus && before && css.borderTopStyle !== 'none' &&
          parseFloat(css.borderTopWidth) > 0 && border.some((v, i) => v !== before.border[i]);
      return { cue: borderIndicator ? 'changed border' : 'no sampled indicator', visible: Boolean(borderIndicator),
        surrounding, indicator: borderIndicator ? border : null, ratio: borderIndicator ? ratio(border, surrounding) : null };
    }
    const borderRatio = ratio(border, surrounding);
    const fillRatio = ratio(fill, surrounding);
    return { cue: 'field boundary', surrounding, border, fill, borderRatio, fillRatio,
      ratio: Math.max(borderRatio, fillRatio), visible: true };
  }, [state, before]);
  result.checks.push({ id, state, ...values, minimum: 3, outcome: values.visible && values.ratio >= 3 ? 'PASS' : 'FAIL' });
}

async function both(id, selector) {
  await page.locator(selector).evaluate(element => element.blur());
  await measure(id, selector, 'default');
  await measure(id, selector, 'focus');
}

try {
  await page.goto(origin);
  await both('Sign-in username', '#studentUsername');
  await both('Sign-in password', '#studentPassword');
  await page.locator('#studentUsername').fill('synthetic_qa');
  await page.locator('#studentPassword').fill('invented-accessibility-only');
  await page.locator('#studentSignIn').click();
  await page.locator('#studentAccountName').waitFor();
  await page.locator('button[data-view="review"]').click();
  await page.getByRole('button', { name: 'Reconnect editing', exact: true }).click();
  await page.waitForFunction(() => /Editing reconnected/.test(document.querySelector('#accountEditingStatus')?.textContent ?? ''));
  await page.getByRole('button', { name: /^Open saved version/ }).first().click();
  await page.getByRole('button', { name: 'Edit class', exact: true }).first().click();
  await page.waitForFunction(() => document.querySelector('#studentEvidence')?.options.length > 1);
  await both('Correction value', '#studentValue');
  await both('Correction source selection', '#studentEvidence');
  await both('Correction reason', '#studentReason');
  await page.keyboard.press('Escape');
  await page.locator('button[data-view="calendar"]').click();
  await page.locator('#studentSelectAll').click();
  await both('Calendar start date', '#studentScheduleClasses input[type=date]');
  await both('Calendar timezone', '#studentBatchTimezone');
  await page.locator('#studentScheduleClasses input[type=date]').fill('2026-11-23');
  await page.locator('#studentBatchTimezone').selectOption('Asia/Kuala_Lumpur');
  await page.locator('#studentBatchConfirmed').check();
  await page.getByRole('button', { name: 'Preview selected classes' }).click();
  await page.locator('#studentPlan input[type=checkbox]').waitFor();
  await measure('Preview confirmation checkbox', '#studentPlan input[type=checkbox]', 'focus');
} catch (error) {
  result.executionError = String(error.message).split('\n')[0];
  process.exitCode = 1;
} finally {
  await writeFile(output, JSON.stringify(result, null, 2) + '\n', { flag: 'wx' });
  await browser.close();
}
console.log(JSON.stringify({ measurements: result.checks.length,
  passes: result.checks.filter(row => row.outcome === 'PASS').length,
  failures: result.checks.filter(row => row.outcome === 'FAIL').length, executionError: result.executionError }));
