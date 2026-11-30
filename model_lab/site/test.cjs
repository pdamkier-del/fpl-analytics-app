'use strict';
const assert = require('node:assert/strict');
const {performance} = require('node:perf_hooks');
const {chromium} = require('playwright');

const address = (process.env.LAB_URL || 'http://127.0.0.1:18103/model-lab/').replace(/\/?$/, '/');
const executable = process.env.BROWSER_PATH || '/usr/bin/chromium';

async function checkText(locator, expected) {
  await locator.waitFor({timeout:30000});
  assert.match(await locator.innerText(),expected);
}
async function required(locator, message) {
  await locator.first().waitFor({state:'attached',timeout:15000}).catch(()=>{});
  assert(await locator.count() > 0,message);
}

async function check(browser,width) {
  const context=await browser.newContext({viewport:{width,height:890}});
  const page=await context.newPage();
  const issues=[],writes=[],shown=[];
  page.on('pageerror',(error)=>issues.push(error.message));
  page.on('request',(request)=>{if(request.method()!=='GET')writes.push(request.method());});
  page.on('response',(r)=>{if(r.status()>=400 && r.url().includes('/model-lab/'))issues.push(r.status()+' '+r.url());});
  const run = name=>shown.push(name);
  const link=(name,root=page)=>root.getByRole('link',{name,exact:true});
  const title=page.locator('h1');
  const visit=async (path,pattern)=>{
    const response=await page.goto(new URL(path,address).href,{timeout:35000});
    assert.equal(response.status(),200,path);
    await checkText(title,pattern);
  };
  const dataset=await context.request.get(new URL('archive/index.json',address).href);
  assert.equal(dataset.status(),200);
  const archive=await dataset.json();
  const first=archive.players.find(row=>row.id===1) || archive.players[0];
  const second=archive.players.find(row=>row.id!==first.id&&row.first_points>1&&row.team===first.team);
  const fixture=archive.fixtures.find(row=>row.uuid===first.fixtures[0]);
  const team=archive.teams.find(row=>row.id===first.team);
  assert.equal(archive.coverage.players,674);
  assert.equal(archive.coverage.player_fixtures,4044);

  const start=performance.now();
  await visit('',/Matematisk bibliotek & Model Explorer/);
  const readyTime=Math.round(performance.now()-start);
  assert.match(await page.locator('.kpis').innerText(),/2\.291/);
  assert.equal(await page.locator('.hero a').count(),5);
  await page.getByRole('searchbox',{name:'Søg på tværs af Model Lab'}).fill('xG');
  await page.getByRole('searchbox',{name:'Søg på tværs af Model Lab'}).press('Enter');
  await checkText(title,/Søgning/);
  await page.getByRole('link',{name:/^pm\.xg /}).click();
  await checkText(page.locator('#detail h2'),/^pm\.xg$/);
  await required(page.getByText('Registreret vej til pm.scenarios',{exact:true}),'xG reaches PM');
  await required(page.getByText('Registreret vej til ts.recommended_action',{exact:true}),'xG reaches TS');
  await required(page.getByText(/^Indirekte forbrugere \([1-9]/),'Reverse transitive matches');
  await page.getByText('Udvid grafen trin for trin',{exact:true}).click();
  await page.getByText(/^Udvid pm\.team\.xg$/).first().click();
  await required(page.getByText(/^Udvid pm\.team\.mu$/),'Graph expands to a downstream team input');
  await page.locator('.graph').getByRole('link',{name:'pm.scenarios',exact:true}).first().click();
  await checkText(page.locator('#detail h2'),/^pm\.scenarios$/);
  await page.goBack();
  await checkText(page.locator('#detail h2'),/^pm\.xg$/);
  await page.locator('.graph').getByRole('link',{name:'ts.recommended_action',exact:true}).first().click();
  await checkText(page.locator('#detail h2'),/^ts\.recommended_action$/);
  await page.reload();
  await checkText(page.locator('#detail h2'),/^ts\.recommended_action$/);
  run('A · xG → PM → TS, indgående og udgående graf, delbart link og tilbage');

  await link('Spillere',page.locator('.navigation')).click();
  await checkText(title,/^Spillere$/);
  await page.getByRole('searchbox',{name:'Søg spiller'}).fill(first.name);
  await link(first.name,page.getByRole('region',{name:'Spillerbibliotek'})).click();
  await checkText(title,new RegExp(first.name));
  assert.equal(await page.getByRole('region',{name:'Seksugersprognose'}).locator('tbody tr').count(),6);
  await required(page.getByRole('img',{name:/Fysisk minutfordeling/}),'Minute plot');
  await required(page.getByRole('img',{name:/Empirisk pointfordeling/}),'Point plot');
  run('B · spillerprofil med seks GW og de originale fordelinger');

  const firstForecast=page.getByRole('region',{name:'Seksugersprognose'}).locator('tbody tr').first();
  await firstForecast.locator('td').nth(2).getByRole('link').click();
  await checkText(title,/TS-input · xP/);
  await required(page.getByRole('region',{name:'Numerisk xP-spor'}).getByText(/\/ 400 =/),'Verified numeric reconstruction');
  await link('Åbn matematisk definition').click();
  await checkText(page.locator('#detail h2'),/^ts\.xpts_mean$/);
  await required(page.locator('#detail [data-dependency="weekly.points"]'),'xP has original point vector dependency');
  run('C · arkivværdi → numerisk rekonstruktion → matematisk definition');

  await visit(`?view=compare&left=${first.id}&right=${second.id}`,/^Sammenlign spillere$/);
  await required(page.getByRole('region',{name:'Historisk sammenligning'}).getByText(first.name,{exact:true}),'Comparison contains first player');
  await required(page.getByRole('region',{name:'Historisk sammenligning'}).getByText(second.name,{exact:true}),'Comparison contains second player');
  await page.getByLabel('Sammenlign variabel',{exact:true}).selectOption('minutes');
  await required(page.getByRole('img',{name:/Historiske Officielle minutter/}),'Historical metric selector');
  await page.getByLabel('Vælg prognoseuge',{exact:true}).selectOption(String(archive.origins[0].gws.at(-1)));
  await required(page.getByRole('img',{name:/Pointfordelinger/}),'Compare calibrated source marginals');
  run('D · sammenligning af historik og marginalfordelinger');

  await visit(`teams/?id=${team.id}`,new RegExp(team.name));
  await required(page.getByRole('img',{name:/Inklusive målintensiteter/}),'Club intensities');
  await required(page.getByRole('region',{name:'Fordeling over formationer'}),'Archive team formation distribution');
  await required(page.getByRole('region',{name:'Officielle slutresultater'}),'Club history');
  await required(page.getByRole('region',{name:'Arkiveret fælles opstilling'}),'Archived expected XI');
  run('E · holdprofil, formation, forventet XI og intensiteter');

  await visit(`matches/?id=${fixture.id}`,/ – /);
  assert.equal(await page.getByLabel('Prognoseorigin',{exact:true}).inputValue(),archive.origins[0].id);
  await page.getByRole('spinbutton',{name:'Draw-indeks'}).fill(String(archive.coverage.draws-1));
  const paired=page.getByRole('region',{name:`Fælles minut- og pointtræk ${archive.coverage.draws-1}`});
  const pair=paired.locator('tr').filter({hasText:first.name}).first();
  const batch=await (await context.request.get(new URL(`archive/matches/${fixture.id}.json`,address).href)).json();
  const row=batch.players.find(p=>p.id===first.id);
  assert.equal(await pair.locator('td').nth(2).innerText(),String(row.minutes.at(-1)));
  assert.equal(await pair.locator('td').nth(3).innerText(),String(row.points.at(-1)));
  await required(page.getByRole('img',{name:/Pointpar i samme kamp/}),'Aligned scatterplot');
  await page.getByText(/^Empirisk korrelationsmatrix/).click();
  await required(page.getByRole('region',{name:'Empiriske korrelationer fra fælles draws'}),'Correlation matrix');
  await required(page.getByRole('region',{name:'Målhændelser summeret over de fælles draws'}),'Archived events');
  run('F · fælles draw 399, arkiverede måltal, scatter og korrelationsmatrix');

  await visit('models/',/^Model Explorer$/);
  const modelHref=async (id,pattern)=>{
    await page.locator(`a.card[href*="id=${id}"]`).click();
    await checkText(title,pattern);
    await page.locator('.stage-track a').first().click();
    await required(page.getByText(/^Grundvariable og funktioner \(/),'Model stage inputs');
  };
  await modelHref('mm.b.unified',/^MM B$/);
  await visit('models/',/^Model Explorer$/);
  await modelHref('pm.b.vfinal',/PM vFinal/);
  await visit('models/',/^Model Explorer$/);
  await modelHref('ts.b.v4_1',/TS v4\.1/);
  await visit('models/?id=ts.b.tc',/Triple Captain/);
  await required(page.locator('.notice').getByText(/BLOCKED.*full-half/),'TC archive blocker visible');
  run('G · modelprofiler, stadier, inputdefinitioner og TC-grænse');

  await visit('library/?var=unknown.physical_to_fpl_clock',/^Variabler$/);
  await checkText(page.locator('#detail h2'),/unknown\.physical_to_fpl_clock/);
  await required(page.getByText('Kilde ukendt',{exact:true}),'Unknown source status');
  await required(page.getByText('Semantik · BLOCKED',{exact:true}),'Unavailable semantics');
  await required(page.locator('#detail .notice').getByText(/Numeriske værdier er utilgængelige/),'No invented unknown values');
  await visit('data/?id=observations',/Officielle spiller/);
  await page.getByLabel('Felt',{exact:true}).selectOption('xg');
  await required(page.getByRole('region',{name:'Officielle spiller–kamp-observationer'}),'Real projected history table');
  await page.getByRole('searchbox',{name:'Søg i datasæt'}).fill('værdi-der-ikke-findes');
  await required(page.getByText('Ingen poster matcher søgningen.',{exact:true}),'Filtered empty dataset');
  run('I · ukendt felt, manglende værdier og faktisk datasætfilter');

  await visit('mm/',/MM · Minutter/);
  await visit('pm/',/PM · Point/);
  await visit('ts/',/TS · Transfers/);
  await visit('library/?var=math.power_discount',/Variabler/);
  await page.locator('#detail math').waitFor();
  await required(page.getByRole('img',{name:/Diskonteringsfunktion/}),'Evaluation of verified mathematical function');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  const traffic=await page.evaluate(()=>performance.getEntriesByType('resource').filter(n=>n.name.includes('/model-lab/'))
    .map(n=>({file:new URL(n.name).pathname.split('/').at(-1),bytes:n.transferSize,ms:Math.round(n.duration)})));
  run('J · matematik, grafer, responsive ruter og indlæsning');

  assert.deepEqual(issues,[],'Browser requests and runtime');
  assert.deepEqual(writes,[],'Read-only browser');
  console.log(JSON.stringify({width,readyTimeMs:readyTime,traffic,passed:shown}));
  await context.close();
}

async function synthetic(browser) {
  const url=process.env.LAB_SYNTHETIC_URL || address;
  const page=await browser.newPage();
  if(!process.env.LAB_SYNTHETIC_URL) {
    // The deployed code gets the extra definition only inside this browser.
    // The site's archive and catalogue are left untouched.
    await page.route('**/library.json*',async(route)=>{
      const response=await route.fetch();const library=await response.json();
      const template=library.variables.find(v=>v.id==='math.power_discount');
      library.variables.push({...template,id:'lab.synthetic_visibility_probe',meaning:'Syntetisk accepttestdefinition',
        semantic_status:'NOT TESTED',semantic_check:null,lifecycle:'experimental',direct_dependencies:[],indirect_dependencies:[]});
      library.statistics.variables++;
      await route.fulfill({response,json:library});
    });
  }
  await page.goto(new URL('library/?q=synthetic_visibility_probe',url).href);
  await checkText(page.locator('#detail h2'),/lab\.synthetic_visibility_probe/);
  await required(page.locator('#detail').getByText('Semantik · NOT TESTED',{exact:true}),'No invented semantic proof');
  await page.getByText('Filtrér efter enhed, model, stadie og status',{exact:true}).click();
  assert(await page.locator('[data-filter=lifecycle]').locator('option[value=experimental]').count());
  await page.getByRole('searchbox',{name:'Søg på tværs af Model Lab'}).fill('synthetic_visibility_probe');
  await page.getByRole('searchbox',{name:'Søg på tværs af Model Lab'}).press('Enter');
  await required(page.getByRole('link',{name:/^lab\.synthetic_visibility_probe /}),'Synthetic definition appears globally');
  console.log('H · browservisning opdateret fra katalogdata alene');
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {for(const width of [1440,390]) await check(browser,width); await synthetic(browser);}
  finally {await browser.close();}
})().catch((error)=>{console.error(error.stack||error.message);process.exitCode=1;});
