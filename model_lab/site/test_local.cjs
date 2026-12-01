'use strict';

const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const {chromium}=require('playwright');

const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const payload=receipt=>JSON.parse(Buffer.from(receipt.envelope.payload,'base64'));
const loadRunner=async filename=>new URL((await fs.readFile(filename,'utf8')).split('\n')[0]);

async function checkBuilder(browser,url,width){
  const context=await browser.newContext({viewport:{width,height:900}});
  try{
    const page=await context.newPage();
    await page.goto(url.href);
    await page.getByRole('link',{name:'Mathematical Builder',exact:true}).first().click();
    await page.getByLabel('Funktion w(k)').waitFor();
    await page.getByLabel('Godkendt funktion eller egen kombination').selectOption('blend');
    await page.getByLabel('Parameterværdi').nth(0).fill('.1');
    await page.getByLabel('Parameterværdi').nth(2).fill('40');
    await page.getByRole('button',{name:'Anvend funktionen på TS',exact:true}).click();
    const reply=page.waitForResponse(async response=>response.ok()&&
      /\/jobs(?:\/[a-f0-9]{64})?$/.test(response.url())&&
      (await response.json()).status==='complete',{timeout:175000});
    await page.getByRole('button',{name:'Kør beregning',exact:true}).click();
    const job=await (await reply).json();
    await page.getByText('Beregning gennemført · signatur verificeret.',{exact:true}).or(
      page.getByText('Gemte resultater genindlæst · signatur verificeret.',{exact:true})).waitFor();
    const result=payload(job);
    assert.equal(result.plan.path.length,6);
    assert.deepEqual(result.request.function.parameters,{a:.1,tau1:2,tau2:40});
    for(const [offset,row] of result.shortlist.entries())
      row.weights.forEach((value,k)=>assert(Math.abs(value-.6**(k+offset))<1e-12));
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    console.log('Actual TS Builder formula',width,job.elapsed_seconds,result.id);
  }finally{await context.close();}
}

