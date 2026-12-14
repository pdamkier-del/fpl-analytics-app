"""I15 synthetic comparison helpers. Trusted adapter inputs only; no I/O or TS calls."""
from dataclasses import dataclass
from collections import Counter
from itertools import combinations
import math
import statistics


def require(ok, message):
    if not ok:
        raise ValueError(message)


def uint(x):
    return type(x) is int and x >= 0


@dataclass(frozen=True)
class Identity:
    scope: str
    state: str
    forecast: str
    scorer: str
    rules: str
    season: str
    gw: int
    rho: float
    ft: int


@dataclass(frozen=True)
class Plan:
    identity: Identity
    draw_ids: tuple
    gross: tuple  # week-major aligned draw vectors, including captain and chip
    paid: tuple
    first_count: int
    ft_next: int
    bb: int | None = None  # zero-based lead within horizon
    fh: int | None = None

    def vectors(self):
        i = self.identity
        require(all((i.scope, i.state, i.forecast, i.scorer, i.rules, i.season))
                and uint(i.gw) and i.gw > 0 and i.rho in (.6, .9)
                and uint(i.ft) and i.ft <= 5, 'identity')
        n, h = len(self.draw_ids), len(self.gross)
        require(n > 0 and len(set(self.draw_ids)) == n and 1 <= h <= 6
                and len(self.paid) == h and all(uint(p) and p <= 5 for p in self.paid)
                and all(len(w) == n and all(math.isfinite(x) for x in w) for w in self.gross), 'draws/costs')
        require(all(c is None or (uint(c) and c < h) for c in (self.bb, self.fh))
                and (self.bb is None or self.bb != self.fh), 'chip leads')
        require(uint(self.first_count) and self.first_count <= 5 and uint(self.ft_next), 'transfers')
        expected_ft = i.ft if self.fh == 0 else min(5, max(0, i.ft-self.first_count)+1)
        require(self.ft_next == expected_ft and self.paid[0] == max(0, self.first_count-i.ft)
                and (self.fh is None or self.paid[self.fh] == 0)
                and (self.fh != 0 or self.first_count == 0), 'first state transition')
        cost = sum(self.paid)
        nvec = tuple(sum(w[d] for w in self.gross)-4*cost for d in range(n))
        wvec = tuple(sum(i.rho**j*w[d] for j,w in enumerate(self.gross))-4*cost for d in range(n))
        jvec = tuple(w-cost for w in wvec)
        require(all(math.isfinite(x) for x in (*nvec, *wvec, *jvec)), 'nonfinite score')
        return {'N': nvec, 'W': wvec, 'J': jvec}


def compare(base, alt, independent=False):
    require(base.identity == alt.identity and base.draw_ids == alt.draw_ids
            and len(base.gross) == len(alt.gross), 'noncomparable plans')
    b, a = base.vectors(), alt.vectors()
    deltas = {k: tuple(y-x for x,y in zip(b[k],a[k])) for k in b}
    require(all(math.isfinite(x) for v in deltas.values() for x in v), 'nonfinite delta')
    means = {k: statistics.mean(v) for k,v in deltas.items()}
    d = deltas['J']
    ci = None
    if independent is True and len(d) >= 2:
        se = statistics.stdev(d)/math.sqrt(len(d))
        ci = (means['J']-1.96*se, means['J']+1.96*se)
    same_arm = (base.bb,base.fh) == (alt.bb,alt.fh)
    close = abs(means['J']) <= .5 or (ci is not None and ci[0] <= 0 <= ci[1])
    return {'delta': means, 'draws': len(d), 'mc_interval': ci,
            'uncertainty': 'MC_ONLY' if ci is not None else 'DESCRIPTIVE',
            'ft_option': same_arm and alt.first_count < base.first_count and alt.ft_next > base.ft_next,
            'ft_delta': alt.ft_next-base.ft_next, 'close_transfer': same_arm and close and alt.first_count != base.first_count,
            'chip_near_tie': not same_arm and close}


def bb_marginal(bench, substituted, ids, sub_ids):
    """Fixed lineup and captain only; caller verifies identical policy and context."""
    require(len(ids) > 0 and tuple(ids) == tuple(sub_ids) and len(set(ids)) == len(ids)
            and len(bench) == len(substituted) == len(ids)
            and all(math.isfinite(x) for x in (*bench,*substituted)), 'bench draws')
    return statistics.mean(b-s for b,s in zip(bench,substituted))


COMPONENTS = ('appearance','goals','assists','cs','saves','dc','bonus','deductions')


def reconcile(total, ledger):
    require(math.isfinite(total) and not set(ledger)-set(COMPONENTS), 'ledger')
    missing = tuple(k for k in COMPONENTS if ledger.get(k) is None)
    known = tuple(ledger[k] for k in COMPONENTS if k not in missing)
    require(all(math.isfinite(x) for x in known), 'component values')
    subtotal = math.fsum(known)
    residual = total-subtotal
    return {'status': 'PARTIAL' if missing else ('RECONCILED' if abs(residual)<=1e-8 else 'MISMATCH'),
            'known_sum': subtotal, 'unexplained_residual': residual, 'missing': missing}


@dataclass(frozen=True)
class Player:
    pid: int
    position: str
    club: str
    price: int  # sale for owned player, purchase for candidate, integer tenths


@dataclass(frozen=True)
class Move:
    out: int
    incoming: Player
    gain: float  # additive proxy, NOT joint TS score


def financing_pairs(owned, moves, bank, ft):
    require(uint(bank) and uint(ft) and ft <= 5, 'bank/FT')
    roster = {p.pid:p for p in owned}
    require(len(owned)==len(roster)==15 and Counter(p.position for p in owned)=={'GK':2,'DEF':5,'MID':5,'FWD':3}
            and max(Counter(p.club for p in owned).values())<=3, 'owned roster')
    def player_ok(p):
        return uint(p.pid) and p.pid>0 and bool(p.club) and uint(p.price) and p.price>0
    require(all(player_ok(p) for p in owned), 'owned data')
    keys = [(m.out,m.incoming.pid) for m in moves]
    require(len(set(keys))==len(keys), 'duplicate moves')
    candidates = {}
    for m in moves:
        require(m.out in roster and player_ok(m.incoming) and m.incoming.pid not in roster
                and roster[m.out].position==m.incoming.position and math.isfinite(m.gain), 'candidate')
        require(candidates.setdefault(m.incoming.pid,m.incoming)==m.incoming, 'conflicting player data')
    results = []
    for a,b in combinations(moves,2):
        if a.out==b.out or a.incoming.pid==b.incoming.pid:
            continue
        ca,cb = (m.incoming.price-roster[m.out].price for m in (a,b))
        if not ((ca<0 and a.gain<0 and cb>bank) or (cb<0 and b.gain<0 and ca>bank)):
            continue
        gain = a.gain+b.gain
        if ca+cb>bank or gain<=0:
            continue
        final = [p for p in owned if p.pid not in (a.out,b.out)]+[a.incoming,b.incoming]
        if max(Counter(p.club for p in final).values())>3:
            continue
        pair = tuple(sorted(((a.out,a.incoming.pid),(b.out,b.incoming.pid))))
        results.append({'pair':pair,'bank_after':bank-ca-cb,'proxy_gain':gain,
                        'proxy_J':gain-5*max(0,2-ft)})
    return tuple(sorted(results,key=lambda r:(-r['proxy_J'],r['pair'])))
