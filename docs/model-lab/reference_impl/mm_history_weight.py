"""Reference prototype for PR9 weighted historical features, not a model runner."""
from datetime import datetime
import math
import numpy as np


def instant(value):
    if type(value) is not str:
        raise ValueError('Expected timestamp string')
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.utcoffset() is None:
        raise ValueError('Timezone required')
    return t


def positive(value):
    if type(value) not in (int, float) or not 0 < value <= 1e6 or not math.isfinite(value):
        raise ValueError('Invalid half-life in days')
    return float(value)


def weights(age_days, policy):
    """Absolute exposure weights, not normalized weights; age since known_at."""
    age = np.asarray(age_days, dtype=float)
    if age.ndim != 1 or not np.isfinite(age).all() or (age < 0).any():
        raise ValueError('Invalid history age')
    if type(policy) is not dict:
        raise ValueError('Invalid weight policy')
    if set(policy) == {'kind', 'half_days'} and policy['kind'] == 'exponential':
        w = np.exp2(-age / positive(policy['half_days']))
    elif set(policy) == {'kind', 'a', 'half_fast_days', 'half_slow_days'} and policy['kind'] == 'blend':
        a = policy['a']
        if type(a) not in (int, float) or not 0 <= a <= 1 or not math.isfinite(a):
            raise ValueError('Invalid blend fraction')
        fast, slow = positive(policy['half_fast_days']), positive(policy['half_slow_days'])
        if fast > slow:
            raise ValueError('Fast half-life exceeds slow half-life')
        w = a * np.exp2(-age / fast) + (1-a) * np.exp2(-age / slow)
    else:
        raise ValueError('Unsupported history weight policy')
    return w


def prior_block(observations, *, cutoff, season, player_uuid, team_id, normal_p, policy, target_fixture_uuid):
    """PR9 role-available block only, using strict prior known_at and same-club scope.

    Input records are already canonical observations; availability is supplied
    by the trusted upstream process, never inferred here. Target truth is not
    passed to the function. Returns six scalar features and two minute histograms.
    Missing conditional durations use None (caller maps to existing NaN contract).
    """
    cut = instant(cutoff)
    if type(normal_p) not in (int, float) or not 0 <= normal_p <= 1 or not math.isfinite(normal_p):
        raise ValueError('Invalid normal role probability')
    seen, eligible = set(), []
    for r in observations:
        key = (r['season'], r['fixture_uuid'], r['player_uuid'])
        if key in seen:
            raise ValueError('Duplicate historical observation')
        seen.add(key)
        if key == (season, target_fixture_uuid, player_uuid):
            raise ValueError('Target outcome in history')
        if (r['season'], r['player_uuid'], r['team_id']) != (season, player_uuid, team_id):
            continue
        known = instant(r['known_at'])
        if known >= cut:
            continue
        kickoff = instant(r['kickoff_at'])
        if kickoff > known or kickoff >= cut:
            raise ValueError('Invalid source clock')
        if type(r['role_available']) is not bool:
            raise ValueError('Unknown availability must be handled upstream')
        if not r['role_available']:
            continue
        if type(r['started']) is not int or r['started'] not in (0, 1) or type(r['minutes']) is not int or not 0 <= r['minutes'] <= 90:
            raise ValueError('Invalid observed minute/start label')
        eligible.append((known, r['fixture_uuid'], r['started'], r['minutes']))
    eligible.sort(key=lambda row: (row[0], row[1]))
    ages = [(cut-r[0]).total_seconds()/86400 for r in eligible]
    w = weights(ages, policy)
    started = np.array([r[2] for r in eligible], dtype=int)
    minutes = np.array([r[3] for r in eligible], dtype=int)
    st = started == 1
    ca = (started == 0) & (minutes > 0)
    hs = np.bincount(minutes[st], weights=w[st], minlength=91).astype(float)
    hc = np.bincount(minutes[ca], weights=w[ca], minlength=91).astype(float)
    sn, cn = float(w[st].sum()), float(w[ca].sum())
    return dict(stable_p=float((8*normal_p + float(w@started))/(8+w.sum())),
                history_n=float(w.sum()), start_n=sn, cameo_n=cn,
                starter_mean=float(w[st]@minutes[st]/sn) if sn else None,
                cameo_mean=float(w[ca]@minutes[ca]/cn) if cn else None,
                starter_hist=hs.tolist(), cameo_hist=hc.tolist(), eligible=len(eligible))
