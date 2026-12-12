"""I12: exact bounded search for a synthetic additive final-bundle problem."""
import hashlib
import itertools
import json
import platform
import random
import statistics
import time

FIXED = (2, 2, 2, 2, 1, 1, 1, 0)


def states():
    rng = random.Random(20261212)
    for _ in range(240):
        rows = []
        for club in (4, 5, 6, 7):
            sale = rng.randint(40, 70)
            rows.append([(0, 0, club)] + [(rng.randint(30, 85)-sale,
                         rng.randint(-800, 1200), rng.randrange(8)) for _ in range(8)])
        yield rows, rng.randint(0, 15), rng.randint(0, 5), FIXED


def exhaustive(rows, bank, ft, fixed):
    n = len(rows)
    best = [None]*(n+1)
    feasible = 0
    for ids in itertools.product(*(range(len(r)) for r in rows)):
        opts = [r[j] for r,j in zip(rows,ids)]
        if sum(x[0] for x in opts) > bank:
            continue
        counts = list(fixed)
        for _,_,club in opts:
            counts[club] += 1
        if max(counts)>3:
            continue
        k = sum(j!=0 for j in ids)
        j = sum(x[1] for x in opts)-500*max(0,k-ft)
        feasible += 1
        if best[k] is None or j>best[k][0] or (j==best[k][0] and ids<best[k][1]):
            best[k] = (j,ids)
    return best,feasible


def bounded(rows, bank, ft, fixed):
    n = len(rows)
    upper = [[None]*(n+1) for _ in range(n+1)]
    lower = [[None]*(n+1) for _ in range(n+1)]
    upper[n][0] = lower[n][0] = 0
    for i in range(n-1,-1,-1):
        for r in range(n-i+1):
            for idx,(cost,gain,_) in enumerate(rows[i]):
                rest = r-int(idx!=0)
                if rest<0 or upper[i+1][rest] is None:
                    continue
                u = gain+upper[i+1][rest]
                l = cost+lower[i+1][rest]
                upper[i][r] = u if upper[i][r] is None else max(u,upper[i][r])
                lower[i][r] = l if lower[i][r] is None else min(l,lower[i][r])
    order = [sorted(range(len(row)),key=lambda j:(-row[j][1],j)) for row in rows]
    best = [None]*(n+1)
    counts = list(fixed)
    stats = dict(nodes=0, leaves=0, count_prunes=0, budget_prunes=0, value_prunes=0, club_prunes=0)
    for k in range(n+1):
        penalty = 500*max(0,k-ft)
        def visit(i,r,cost,gain,ids):
            stats['nodes'] += 1
            if r<0 or r>n-i or upper[i][r] is None:
                stats['count_prunes'] += 1
                return
            if cost+lower[i][r]>bank:
                stats['budget_prunes'] += 1
                return
            if best[k] is not None and gain+upper[i][r]-penalty<best[k][0]:
                stats['value_prunes'] += 1
                return
            if i==n:
                stats['leaves'] += 1
                val = gain-penalty
                if best[k] is None or val>best[k][0] or (val==best[k][0] and ids<best[k][1]):
                    best[k] = (val,ids)
                return
            for idx in order[i]:
                c,g,club = rows[i][idx]
                if counts[club]>=3:
                    stats['club_prunes'] += 1
                    continue
                counts[club] += 1
                visit(i+1,r-int(idx!=0),cost+c,gain+g,ids+(idx,))
                counts[club] -= 1
        visit(0,k,0,0,())
    assert tuple(counts)==fixed
    return best,stats


def check(rows,bank,ft,fixed):
    ref,_=exhaustive(rows,bank,ft,fixed)
    got,_=bounded(rows,bank,ft,fixed)
    assert ref==got,(ref,got)
    return got


def edges():
    # Four active slots, eleven fixed. Expensive upgrade visited first;
    # final bundle can be funded by a negative-gain downgrade in a later slot.
    rows=[[(0,0,4),(10,400,4)],[(0,0,5),(-10,-100,5)],[(0,0,6)],[(0,0,7)]]
    assert check(rows,0,2,FIXED)[2]==(300,(1,1,0,0))
    assert check(rows,0,2,FIXED)[1]==(-100,(0,1,0,0))
    # Club 0 and 1 already have 3 players each with the unresolved originals.
    # Swapping their clubs is legal in the final roster.
    rows=[[(0,0,0),(0,200,1)],[(0,0,1),(0,200,0)],[(0,0,6)],[(0,0,7)]]
    result=check(rows,0,2,FIXED)
    assert result[1] is None and result[2]==(400,(1,1,0,0))
    rows=[[(0,0,c),(0,-100,c),(0,-100,c)] for c in (4,5,6,7)]
    result=check(rows,0,4,FIXED)
    assert result[0]==(0,(0,0,0,0)) and result[4]==(-400,(1,1,1,1))
    rows=[[(0,0,c),(1,100,c)] for c in (4,5,6,7)]
    assert check(rows,0,5,FIXED)[1:]==[None]*4
    # Tie across distinct slots: strict objective pruning preserves canonical choice.
    rows=[[(0,0,c),(0,100,c)] for c in (4,5,6,7)]
    assert check(rows,0,5,FIXED)[1]==(100,(0,0,0,1))


def run():
    edges()
    ss=list(states()); timings={'exhaustive':[],'bounded':[]}
    for repeat in range(3):
        for mode in (('exhaustive','bounded') if repeat%2==0 else ('bounded','exhaustive')):
            start=time.perf_counter()
            results=[(exhaustive if mode=='exhaustive' else bounded)(*s) for s in ss]
            timings[mode].append(time.perf_counter()-start)
            if mode=='exhaustive': refs=results
            else: candidates=results
        assert all(r[0]==c[0] for r,c in zip(refs,candidates))
    totals={k:sum(c[1][k] for c in candidates) for k in candidates[0][1]}
    print(json.dumps({'python':platform.python_version(),'platform':platform.platform(),
        'source_sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),
        'states':len(ss),'exact_count_cells':5*len(ss),'infeasible_cells':sum(x is None for r,_ in refs for x in r),
        'full_cartesian_tuples':len(ss)*9**4,'oracle_feasible_leaves':sum(r[1] for r in refs),
        'bounded_counts':totals,'timings_seconds':timings,
        'median_seconds':{k:statistics.median(v) for k,v in timings.items()},
        'assertions':'passed'},indent=2))


if __name__=='__main__': run()
