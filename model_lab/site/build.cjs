/* Build the read-only Pages Explorer from the checked catalogue and archives. */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const katex = require('katex');

const [input, directory, dataDirectory] = process.argv.slice(2);
if (!input || !directory || !dataDirectory) throw new Error('Usage: build.cjs <catalogue.json> <site directory> <exported data directory>');
const hosted = process.env.LAB_HOSTED_API || '';
const design = process.env.LAB_DESIGN_PREVIEW === '1';
const dataFolder = process.env.LAB_DATA_DIRECTORY;
if(dataFolder&&!design) throw new Error('Data Laboratory is only built into the separate model preview');
if (hosted && !/^https:\/\/[a-z0-9][a-z0-9-]*\.onrender\.com$/.test(hosted)) throw new Error('Invalid configured hosted runner');
const library = JSON.parse(fs.readFileSync(input, 'utf8'));
const audit = JSON.parse(fs.readFileSync(path.join(__dirname, '../PHASE_1C_AUDIT.json'), 'utf8'));
const evidence = new Map(audit.field_and_dependency_coverage.definitions.map(([id, status, check]) => [id, {status, check}]));
const ids = new Set(library.variables.map((row) => row.id));
const data = JSON.parse(fs.readFileSync(path.join(dataDirectory, 'index.json'), 'utf8'));
for (const fields of Object.values(data.fields)) {
  for (const field of Object.values(fields)) {
    if (!ids.has(field.definition)) throw new Error('Unresolved numeric definition ' + field.definition);
  }
}
for (const variable of library.variables) {
  const proof = evidence.get(variable.id);
  variable.semantic_status = proof?.status || 'NOT TESTED';
  variable.semantic_check = proof?.check || null;
  if (variable.latex) {
    variable.mathml = katex.renderToString(variable.latex, {
      output: 'mathml', throwOnError: true, trust: false, strict: 'error',
    });
  }
}
library.audit = {checks: audit.checks, counts: audit.field_and_dependency_coverage.counts,
  ports: audit.ports, decision: audit.decision, revision: audit.base_audit_revision};
library.site_source = process.env.LAB_SOURCE_REVISION || null;
const version = createHash('sha256');
const scripts = ['lab.css','lab.js','plots.js','local_runner.js','workspace.js','builder_math.js','builder.js','experiment_contracts.js','experiments.js'];
const designFiles=['formula.css','formula-analysis.js','formula-workspace.js'];
if(design) scripts.push(...designFiles);
const dataScripts=['minimal-mm.js','data-lab.js'];
const dataFiles=['registry.json','report.json'];
if(dataFolder){
  scripts.push(...dataScripts,'data-lab-worker.js','mm-generator.js');
  for(const name of dataFiles) version.update(fs.readFileSync(path.join(dataFolder,name)));
}
for (const name of scripts) version.update(fs.readFileSync(path.join(__dirname,name)));
version.update(JSON.stringify(library)).update(JSON.stringify(data)).update(hosted);
const build = version.digest('hex').slice(0,20);

const template = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const nav=design?`<nav class="research-nav" aria-label="Primær navigation">
  <a data-area="models" href="@@ROOT@@?view=formula">Modeller</a>
  <a data-area="experiments" href="@@ROOT@@experiments/">Eksperimenter</a>
  <a data-area="library" href="@@ROOT@@library/">Matematisk bibliotek</a>
  <a data-area="research" href="@@ROOT@@?view=research">Forskningslogbog</a>
</nav>`:'';
const designAssets=design?['<meta name="robots" content="noindex">',...[...designFiles,...(dataFolder?dataScripts:[])].map(name=>name.endsWith('.css')?
  `<link rel="stylesheet" href="@@ROOT@@${name}?v=@@BUILD@@">`:`<script defer src="@@ROOT@@${name}?v=@@BUILD@@"></script>`)].join('\n  '):'';
const routes = {all:'home', mm:'variables', pm:'variables', ts:'variables', library:'variables',
  players:'players', teams:'teams', matches:'matches', data:'data', models:'models',
  workspace:'workspace',builder:'builder',experiments:'experiments',evaluation:'evaluation'};
for (const [scope, view] of Object.entries(routes)) {
  const target = scope === 'all' ? directory : path.join(directory, scope);
  fs.mkdirSync(target, {recursive: true});
  const html = template.replace('@@FORMULA_ASSETS@@',designAssets).replace('@@FORMULA_NAV@@',nav)
    .replace('@@BODY_CLASS@@',design?'formula-design':'')
    .replaceAll('@@SCOPE@@', scope).replaceAll('@@VIEW@@', view)
    .replaceAll('@@ROOT@@', scope === 'all' ? './' : '../').replaceAll('@@BUILD@@',build).replaceAll('@@RUNNER@@',hosted);
  fs.writeFileSync(path.join(target, 'index.html'), html);
}
for (const asset of scripts) fs.copyFileSync(path.join(__dirname, asset), path.join(directory, asset));
fs.cpSync(dataDirectory, path.join(directory,'archive'), {recursive:true});
if(dataFolder){
  const target=path.join(directory,'data-lab');
  fs.mkdirSync(target,{recursive:true});
  for(const name of dataFiles) fs.copyFileSync(path.join(dataFolder,name),path.join(target,name));
}
fs.writeFileSync(path.join(directory, 'library.json'), JSON.stringify(library) + '\n');

function fileInventory(folder, prefix='') {
  const result = [];
  for (const entry of fs.readdirSync(folder,{withFileTypes:true}).sort((a,b) => a.name.localeCompare(b.name))) {
    const relative = prefix+entry.name;
    if (relative === 'publication.json') continue;
    if (entry.isDirectory()) result.push(...fileInventory(path.join(folder,entry.name),relative+'/'));
    else if (entry.isFile()) {
      const bytes = fs.readFileSync(path.join(folder,entry.name));
      result.push([relative,{bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}]);
    } else throw new Error('Unsupported asset ' + relative);
  }
  return result;
}
const manifest = {schema:'fpl.model-lab.site/1.0',source:library.site_source,build,
  forecast_sha256:data.origins[0].sha256,catalogue:library.statistics,archive:data.coverage,
  assets:Object.fromEntries(fileInventory(directory))};
fs.writeFileSync(path.join(directory,'publication.json'), JSON.stringify(manifest) + '\n');
console.log(JSON.stringify({catalogue:library.statistics,archive:data.coverage,assetCount:Object.keys(manifest.assets).length}));
