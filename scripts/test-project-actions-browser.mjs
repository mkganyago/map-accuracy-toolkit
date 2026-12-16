import {createRequire} from 'node:module';import assert from 'node:assert/strict';import {acceptDisclaimer} from './browser-disclaimer.mjs';
const require=createRequire(new URL('../frontend/package.json',import.meta.url)),{chromium}=require('playwright');const browser=await chromium.launch({headless:true,channel:'chromium'});
try{
 const context=await browser.newContext();await context.route('**/python.worker.js',r=>r.fulfill({contentType:'application/javascript',body:'self.onmessage=()=>{};'}));
 const page=await context.newPage({viewport:{width:1280,height:900}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(process.env.PROJECT_APP_URL||'http://127.0.0.1:4173/');await acceptDisclaimer(page);
 const sidebar=page.getByRole('complementary',{name:'Workspace navigation'}),nav=name=>sidebar.getByRole('button',{name,exact:true}).click();
 assert.deepEqual(await sidebar.locator('.navgroup-label').allTextContents(),['Start here','Prepare data','Assess accuracy','Present results','Help & information']);
 assert.deepEqual(await sidebar.locator('.nav').allTextContents(),['Tutorial','Assessment overview','Classification Raster Analysis','Sampling design','Confusion matrix','Accuracy metrics','TOC curves','Model comparison','Figures','Assessment report','References','Disclaimer']);
 assert.equal(await sidebar.getByRole('button',{name:'Projects',exact:true}).count(),0);
 await nav('Confusion matrix');await page.locator('.matrix tbody th input').first().fill('Draft forest');
 await page.getByRole('button',{name:'Save project',exact:true}).click();const save=page.getByRole('dialog',{name:'Save project',exact:true});await save.waitFor();
 assert(!(await save.getByLabel('Include the original local raster and vector files').isChecked()));
 const pending=page.waitForEvent('download');await save.getByRole('button',{name:'Save complete project',exact:true}).click();await(await pending).saveAs('/tmp/header-project-draft.zip');await page.getByText(/Project saved. Keep this ZIP/).waitFor();
 assert.equal(new URL(page.url()).hash,'#confusion-matrix');
 await page.locator('.matrix tbody th input').first().fill('Changed draft');
 const chooser=page.waitForEvent('filechooser');await page.getByRole('button',{name:'Open project',exact:true}).click();await(await chooser).setFiles('/tmp/header-project-draft.zip');await page.getByText(/Project restored. Completed matrix/).waitFor();
 assert.equal(await page.locator('.matrix tbody th input').first().inputValue(),'Draft forest');
 const invalid=page.waitForEvent('filechooser');await page.getByRole('button',{name:'Open project',exact:true}).click();await(await invalid).setFiles({name:'invalid.zip',mimeType:'application/zip',buffer:Buffer.from('invalid')});await page.getByText(/Could not restore the project/).waitFor();assert.equal(await page.locator('.matrix tbody th input').first().inputValue(),'Draft forest');
 await page.getByRole('button',{name:'New project',exact:true}).click();const fresh=page.getByRole('dialog',{name:'Start a new project?',exact:true});await fresh.getByRole('button',{name:'Keep current project',exact:true}).click();assert.equal(await page.locator('.matrix tbody th input').first().inputValue(),'Draft forest');
 await nav('Classification Raster Analysis');await page.getByLabel('Raster sampling purpose',{exact:true}).selectOption('scores');
 await page.getByRole('button',{name:'New project',exact:true}).click();await fresh.getByRole('button',{name:'Start new project',exact:true}).click();await page.getByRole('heading',{name:'Confusion matrix',exact:true,level:1}).waitFor();
 assert.equal(await page.locator('.matrix tbody th input').first().inputValue(),'Class 1');assert.deepEqual(await page.locator('.matrix tbody td input[type=number]').evaluateAll(els=>els.map(el=>el.value)),['0','0','0','0','0','0']);
 assert.equal(await page.getByLabel('Reference sampling method',{exact:true}).inputValue(),'unknown');assert.equal(await page.locator('.legal-dialog').count(),0);
 assert(!(await page.getByRole('button',{name:'Run analysis',exact:true}).isDisabled()));
 await nav('Classification Raster Analysis');assert.equal(await page.getByLabel('Raster sampling purpose',{exact:true}).inputValue(),'classes');
 for(const width of [320,390,640,768,1280]){
  await page.setViewportSize({width,height:800});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
  await page.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight));
  for(const name of ['New project','Open project','Save project']){const rect=await page.getByRole('button',{name,exact:true}).boundingBox();assert(rect.x>=0&&rect.x+rect.width<=width+.5);assert(rect.y>=0&&rect.y+rect.height<=800)}
  await page.getByRole('button',{name:'Save project',exact:true}).click();await save.waitFor();assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);await save.getByRole('button',{name:'Close save project',exact:true}).click();
 }
 for(const [hash,title] of [['overview','Assessment overview'],['data-matrix','Confusion matrix'],['metrics','Accuracy metrics'],['reports','Assessment report'],['projects','Assessment overview']]){await page.goto((process.env.PROJECT_APP_URL||'http://127.0.0.1:4173/').replace(/#.*$/,'')+'#'+hash);await page.getByRole('heading',{name:title,exact:true}).first().waitFor()}
 assert.deepEqual(errors,[]);console.log('Workflow groups, header project actions, real draft ZIP save/restore, invalid-file preservation, confirmed blank reset, sticky mobile header and legacy routes passed.');
}finally{await browser.close()}
