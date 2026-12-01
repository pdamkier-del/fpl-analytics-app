'use strict';

const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {execFile}=require('node:child_process');
const {performance}=require('node:perf_hooks');
const {promisify}=require('node:util');
const {chromium}=require('playwright');
const {address,executable,routeNetwork,jsonResource,checkText,required}=require('./test.cjs');
const exec=promisify(execFile);
const offline=process.env.LAB_OFFLINE_FILES;
const numeric=(str)=>Number(str.trim().replace(',','.'));
const close=(a,b,tolerance=1e-10)=>assert(Math.abs(a-b)<tolerance,`${a} differs from ${b}`);
const uiStat=(p,key)=>p.locator(`[data-metric=${key}]`).getAttribute('data-value').then(Number);
const href=(name,params)=>new URL(name+(params?'?'+new URLSearchParams(params):''),address).href;
const specIn=(url)=>JSON.parse(new URL(url).searchParams.get('ws'));

async function runOfflineFromBrowser(page,was,working,mode) {
  await page.getByText('Lokal beregning og signeret import',{exact:true}).click();
  const download=page.waitForEvent('download');
  await page.getByRole('button',{name:'Hent beregningsanmodning'}).click();
  const downloaded=path.join(offline,'browser-request.json');
  const receipt=await download;await receipt.saveAs(downloaded);
  assert.deepEqual(JSON.parse(await fs.readFile(downloaded)),working);
  assert.deepEqual({...was,intervention:{...was.intervention,start_minutes_mean:45}},working);
  const signed=path.join(offline,'signed.json');
  if(mode==='execute') {
    const begin=performance.now();
    const run=await exec(process.env.LAB_PYTHON||'python',['-m','model_lab.engine.workspace','--paths',process.env.LAB_RUNTIME,
      'run','--request',downloaded,'--signing-key',path.join(offline,'private.pem'),'--out',signed],{timeout:360000});
    console.log(JSON.stringify({offlineRun:run.stdout.trim(),elapsedMs:Math.round(performance.now()-begin)}));
  }
  const envelope=JSON.parse(await fs.readFile(signed));
  const result=JSON.parse(Buffer.from(envelope.payload,'base64'));
  assert.deepEqual(result.request,working);
  const upload=page.getByLabel('Signeret beregningsresultat');
  const key=page.getByLabel('Offentlig Ed25519-nøgle');
  const message=page.locator('.workbench-status');
  await upload.setInputFiles(signed);
  await checkText(message,/Vælg først/);
  await key.setInputFiles(path.join(offline,'public.pem'));
  await checkText(message,/Betroet nøgle: [a-f0-9]{64}/);
  const invalid=Buffer.from(envelope.signature,'base64');invalid[0]^=1;
  await upload.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...envelope,signature:invalid.toString('base64')}))});
  await checkText(message,/Signaturen kunne ikke verificeres/);
  await upload.setInputFiles(signed);
  await checkText(page.locator('#workspace-run-status'),/Importeret, signaturverificeret/);
  assert.match(await page.locator('#model-context').innerText(),new RegExp(result.id.slice(0,12)));
  return result;
}

