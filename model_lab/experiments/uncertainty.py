"""Exploratory paired moving-block bootstrap over ordered forecast origins."""
from math import ceil, isfinite, sqrt
from random import Random
from statistics import mean
from model_lab.experiments.compare import summarize


def _quantile(xs, p):
    z = (len(xs)-1)*p
    i = int(z)
    return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(z-i)


def intervals(pairs, *, metric, origin_order, block, seed, minimum_coverage,
              aggregation='macro_origin', draws=2000, alpha=.05):
    """Same sampled origin blocks for all arms; approximate marginal intervals.

    Origin order must be a verified consecutive schedule, not lexical order.
    Caller authenticates rows, scope, chronology, splits, and planned arms.
    Noncircular overlapping blocks, last block truncated; edge weights differ.
    No automatic significance or winner, no registered-trial replacement.
    """
    if (type(origin_order) not in (list, tuple) or not origin_order or
            any(type(o) is not str or not o for o in origin_order) or len(set(origin_order)) != len(origin_order)):
        raise ValueError('Expected unique ordered origins')
    if type(block) is not int or not 1 <= block <= 12 or type(seed) is not int:
        raise ValueError('Invalid block or seed')
    if type(draws) is not int or not 1000 <= draws <= 10000:
        raise ValueError('Invalid bootstrap budget')
    for x in (alpha, minimum_coverage):
        if type(x) not in (int,float) or not isfinite(x) or not 0 < x <= 1:
            raise ValueError('Invalid interval or coverage policy')
    if not .01 <= alpha <= .2:
        raise ValueError('Unsupported alpha')
    s = summarize(pairs, metric=metric, aggregation=aggregation)
    refrows = next(iter(pairs.values()))
    if {r['key'][1] for r in refrows} != set(origin_order):
        raise ValueError('Origin order must include every reference origin')
    eligible = {tuple(r['key']): r['reference'] for r in refrows if r['reference'] is not None}
    works = {a:{tuple(r['key']):r['working'] for r in rows if r['reason'] is None} for a,rows in pairs.items()}
    common = sorted(set(eligible).intersection(*(set(w) for w in works.values())))
    groups = {o:[k for k in common if k[1]==o] for o in origin_order}
    totals = {o:sum(k[1]==o for k in eligible) for o in origin_order}
    coverage = {o:len(groups[o])/totals[o] if totals[o] else None for o in origin_order}
    out = {'summary':s,'origin_coverage':coverage,'block':block,'seed':seed,'draws':draws,'alpha':alpha,
           'status':'exploratory','intervals':{},'method':'paired_non_circular_moving_block_percentile_marginal'}
    if any(v is None or v < minimum_coverage for v in coverage.values()):
        out['status']='insufficient_coverage'; return out
    n = len(origin_order)
    if n < max(12,4*block):
        out['status']='insufficient_origins'; return out
    sizes = [len(groups[o]) for o in origin_order]
    def origin_means(v):
        return [mean(v[k] for k in groups[o]) for o in origin_order]
    ref = origin_means(eligible)
    arm_means = {a:origin_means(v) for a,v in works.items()}
    def score(v, ix):
        if aggregation == 'macro_origin':
            return mean(sqrt(v[i]) if metric=='rmse' else v[i] for i in ix)
        q = sum(v[i]*sizes[i] for i in ix)/sum(sizes[i] for i in ix)
        return sqrt(q) if metric=='rmse' else q
    rng = Random(seed)
    samples = {a:[] for a in works}
    for _ in range(draws):
        ix = []
        for _ in range(ceil(n/block)):
            j = rng.randrange(n-block+1)
            ix.extend(range(j,j+block))
        ix = ix[:n]
        baseline = score(ref, ix)
        for a,v in arm_means.items():
            d = score(v, ix)-baseline
            if not isfinite(d): raise ValueError('Nonfinite bootstrap delta')
            samples[a].append(d)
    for a,v in samples.items():
        v.sort()
        out['intervals'][a] = {'delta':s['candidates'][a]['delta'],
                               'lower':_quantile(v,alpha/2),'upper':_quantile(v,1-alpha/2)}
    return out
