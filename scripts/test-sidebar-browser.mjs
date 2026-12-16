import {createRequire} from 'node:module';import assert from 'node:assert/strict';import {acceptDisclaimer} from './browser-disclaimer.mjs';
const require=createRequire(new URL('../frontend/package.json',import.meta.url)),{chromium}=require('playwright'),browser=await chromium.launch({headless:true,channel:'chromium'});
try{
 const context=await browser.newContext();await context.route('**/python.worker.js',r=>r.fulfill({contentType:'application/javascript',body:'self.onmessage=()=>{};'}));
 const page=await context.newPage();await page.goto(process.env.SIDEBAR_APP_URL||'http://127.0.0.1:4173/');await acceptDisclaimer(page);
 const sidebar=page.getByRole('complementary',{name:'Workspace navigation'}),last=sidebar.getByRole('button',{name:'Disclaimer',exact:true});
 assert.equal((await sidebar.locator('.nav').allTextContents())[0],'Tutorial');
 assert.equal(await sidebar.getByRole('button',{name:'Raster & points',exact:true}).count(),0);
 await sidebar.getByRole('button',{name:'Classification Raster Analysis',exact:true}).click();
 await page.getByRole('heading',{name:'Classification Raster Analysis',exact:true}).waitFor();
 assert.equal(new URL(page.url()).hash,'#classification-raster-analysis');
 const intro=page.locator('.spatial-intro'),help=page.getByRole('button',{name:'About Classification Raster Analysis',exact:true});
 assert.equal(await intro.locator(':scope > p').count(),1);
 assert.equal(await intro.getByRole('button',{name:'Load Katanino 2020 demo',exact:true}).count(),1);
 await page.getByLabel('Raster sampling purpose',{exact:true}).selectOption('scores');
 for(const width of [320,390,768,1280]){
  await page.setViewportSize({width,height:800});await help.click();
  const modal=page.getByRole('dialog',{name:'Classification Raster Analysis',exact:true});await modal.waitFor();
  for(const name of ['Workflow','Supported formats','Tinigua teaching data'])assert(await modal.getByRole('heading',{name,exact:true}).isVisible());
  assert.match(await modal.innerText(),/full-resolution containing pixel/);assert.match(await modal.innerText(),/GPL-3.0/);
  const box=await modal.boundingBox();assert(box.x>=0&&box.x+box.width<=width+.5);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
  await page.keyboard.press('Escape');assert(!(await modal.isVisible()));assert(await help.evaluate(el=>document.activeElement===el));
  assert.equal(await page.getByLabel('Raster sampling purpose',{exact:true}).inputValue(),'scores');
 }
 await help.click();await page.getByRole('button',{name:'Close classification raster information',exact:true}).click();
 await page.goto((process.env.SIDEBAR_APP_URL||'http://127.0.0.1:4173/').replace(/#.*$/,'')+'#raster-points');
 await page.getByRole('heading',{name:'Classification Raster Analysis',exact:true}).waitFor();

 for(const [width,height] of [[1280,720],[1024,600],[768,480],[640,400]]){
  await page.setViewportSize({width,height});await sidebar.evaluate(el=>el.scrollTop=0);const before=await page.evaluate(()=>window.scrollY);
  assert(await sidebar.evaluate(el=>el.scrollHeight>el.clientHeight),'Expected scrollable sidebar');
  const first=await sidebar.getByRole('button',{name:'Assessment overview',exact:true}).boundingBox();assert(first.height>=36,'Menu rows must not shrink to fit');
  await sidebar.hover();await page.mouse.wheel(0,1500);await page.waitForTimeout(150);assert(await sidebar.evaluate(el=>el.scrollTop>0));assert.equal(await page.evaluate(()=>window.scrollY),before,'Menu scrolling moved the page');
  await last.click();assert.equal(new URL(page.url()).hash,'#disclaimer');const panel=await sidebar.boundingBox(),button=await last.boundingBox();assert(button.y>=panel.y&&button.y+button.height<=panel.y+panel.height+1);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
 }
 // Enlarged type exercises the same overflow pressure as desktop browser zoom.
 await page.setViewportSize({width:900,height:500});await page.addStyleTag({content:'aside button{font-size:24px!important}'});await last.click();assert(await sidebar.evaluate(el=>el.scrollTop>0));
 await sidebar.focus();const start=await sidebar.evaluate(el=>el.scrollTop);await page.keyboard.press('Home');await page.waitForTimeout(150);assert((await sidebar.evaluate(el=>el.scrollTop))<=start);
 for(const width of [320,390,600]){await page.setViewportSize({width,height:600});await sidebar.evaluate(el=>el.scrollLeft=0);assert(await sidebar.evaluate(el=>el.scrollWidth>el.clientWidth));await last.click();assert(await sidebar.evaluate(el=>el.scrollLeft>0));assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)}
 console.log('Tutorial-first menu, classification page rename and legacy link, accessible information modal, preserved form state, desktop/mobile layout and independent sidebar scrolling passed.');
}finally{await browser.close()}
