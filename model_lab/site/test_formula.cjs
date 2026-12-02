'use strict';

const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {address,executable,routeNetwork}=require('./test.cjs');
global.BuilderMath=require('./builder_math.js');
const math=require('./formula-analysis.js');

function arithmetic() {
  const pmf=Array(91).fill(0);pmf[0]=.4;pmf[30]=.2;pmf[90]=.4;
  const expected=math.minutes(pmf,'xmins',0,[30,60]);
  assert.equal(expected.baseline,42);
  assert.equal(expected.at(.1,.2),57);
  assert.equal(expected.at(.1,.31),null);
  assert.equal(expected.at(-.1,.2),null);
  assert.throws(()=>math.minutes(pmf,'xmins',0,[0,60]),/forskellige/);
  assert.throws(()=>math.minutes([...pmf.slice(0,-1),.5],'xmins',0,[60]),/ugyldig/);
  assert.equal(math.minutes(pmf,'p60',30,[90]).at(.1),.5);
  assert.deepEqual(math.points([0,1,30],[2,1,-1]).candidate,[2,2,0]);
  const ts=math.weights(.5,[1,.6,.36,.216,.1296,.07776]);
  assert.deepEqual(ts.values,[1,.5,.25,.125,.0625,.03125]);
  assert.deepEqual(ts.derivatives,[0,1,1,.75,.5,.3125]);
  assert.deepEqual(ts.elasticities,[0,1,2,3,4,5]);
  assert.equal(math.weights(0,[1,.6,.36,.216,.1296,.07776]).elasticities[1],null);
  assert.throws(()=>math.weights(1.05,[1,.6,.36,.216,.1296,.07776]),/intervallet/);
}

async function run(browser,width) {
  const context=await browser.newContext({viewport:{width,height:900}});
  await routeNetwork(context,address);
  const page=await context.newPage();
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  const choose=label=>page.getByRole('navigation',{name:'Vælg model'}).getByRole('link',{name:label,exact:true}).click();
  const lens=label=>page.getByRole('navigation',{name:'Analytisk perspektiv'}).getByRole('link',{name:label,exact:true}).click();
  try {
    await page.goto(address);
    await page.getByRole('heading',{name:'Minutmodel',exact:true}).waitFor();
    const nav=page.getByRole('navigation',{name:'Primær navigation'});
    assert.deepEqual(await nav.getByRole('link').allTextContents(),['Modeller','Eksperimenter','Matematisk bibliotek','Forskningslogbog']);
    const mass=page.getByLabel('Flytning (procentpoint)');
    await mass.fill(String(Number(await mass.getAttribute('max'))/2));
    await page.getByText('Forhåndsvisning på den arkiverede marginal · masse bevaret.',{exact:true}).waitFor();
    const ribbon=page.getByRole('region',{name:'Fast formelvisning'});
    assert.equal(await ribbon.locator('math').count(),1);
    if(width<760) await page.getByText('Formelhierarki',{exact:true}).click();
    const originalFormula=await ribbon.locator('math').textContent();
    const root=page.getByLabel('Fold afhængigheder ud for Forventede minutter').first();
    await root.click();
    await page.locator('.formula-branches').getByRole('link',{name:'Minutfordeling',exact:true}).first().click();
    await page.getByRole('heading',{name:'Minutfordeling',exact:true}).waitFor();
    assert.ok((await ribbon.locator('math').allTextContents()).some(content=>content!==originalFormula));
    await page.getByLabel('Flytning (procentpoint)').waitFor();
    await page.getByText('Todimensionel variation og konturer',{exact:true}).click();
    await page.getByRole('img',{name:/Grå felter kræver mere masse/}).waitFor();
    await page.getByRole('link',{name:'Åbn kontrolleret ændring af startervarighed'}).click();
    await page.getByRole('heading',{name:/Prognosesammenligning/}).waitFor();
    assert.equal(new URL(page.url()).searchParams.get('lens'),'effect');
    assert.equal(JSON.parse(new URL(page.url()).searchParams.get('ws')).intervention.kind,'mm');
    await lens('Statistisk kvalitet');
    await page.getByLabel('Målemetode').selectOption('brier');
    await choose('PM');
    await page.getByText('Diskret forskel',{exact:true}).waitFor();
    await page.getByText('Dekomponering af arkiverede point',{exact:true}).click();
    await page.getByRole('region',{name:'PM-pointkomponenter'}).waitFor();
    await choose('TS');
    await page.getByLabel('Kandidatens tidsvægt ρ').fill('.81');
    await page.getByRole('link',{name:'Anvend ρ i funktion og plan'}).click();
    await page.getByLabel('Parameterværdi').waitFor();
    assert.equal(await page.getByLabel('Parameterværdi').inputValue(),'0.81');
    await choose('Samlet system');
    assert.equal(await ribbon.locator('.formula-chain math').count(),3);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    if(process.env.LAB_SCREENSHOTS) await page.screenshot({path:`${process.env.LAB_SCREENSHOTS}/formula-${width}.png`});
    await nav.getByRole('link',{name:'Matematisk bibliotek',exact:true}).click();
    await page.getByRole('heading',{name:'Variabler',exact:true}).waitFor();
    await nav.getByRole('link',{name:'Eksperimenter',exact:true}).click();
    await page.getByRole('heading',{name:'Eksperimenter',exact:true}).waitFor();
    await nav.getByRole('link',{name:'Forskningslogbog',exact:true}).click();
    await page.getByRole('heading',{name:'Forskningslogbog',exact:true}).waitFor();
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({width,analyticTools:true,formulaVersions:true,system:true,publicResearchSections:true}));
  } finally {await context.close();}
}

async function main(){
  arithmetic();
  if(process.argv.includes('--math-only')) return;
  const browser=await chromium.launch({executablePath:executable,args:['--no-sandbox']});
  try {for(const width of [1440,390]) await run(browser,width);} finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
