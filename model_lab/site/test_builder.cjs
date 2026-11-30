'use strict';

const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {execFile}=require('node:child_process');
const {sign}=require('node:crypto');
const {promisify}=require('node:util');
const {chromium}=require('playwright');
const {address,executable,routeNetwork,jsonResource,checkText}=require('./test.cjs');
const math=require('./builder_math.js');

const exec=promisify(execFile);
const folder=process.env.LAB_BUILDER_FILES;
const formula='a * exp(-k / tau1) + (1 - a) * exp(-k / tau2)';
const avg=values=>values.reduce((sum,value)=>sum+value,0)/values.length;
const close=(a,b)=>assert(Math.abs(a-b)<1e-10,`${a} does not match ${b}`);
const href=relative=>new URL(relative,address).href;

function checkMath() {
  const compile=(source,parameters={},units={})=>math.compile(math.parse(source),parameters,units);
  close(compile('exp(log(rho)*k)',{rho:.9},{rho:{}}).weights[3],.729);
  assert.deepEqual(compile('rho^k',{rho:.6},{rho:{}}).weights,[1,.6,.36,.216,.1296,.07776]);
  const combined=compile(formula,{a:.4,tau1:2,tau2:12},{a:{},tau1:{},tau2:{}});
  close(combined.weights[5],.4283783775698258);
  assert.match(math.mathLabel(combined.function.expression),/\\exp\\left/);
  assert.match(math.mathLabel(math.parse('log(1)')),/\\ln/);
  for(const s of ['1/0','log(k)','2^k','1+foo','window.alert(1)','exp.call(0)','constructor(0)','1e999',
    '2^(.5*k)','0.95^k+0.001','1;1','['.repeat(200),'-'.repeat(65)+'1']) assert.throws(()=>compile(s));
  assert.throws(()=>compile('exp(-k*tau)',{tau:2},{tau:{gw:1}}),/dimensionsløs/);
  assert.throws(()=>compile('a+b',{a:2,b:2},{a:{physical_minute:1},b:{official_minute:1}}),/samme enhed/);
  assert.throws(()=>compile('1',{unused:1},{unused:{}}),/ubrugte/);
  assert.deepEqual(compile('exp(-k * a / b)',{a:1,b:2},{a:{gw:1},b:{gw:1}}).weights,
    Array.from({length:6},(_,k)=>Math.exp(-k/2)));
}

async function download(page,label,destination) {
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name:label,exact:true}).click();
  await (await pending).saveAs(destination);
  return JSON.parse(await fs.readFile(destination));
}

async function trust(page,box) {
  await page.getByLabel('Offentlig Ed25519-nøgle').setInputFiles(path.join(folder,'public.pem'));
  await checkText(box.locator('.workbench-status'),/Betroet nøgle: [a-f0-9]{64}/);
}

