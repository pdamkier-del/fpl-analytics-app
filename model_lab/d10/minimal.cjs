// Use only the pinned PR91 source. Expose private helpers in memory, leaving
// the original evaluator and its arithmetic intact.
'use strict';
const fs = require('node:fs');
const crypto = require('node:crypto');
const source = fs.readFileSync(process.argv[2], 'utf8');
if (crypto.createHash('sha256').update(source).digest('hex') !==
    '22fd85571dcdfb5955a4f8f0962da3cfdccd9f17933657054b0b436f1abccbb1')
  throw Error('Expected PR91 minimal-mm.js');
const calibration = source.match(/const calibrated=.*;/)[0];
const exposed = source.replace('return {schema,day,key,', `
  function target(pmf, trained, shrink) {
    const population = probabilities(trained.population, trained.start);
    ${calibration}
    return calibrated(probabilities(pmf, trained.start), shrink);
  }
  return {training, target, schema,day,key,`);
const mm = require('node:vm').runInNewContext(exposed + '\nMinimalMM;', {});
const {rows, freeze, cutoff, frozen, mode} = JSON.parse(fs.readFileSync(0, 'utf8'));
mm.checkRows(rows);
if (mode === 'freeze') {
  if (rows.some(r => r.known >= freeze)) throw Error('Late fit row');
  const fit = mm.evaluate(rows);
  const trained = mm.training(rows, fit.ranges);
  process.stdout.write(JSON.stringify({fit, trained}));
  return;
}
if (mode !== 'predict' || freeze > cutoff || rows.some(r => r.known >= cutoff))
  throw Error('Invalid prediction request');
const histories = new Map();
for (const row of rows) {
  if (!histories.has(row.player)) histories.set(row.player, []);
  histories.get(row.player).push(row);
}
const forecasts = {};
for (const [player, history] of histories) {
  history.sort((a,b) => b.kickoff-a.kickoff || mm.key(b).localeCompare(mm.key(a)));
  forecasts[player] = {};
  for (const [arm, {parameter, shrink}] of Object.entries(frozen.fit.results)) {
    const {mean, pmf} = mm.prediction(arm, parameter, history, true);
    const p = mm.target(pmf, frozen.trained, shrink);
    forecasts[player][arm] = {mean, pmf: Array.from(pmf), p};
  }
}
process.stdout.write(JSON.stringify(forecasts));
