import {navigateWorkspace} from './browser-navigation.mjs';
import {acceptDisclaimer} from './browser-disclaimer.mjs';
/** Run against a local Pages build: npm run tutorial:screenshots --prefix frontend.
 * Install Chromium once with: cd frontend && npx playwright install chromium
 * The script replaces only the documented teaching screenshots and uses no private data.
 */
import { createRequire } from 'node:module';
import { mkdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium } = require('playwright');
const output = new URL('../frontend/public/tutorial/', import.meta.url);
mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ headless: true, channel: 'chromium' });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 960 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.TUTORIAL_APP_URL || 'http://127.0.0.1:4173');await acceptDisclaimer(page);
  await page.getByText('Analysis ready', { exact: true }).waitFor({ timeout: 180000 });
  const navigate=name=>navigateWorkspace(page,name);
  const ready = async () => page.getByText('Analysis ready', { exact: true }).waitFor();
  const shot = async name => { await page.screenshot({ path: fileURLToPath(new URL(name, output)), animations: 'disabled' }); console.log(name); };
  const loadPractice = async () => {
    await navigate('Confusion matrix');
    await page.getByRole('combobox', { name: 'Analysis mode' }).selectOption('accuracy');
    await page.locator('select').filter({ has: page.locator('option[value="tutorial"]') }).selectOption('tutorial');
    await ready();
  };
  await loadPractice();
  await navigate('Assessment overview');
  assert.match(await page.locator('.stat').nth(1).innerText(), /92.50%/);
  await shot('01-overview.png');
  await navigate('Confusion matrix');
  await shot('02-matrix.png');
  await navigate('Accuracy metrics');
  await shot('03-metrics.png');
  await page.getByRole('button', { name: 'How Producer accuracy is calculated', exact: true }).first().click();
  await page.getByRole('dialog').waitFor();
  await shot('04-metric-info.png');
  await page.keyboard.press('Escape');
  await navigate('Confusion matrix');
  await page.getByRole('combobox', { name: 'Sampling design', exact: true }).selectOption('strat');
  await page.getByLabel('Total map area (optional, e.g. ha)').fill('10000');
  const rows = page.locator('.matrix tbody tr');
  await rows.nth(0).locator('td').last().locator('input').fill('8000');
  await rows.nth(1).locator('td').last().locator('input').fill('2000');
  await page.getByRole('button', { name: 'Run analysis', exact: true }).click();
  await ready();
  await shot('05-stratified.png');
  await navigate('Assessment overview');
  assert.match(await page.locator('.stat').nth(1).innerText(), /91.00%/);
  await navigate('Sampling design');
  await page.getByRole('button', { name: 'Calculate sample size', exact: true }).click();
  await page.getByRole('button', { name: 'How Anticipated SE is calculated', exact: true }).waitFor();
  await shot('07-sampling.png');
  await loadPractice();
  await navigate('Figures');
  // Capture two readable, complete plots rather than many small thumbnails.
  for (const label of ['Mapped vs adjusted area','Overall disagreement sources','Category disagreement sources','Overall disagreement components','Category disagreement components','Category intensity','Component intensity']) {
    await page.getByLabel(label, { exact: true }).uncheck();
  }
  await page.getByRole('button', { name: 'Render selected figures', exact: true }).click();
  await page.getByRole('img', { name: 'Accuracy profile', exact: true }).waitFor({ timeout: 90000 });
  await page.getByRole('img', { name: 'Confusion matrix', exact: true }).waitFor();
  await page.locator('.figuregrid').scrollIntoViewIfNeeded();
  await shot('06-figures.png');
  await navigate('Confusion matrix');
  await page.getByRole('button', { name: 'Paired samples CSV', exact: true }).click();
  await page.locator('input[type="file"]').setInputFiles(fileURLToPath(new URL('../frontend/public/tutorial/paired_samples.csv', import.meta.url)));
  await ready();
  await navigate('Model comparison');
  await page.getByRole('button', { name: 'Run paired / block analysis', exact: true }).click();
  await page.getByRole('button', { name: 'How Exact McNemar p-value is calculated', exact: true }).waitFor();
  assert.match(await page.locator('.panel table').innerText(), /Spatial block bootstrap/);
  await shot('08-comparison.png');
  await page.getByRole('button', { name: 'How Bootstrap method is calculated', exact: true }).evaluate(node=>node.scrollIntoView({block:'center'}));
  await shot('08b-comparison-intervals.png');
  await loadPractice();
  await page.getByRole('combobox', { name: 'Analysis mode' }).selectOption('change');
  await page.getByRole('button', { name: 'Run analysis', exact: true }).click();
  await ready();
  await navigate('Accuracy metrics');
  await page.getByRole('heading', { name: 'Overall statistics', exact: true }).evaluate(node=>node.scrollIntoView({block:'start'}));
  await shot('09-temporal.png');
  assert.deepEqual(errors, []);
  for (const name of ['01-overview.png','02-matrix.png','03-metrics.png','04-metric-info.png','05-stratified.png','06-figures.png','07-sampling.png','08-comparison.png','08b-comparison-intervals.png','09-temporal.png']) {
    assert(statSync(new URL(name, output)).size > 10000, `Empty screenshot: ${name}`);
  }
  console.log('Ten teaching screenshots captured; practice and weighted benchmark values verified.');
} finally { await browser.close(); }