async function tsFlow(context,page,width) {
  const reference=await jsonResource(context,'archive/builder/reference.json');
  const v41=await jsonResource(context,'archive/builder/v41.json');
  const status=page.locator('#builder-run-status');
  const expression=page.getByLabel('Funktion w(k)',{exact:true});
  const presets=page.getByLabel('Godkendt funktion eller egen kombination');
  const plan=page.getByRole('region',{name:'Seks-GW-plan',exact:true});
  const apply=page.getByRole('button',{name:'Anvend funktionen på TS',exact:true});
  await page.goto(href('library/?var=ts.weights'));
  await page.getByRole('link',{name:'Åbn funktionen i Mathematical Builder',exact:true}).click();
  await checkText(status,/Faktisk TS-kørsel/);
  assert.equal(await plan.locator('tbody tr').count(),12);
  await presets.selectOption('v41');
  await checkText(status,/Kun matematisk/);
  await apply.focus();
  await page.keyboard.press('Enter');
  await checkText(status,/publiceret replaykvittering/);
  assert(await page.locator('[data-series=working]:visible').count()>=2);
  assert(await page.locator('[data-series=reference]:visible').count()>=2);
  assert.notDeepEqual(v41.plan.path,reference.plan.path);
  const hits=plan.locator('tbody tr').nth(5).locator('td').nth(5);
  assert.equal(await hits.innerText(),String(v41.plan.path[2].official_hit_points));

  await expression.fill('window.alert(1)');
  await checkText(page.locator('#builder-validation'),/Uventet symbol/);
  assert.equal(await apply.isDisabled(),true);
  assert.equal(await plan.locator('tbody tr').count(),6);
  await presets.selectOption('blend');
  assert.equal(await expression.inputValue(),formula);
  await page.getByLabel('Parameterenhed').nth(1).selectOption('gw');
  await checkText(page.locator('#builder-validation'),/dimensionsløs/);
  await page.getByLabel('Parameterenhed').nth(1).selectOption('');
  await page.getByLabel('Parameterværdi').nth(0).fill('.1');
  await page.getByLabel('Parameterværdi').nth(2).fill('40');
  await apply.click();
  await checkText(status,/Afventer faktisk genberegning/);
  const versions=page.locator('details').filter({has:page.getByText('Versioner og reference',{exact:true})});
  await versions.locator('summary').click();
  await page.getByRole('button',{name:'Gem ny version',exact:true}).click();
  await checkText(versions.locator('.workbench-status'),/Version 1 er gemt/);
  let customId=null;
  if(folder) {
    const downloaded=path.join(folder,'ts-request-'+width+'.json');
    const req=await download(page,'Hent TS-anmodning',downloaded);
    assert.deepEqual(req.function.parameters,{a:.1,tau1:2,tau2:40});
    assert.equal(req.reference,reference.request.reference);
    const signed=path.join(folder,'ts-signed.json');
    if(width===1440&&process.env.LAB_BUILDER_EXECUTE==='1') {
      const start=Date.now();
      const worker=await exec(process.env.LAB_PYTHON||'python',['-m','model_lab.engine.builder','--paths',process.env.LAB_RUNTIME,
        'run','--request',downloaded,'--signing-key',path.join(folder,'private.pem'),'--out',signed],{timeout:360000});
      console.log(JSON.stringify({customRuntimeSeconds:(Date.now()-start)/1000,id:worker.stdout.trim()}));
    }
    const envelope=JSON.parse(await fs.readFile(signed));
    const actual=JSON.parse(Buffer.from(envelope.payload,'base64'));
    assert.deepEqual(actual.request,req);
    assert.notDeepEqual(actual.plan.path,reference.plan.path);
    assert.deepEqual(actual.shortlist,reference.shortlist);
    assert.equal(actual.plan.forecast,reference.plan.forecast);
    assert.equal(actual.plan.manager,reference.plan.manager);
    const box=page.locator('details').filter({has:page.getByText('Lokal TS-beregning og signeret import',{exact:true})});
    await trust(page,box);
    const broken=Buffer.from(envelope.signature,'base64');
    broken[0]^=1;
    const upload=page.getByLabel('Signeret beregningsresultat');
    await upload.setInputFiles({name:'invalid.json',mimeType:'application/json',
      buffer:Buffer.from(JSON.stringify({...envelope,signature:broken.toString('base64')}))});
    await checkText(box.locator('.workbench-status'),/Signaturen kunne ikke verificeres/);
    await upload.setInputFiles(signed);
    await checkText(status,/lokal signatur verificeret/);
    assert.equal(await plan.locator('tbody tr').count(),12);
    customId=actual.id;
    await apply.click();
    await checkText(status,/lokal signatur verificeret/);
  }
  await page.reload();
  await checkText(status,/publiceret replaykvittering/);
  await versions.locator('summary').click();
  await page.getByLabel('Gemt modelversion').selectOption('1');
  assert.equal(await page.getByLabel('Parameterværdi').nth(0).inputValue(),'0.1');
  await checkText(status,/Kun matematisk/);
  await page.getByRole('button',{name:'Gendan reference',exact:true}).click();
  await checkText(status,/publiceret replaykvittering/);
  assert.equal(await expression.inputValue(),'rho^k');
  assert.equal(await page.getByLabel('Parameterværdi').inputValue(),'0.6');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  return customId;
}

