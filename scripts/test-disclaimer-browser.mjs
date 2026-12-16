import {createRequire} from 'node:module';import assert from 'node:assert/strict';import fs from 'node:fs';
const require=createRequire(new URL('../frontend/package.json',import.meta.url)),{chromium}=require('playwright');
const browser=await chromium.launch({headless:true,channel:'chromium'}),base=process.env.DISCLAIMER_APP_URL||'http://127.0.0.1:4173/';
const title='Disclaimer and limitation of liability',key='map-accuracy-toolkit.disclaimer-acceptance';
const notice=JSON.parse(fs.readFileSync(new URL('../frontend/src/disclaimer.json',import.meta.url)));
async function context(options={}){
 const ctx=await browser.newContext(options);
 // This UI test isolates acceptance from large scientific-library downloads.
 await ctx.route('**/python.worker.js',r=>r.fulfill({contentType:'application/javascript',body:'self.onmessage=()=>{};'}));
 return ctx;
}
try{
 const ctx=await context(),page=await ctx.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(base);const modal=page.getByRole('dialog',{name:title,exact:true});await modal.waitFor();
 assert.equal(await modal.locator('section').count(),notice.sections.length);
 assert.equal(await page.evaluate(()=>localStorage.getItem('map-accuracy-toolkit.disclaimer-acceptance')),null);
 assert.equal(await modal.locator('.legal-dialog-body').evaluate(el=>el.scrollTop),0);await page.keyboard.press('Escape');assert(await modal.isVisible());
 assert(await page.evaluate(()=>document.activeElement?.id==='disclaimer-dialog-title'));
 await page.keyboard.press('Tab');assert(await page.evaluate(()=>!!document.activeElement?.closest('.legal-dialog')));
 const nav=page.locator('aside .nav');const labels=await nav.allTextContents();assert(labels.at(-2).includes('References'));assert(labels.at(-1).includes('Disclaimer'));
 for(const width of [320,390,768,1280]){await page.setViewportSize({width,height:800});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);assert(await modal.getByRole('button',{name:'I have read and accept'}).isVisible());const bounds=await modal.boundingBox();assert(bounds.x>=0&&bounds.x+bounds.width<=width+.5);assert(bounds.y>=0&&bounds.y+bounds.height<=800+.5)}
 if(process.env.DISCLAIMER_CAPTURE){await page.setViewportSize({width:1280,height:900});await modal.locator('.legal-dialog-body').evaluate(el=>el.scrollTop=0);await modal.screenshot({path:'/tmp/toolkit-disclaimer-popup.png'})}
 await modal.getByRole('button',{name:'I have read and accept',exact:true}).click();assert.equal(await modal.count(),0);
 const accepted=await page.evaluate(k=>JSON.parse(localStorage.getItem(k)),key);assert.equal(accepted.version,JSON.stringify(notice));assert(Number.isFinite(Date.parse(accepted.acceptedAt)));
 assert.equal(await page.locator('#platform-disclaimer').count(),0);
 await page.locator('aside').getByRole('button',{name:'Disclaimer',exact:true}).click();assert.equal(new URL(page.url()).hash,'#disclaimer');await page.getByRole('heading',{name:title,exact:true}).waitFor();
 assert.equal(await page.locator('#platform-disclaimer section').count(),notice.sections.length);assert.equal(await page.getByLabel('Analysis mode').count(),0);assert.equal(await page.getByRole('button',{name:'Run analysis',exact:true}).count(),0);
 assert.equal(await page.locator('#platform-disclaimer details').count(),0);
 const download=page.waitForEvent('download');await page.getByRole('link',{name:'Download the disclaimer',exact:true}).click();const file=await download;assert.equal(file.suggestedFilename(),'disclaimer.txt');
 if(process.env.DISCLAIMER_CAPTURE)await page.screenshot({path:'/tmp/toolkit-disclaimer-page.png',fullPage:true});
 await page.reload();await page.locator('#platform-disclaimer').waitFor();assert.equal(await modal.count(),0);
 for(const tab of ['Assessment overview','References','Confusion matrix']){await page.locator('aside').getByRole('button',{name:tab,exact:true}).click();assert.equal(await page.locator('#platform-disclaimer').count(),0)}
 await page.locator('.footer-legal').click();await page.locator('#platform-disclaimer').waitFor();
 // A changed notice version must not inherit an earlier acceptance.
 await page.evaluate(k=>localStorage.setItem(k,JSON.stringify({version:'older wording'})),key);await page.reload();await modal.waitFor();
 await modal.getByRole('button',{name:'I have read and accept',exact:true}).click();assert.deepEqual(errors,[]);await ctx.close();
 // Storage restrictions must not prevent acceptance during the current visit.
 const restricted=await context();await restricted.addInitScript(()=>{Storage.prototype.getItem=()=>{throw Error('Blocked')};Storage.prototype.setItem=()=>{throw Error('Blocked')}});
 const p=await restricted.newPage();await p.goto(base+'#disclaimer');await p.getByRole('dialog',{name:title,exact:true}).getByRole('button',{name:'I have read and accept',exact:true}).click();await p.getByRole('heading',{name:title,exact:true}).waitFor();assert.equal(await p.locator('dialog.legal-dialog').count(),0);await restricted.close();
 console.log('Disclaimer popup, keyboard/modal behaviour, mobile layout, explicit/persisted/versioned acceptance, blocked storage, dedicated navigation, download and removal from main pages passed.');
}finally{await browser.close()}
