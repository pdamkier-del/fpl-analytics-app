'use strict';

// Local calculations on archived marginals and the registered TS weight.
const FormulaAnalysis = (() => {
  const sum = values => values.reduce((total, value) => total + value, 0);
  const mean = values => sum(values) / values.length;
  const minuteMeasure = {
    xmins: minute => minute,
    p60: minute => Number(minute >= 60),
    p90: minute => Number(minute === 90),
  };

  function minutes(pmf, metric, donor, targets) {
    if (!Array.isArray(pmf) || pmf.length !== 91 || pmf.some(p => !Number.isFinite(p) || p < 0) ||
        Math.abs(sum(pmf) - 1) > 1e-8 || !Object.hasOwn(minuteMeasure, metric))
      throw new Error('Den arkiverede minutfordeling er ugyldig.');
    const positions = [donor, ...targets];
    if (new Set(positions).size !== positions.length || positions.some(m => !Number.isInteger(m) || m < 0 || m > 90))
      throw new Error('Vælg forskellige minutudfald fra 0 til 90.');
    const measure = minuteMeasure[metric];
    const baseline = sum(pmf.map((mass, minute) => mass * measure(minute)));
    const slopes = targets.map(minute => measure(minute) - measure(donor));
    const available = pmf[donor];
    function at(...mass) {
      if (mass.length !== targets.length || mass.some(p => !Number.isFinite(p) || p < 0) || sum(mass) > available + 1e-12)
        return null;
      return baseline + sum(mass.map((p, index) => p * slopes[index]));
    }
    return {baseline, available, slopes, at};
  }

  function points(minutes, points) {
    if (!minutes.length || minutes.length !== points.length ||
        minutes.some(value => !Number.isFinite(value) || value < 0) || points.some(value => !Number.isFinite(value)))
      throw new Error('Der mangler ordnede og fælles minut- og pointtræk.');
    return {baseline:mean(points), played:mean(minutes.map(value => Number(value > 0))),
      candidate:points.map((value, index) => value + Number(minutes[index] > 0))};
  }

  function weights(rho, reference) {
    const compiled = BuilderMath.compile(BuilderMath.parse('rho^k'), {rho}, {rho:{}});
    const values = compiled.weights;
    if (reference.length !== values.length) throw new Error('Referencehorisonten er ikke seks gameweeks.');
    return {values, deltas:values.map((value, k) => value - reference[k]),
      derivatives:values.map((_, k) => k === 0 ? 0 : k * rho ** (k - 1)),
      elasticities:values.map((value, k) => rho > 0 && value > 0 ? k : null)};
  }

  function interval(draws) {
    const ordered = [...draws].sort((a,b) => a - b);
    return [.05,.5,.95].map(q => ordered[Math.floor(q * (ordered.length - 1))]);
  }

  return {minutes, points, weights, interval, mean};
})();
if (typeof module !== 'undefined') module.exports = FormulaAnalysis;
