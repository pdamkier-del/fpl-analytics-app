'use strict';

const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {chromium}=require('playwright');
const folder=process.env.LAB_PREVIEW_ASSETS;
const site=process.env.LAB_URL||'https://pdamkier-del.github.io/fpl-analytics-app/model-lab-preview/';
const credentialFile=process.env.LAB_HOSTED_TOKEN_FILE;
const hypothesis=process.env.LAB_TEST_HYPOTHESIS||'Formelpreview · afgrænset ændring af startervarighed';
const conclusion='Test af den signerede forskningsarbejdsgang. Ingen ændring af den aktive model.';
let credential;

async function main(){
  if(!credentialFile) throw new Error('LAB_HOSTED_TOKEN_FILE is required');
  credential=(await fs.readFile(credentialFile,'utf8')).trim();
  const pinFile=process.env.LAB_BROWSER_TLS_PINS;
  const pins=pinFile?(await fs.readFile(pinFile,'utf8')).trim().split(/\s+/).join(','):null;
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/usr/bin/chromium',args:[
    '--no-sandbox',...(pins?[`--ignore-certificate-errors-spki-list=${pins}`]:[])]});
  try {
    const width=Number(process.env.LAB_HOSTED_TEST_WIDTH)||1440;
    const context=await browser.newContext({viewport:{width,height:940},isMobile:width<500,hasTouch:width<500});
    if(folder){
      const base=new URL(site);
      await context.route(new URL('**',base).href,async route=>{
        let file=new URL(route.request().url()).pathname.slice(base.pathname.length);
        if(!file||file.endsWith('/')) file+='index.html';
        const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json'};
        await route.fulfill({path:path.join(folder,file),contentType:mime[path.extname(file)]||'application/octet-stream'});
      });
    }
    const page=await context.newPage();
    await page.goto(site);
    await page.getByText('Forskeradgang til beregning',{exact:true}).click();
    await page.getByLabel('Forskeradgangsnøgle').fill(credential);
    await page.getByRole('button',{name:'Forbind forskerarkiv'}).click();
    await page.getByRole('button',{name:'Log af forskerarkivet'}).waitFor({timeout:80000});
    if(!process.argv.includes('--read-only')){
      await page.getByRole('link',{name:'Åbn kontrolleret ændring af startervarighed'}).click();
      await page.getByLabel('Hypotese').fill(hypothesis);
      const duration=page.getByLabel('Startvarighed i fysiske minutter');
      await duration.fill('47.375');
      await duration.press('Enter');
      await page.waitForURL(url=>JSON.parse(url.searchParams.get('ws')).intervention.start_minutes_mean===47.375);
      assert.equal(await page.getByLabel('Hypotese').inputValue(),hypothesis);
      const posted=page.waitForResponse(reply=>reply.request().method()==='POST'&&reply.url().endsWith('/model-lab-runner/v1/jobs'));
      await page.getByRole('button',{name:'Kør beregning',exact:true}).click();
      const reply=await posted;
      assert.equal(reply.status(),200);
      const queued=await reply.json();
      assert.ok(['queued','running','complete'].includes(queued.status));
      console.log('Hosted job accepted through formula workspace:',queued.status);
      await page.locator('#workspace-run-status').filter({hasText:/signaturverificeret/}).waitFor({timeout:840000});
      await page.getByLabel('Konklusion').fill(conclusion);
      await page.getByRole('button',{name:'Gem version og konklusion'}).click();
      await page.getByText('Gemt i forskningslogbogen.',{exact:false}).first().waitFor();
    }
    await page.getByRole('navigation',{name:'Primær navigation'}).getByRole('link',{name:'Forskningslogbog'}).click();
    await page.getByText(hypothesis,{exact:true}).first().click();
    await page.getByRole('button',{name:'Verificér signeret resultat',exact:true}).first().click();
    await page.getByText('Verificeret resultat',{exact:true}).first().waitFor();
    await page.getByRole('region',{name:'Seks-GW-plan',exact:true}).first().waitFor();
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    console.log('Signed result, configuration and conclusion reopened from the owner journal');
  } finally {await browser.close();}
}
main().catch(error=>{
  const msg=credential?error.stack.replaceAll(credential,'[REDACTED]'):error.stack;
  console.error(msg);process.exitCode=1;
});
