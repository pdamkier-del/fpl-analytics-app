"""Exploratory one-parameter score curves; never fits or selects a model."""
from math import isfinite
from model_lab.experiments.compare import sufficient_coverage, summarize


def _number(x):
    if type(x) not in (int, float) or not isfinite(x):
        raise ValueError('Expected finite numeric value')
    return x


def score_curve(pairs_by_candidate, *, parameter, reference_value, candidate_values,
                metric, minimum_coverage, aggregation='micro'):
    """Use a single common cohort and predeclared numeric sweep.

    Call only after all planned arms complete and upstream verifies their
    actual manifests differ solely in the specified parameter. Caller owns
    the preregistered coverage threshold and authenticated evaluation.
    Secants describe the tested grid, not a derivative or uncertainty bound.
    """
    if type(parameter) is not str or not parameter.strip():
        raise ValueError('Expected parameter name')
    ref = _number(reference_value)
    threshold = _number(minimum_coverage)
    if not 0 < threshold <= 1:
        raise ValueError('Coverage threshold must be in (0, 1]')
    if type(candidate_values) is not dict or type(pairs_by_candidate) is not dict:
        raise ValueError('Expected candidate mappings')
    if not 1 <= len(candidate_values) <= 11 or candidate_values.keys() != pairs_by_candidate.keys():
        raise ValueError('Expected all planned arms, at most eleven plus reference')
    xs = [ref, *(_number(x) for x in candidate_values.values())]
    if len(set(xs)) != len(xs):
        raise ValueError('Duplicate parameter value')
    summary = summarize(pairs_by_candidate, metric=metric, aggregation=aggregation)
    base = summary['reference']
    adequate = sufficient_coverage(summary,threshold) and base is not None
    result = {'parameter': parameter, 'reference_value': ref, 'minimum_coverage': threshold,
              'summary': summary, 'status': 'descriptive' if adequate else 'insufficient_coverage',
              'points': [], 'secants': [], 'reference_secants': {}}
    if not adequate:
        return result
    points = [{'candidate': None, 'value': ref, 'score': base, 'delta': 0.0}]
    for name, x in candidate_values.items():
        c = summary['candidates'][name]
        points.append({'candidate': name, 'value': x, 'score': c['score'], 'delta': c['delta']})
    points.sort(key=lambda p: p['value'])
    for a, b in zip(points, points[1:]):
        dx = _number(b['value'] - a['value'])
        slope = _number((b['score'] - a['score']) / dx)
        segment = {'left': a['value'], 'right': b['value'], 'slope': slope}
        result['secants'].append(segment)
        if b['candidate'] is None:
            result['reference_secants']['left'] = slope
        if a['candidate'] is None:
            result['reference_secants']['right'] = slope
    result['points'] = points
    return result
