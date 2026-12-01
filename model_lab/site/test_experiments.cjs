'use strict';

const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {execFile}=require('node:child_process');
const {sign}=require('node:crypto');
const {promisify}=require('node:util');
const {chromium}=require('playwright');
const {address,executable,routeNetwork,jsonResource,checkText}=require('./test.cjs');

const exec=promisify(execFile);
const temp=process.env.LAB_EXPERIMENT_FILES;
const href=route=>new URL(route,address).href;
const region=(page,name)=>page.getByRole('region',{name,exact:true});
const close=(a,b)=>assert(Math.abs(a-b)<1e-10,`${a} != ${b}`);
const average=values=>values.reduce((sum,v)=>sum+v,0)/values.length;

async function downloaded(page,name,filename) {
  const request=page.waitForEvent('download');
  await page.getByRole('button',{name,exact:true}).click();
  await (await request).saveAs(filename);
  return JSON.parse(await fs.readFile(filename));
}

async function trust(page) {
  const section=page.locator('details').filter({has:page.getByText('Gem en signeret lokal kørsel',{exact:true})});
  await section.locator('summary').click();
  await page.getByLabel('Offentlig Ed25519-nøgle').setInputFiles(path.join(temp,'public.pem'));
  await checkText(section.locator('.workbench-status'),/Betroet nøgle: [a-f0-9]{64}/);
  return section;
}

async function historyFlow(context,page) {
  const mm=await jsonResource(context,'archive/experiments/mm.json');
  const history=await jsonResource(context,'archive/workspace/replay-scores.json');
  const original=history.rows.map((row,i)=>({...Object.fromEntries(history.row_fields.map((key,j)=>[key,row[j]])),i}));
  const scores=region(page,'MM-sammenligning'), count=page.locator('#experiment-common');
  await page.goto(href('experiments/'));
  await scores.waitFor();
  assert.equal(await scores.locator('tbody tr').count(),6);
  assert.match(await scores.innerText(),/Uden fælles rolletildeling/);
  const scope=await jsonResource(context,'archive/experiments/index.json');
  assert.equal(mm.id,scope.examples.mm.id);
  const expected=async(rows,metric)=>{
    assert.equal(Number(await count.getAttribute('data-n')),rows.length);
    for(const [id,output] of Object.entries(mm.output)) {
      const probabilities=rows.map(row=>[output.probabilities_and_means[row.i][0], row.values.start.y]);
      const clipped=p=>Math.max(history.log_loss_epsilon,Math.min(1-history.log_loss_epsilon,p));
      const score=average(probabilities.map(([p,y])=>metric==='brier'?(p-y)**2:y?-Math.log(clipped(p)):-Math.log1p(-clipped(p))));
      close(Number(await scores.locator(`[data-estimate=${JSON.stringify(id)}]`).getAttribute('data-value')),score);
    }
  };
  await expected(original,'brier');
  const curve=page.locator('figure').filter({has:page.getByRole('heading',{name:'Score ved hver parameterstyrke',exact:true})});
  await curve.locator('canvas[data-axis-checked]').waitFor();
  assert.notEqual(await curve.locator('canvas').getAttribute('data-axis-checked'),'clipped');
  await page.getByLabel('Evalueringsmål',{exact:true}).selectOption('start.log_loss');
  const traffic=[];
  page.on('request',req=>traffic.push(req.url()));
  await page.getByLabel('Spiller',{exact:true}).selectOption('1');
  await expected(original.filter(row=>row.id===1),'log_loss');
  await page.getByLabel('Spiller',{exact:true}).selectOption('');
  await page.getByLabel('Hold ved prognosen',{exact:true}).selectOption('1');
  await expected(original.filter(row=>row.team===1),'log_loss');
  await page.getByLabel('Origin',{exact:true}).selectOption('7');
  await expected(original.filter(row=>row.team===1&&row.gw===7),'log_loss');
  assert.deepEqual(traffic,[],'View filtering must reuse the loaded observations and predictions');
  await page.getByRole('heading',{name:'Score ved hver parameterstyrke',exact:true}).waitFor();
  await checkText(page.locator('#view'),/For få tidsblokke/);
  if(temp) {
    const file=path.join(temp,'mm-signed.json');
    await trust(page);
    await page.getByLabel('Signeret beregningsresultat').setInputFiles(file);
    await page.waitForURL(/record=/);
    await page.reload();
    await scores.waitFor();
    await expected(original,'brier');
  }
  return {all:original.length,player:original.filter(r=>r.id===1).length,team:original.filter(r=>r.team===1).length};
}

async function publishedTransfers(page) {
  await page.getByRole('link',{name:'TS-forsøg · GW13–18',exact:true}).click();
  const result=region(page,'Transferrespons');
  await result.waitFor();
  assert.equal(await result.locator('tbody tr').count(),6);
  const rows=result.locator('tbody tr');
  assert.match(await rows.nth(1).innerText(),/0.4\s+10\s+20/);
  await page.getByLabel('Responsmål',{exact:true}).selectOption('hits');
  await page.getByRole('heading',{name:'Hitpoint pr. gameweek',exact:true}).waitFor();
  await page.getByLabel('Vis transfersti for',{exact:true}).selectOption('1');
  await page.getByText('Transfersti, startopstilling og trup pr. GW',{exact:true}).click();
  assert.equal(await region(page,'Trup pr. gameweek').locator('tbody tr').count(),6);
  await page.getByRole('link',{name:'Afvist kontrolforsøg',exact:true}).click();
  await checkText(region(page,'Forsøgsloggens status'),/Afvist/);
  await checkText(region(page,'Forsøgsloggens status'),/bryder operatorens matematiske domæne/);
  assert.equal(await region(page,'Transferrespons').locator('tbody tr').count(),1);
  await page.goBack();
  await result.waitFor();
  assert.equal(await result.locator('tbody tr').count(),6);
}

