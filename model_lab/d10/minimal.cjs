// Use PR91's own fitting, calibration and history weights. No synthetic PM draws.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const file = path.resolve(process.argv[2]);
if (crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex') !==
    '22fd85571dcdfb5955a4f8f0962da3cfdccd9f17933657054b0b436f1abccbb1')
  throw Error('Expected PR91 minimal-mm.js');
const mm = require(file);
const {rows, freeze, cutoff} = JSON.parse(fs.readFileSync(0, 'utf8'));
mm.checkRows(rows);
if (freeze > cutoff || rows.some(r => r.known >= cutoff)) throw Error('Future label');
const fit = mm.evaluate(rows.filter(r => r.known < freeze));
const histories = new Map();
for (const row of rows) {
  if (!histories.has(row.player)) histories.set(row.player, []);
  histories.get(row.player).push(row);
}
const forecasts = {};
for (const [player, history] of histories) {
  history.sort((a,b) => b.kickoff-a.kickoff || mm.key(b).localeCompare(mm.key(a)));
  forecasts[player] = {};
  for (const [arm, {parameter}] of Object.entries(fit.results)) {
    const {mean, pmf} = mm.prediction(arm, parameter, history, true);
    forecasts[player][arm] = {mean, pmf: Array.from(pmf)};
  }
}
process.stdout.write(JSON.stringify({fit, forecasts}));
