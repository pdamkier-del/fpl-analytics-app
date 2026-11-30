"""Isolated Builder adapter for the frozen TS path search."""
from dataclasses import replace
from math import isfinite, isclose
from unittest.mock import patch

from model_lab.engine.contracts import digest


def plan_weighted(planner, state, meta, origin, gw, config, weights, horizon, *, prepared_trace=None):
    """Use in one isolated worker inside the existing B scoring context.

    Keep candidate generation at the original absolute .6 suffix; change only
    objective and beam weights. Caller authenticates origin/state and result.
    """
    if type(gw) is not int or not 1 <= gw <= 38:
        raise ValueError('Invalid origin GW')
    expected = tuple(range(gw, min(gw + 6, 39)))
    if tuple(horizon) != expected or set(origin.gw.unique()) != set(expected):
        raise ValueError('Incomplete original horizon')
    if type(weights) not in (tuple, list) or len(weights) != 6 or any(
            type(w) not in (int, float) or not 0 <= w <= 1 or not isfinite(w) for w in weights):
        raise ValueError('Invalid objective weights')
    weights = tuple(float(w) for w in weights)
    if weights[0] != 1 or any(a < b for a, b in zip(weights, weights[1:])):
        raise ValueError('Weights must start at one and be nonincreasing')
    shortlist = tuple(config.weights)
    if (len(shortlist) != 6 or any(abs(w - .6**k) > 1e-12 for k, w in enumerate(shortlist))
            or config.candidate_backend != 'fast_local' or config.discount_transfer_costs
            or config.hit_uncertainty_buffer != 1 or config.free_hit_gw is not None):
        raise ValueError('Unexpected frozen shortlist or cost policy')
    prepare = planner._prepare_local_candidates
    generate = planner._fast_local_candidate_squads

    def suffix(gws):
        gws = tuple(gws)
        if not gws or gws != expected[gws[0]-gw:] or gws[0] < gw:
            raise ValueError('Invalid shortlist suffix')
        return shortlist[gws[0]-gw:gws[-1]-gw+1]

    def prepare_fixed(meta, origin, gws, weights, top):
        fixed = suffix(gws)
        prepared = prepare(meta, origin, gws, fixed, top)
        if prepared_trace is not None:
            prepared_trace.append({'gw': int(gws[0]), 'weights': list(fixed),
                                   'targets_sha256': digest(prepared[2])})
        return prepared

    def generate_fixed(state, meta, origin, gws, weights, *settings, **prepared):
        return generate(state, meta, origin, gws, suffix(gws), *settings, **prepared)

    candidate = replace(config, weights=weights)
    with patch.object(planner, '_prepare_local_candidates', prepare_fixed), \
            patch.object(planner, '_fast_local_candidate_squads', generate_fixed):
        result = planner.plan_transfer_path(state, meta, origin, gw, candidate)
    if (tuple(result.horizon_gws) != expected or tuple(result.weights) != weights[:len(expected)]
            or tuple(a.gw for a in result.path) != expected):
        raise ValueError('Incomplete or incompatible path')
    objective = 0.
    for w, a in zip(result.weights, result.path, strict=True):
        paid = max(0, a.transfers - a.free_transfers_before)
        if a.official_hit_points != 4*paid or a.uncertainty_penalty != paid:
            raise ValueError('Transfer cost mismatch')
        if a.free_transfers_after != min(5, max(0, a.free_transfers_before-a.transfers)+1):
            raise ValueError('Free transfer transition mismatch')
        objective += w*a.projected_manager_score-a.official_hit_points-a.uncertainty_penalty
    if not isclose(result.objective, objective, rel_tol=0, abs_tol=1e-10):
        raise ValueError('Objective does not reconcile')
    return result
