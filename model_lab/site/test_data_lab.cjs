'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const MM=require('./minimal-mm.js');
const G=require('./mm-generator.js');

function math(){
  const origin=Date.UTC(2031,0,1);
  const known=[{kickoff:origin+14*MM.day,minutes:60},{kickoff:origin+7*MM.day,minutes:30},{kickoff:origin,minutes:90}];
  assert.equal(MM.prediction('A',null,known).mean,60);
  assert.equal(MM.prediction('B',.5,known).mean,45);
  assert.equal(MM.prediction('C',0,known).mean,60);
  assert.ok(Math.abs(MM.prediction('C',.5,known).mean-MM.prediction('D',7,known).mean)<1e-12);
  assert.equal(MM.prediction('D','infinite',known).mean,60);
  assert.throws(()=>MM.prediction('D',-1,known),/ugyldig/);
  assert.ok(Math.abs(G.risk(.02,2)-(1-Math.exp(-.04)))<1e-12);
  const g=G.generate({regime:'G6',seed:179,weeks:24,stress:true});
  assert.deepEqual(g,G.generate({regime:'G6',seed:179,weeks:24,stress:true}));
  assert.notDeepEqual(g.rows,G.generate({regime:'G6',seed:180,weeks:24,stress:true}).rows);
  assert.ok(g.audit.match_injuries>0&&g.audit.training_injuries>0&&g.audit.manager_breaks>0);
  assert.ok(g.rows.every(row=>!['hurt','rosterOrder','injury_duration','yellows'].some(key=>key in row)));
  const teams=new Map();
  for(const row of g.rows){
    const id=row.fixture+'/'+row.team;
    if(!teams.has(id))teams.set(id,{minutes:0,started:0,incoming:0,windows:new Set()});
    const totals=teams.get(id);
    totals.minutes+=row.minutes;totals.started+=row.started;
    if(row.sub_on){totals.incoming++;totals.windows.add(row.sub_on);}
  }
  for(const team of teams.values())assert.ok(team.minutes===990&&team.started===11&&team.incoming<=5&&team.windows.size<=3);
  const ranges=MM.defaultRanges(g.rows);
  const result=MM.evaluate(g.rows,{ranges,fixed:{C:.6}});
  assert.ok(result.test>0&&Object.values(result.results).every(r=>r.rows===result.test));
  assert.ok(result.results.C.events.play.brier>=0&&result.results.C.crps>=0);
  assert.equal(result.results.C.parameter,.6);
  const finalWeek=Math.max(...g.rows.map(r=>r.gw));
  const withheld=g.rows.map(r=>r.gw===finalWeek?{...r,minutes:r.minutes===0?90:0}:r);
  const test2=MM.evaluate(withheld,{ranges});
  const initial=MM.evaluate(g.rows,{ranges});
  assert.deepEqual(initial.results.C.grid,test2.results.C.grid);
  assert.equal(initial.results.C.shrink,test2.results.C.shrink);
  const sampled=MM.sample(g.rows,{method:'row',seed:151,count:10});
  assert.deepEqual(sampled,MM.sample(g.rows,{method:'row',seed:151,count:10}));
  assert.throws(()=>MM.evaluate([...g.rows,g.rows[0]]),/Dublet/);
  assert.throws(()=>MM.evaluate(g.rows,{ranges:[ranges[0],ranges[0],ranges[2],ranges[3]]}),/kronologiske/);
  assert.throws(()=>MM.evaluate(g.rows.map((r,i)=>i? r:{...r,kind:'empirical'}),{ranges}),/separat/);
  console.log('Exact weights, leakage boundaries, aligned scoring, reproducible samples, censored generator and team constraints passed');
}
async function browsers(){
  const {chromium}=require('playwright');
  const {address,executable,routeNetwork}=require('./test.cjs');
  const pins=process.env.LAB_BROWSER_TLS_PINS;
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox',
    ...(pins?['--ignore-certificate-errors-spki-list='+pins]:[])]});
  try {
    for(const width of [1440,390]){
      const context=await browser.newContext({viewport:{width,height:900}});
      await routeNetwork(context,address);
      const page=await context.newPage();
      await page.goto(address+'?view=formula&model=mm&lens=quality&data=1');
      await page.getByRole('heading',{name:'Data Laboratory og Minimal MM',exact:true}).waitFor();
      await page.getByText('Datasætregister og variabeldækning',{exact:true}).click();
      await page.getByRole('region',{name:'Dækningsmatrix på registreret observationsniveau'}).waitFor();
      await page.getByRole('button',{name:'Indlæs valgte observationer',exact:true}).click();
      await page.getByText(/7[.\s]506 valgte observationer/).waitFor({timeout:180000});
      await page.getByRole('button',{name:'Beregn Minimal MM på udvalget',exact:true}).click();
      const stats=page.getByRole('region',{name:'Minimal MM · forventede minutter'});
      await stats.waitFor({timeout:120000});
      assert.equal(await stats.locator('tbody tr').count(),4);
      await page.getByText('Sammenligning med original før-deadline-prognose',{exact:true}).click();
      const reference=page.getByRole('region',{name:'Fælles mål, identitet og cutoff'});
      assert.equal(await reference.locator('tbody tr').count(),5);
      assert.match(await reference.locator('tbody tr').last().textContent(),/2949/);
      await page.getByLabel('Observationsklasse').selectOption('synthetic');
      await page.getByLabel('Generatorregime').selectOption('G6');
      await page.getByLabel('Stressregime').check();
      await page.getByRole('button',{name:'Indlæs valgte observationer',exact:true}).click();
      await page.getByRole('button',{name:'Beregn Minimal MM på udvalget',exact:true}).click();
      await page.getByText('Syntetisk robusthedsberegning gennemført.',{exact:true}).waitFor({timeout:120000});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
      console.log(JSON.stringify({width,empirical:true,reference:true,synthetic:true}));
      if(width===1440&&process.env.LAB_DATA_DIRECTORY){
        const importPage=await context.newPage();
        await importPage.goto(address+'?view=formula&model=mm&lens=quality&data=1');
        const input=importPage.getByLabel('Importér registrerede sæsonfiler');
        await input.setInputFiles({name:'invalid.json.gz',mimeType:'application/gzip',buffer:Buffer.from('invalid')});
        await importPage.getByText('Filens SHA-256 findes ikke i det registrerede datasæt.',{exact:true}).waitFor();
        await input.setInputFiles(path.join(process.env.LAB_DATA_DIRECTORY,'minutes-2024-25.json.gz'));
        await importPage.getByText('Kontrolsum og rækker verificeret. Vælg sæsoner og indlæs.',{exact:true}).waitFor();
        await importPage.getByRole('button',{name:'Indlæs valgte observationer',exact:true}).click();
        await importPage.getByText(/27[.\s]283 valgte observationer/).waitFor();
        await importPage.getByRole('button',{name:'Beregn Minimal MM på udvalget',exact:true}).click();
        const row=importPage.getByRole('region',{name:'Minimal MM · forventede minutter'}).locator('tbody tr').nth(2);
        assert.match(await row.textContent(),/11590.*23[,.]13/);
        console.log('Checksum rejection and 2024/25 import passed');
      }
      await context.close();
    }
    if(process.env.LAB_QA_TOKENS_DIRECTORY)await archive(browser,address,process.env.LAB_QA_TOKENS_DIRECTORY);
  }finally{await browser.close();}
}
async function archive(browser,address,directory){
  const credentials=await Promise.all(['a','b'].map(async owner=>(await fs.readFile(path.join(directory,`qa-${owner}.token`),'utf8')).trim()));
  const hypothesis='QA Data Lab '+new Date().toISOString();
  const conclusion='Syntetisk test af gemning og ejerisolation.';
  async function connect(width,owner){
    const context=await browser.newContext({viewport:{width,height:900}});
    const page=await context.newPage();
    await page.goto(address+'?view=formula&model=mm&lens=quality&data=1');
    await page.getByText('Forskeradgang til beregning',{exact:true}).click();
    await page.getByLabel('Forskeradgangsnøgle').fill(credentials[owner]);
    await page.getByRole('button',{name:'Forbind forskerarkiv',exact:true}).click();
    await page.getByRole('button',{name:'Log af forskerarkivet',exact:true}).waitFor({timeout:80000});
    return {context,page};
  }
  try{
    const desktop=await connect(1440,0);
    await desktop.page.getByLabel('Observationsklasse').selectOption('synthetic');
    await desktop.page.getByLabel('Generatorregime').selectOption('G6');
    await desktop.page.getByRole('button',{name:'Indlæs valgte observationer',exact:true}).click();
    await desktop.page.getByLabel('Data Lab-hypotese').fill(hypothesis);
    await desktop.page.getByRole('button',{name:'Beregn Minimal MM på udvalget',exact:true}).click();
    await desktop.page.getByLabel('Konklusion til Data Lab-forsøget').fill(conclusion);
    await desktop.page.getByRole('button',{name:'Gem Data Lab-forsøg i Neon',exact:true}).click();
    await desktop.page.getByText('Forsøgsrecepten er gemt.',{exact:false}).waitFor({timeout:80000});
    await desktop.context.close();
    for(const owner of [0,1]){
      const mobile=await connect(390,owner);
      const records=mobile.page.waitForResponse(r=>r.request().method()==='GET'&&new URL(r.url()).pathname.includes('/records/experiment'));
      await mobile.page.goto(address+'?view=research');
      assert.equal((await records).status(),200);
      await mobile.page.getByText('Registrerede forskningsspørgsmål',{exact:true}).waitFor();
      const record=mobile.page.getByText(hypothesis,{exact:true});
      if(owner===0){
        await record.click();
        await mobile.page.locator('details').filter({has:record}).getByText(conclusion,{exact:true}).waitFor();
      }else assert.equal(await record.count(),0);
      await mobile.context.close();
    }
    console.log('Neon save, fresh mobile readback and separate-owner isolation passed');
  }catch(error){
    let message=error.message;
    for(const credential of credentials)message=message.replaceAll(credential,'[redacted]');
    throw new Error(message);
  }
}
async function main(){math();if(!process.argv.includes('--math-only'))await browsers();}
main().catch(error=>{console.error(error);process.exitCode=1;});
