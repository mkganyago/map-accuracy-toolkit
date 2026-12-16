import {navigateWorkspace} from './browser-navigation.mjs';
import {acceptDisclaimer} from './browser-disclaimer.mjs';
/** Exercise actual browser Python, threshold inspection, imports, multi-curve ranking,
 * exports, and responsive layout. Start a Pages preview on 4173 first. */
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const {chromium}=require('playwright');
const browser=await chromium.launch({headless:true,channel:'chromium'});
try {
 const page=await browser.newPage({viewport:{width:1280,height:960}});const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(process.env.TOC_APP_URL||'http://127.0.0.1:4173/');await acceptDisclaimer(page);
 await page.getByText('Analysis ready',{exact:true}).waitFor({timeout:180000});
 const nav=name=>navigateWorkspace(page,name);
 await nav('TOC curves');
 await page.getByRole('button',{name:'Load Liu & Pontius example',exact:true}).click();
 await page.getByLabel('Population size for stratum 1',{exact:true}).waitFor({timeout:90000});
 assert.equal(await page.getByLabel('Population size for stratum 2',{exact:true}).inputValue(),'40');
 await page.getByRole('button',{name:'Calculate TOC curves',exact:true}).click();
 await page.locator('.toc-chart').waitFor({timeout:90000});
 assert.match(await page.locator('.toc-legend').innerText(),/0\.8646/);
 assert.match(await page.locator('.toc-legend').innerText(),/0\.6250/);
 await page.getByLabel('TOC threshold rank',{exact:true}).fill('4');
 assert.equal(await page.getByTestId('toc-hits').innerText(),'20');
 assert.equal(await page.getByTestId('toc-false').innerText(),'10');
 assert.equal(await page.getByTestId('toc-misses').innerText(),'20');
 assert.equal(await page.getByTestId('toc-correct').innerText(),'50');
 await page.getByLabel('How TOC AUC is calculated',{exact:true}).click();
 assert.match(await page.locator('.toc-info-dialog[open]').innerText(),/parallelogram/);
 await page.keyboard.press('Escape');
 await page.getByLabel('How TOC Hits is calculated',{exact:true}).click();await page.getByRole('dialog',{name:'TOC Hits: formula and reference',exact:true}).waitFor();await page.keyboard.press('Escape');
 await nav('Assessment overview');await nav('TOC curves');assert.equal(await page.getByLabel('TOC threshold rank',{exact:true}).inputValue(),'4');
 for (const [label,path] of [['Export TOC PNG · 300 dpi','/tmp/toc-browser-export.png'],['Export TOC JPEG · 300 dpi','/tmp/toc-browser-export.jpg'],['Export all TOC thresholds CSV','/tmp/toc-browser-thresholds.csv'],['Export TOC analysis JSON','/tmp/toc-browser-analysis.json']]) {
  const promise=page.waitForEvent('download');await page.getByRole('button',{name:label,exact:true}).click();const download=await promise;await download.saveAs(path);
 }
 const exported=JSON.parse(readFileSync('/tmp/toc-browser-analysis.json','utf8'));assert.equal(exported.results.extent,100);assert.equal(exported.results.curves[0].points[4].threshold,42);
 assert.equal(readFileSync('/tmp/toc-browser-thresholds.csv','utf8').split('\n').length,15);
 if(process.env.TOC_CAPTURE){await page.getByLabel('Threshold labels',{exact:true}).check();await page.locator('section.panel').filter({has:page.getByRole('heading',{name:'2. Explore the TOC space',exact:true})}).screenshot({path:new URL('../frontend/public/tutorial/10-toc.png',import.meta.url).pathname,animations:'disabled'});}
 for(const width of [320,390,768,1280]){await page.setViewportSize({width,height:960});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,'Overflow at '+width);}
 await page.setViewportSize({width:1280,height:960});
 // A separate uploaded dataset with two scores: perfect and reversed ranking.
 await page.getByLabel('Import TOC observations',{exact:true}).setInputFiles({name:'two-indices.csv',mimeType:'text/csv',buffer:Buffer.from('reference,score_a,score_b\n1,0.9,0.1\n1,0.8,0.2\n0,0.2,0.8\n0,0.1,0.9\n')});
 await page.getByRole('button',{name:'Add index curve',exact:true}).click();
 await page.getByRole('button',{name:'Calculate TOC curves',exact:true}).click();await page.locator('.toc-chart').waitFor({timeout:90000});
 assert.match(await page.locator('.toc-legend').innerText(),/score_a · AUC 1\.0000/);assert.match(await page.locator('.toc-legend').innerText(),/score_b · AUC 0\.0000/);
 await page.getByLabel('Score direction 2',{exact:true}).selectOption('lower');assert.equal(await page.locator('.toc-chart').count(),0);
 await page.getByRole('button',{name:'Calculate TOC curves',exact:true}).click();await page.locator('.toc-chart').waitFor({timeout:90000});assert.match(await page.locator('.toc-legend').innerText(),/score_b · AUC 1\.0000/);
 // Invalid records are surfaced without retaining a stale result.
 await page.getByLabel('TOC CSV data',{exact:true}).fill('reference,score\n1,nan\n0,0.2');assert.equal(await page.locator('.toc-chart').count(),0);
 await page.getByRole('button',{name:'Read CSV columns',exact:true}).click();await page.getByRole('button',{name:'Calculate TOC curves',exact:true}).click();await page.locator('.toc-page [role="alert"]').waitFor();assert.match(await page.locator('.toc-page [role="alert"]').innerText(),/finite/);
 assert.deepEqual(errors,[]);console.log('TOC example, threshold counts, multi-index directions, stale-result clearing, four exports, invalid-data reporting and responsive layouts passed.');
} finally {await browser.close();}