async function browserWorkflow(browser,width) {
  const context=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});
  await routeNetwork(context,address);
  const page=await context.newPage();
  const issues=[],writes=[],requests=[];
  page.on('pageerror',error=>issues.push(error.message));
  page.on('request',req=>{requests.push(req.url());if(req.method()!=='GET') writes.push(req.url());});
  const wait=async (name)=>page.getByRole('heading',{name,level:2}).waitFor();
  const archive=await jsonResource(context,'archive/index.json');
  const index=await jsonResource(context,'archive/workspace/index.json');
  const mm=index.examples.find(row=>row.request.intervention.kind==='mm');
  const chosen=archive.players.find(row=>row.uuid===mm.request.intervention.player_uuid);
  const forPlayer=await jsonResource(context,'archive/matches/'+archive.fixtures.find(match=>match.uuid===mm.request.fixture_uuid).id+'.json');
  const original=forPlayer.players.find(p=>p.id===chosen.id);
  const ref=index.reference.id.slice(0,12);
  const control=page.getByLabel('Godkendt ændring');
  const status=page.locator('#workspace-run-status');
  const comparison=page.getByRole('region',{name:'Prognosesammenligning',exact:true});
  async function graphPair(run,key,expectedOriginal) {
    await comparison.waitFor();
    const row=comparison.locator('tbody tr').first().locator('td');
    close(numeric(await row.nth(1).innerText()),expectedOriginal,.00006);
    close(numeric(await row.nth(2).innerText()),run.fixture.rows.find(p=>p.id===chosen.id)[key],.00006);
    assert(await page.locator('.chart [data-series=working]:visible').count()>0);
    assert(await page.locator('.chart [data-series=reference]:visible').count()>0);
  }
  const begin=performance.now();
  await page.goto(href('workspace/'));
  await checkText(status,/Frosset reference/);
  const workbenchReady=performance.now()-begin;
  await comparison.waitFor();
  assert.equal(await page.locator('.chart [data-series=working]:visible').count(),0);
  await control.selectOption('mm');
  await checkText(status,/Publiceret, faktisk genberegning/);
  const mmRun=await jsonResource(context,'archive/workspace/mm.json');
  await graphPair(mmRun,'xp',original.weekly.xpts);
  const duration=page.getByLabel('Startvarighed i fysiske minutter');
  assert.equal(await duration.inputValue(),'44');
  await duration.fill('45');
  await checkText(status,new RegExp('tilhører kørsel '+mmRun.id.slice(0,12)));
  await duration.press('Enter');
  await checkText(status,/Afventer lokal beregning/);
  await comparison.waitFor();
  assert.equal(await page.locator('.chart [data-series=working]:visible').count(),0);
  assert.match(await page.locator('#model-context').innerText(),new RegExp(ref));
  const working=specIn(page.url());
  let signedId=null;
  if(offline) {
    const work=await runOfflineFromBrowser(page,mm.request,working,width===1440?process.env.LAB_OFFLINE_MODE:undefined);
    signedId=work.id;
    await graphPair(work,'xp',original.weekly.xpts);
    await page.getByLabel('Prognoseværdi').selectOption('xmin');
    await graphPair(work,'xmin',original.weekly.xmins);
    await wait(/Konsekvenser for kampens spillere/);
    await wait(/Konsekvens for TS/);
    await page.getByText('Kvitteringer, kodeversioner og identiteter',{exact:true}).click();
    await required(page.getByText('Ændret kontrolsum',{exact:true}),'Recalculated fixture and PM ledger');
    const definition=comparison.locator('tbody tr').first().locator('a').last();
    await definition.click();
    await wait('Kontrolleret sammenligning');
    assert.deepEqual(specIn(page.url()),working);
    const navigation=page.locator('details.nav-library');
    if(await navigation.count()&&await navigation.getAttribute('open')===null)
      await navigation.locator('summary').click();
    await page.getByRole('link',{name:'Spillere',exact:true}).first().click();
    assert.deepEqual(specIn(page.url()),working);
    await page.goBack();await wait('Kontrolleret sammenligning');
    await page.goBack();await checkText(status,/Importeret, signaturverificeret/);
    await page.reload();await checkText(status,/Afventer lokal beregning/);
  }
  await page.getByRole('link',{name:'Gendan reference',exact:true}).click();
  await checkText(status,/Frosset reference/);
  assert.equal(specIn(page.url()),null);
  await comparison.waitFor();
  await control.selectOption('pm');await checkText(status,/Publiceret, faktisk genberegning/);
  await wait(/Konsekvenser for kampens spillere/);
  await page.getByText('Kvitteringer, kodeversioner og identiteter',{exact:true}).click();
  assert.equal(await page.getByText('Identisk kontrolsum',{exact:true}).count(),3);
  await control.selectOption('ts');await checkText(status,/Publiceret, faktisk genberegning/);
  await wait(/Konsekvens for TS/);
  const planner=page.getByRole('region',{name:'Seks-GW-plan',exact:true});
  await planner.waitFor();assert.equal(await planner.locator('tbody tr').count(),12);
  await page.getByText('Kvitteringer, kodeversioner og identiteter',{exact:true}).click();
  assert.equal(await page.getByText('Identisk output',{exact:true}).count(),2);
  await page.getByText('Undersøg tidsvægten ρᵏ',{exact:true}).click();
  await page.getByLabel('ρ til forhåndsvisning').fill('0.8');
  assert.equal(specIn(page.url()).intervention.rho,.9);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);

  const scoreTime=performance.now();
  await page.locator('[data-nav=evaluation]').click();
  const coverage=page.locator('#evaluation-coverage');await coverage.waitFor();
  const historicalReadyMs=Math.round(performance.now()-scoreTime);
  const data=await jsonResource(context,'archive/workspace/historical.json');
  const allowed=new Set(data.sources.map(r=>r.gw));
  const withGw12=data.review==='8c1e33e9bc3cd05e01b95e382caf9a27beac603f';
  assert(withGw12||data.review==='bd605c60bf35f0b39c1ceb1ac85561b5869fd1de');
  assert.deepEqual([...allowed],withGw12?[8,9,10,11,12]:[8,9,10,11]);
  const forecastRows=data.rows.map(r=>Object.fromEntries(data.row_fields.map((key,i)=>[key,r[i]])));
  async function assertScores(cohort) {
    assert.equal(Number(await coverage.getAttribute('data-n')),cohort.length);
    const average=f=>cohort.reduce((sum,row)=>sum+f(row.values.start),0)/cohort.length;
    close(await uiStat(page,'brier'),average(({p,y})=>(p-y)**2));
    close(await uiStat(page,'log_loss'),average(({p,y})=>{
      const p1=Math.min(1-data.log_loss_epsilon,Math.max(data.log_loss_epsilon,p));
      return -(y?Math.log(p1):Math.log1p(-p1));
    }));
  }
  const since=requests.length;
  await assertScores(forecastRows);assert.equal(forecastRows.length,withGw12?3353:2679);
  if(withGw12) {
    const round=forecastRows.filter(row=>row.gw===12);
    assert.equal(round.length,674);
    await page.getByLabel('Fra gameweek').selectOption('12');
    await assertScores(round);
    await page.getByLabel('Fra gameweek').selectOption('8');
  }
  await page.getByLabel('Målemetode').selectOption('log_loss');
  await page.getByRole('heading',{name:'Log-loss pr. GW',exact:true}).waitFor();
  await page.getByLabel('Spiller',{exact:true}).selectOption('1');
  await assertScores(forecastRows.filter(row=>row.id===1));
  await page.getByLabel('Hold ved prognosen').selectOption('1');
  await assertScores(forecastRows.filter(row=>row.id===1&&row.team===1));
  await page.getByLabel('Spiller',{exact:true}).selectOption('');
  await assertScores(forecastRows.filter(row=>row.team===1));
  await page.getByLabel('Position',{exact:true}).selectOption('1');
  await page.getByLabel('Rolle ved prognosen').selectOption('GK');
  await page.getByLabel('Fra gameweek').selectOption('9');
  await assertScores(forecastRows.filter(row=>row.team===1&&row.position===1&&row.role==='GK'&&row.gw>=9));
  await page.getByLabel('Til gameweek').selectOption('8');
  assert.equal(await coverage.getAttribute('data-n'),'0');
  assert.equal(await page.locator('[data-metric=brier]').getAttribute('data-value'),null);
  await page.getByLabel('Fra gameweek').selectOption('8');
  await page.getByLabel('Målvariabel').selectOption('points');
  await page.getByRole('heading',{name:'MAE pr. GW',exact:true}).waitFor();
  const subset=forecastRows.filter(row=>row.team===1&&row.position===1&&row.role==='GK'&&row.gw===8);
  close(await uiStat(page,'mae'),subset.reduce((sum,row)=>sum+Math.abs(row.values.points.p-row.values.points.y),0)/subset.length);
  await page.getByText('Prognose, udfald og score pr. række',{exact:true}).click();
  await required(page.getByRole('region',{name:'Detaljeret historisk scoring',exact:true}),'Actual row table');
  assert.equal(requests.length,since,'Presentation filters re-use data already loaded');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  await page.goto(href('workspace/',{ws:JSON.stringify({...working,intervention:{kind:'ts',rho:.8}})}));
  await required(page.getByText('Arbejdskonfigurationen er ugyldig for denne reference.',{exact:true}),'Draft parameter domain');
  await checkText(status,/Frosset reference/);
  assert.deepEqual(issues,[]);assert.deepEqual(writes,[]);
  console.log(JSON.stringify({width,mm: mmRun.id,offline: signedId,reference: ref,historicalRows:forecastRows.length,
    historicalReadyMs,comparisonReadyMs: Math.round(workbenchReady),allPlayerTeamMetrics:true,networkWrites:writes.length}));
  await context.close();
}

(async()=>{
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {for(const width of [1440,390]) await browserWorkflow(browser,width);}
  finally {await browser.close();}
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
