/* Add inert MathML to the public JSON at build time. */
'use strict';
const fs = require('node:fs');
const katex = require('katex');

const [input, output] = process.argv.slice(2);
const library = JSON.parse(fs.readFileSync(input, 'utf8'));
for (const variable of library.variables) {
  if (variable.latex) {
    variable.mathml = katex.renderToString(variable.latex, {
      output: 'mathml',
      throwOnError: true,
      trust: false,
      strict: 'error',
    });
  }
}
fs.writeFileSync(output, JSON.stringify(library) + '\n');
