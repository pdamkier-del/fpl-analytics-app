'use strict';

const assert=require('node:assert/strict');
const path=require('node:path');
const {chromium}=require('playwright');
const {address,executable,routeNetwork,jsonResource,checkText}=require('./test.cjs');
const avg=(rows)=>rows.reduce((total,x)=>total+x,0)/rows.length;
const close=(a,b)=>assert(Math.abs(a-b)<1e-10,`${a} differs from ${b}`);
const records=(data)=>data.rows.map(row=>Object.fromEntries(data.row_fields.map((key,i)=>[key,row[i]])));

async function check(browser,width) {
  const context=await browser.newContext({viewport:{width,height:900}});
  await routeNetwork(context,address);
  const page=await context.newPage();
  const errors=[],writes=[],requests=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('request',req=>{requests.push(req.url());if(req.method()!=='GET') writes.push(req.url());});
  const data=await jsonResource(context,'archive/workspace/replay-scores.json');
  const originals=await jsonResource(context,'archive/workspace/historical.json');
  const matched=records(originals).filter(row=>row.values?.start);
  assert.equal(matched.length,originals.scored);
  const originalCount=new RegExp(new Intl.NumberFormat('da-DK').format(matched.length).replaceAll('.','\\.')+' matchede');
  const table=page.getByRole('region',{name:'Parrede historiske scores',exact:true});
  const count=page.locator('#evaluation-coverage');
  const score=(m,arm)=>table.locator(`[data-metric=${m}][data-arm=${arm}]`).getAttribute('data-value').then(Number);
  const checkPopulation=async(rows,target='start')=>{
    await count.waitFor();
    assert.equal(Number(await count.getAttribute('data-n')),rows.length);
    assert(rows.every(r=>r.values[target].y===r.working[target].y));
    const clamped=p=>Math.max(data.log_loss_epsilon,Math.min(1-data.log_loss_epsilon,p));
    const fns=target==='points'?{
      mae:a=>avg(a.map(v=>Math.abs(v.p-v.y))),rmse:a=>Math.sqrt(avg(a.map(v=>(v.p-v.y)**2))),bias:a=>avg(a.map(v=>v.p-v.y)),
    }:{brier:a=>avg(a.map(v=>(v.p-v.y)**2)),log_loss:a=>avg(a.map(v=>v.y?-Math.log(clamped(v.p)):-Math.log1p(-clamped(v.p))))};
    for(const [name,loss] of Object.entries(fns)) {
      const a=loss(rows.map(r=>r.values[target])),b=loss(rows.map(r=>r.working[target]));
      close(await score(name,'reference'),a);close(await score(name,'working'),b);close(await score(name,'delta'),b-a);
    }
  };
  const all=records(data);
  await page.goto(new URL('evaluation/',address).href);
  await checkText(count,originalCount);
  const original=Number(await page.locator('[data-metric=brier]').getAttribute('data-value'));
  close(original,avg(matched.map(row=>(row.values.start.p-row.values.start.y)**2)));
  const series=page.getByLabel('Prognoseserie');
  await series.selectOption('replay');
  await table.waitFor();
  assert.equal(all.length,2002);
  await checkPopulation(all);
  assert(await page.locator('[data-series=working]:visible').count()>0);
  const archiveRequestCount=requests.length;
  await page.getByLabel('Målemetode').selectOption('log_loss');
  await page.getByRole('heading',{name:'Log-loss pr. GW',exact:true}).waitFor();
  await page.getByLabel('Spiller',{exact:true}).selectOption('1');
  await checkPopulation(all.filter(r=>r.id===1));
  await page.getByLabel('Hold ved prognosen').selectOption('1');
  await page.getByLabel('Spiller',{exact:true}).selectOption('');
  await checkPopulation(all.filter(r=>r.team===1));
  const gw8=data.sources.find(r=>r.gw===8);
  await page.getByLabel('Forecast-origin').selectOption(gw8.origin);
  await page.getByLabel('Position',{exact:true}).selectOption('2');
  const role=all.find(r=>r.team===1&&r.gw===8&&r.position===2&&r.role)?.role||'ukendt';
  await page.getByLabel('Rolle ved prognosen').selectOption(role);
  const compound=all.filter(r=>r.team===1&&r.origin===gw8.origin&&r.position===2&&(r.role||'ukendt')===role);
  await checkPopulation(compound);
  await page.getByLabel('Målvariabel').selectOption('points');
  await page.getByLabel('Målemetode').selectOption('rmse');
  await checkPopulation(compound,'points');
  await page.getByText('Prognose, udfald og score pr. række',{exact:true}).click();
  await page.getByRole('region',{name:'Detaljeret historisk scoring',exact:true}).waitFor();
  assert.equal(requests.length,archiveRequestCount,'Population changes only query loaded scores');
  await page.getByText('Dækning pr. origin og mål-GW',{exact:true}).click();
  const matrix=page.getByRole('region',{name:'Arkivets origin–mål-GW-matrix',exact:true});
  assert.equal(await matrix.locator('tbody tr').count(),54);
  assert.match(await matrix.innerText(),/Afventer udfald/);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);

  const folder=process.env.LAB_HISTORICAL_IMPORT;
  if(folder) {
    await page.getByLabel('Hold ved prognosen').selectOption('');
    await page.getByLabel('Position',{exact:true}).selectOption('');
    await page.getByLabel('Rolle ved prognosen').selectOption('');
    await page.getByLabel('Målvariabel').selectOption('start');
    await page.getByText('Importér lokalt reproduceret replay',{exact:true}).click();
    await page.getByLabel('Offentlig Ed25519-nøgle').setInputFiles(path.join(folder,'public.pem'));
    await checkText(page.locator('.workbench-status'),/Betroet nøgle: [a-f0-9]{64}/);
    await page.getByLabel('Signeret beregningsresultat').setInputFiles(path.join(folder,'signed-scores.json'));
    await page.getByText('Signaturen og de publicerede replaykvitteringer er afstemt i denne fane.',{exact:true}).waitFor();
    await checkPopulation(all.filter(r=>r.gw===7));
  }
  await series.selectOption('original');
  await page.getByText('Originale før-deadline-prognoser · Origin-GW (lead 0)',{exact:true}).waitFor();
  await page.getByLabel('Hold ved prognosen').selectOption('');
  await page.getByLabel('Position',{exact:true}).selectOption('');
  await checkText(count,originalCount);
  assert.deepEqual(errors,[]);
  assert.deepEqual(writes,[]);
  console.log(JSON.stringify({width,rows:all.length,activeOrigins:data.sources.map(r=>r.gw),sharedPopulation:true,
    commonOutcome:true,coverageRows:54,imported:!!folder,writes:writes.length}));
  await context.close();
}

(async()=>{
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {for(const width of [1440,390]) await check(browser,width);}
  finally {await browser.close();}
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
