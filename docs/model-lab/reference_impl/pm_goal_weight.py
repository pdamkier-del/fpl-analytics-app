"""Research-only NP goal-weight response from verified archived audit rows."""
import math
import numpy as np

COLUMNS = ('np_last_xg', 'np_recent3_xg')


def goal_weights(rows, model, original_weights, strength=1.0):
    """Change only the strength of the frozen short-form log-weight correction.

    rows must be the complete, verified public roster for the selected fixtures.
    Caller authenticates model/row source, cutoff, fixture set and archive hash.
    Return a new mapping; never mutate the original or rescale penalty weights.
    """
    if type(strength) not in (int, float) or not 0 <= strength <= 2 or not math.isfinite(strength):
        raise ValueError('Strength outside proposed [0,2] domain')
    if tuple(model['columns']) != COLUMNS:
        raise ValueError('Unexpected frozen allocation columns')
    mean, scale, coef = (np.asarray(model[k], dtype=float) for k in ('mean', 'scale', 'coef'))
    if any(a.shape != (2,) or not np.isfinite(a).all() for a in (mean, scale, coef)) or (scale <= 0).any():
        raise ValueError('Invalid frozen coefficients or scaling')
    if not rows:
        raise ValueError('Empty audit roster')
    keys = [(r['fixture_uuid'], r['player_uuid']) for r in rows]
    if len(set(keys)) != len(keys) or set(keys) != set(original_weights):
        raise ValueError('Duplicate or mismatched audit roster')
    x = np.asarray([[r[k] for k in COLUMNS] for r in rows], dtype=float)
    rate = np.asarray([r['nonpenalty_rate90'] for r in rows], dtype=float)
    old = np.asarray([original_weights[k] for k in keys], dtype=float)
    if not all(np.isfinite(a).all() for a in (x, rate, old)) or (x < 0).any() or (rate < 0).any() or (old <= 0).any():
        raise ValueError('Invalid audit rates or weights')
    linear = ((x-mean)/scale) @ coef
    if not np.isfinite(linear).all():
        raise ValueError('Nonfinite allocation predictor')
    base = np.maximum(rate, 1e-12)
    reference = base * np.exp(np.clip(linear, -4, 4))
    if not np.allclose(reference, old, rtol=1e-12, atol=1e-15):
        raise ValueError('Archived reference weights do not reproduce')
    # Preserve the exact archived float values for reference/no-op.
    if strength == 1:
        return dict(original_weights)
    revised = base * np.exp(np.clip(strength*linear, -4, 4))
    if not np.isfinite(revised).all() or (revised <= 0).any():
        raise ValueError('Invalid revised ordinary goal weights')
    return {key: float(w) for key, w in zip(keys, revised)}
