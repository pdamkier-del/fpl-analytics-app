/* Generate the static routes with shared assets and inert build-time MathML. */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const katex = require('katex');

const [input, directory] = process.argv.slice(2);
const library = JSON.parse(fs.readFileSync(input, 'utf8'));
const audit = JSON.parse(fs.readFileSync(path.join(__dirname, '../PHASE_1C_AUDIT.json'), 'utf8'));
const evidence = new Map(audit.field_and_dependency_coverage.definitions.map(([id,status,reason]) => [id,{status,reason}]));
for (const variable of library.variables) {
  variable.semantic_evidence = evidence.get(variable.id) || {status:'NOT TESTED',reason:'No matching audit row'};
  if (variable.latex) {
    variable.mathml = katex.renderToString(variable.latex, {
      output: 'mathml', throwOnError: true, trust: false, strict: 'error',
    });
  }
}
fs.mkdirSync(directory, {recursive: true});
const template = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
for (const scope of ['all', 'mm', 'pm', 'ts']) {
  const target = scope === 'all' ? directory : path.join(directory, scope);
  fs.mkdirSync(target, {recursive: true});
  const html = template.replaceAll('@@SCOPE@@', scope).replaceAll('@@ROOT@@', scope === 'all' ? './' : '../');
  fs.writeFileSync(path.join(target, 'index.html'), html);
}
for (const name of ['lab.css', 'lab.js']) fs.copyFileSync(path.join(__dirname, name), path.join(directory, name));
fs.writeFileSync(path.join(directory, 'library.json'), JSON.stringify(library) + '\n');
