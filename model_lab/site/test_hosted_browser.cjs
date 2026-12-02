'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require('playwright');

const origin = 'https://pdamkier-del.github.io';
const site = origin+'/model-lab/';
const [root, api, first, second] = process.argv.slice(2);

async function browserContext(browser,width,token) {
  const context=await browser.newContext({viewport:{width,height:900}});
  await context.route(origin+'/model-lab/**',async route=>{
    let name=new URL(route.request().url()).pathname.slice('/model-lab/'.length);
    if(!name||name.endsWith('/'))name+='index.html';
    const type={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json'}[path.extname(name)];
    await route.fulfill({body:await fs.readFile(path.join(root,name)),contentType:type||'application/octet-stream'});
  });
  await context.route('https://model-lab-test.onrender.com/model-lab-runner/v1/**',async route=>{
    const response=await route.fetch({url:api+new URL(route.request().url()).pathname});
    await route.fulfill({response});
  });
  const page=await context.newPage();
  await page.goto(site+'builder/');
  await page.getByText('Forskeradgang til beregning',{exact:true}).click();
  await page.getByLabel('Forskeradgangsnøgle').fill(token);
  await page.getByRole('button',{name:'Forbind forskerarkiv',exact:true}).click();
  await page.getByRole('button',{name:'Log af forskerarkivet',exact:true}).waitFor();
  await page.getByLabel('Funktion w(k)').waitFor();
  return {context,page};
}

async function main(){
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
  try{
    const desktop=await browserContext(browser,1440,first), page=desktop.page;
    await page.getByLabel('Godkendt funktion eller egen kombination').selectOption('blend');
    await page.getByLabel('Parameterværdi').nth(0).fill('.1');
    await page.getByLabel('Parameterværdi').nth(2).fill('40');
    await page.getByRole('button',{name:'Anvend funktionen på TS',exact:true}).click();
    await page.getByRole('button',{name:'Kør beregning',exact:true}).click();
    await page.getByText('Beregning gennemført · signatur verificeret.',{exact:true}).waitFor({timeout:180000});
    await page.getByText('Versioner og reference',{exact:true}).click();
    await page.getByRole('button',{name:'Gem ny version',exact:true}).click();
    await page.getByText('Konfigurationen er gemt i forskerarkivet.',{exact:true}).waitFor();
    await desktop.context.close();

    const mobile=await browserContext(browser,390,first);
    await mobile.page.getByText('Versioner og reference',{exact:true}).click();
    await mobile.page.getByLabel('Gemt modelversion').selectOption('1');
    assert.equal(await mobile.page.getByLabel('Parameterværdi').first().inputValue(),'0.1');
    assert.equal(await mobile.page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await mobile.context.close();

    const other=await browserContext(browser,390,second);
    await other.page.getByText('Versioner og reference',{exact:true}).click();
    assert.equal(await other.page.getByLabel('Gemt modelversion').locator('option').count(),1);
    await other.context.close();
  }finally{await browser.close();}
}

main().catch(error=>{console.error(error.stack);process.exitCode=1;});
