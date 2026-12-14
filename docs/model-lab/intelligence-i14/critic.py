"""I14 pure research prototype. No I/O, authorization, TS calls or production wiring."""
from dataclasses import dataclass
import hashlib
import json
import math
import statistics


@dataclass(frozen=True)
class Context:
    scope: str
    state: str
    forecast: str
    scorer: str
    season: str
    gw: int
    rho: float
    cutoff: int
    expiry: int
    deadline: int
    verified: bool
    authorized: bool
    approved: bool

    def key(self):
        return (self.scope, self.state, self.forecast, self.scorer, self.season,
                self.gw, self.rho, self.cutoff, self.expiry, self.deadline)


def valid(ctx, current, now):
    # current must be reconstructed by a trusted adapter, not supplied by a client.
    return (ctx == current and all((ctx.verified, ctx.authorized, ctx.approved))
            and all((ctx.scope, ctx.state, ctx.forecast, ctx.scorer, ctx.season))
            and ctx.gw > 0 and ctx.rho in (.6, .9)
            and ctx.cutoff <= now < min(ctx.expiry, ctx.deadline))


@dataclass(frozen=True)
class Player:
    pid: int
    position: str
    # Ordered five most recent eligible club fixtures, None = unknown. Each
    # observed tuple: (fixture_id, known_at_epoch, minutes, started).
    fixtures: tuple = ()
    p_play: float | None = None
    fixture_xm: float | None = None  # only supported single-fixture forecast
    yellows: int | None = None
    yellow_limit: int | None = None
    yellow_window_verified: bool = False
    components_missing: tuple = ()


def history(p, cutoff):
    if len(p.fixtures) != 5 or any(f is None for f in p.fixtures):
        return None
    if len({f[0] for f in p.fixtures}) != 5:
        return None
    if any(f[1] > cutoff or not 0 <= f[2] <= 90 or not isinstance(f[3], bool)
           for f in p.fixtures):
        return None
    return sum(f[2] for f in p.fixtures), sum(f[3] for f in p.fixtures)


@dataclass(frozen=True)
class Finding:
    code: str
    players: tuple = ()
    priority: int = 0
    observed: tuple = ()
    forecast: tuple = ()
    request: tuple | None = None


def critique(ctx, current, now, outgoing, incoming):
    if not valid(ctx, current, now):
        return (Finding('STATE_UNVERIFIED', priority=100),)
    findings = []
    players = tuple(outgoing) + tuple(incoming)
    if len({p.pid for p in players}) != len(players):
        raise ValueError('duplicate or overlapping current transfer ids')
    if any(p.position not in ('GK', 'DEF', 'MID', 'FWD') for p in players):
        raise ValueError('invalid position')
    if (len(outgoing) != len(incoming) or
            sorted(p.position for p in outgoing) != sorted(p.position for p in incoming)):
        raise ValueError('unbalanced transfer positions')
    for p in players:
        h = history(p, ctx.cutoff)
        if p.components_missing:
            findings.append(Finding('MISSING_COMPONENT', (p.pid,), 40,
                                    observed=tuple(p.components_missing)))
        if h is None:
            findings.append(Finding('HISTORY_INCOMPLETE', (p.pid,), 30))
        else:
            minutes, starts = h
            if (p in outgoing and minutes >= 360 and starts >= 4 and
                    p.p_play is not None and .8 <= p.p_play <= 1):
                findings.append(Finding('STABLE_SALE', (p.pid,), 80, h,
                                        (p.p_play,), ('KEEP_PLAYER', p.pid)))
            if (p.fixture_xm is not None and 0 <= p.fixture_xm <= 90 and
                    ((minutes >= 360 and p.fixture_xm <= 54) or
                     (minutes <= 150 and p.fixture_xm >= 72))):
                findings.append(Finding('FORECAST_ROLE_MISMATCH', (p.pid,), 65,
                                        h, (p.fixture_xm,),
                                        ('KEEP_PLAYER', p.pid) if p in outgoing else None))
        if (p.yellow_window_verified and p.yellow_limit is not None and
                p.yellow_limit > 0 and p.yellows == p.yellow_limit - 1):
            findings.append(Finding('YELLOW_RISK', (p.pid,), 60,
                                    (p.yellows, p.yellow_limit)))
    if (sum(p.position in ('GK', 'DEF') for p in outgoing) >= 2 and
            len(incoming) >= 2 and all(p.position in ('GK', 'DEF') for p in incoming)):
        findings.append(Finding('DEFENSIVE_CLUSTER', tuple(sorted(p.pid for p in outgoing)),
                                70, request=('OFFENSIVE_BUNDLE',)))
    return tuple(sorted(findings, key=lambda f: (-f.priority, f.code, f.players)))