async function main(){
  const url=await loadRunner(process.env.LAB_RUNNER_URL_FILE);
  const remote=async (resource,opts={},origin=url, token=url.hash.slice(8))=>fetch(new URL('/model-lab-runner/v1/'+resource,origin),
    {...opts,headers:{'Authorization':'Bearer '+token,...opts.headers}});
  const remoteJob=async(method,request)=>{
    const start=await remote('jobs',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({method,request,retry:false})});
    assert.equal(start.status,200);
    let status=await start.json();
    for(let i=0;i<240&&status.status==='running';i++){
      await sleep(500);
      status=await (await remote('jobs/'+status.id)).json();
    }
    assert.equal(status.status,'complete',JSON.stringify({id:status.id,status:status.status}));
    return status;
  };
  const pub=async name=>(await fetch(new URL(name,url))).json();
  const index=await pub('archive/workspace/index.json');
  const mm=index.examples.find(x=>x.request.intervention.kind==='mm').request;
  const reference=index.examples.find(x=>x.request.intervention.kind==='reference');
  const original=await pub('archive/'+reference.file);
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/usr/bin/chromium',headless:true,
    args:['--no-sandbox']});
  try {
    assert.equal((await remote('info',{},url,'')).status,401);
    assert.equal((await remote('info',{headers:{Origin:'https://example.com'}})).status,403);
    const ref=await remoteJob('workspace',reference.request);
    const actualRef=payload(ref);
    const builder=await pub('archive/builder/index.json');
    assert.equal(actualRef.runtime,builder.workspace_runtime);
    for(const k of Object.keys(original).filter(k=>!['runtime','id'].includes(k)))
      assert.deepEqual(actualRef[k],original[k],k);
    console.log('Exact numerical reference parity',ref.elapsed_seconds,actualRef.id);
    const context=await browser.newContext({viewport:{width:1440,height:940}});
    const page=await context.newPage();
    const errors=[];
    page.on('pageerror',err=>errors.push(err.message));
    await page.goto(url.href);
    await page.getByRole('heading',{name:/Matematisk bibliotek/}).waitFor();
    assert.equal(new URL(page.url()).hash,'');
    const go=page.getByRole('link',{name:'Model Workspace',exact:true}).first();
    await go.click();
    await page.getByRole('heading',{name:'Model Workspace',exact:true}).waitFor();

    const cases={};
    for(const kind of ['mm','pm','mm-pm']){
      const edit=kind==='pm'?{kind,appearance_bonus:1}:{...mm.intervention,kind,start_minutes_mean:43.125,
        ...(kind==='mm-pm'?{appearance_bonus:1}:{})};
      const draft={...reference.request,intervention:edit};
      // Each request uses the actual editor route. The PM preset is also
      // submitted to the runner so its published numerical receipt is checked.
      await page.goto(new URL('workspace/?ws='+encodeURIComponent(JSON.stringify(draft)),url).href);
      const collector=page.waitForResponse(async r=>/\/jobs\/[a-f0-9]{64}$/.test(r.url())&&r.request().method()==='GET'&&r.ok()&&
        (await r.json()).status==='complete',{timeout:240000});
      await page.getByRole('button',{name:'Kør beregning',exact:true}).click();
      const entry=await (await collector).json();
      const actual=payload(entry);
      assert.deepEqual(actual.request.intervention,edit);
      await page.locator('#workspace-run-status').filter({hasText:/signaturverificeret/}).waitFor({timeout:20000});
      cases[kind]=actual;
      console.log(kind,entry.elapsed_seconds,entry.peak_worker_rss_kib,actual.id);
    }
    const a=cases.mm.fixture,b=cases.pm.fixture,c=cases['mm-pm'].fixture;
    assert.equal(b.timeline,original.fixture.timeline);
    assert.equal(b.events,original.fixture.events);
    assert.equal(c.timeline,a.timeline);
    assert.equal(c.events,a.events);
    assert.notEqual(c.timeline,original.fixture.timeline);
    assert.notDeepEqual(c.rows,a.rows);
    assert.equal(errors.length,0,errors.join(', '));
    await context.close();

    const mobile=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
    const p=await mobile.newPage();
    await p.goto(url.href);
    await p.goto(new URL('experiments/?new=ts',url).href);
    await p.getByLabel('Kandidatværdier').fill('0.735');
    await p.getByLabel('Medtag blandingen med to eksponentialfunktioner').uncheck();
    const started=p.waitForResponse(r=>r.request().method()==='POST'&&r.url().endsWith('/jobs'));
    await p.getByRole('button',{name:'Kør forsøg',exact:true}).click();
    const job=await (await started).json();
    await p.getByRole('button',{name:'Afbryd',exact:true}).click();
    await p.getByText('Beregningen blev afbrudt. Tryk igen for at prøve på ny.',{exact:true}).waitFor({timeout:30000});
    const done=p.waitForResponse(async r=>r.url().endsWith('/jobs/'+job.id)&&r.request().method()==='GET'&&r.ok()&&
      (await r.json()).status==='complete',{timeout:240000});
    await p.getByRole('button',{name:'Kør forsøg',exact:true}).click();
    const first=await (await done).json();
    const run=payload(first);
    assert.equal(first.attempt,2);
    assert.equal(JSON.parse(run.manifest).attempts[1].value,.735);
    assert.equal(run.output['1'].path.length,6);
    const candidate=run.events.map(event=>JSON.parse(event)).findLast(event=>event.ordinal===1&&event.status==='complete');
    for(const key of ['b.mm-pm.fixture@1.0.0','b.pm.weekly@1.0.0']) {
      assert.equal(candidate.reuse[key],true,key+' was started again for the TS edit');
      assert.equal(run.output['1'].run.artifacts[key],run.output['0'].run.artifacts[key]);
    }
    // A resumed manifest may already have completed its cold reference attempt.
    if(run.cache) assert(!Object.hasOwn(run.cache.numerical_starts,'b.mm-pm.fixture@1.0.0'));
    await p.waitForURL(/record=[a-f0-9]{64}/,{timeout:30000});
    await p.getByRole('heading',{name:'Forskningslog',exact:true}).waitFor();
    await p.getByText('Manuel forskningskonklusion',{exact:true}).click();
    const conclusion='Kontrol med fast shortlist og to identiske starttilstande.';
    await p.getByLabel('Konklusion og begrænsning').fill(conclusion);
    await p.getByRole('button',{name:'Tilføj konklusion',exact:true}).click();
    await p.getByText('Konklusionen er gemt i det lokale forskningsarkiv.',{exact:true}).waitFor();
    await p.reload();
    await p.getByRole('heading',{name:'Forskningslog',exact:true}).waitFor();
    assert(await p.locator('canvas').count()>0);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    console.log('TS browser, 390 px, cancel/retry and immutable reload',first.elapsed_seconds,first.peak_worker_rss_kib,run.id);
    const repeated=await remoteJob('experiment',JSON.parse(run.manifest).proposal);
    assert.equal(repeated.result,first.result);
    assert.equal(repeated.attempt,first.attempt);
    await mobile.close();

    const fresh=await browser.newContext({viewport:{width:390,height:844}});
    const freshPage=await fresh.newPage();
    await freshPage.goto(url.href);
    await freshPage.goto(new URL('experiments/?job='+job.id,url).href);
    await freshPage.waitForURL(/record=[a-f0-9]{64}/,{timeout:30000});
    await freshPage.getByText('Manuel forskningskonklusion',{exact:true}).click();
    await freshPage.getByText(conclusion,{exact:false}).waitFor();
    await fresh.close();
    console.log('Finished experiment and conclusion restored from disk in a fresh browser.');
    await checkBuilder(browser,url,1440);
    await checkBuilder(browser,url,390);

    if(process.env.LAB_RUNNER_SECOND_FILE){
      const another=await loadRunner(process.env.LAB_RUNNER_SECOND_FILE);
      assert.equal((await remote('jobs/'+job.id,{},another)).status,401);
      assert.equal((await remote('jobs/'+job.id,{},another,another.hash.slice(8))).status,404);
      const m=await browser.newContext({viewport:{width:1440,height:940}});
      const page2=await m.newPage();
      await page2.goto(another.href);
      await page2.goto(new URL('experiments/?new=mm',another).href);
      await page2.getByLabel('Kandidatværdier').fill('0.63');
      await page2.getByLabel('GW6',{exact:true}).uncheck();
      await page2.getByLabel('GW8',{exact:true}).uncheck();
      await page2.getByLabel('Medtag kontrolarmen uden rolletildeling').uncheck();
      const end=page2.waitForResponse(async r=>/\/jobs\/[a-f0-9]{64}$/.test(r.url())&&r.request().method()==='GET'&&r.ok()&&
        (await r.json()).status==='complete',{timeout:430000});
      await page2.getByRole('button',{name:'Kør forsøg',exact:true}).click();
      const completed=await (await end).json();
      const scored=payload(completed);
      assert.deepEqual(JSON.parse(scored.manifest).proposal.weeks,[7]);
      assert(scored.output['1'].probabilities_and_means.length>650);
      assert.equal(JSON.parse(scored.manifest).attempts[1].value,.63);
      await page2.waitForURL(/record=[a-f0-9]{64}/,{timeout:30000});
      await page2.getByRole('heading',{name:'Forskningslog',exact:true}).waitFor();
      console.log('Actual historical MM browser calculation and two owner stores',completed.elapsed_seconds,completed.peak_worker_rss_kib,scored.id);
      await m.close();
    }
  } finally {await browser.close();}
}

main().catch(error=>{
  console.error(error.stack?.replace(/#runner=[A-Za-z0-9_-]+/g,'#runner=[private]')||'Browser test failed');
  process.exitCode=1;
});
