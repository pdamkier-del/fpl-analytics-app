"""Descriptive factorial and ablation contrasts on a frozen common cohort."""
from math import isfinite
from model_lab.experiments.compare import sufficient_coverage, summarize


def _compare(pairs, arms, metric, aggregation, minimum_coverage):
    if (type(minimum_coverage) not in (int, float) or
            not isfinite(minimum_coverage) or not 0 < minimum_coverage <= 1):
        raise ValueError('Invalid coverage threshold')
    if type(pairs) is not dict or set(pairs) != set(arms) or len(arms) != len(set(arms)):
        raise ValueError('Every planned distinct arm is required')
    s = summarize(pairs, metric=metric, aggregation=aggregation)
    ok = sufficient_coverage(s,minimum_coverage) and s['reference'] is not None
    return {'status': 'descriptive' if ok else 'insufficient_coverage',
            'minimum_coverage': minimum_coverage, 'summary': s, 'contrasts': None}


def factorial(pairs, *, a, b, both, factors, metric, minimum_coverage, aggregation='micro'):
    """2x2 design: reference=(0,0), a=(1,0), b=(0,1), both=(1,1).

    Caller must verify manifests, fixed levels and all four actual runs.
    Interaction is a contrast on the selected score scale, not causal proof.
    """
    if (type(factors) not in (list, tuple) or len(factors) != 2 or
            any(type(f) is not str or not f.strip() for f in factors) or factors[0] == factors[1]):
        raise ValueError('Expected two distinct named factors')
    out = _compare(pairs, (a, b, both), metric, aggregation, minimum_coverage)
    out['factors'] = list(factors)
    out['arms'] = {'10': a, '01': b, '11': both}
    if out['status'] == 'descriptive':
        s = out['summary']
        da, db, dab = (s['candidates'][k]['delta'] for k in (a, b, both))
        contrasts = {'a_at_b0': da, 'a_at_b1': dab-db, 'b_at_a0': db,
                     'b_at_a1': dab-da, 'interaction': dab-da-db,
                     'joint_change': dab}
        if not all(isfinite(x) for x in contrasts.values()):
            raise ValueError('Nonfinite contrast')
        out['contrasts'] = contrasts
    return out


def ablation(pairs, *, removed_terms, metric, minimum_coverage, aggregation='micro'):
    """Full reference vs independently removed single terms; no automatic removal.

    Caller verifies term removal, whether refitting is necessary, and frozen
    inputs, splits and actual manifests. Not valid for unlike TS objectives.
    """
    if (type(removed_terms) is not dict or not 1 <= len(removed_terms) <= 11 or
            any(type(t) is not str or not t.strip() for t in removed_terms.values()) or
            len(set(removed_terms.values())) != len(removed_terms)):
        raise ValueError('Expected distinct single-term ablations')
    out = _compare(pairs, tuple(removed_terms), metric, aggregation, minimum_coverage)
    out['removed_terms'] = dict(removed_terms)
    if out['status'] == 'descriptive':
        out['contrasts'] = {term: out['summary']['candidates'][arm]['delta']
                            for arm, term in removed_terms.items()}
    return out


def factorial_cells(cells, levels):
    """Check exact 2x2 configurations prior to any operator authorization."""
    if (type(levels) is not dict or len(levels)!=2 or
            any(not isinstance(key,str) or not key or not isinstance(values,(list,tuple)) or
                len(values)!=2 or values[0]==values[1] for key,values in levels.items()) or
            type(cells) is not dict or set(cells)!={'00','10','01','11'}):
        raise ValueError('Expected two distinct axes and all four cells')
    axes=list(levels)
    reference=cells['00']
    if not isinstance(reference,dict) or not set(axes)<=reference.keys():
        raise ValueError('Unknown factorial parameter')
    invariant={k:v for k,v in reference.items() if k not in axes}
    for key,actual in cells.items():
        required={**invariant,**{axis:levels[axis][int(key[i])] for i,axis in enumerate(axes)}}
        if actual!=required:
            raise ValueError('Factorial cell changes a fixed parameter or misses its declared level')
    return {'axes':axes,'cells':['00','10','01','11']}