@dataclass(frozen=True)
class Request:
    key: str
    constraint: tuple
    max_seconds: int


def request_key(ctx, constraint):
    return hashlib.sha256(json.dumps((ctx.key(), constraint), separators=(',', ':')).encode()).hexdigest()


def propose(ctx, current, now, findings, previous=(), round_index=0,
            remaining_seconds=0, per_request_seconds=30, margin=10, covered=()):
    # previous = all accepted request objects from both rounds, verified upstream.
    # covered = constraints already satisfied by an existing comparable plan.
    # Return typed suggestions only; caller must revalidate before any execution.
    if (not valid(ctx, current, now) or round_index not in (0, 1) or
            any(f.code == 'STATE_UNVERIFIED' for f in findings)):
        return (), ('BLOCKED',)
    if any(r.key != request_key(ctx, r.constraint) for r in previous):
        return (), ('IDENTITY_MISMATCH',)
    if per_request_seconds <= 0 or margin < 0 or remaining_seconds < 0:
        raise ValueError('invalid budget')
    seen = {r.key for r in previous}
    seen.update(request_key(ctx, c) for c in covered)
    left = min(remaining_seconds, ctx.deadline-now-margin, ctx.expiry-now-margin)
    candidates = []
    for f in sorted(findings, key=lambda x: (-x.priority, x.code, x.players)):
        c = f.request
        if c is None:
            continue
        if not (c == ('OFFENSIVE_BUNDLE',) or (len(c) == 2 and c[0] == 'KEEP_PLAYER'
                and type(c[1]) is int and c[1] > 0 and c[1] in f.players)):
            return (), ('UNSUPPORTED_REQUEST',)
        if request_key(ctx, c) not in seen and c not in candidates:
            candidates.append(c)
    # I04: strongest keep first, offensive alternative second, other keeps next.
    keep = [c for c in candidates if c[0] == 'KEEP_PLAYER']
    other = [c for c in candidates if c[0] != 'KEEP_PLAYER']
    ordered = keep[:1] + other + keep[1:]
    proposals, pending = [], []
    considered = set()
    for c in ordered:
        key = request_key(ctx, c)
        if key in seen or key in considered:
            continue
        considered.add(key)
        if len(previous)+len(proposals) >= 3 or left < per_request_seconds:
            pending.append(c)
            continue
        proposals.append(Request(key, c, per_request_seconds))
        left -= per_request_seconds
    return tuple(proposals), tuple(pending)


def paired_mc(base, alternative, base_ids, alternative_ids, independent):
    # Inputs are already objective draw vectors on same verified context/rho;
    # provenance and independence must be checked by the adapter, not this flag.
    if (len(base) != len(alternative) or len(base) != len(base_ids) or
            tuple(base_ids) != tuple(alternative_ids) or len(set(base_ids)) != len(base_ids)
            or not base or not all(math.isfinite(x) for x in (*base, *alternative))):
        return {'status': 'UNAVAILABLE'}
    d = [a-b for b,a in zip(base, alternative)]
    if not all(math.isfinite(x) for x in d):
        return {'status': 'UNAVAILABLE'}
    mean = statistics.mean(d)
    if len(d) < 2 or not independent:
        return {'status': 'DESCRIPTIVE', 'mean': mean, 'n': len(d)}
    sd = statistics.stdev(d)
    se = sd / math.sqrt(len(d))
    return {'status': 'MC_ONLY', 'mean': mean, 'n': len(d), 'sd': sd,
            'se': se, 'ci': (mean-1.96*se, mean+1.96*se)}
