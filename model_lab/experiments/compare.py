"""Common-cohort experiment summaries from PR83 pair_losses rows.
Exploratory descriptive statistics only; caller verifies source and labels.
"""
from collections import defaultdict
from math import isfinite, sqrt
from statistics import mean


def summarize(pairs_by_candidate, *, metric, aggregation='micro'):
    """Use one intersection across ALL planned successful candidate arms.

    Input: mapping candidate ID -> site.evaluation.pair_losses output.
    Keys are the original nine-field tuple (JSON lists also accepted).
    RMSE consumes mse rows. Macro means equal-origin mean of origin scores.
    Missing rows are never zero-filled. Failed runs belong in the batch log.
    """
    if metric not in ('brier', 'log_loss', 'mae', 'mse', 'rmse', 'bias', 'probability'):
        raise ValueError('Unsupported metric')
    if aggregation not in ('micro', 'macro_origin'):
        raise ValueError('Unsupported aggregation')
    if not isinstance(pairs_by_candidate, dict) or not pairs_by_candidate or len(pairs_by_candidate) > 12:
        raise ValueError('Expected bounded candidate mapping')
    source_metric = 'mse' if metric == 'rmse' else metric
    reference = None
    indexed = {}
    individual = {}
    def loss(v):
        if v is not None and (type(v) not in (int, float) or not isfinite(v) or (metric != 'bias' and v < 0) or (metric == 'probability' and v > 1)):
            raise ValueError('Invalid loss')
        return v
    for name, rows in pairs_by_candidate.items():
        if not isinstance(name, str) or not name:
            raise ValueError('Invalid candidate ID')
        ref, work = {}, {}
        individual[name] = 0
        for row in rows:
            key = tuple(row['key'])
            if len(key) != 9 or not all(isinstance(k, str) and k for k in key) or key[-1] != source_metric:
                raise ValueError('Unexpected scoring key or metric')
            if key in ref:
                raise ValueError('Duplicate scoring key')
            r, w = loss(row['reference']), loss(row['working'])
            individual[name] += int(w is not None)
            ref[key] = r
            if row['reason'] is None:
                if r is None or w is None or not isfinite(w-r) or row['delta'] != w-r:
                    raise ValueError('Inconsistent matched loss')
                work[key] = w
            elif row['delta'] is not None:
                raise ValueError('Unmatched row has a delta')
        if reference is None:
            reference = ref
        elif ref != reference:
            raise ValueError('Reference cohort or losses changed')
        indexed[name] = work
    # Do not pool incompatible targets, units, grains or label revisions.
    scopes = {(k[0], k[4], k[5], k[6], k[7]) for k in reference}
    if len(scopes) > 1:
        raise ValueError('Mixed scoring scope; select a compatible population')
    eligible = {k for k, v in reference.items() if v is not None}
    common = sorted(eligible.intersection(*(set(w) for w in indexed.values())))
    origins = defaultdict(list)
    origin_eligible = {k[1]: 0 for k in reference}
    for key in eligible:
        origin_eligible[key[1]] += 1
    for key in common:
        origins[key[1]].append(key)
    def score(values):
        if not common:
            return None
        def group(keys):
            v = mean(values[k] for k in keys)
            return sqrt(v) if metric == 'rmse' else v
        return group(common) if aggregation == 'micro' else mean(group(keys) for keys in origins.values())
    baseline = score(reference)
    candidates = {}
    for name, work in indexed.items():
        value = score(work)
        candidates[name] = {'score': value, 'delta': None if value is None else value-baseline,
                            'pairwise_n': len(eligible & work.keys()), 'individual_n':individual[name]}
    return {'metric': metric, 'aggregation': aggregation, 'reference': baseline,
            'candidates': candidates, 'eligible': len(eligible), 'common_n': len(common),
            'reference_missing': len(reference)-len(eligible),
            'coverage': len(common)/len(eligible) if eligible else None,
            'origin_counts': {k: len(origins[k]) for k in origin_eligible}, 'origin_eligible': origin_eligible,
            'evidence': 'descriptive_common_cohort'}


def sufficient_coverage(summary, minimum):
    if summary['coverage'] is None or summary['coverage'] < minimum:
        return False
    return all(eligible and summary['origin_counts'][origin]/eligible >= minimum
               for origin,eligible in summary['origin_eligible'].items())


def freeze_common(pairs):
    """Apply the same complete-case mask before narrower numeric/ablation contrasts."""
    keep=set.intersection(*({tuple(row['key']) for row in rows if row['reason'] is None}
                            for rows in pairs.values()))
    return {name:[row if tuple(row['key']) in keep else {**row,'working':None,'delta':None,'reason':'joint_nonmatch'}
                  for row in rows]
            for name,rows in pairs.items()}