async function localTransfer(context,page,width) {
  await page.getByRole('link',{name:'Mathematical Builder',exact:true}).click();
  const weight=page.getByLabel('Godkendt funktion eller egen kombination');
  await weight.selectOption('blend');
  await page.getByRole('button',{name:'Brug funktionen i et forsøg',exact:true}).click();
  await page.getByRole('heading',{name:'Nyt forsøg',exact:true}).waitFor();
  assert.equal(await page.locator('#view').getByRole('heading',{name:'Forskningslog',exact:true}).count(),0);
  await page.getByLabel('Kandidatværdier',{exact:true}).fill('0.2');
  await page.getByLabel('Hypotese',{exact:true}).fill('Browserprøve af to tidskonstanter.');
  const proposalFile=path.join(temp,'proposal-'+width+'.json');
  const proposal=await downloaded(page,'Hent forsøgsforslag',proposalFile);
  assert.equal(proposal.axis,'a');
  assert.deepEqual(proposal.candidates[0].function.parameters,{a:.2,tau1:2,tau2:12});
  const signed=path.join(temp,'ts-signed.json');
  const mode=process.env.LAB_EXPERIMENT_EXECUTE;
  if(mode==='1'&&width===1440) {
    const out=path.join(temp,'experiment');
    const prep=['-m','model_lab.experiments.run','--paths',process.env.LAB_RUNTIME,'--proposal',proposalFile,'--out',out];
    const python=process.env.LAB_PYTHON||'python';
    await exec(python,[...prep,'--prepare-only'],{timeout:360000});
    const manifest=JSON.parse(await fs.readFile(path.join(out,'manifest.json')));
    assert.deepEqual(manifest.proposal,proposal);
    await exec(python,prep,{timeout:360000});
    await exec(python,['-m','model_lab.experiments.report','--run',out,'--out',signed,'--signing-key',path.join(temp,'private.pem')],
      {timeout:360000});
  }
  const envelope=JSON.parse(await fs.readFile(signed));
  const rendered=JSON.parse(Buffer.from(envelope.payload,'base64'));
  assert.deepEqual(JSON.parse(rendered.manifest).proposal,proposal);
  assert.notDeepEqual(rendered.output['0'].run.plan.weights,rendered.output['1'].run.plan.weights);
  const section=await trust(page), input=page.getByLabel('Signeret beregningsresultat');
  const invalid=Buffer.from(envelope.signature,'base64');
  invalid[0]^=1;
  await input.setInputFiles({name:'invalid.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({...envelope,signature:invalid.toString('base64')}))});
  await checkText(section.locator('.workbench-status'),/Signaturen kunne ikke verificeres/);
  const changed=JSON.parse(rendered.manifest);
  changed.dataset.start_sha256='0'.repeat(64);
  const bad=Buffer.from(JSON.stringify({...rendered,manifest:JSON.stringify(changed)}));
  const sig=sign(null,bad,await fs.readFile(path.join(temp,'private.pem'))).toString('base64');
  await input.setInputFiles({name:'bad-manifest.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({...envelope,payload:bad.toString('base64'),signature:sig}))});
  await checkText(section.locator('.workbench-status'),/manifest stemmer ikke/);
  await input.setInputFiles(signed);
  const log=region(page,'Forsøgsloggens status');
  await log.waitFor();
  await checkText(log,/Gennemført/);
  assert.equal(await log.locator('tbody tr').count(),2);
  assert.match(page.url(),/record=/);
  const saved=await downloaded(page,'Hent manifest',path.join(temp,'manifest-'+width+'.json'));
  assert.deepEqual(saved,JSON.parse(rendered.manifest));
  const storedURL=page.url();
  await page.getByText('Manuel forskningskonklusion',{exact:true}).click();
  await page.getByLabel('Konklusion og begrænsning').fill('Kun respons på den arkiverede prognose.');
  await page.getByRole('button',{name:'Tilføj konklusion',exact:true}).click();
  await checkText(page.locator('#view'),/Konklusionen er gemt/);
  await page.reload();
  await log.waitFor();
  assert.equal(page.url(),storedURL);
  await page.getByText('Manuel forskningskonklusion',{exact:true}).click();
  await page.getByText(/Kun respons på den arkiverede prognose/).waitFor();
  await page.getByRole('link',{name:'Nyt TS-forsøg',exact:true}).click();
  assert.equal(await log.count(),0,'New proposal inherits no results');
  await page.goBack();await log.waitFor();
  return rendered.id;
}

(async()=>{
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {
    for(const width of [1440,390]) {
      const context=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});
      await routeNetwork(context,address);
      await context.addInitScript(()=>{
        const fill=CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText=function(text,x,...args) {
          if(this.textAlign==='right') {
            if(x<this.measureText(text).width) this.canvas.dataset.axisChecked='clipped';
            else this.canvas.dataset.axisChecked||='visible';
          }
          return fill.call(this,text,x,...args);
        };
      });
      const page=await context.newPage();
      const writes=[],errors=[];
      page.on('pageerror',error=>errors.push(error.message));
      page.on('request',req=>{if(req.method()!=='GET') writes.push(req.url());});
      const history=await historyFlow(context,page);
      await publishedTransfers(page);
      const local=temp?await localTransfer(context,page,width):null;
      assert.deepEqual(writes,[]);
      assert.deepEqual(errors,[]);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
      console.log(JSON.stringify({width,history,local,writes:writes.length}));
      await context.close();
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