async function roleFlow(context,page) {
  const data=await jsonResource(context,'archive/builder/role-scores.json');
  await page.getByLabel('Godkendt udskiftningspunkt').selectOption('role');
  const control=page.getByLabel('Styrke',{exact:true});
  await control.waitFor();
  await control.fill('1.01');
  await checkText(page.locator('#builder-role-status'),/mellem 0 og 1/);
  await page.getByRole('button',{name:'Indlæs beregnet kandidat · 0,75',exact:true}).click();
  await checkText(page.locator('#builder-role-status'),/Faktisk genberegning/);
  const roleVersions=page.locator('details').filter({has:page.getByText('Versioner og reference',{exact:true})});
  await roleVersions.locator('summary').click();
  await page.getByRole('button',{name:'Gem ny version',exact:true}).click();
  await checkText(roleVersions.locator('.workbench-status'),/Version 1 er gemt/);
  await page.getByRole('link',{name:'Se denne beregnings Brier score og log-loss',exact:true}).click();
  const region=page.getByRole('region',{name:'Parrede historiske scores',exact:true});
  await region.waitFor();
  assert.match(await region.innerText(),/0,75/);
  const counts=page.locator('#evaluation-coverage');
  const rows=data.rows.map(row=>Object.fromEntries(data.row_fields.map((key,i)=>[key,row[i]])));
  async function checkRows(subset) {
    assert.equal(Number(await counts.getAttribute('data-n')),subset.length);
    for(const [column,arm] of [['values','reference'],['working','working']]) {
      const rows=subset.map(row=>row[column].start);
      assert(subset.every(row=>row.values.start.y===row.working.start.y));
      const brier=avg(rows.map(({p,y})=>(p-y)**2));
      const log=avg(rows.map(({p,y})=>{
        const q=Math.max(data.log_loss_epsilon,Math.min(1-data.log_loss_epsilon,p));
        return y?-Math.log(q):-Math.log1p(-q);
      }));
      for(const [key,value] of [['brier',brier],['log_loss',log]]) {
        close(Number(await region.locator(`[data-metric=${key}][data-arm=${arm}]`).getAttribute('data-value')),value);
      }
    }
  }
  await checkRows(rows);
  await page.getByLabel('Målemetode').selectOption('log_loss');
  await page.getByRole('heading',{name:'Log-loss pr. GW',exact:true}).waitFor();
  await page.getByLabel('Spiller',{exact:true}).selectOption('1');
  await checkRows(rows.filter(r=>r.id===1));
  await page.getByLabel('Spiller',{exact:true}).selectOption('');
  await page.getByLabel('Hold ved prognosen').selectOption('1');
  await checkRows(rows.filter(r=>r.team===1));
  await page.getByLabel('Hold ved prognosen').selectOption('');
  await page.getByRole('link',{name:'Åbn styrkeparameteren i Mathematical Builder',exact:true}).click();
  await page.getByRole('link',{name:'Se kontrolarmen uden fælles rolletildeling',exact:true}).click();
  await checkText(region,/uden fælles rolletildeling/);
  await page.getByLabel('Prognoseserie').selectOption('role');
  await checkText(region,/0,75/);
  if(folder) {
    const details=page.locator('details').filter({has:page.getByText('Importér signeret rollekørsel',{exact:true})});
    await details.locator('summary').click();
    await trust(page,details);
    const upload=page.getByLabel('Signeret beregningsresultat');
    const file=path.join(folder,'role-0','signed-scores.json');
    const envelope=JSON.parse(await fs.readFile(file));
    const tampered=JSON.parse(Buffer.from(envelope.payload,'base64'));
    tampered.rows[0].at(-1).start.y=1-tampered.rows[0].at(-1).start.y;
    const bytes=Buffer.from(JSON.stringify(tampered));
    const signature=sign(null,bytes,await fs.readFile(path.join(folder,'private.pem'))).toString('base64');
    await upload.setInputFiles({name:'wrong-label.json',mimeType:'application/json',
      buffer:Buffer.from(JSON.stringify({...envelope,payload:bytes.toString('base64'),signature}))});
    await checkText(details.locator('.workbench-status'),/scorede udfald/);
    await upload.setInputFiles(file);
    await page.getByText(/Lokal genberegning · Signatur, fælles reference/).waitFor();
    assert.equal(Number(await counts.getAttribute('data-n')),667);
    assert.match(await region.innerText(),/0,00/);
  }
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  await page.goto(href('builder/?slot=role'));
  await roleVersions.locator('summary').click();
  await page.getByLabel('Gemt modelversion').selectOption('1');
  assert.equal(await control.inputValue(),'0.75');
  await page.getByLabel('Godkendt udskiftningspunkt').selectOption('ts');
  await roleVersions.locator('summary').click();
  await page.getByLabel('Gemt modelversion').selectOption('1');
  assert.equal(await page.getByLabel('Parameterværdi').nth(0).inputValue(),'0.1');
  return {rows:rows.length,player:rows.filter(r=>r.id===1).length,team:rows.filter(r=>r.team===1).length};
}

(async()=>{
  checkMath();
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {
    for(const width of [1440,390]) {
      const context=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});
      await routeNetwork(context,address);
      const page=await context.newPage();
      const errors=[],writes=[];
      page.on('pageerror',error=>errors.push(error.message));
      page.on('request',req=>{if(req.method()!=='GET') writes.push(req.url());});
      const custom=await tsFlow(context,page,width);
      const populations=await roleFlow(context,page);
      assert.deepEqual(errors,[]);
      assert.deepEqual(writes,[]);
      console.log(JSON.stringify({width,custom,populations,imported:!!folder,writes:writes.length}));
      await context.close();
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
