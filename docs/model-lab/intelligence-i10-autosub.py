"""Synthetic parity/performance experiment; no real manager or FPL runtime."""
import itertools
import functools
import hashlib
import json
import platform
import statistics
import time
import numpy as np

FIELD=('DEF','MID','FWD')
START_MIN={'DEF':3,'MID':2,'FWD':1}
START_MAX={'DEF':5,'MID':5,'FWD':3}
MIN=np.array([3,2,1]); MAX=np.array([5,5,3])
SUBSETS=sorted(itertools.product((0,1),repeat=3),key=lambda b:(sum(b),b),reverse=True)


def autosub_points(points,plays,positions,starters,bench):
    """Score legal automatic replacements; no bench points for cameo starters.

    Rows are aligned PM scenarios; columns are squad players. The three
    outfield bench indices are already in manager priority order. Feasibility
    retains unfilled absent slots in the nominated formation, allowing normal
    FPL replacements even when fewer than eleven players ultimately appear.
    """
    points=np.asarray(points,float);plays=np.asarray(plays,bool)
    positions=np.asarray(positions)
    field=[i for i in starters if positions[i]!='GKP']
    gk=next(i for i in starters if positions[i]=='GKP')
    reserve=next(i for i in bench if positions[i]=='GKP')
    subs=[i for i in bench if positions[i]!='GKP']
    total=points[:,starters].sum(axis=1)
    total+=np.where(~plays[:,gk]&plays[:,reserve],points[:,reserve],0.)
    counts=np.array([sum(positions[i]==pos for i in field)for pos in FIELD])
    missing=np.column_stack([(~plays[:,[i for i in field if positions[i]==pos]]).sum(axis=1)for pos in FIELD])
    available=(~plays[:,field]).sum(axis=1)
    extra=np.zeros(len(points));assigned=np.zeros(len(points),bool)
    subsets=sorted(itertools.product((0,1),repeat=3),key=lambda b:(sum(b),b),reverse=True)
    for bits in subsets:
        chosen=[i for i,yes in zip(subs,bits)if yes]
        k=len(chosen)
        additions=np.array([sum(positions[i]==pos for i in chosen)for pos in FIELD])
        lower=np.maximum(0,counts+additions-np.array([START_MAX[p]for p in FIELD]))
        upper=np.minimum(missing,counts+additions-np.array([START_MIN[p]for p in FIELD]))
        valid=(~assigned)&(available>=k)&plays[:,chosen].all(axis=1)&(upper>=lower).all(axis=1)&(lower.sum()<=k)&(upper.sum(axis=1)>=k)
        extra[valid]=points[:,chosen].sum(axis=1)[valid];assigned|=valid
    if not assigned.all():raise ValueError('No legal autosub resolution')
    return total+extra


@functools.lru_cache(maxsize=64)
def lookup(counts,bench_positions):
    c=np.array(counts)
    shape=tuple(c+1)+(8,)
    grid=np.indices(shape).reshape(4,-1).T
    m=grid[:,:3]; q=grid[:,3]
    result=np.full(len(grid),255,dtype=np.uint8)
    for bits in SUBSETS:
        mask=sum(v<<i for i,v in enumerate(bits)); k=sum(bits)
        a=np.bincount([pos for pos,bit in zip(bench_positions,bits) if bit],minlength=3)
        lower=np.maximum(0,c+a-MAX); upper=np.minimum(m,c+a-MIN)
        ok=(result==255)&(m.sum(axis=1)>=k)&((q&mask)==mask)&(upper>=lower).all(axis=1)&(lower.sum()<=k)&(upper.sum(axis=1)>=k)
        result[ok]=mask
    assert np.all(result<8)
    result=result.reshape(shape); result.flags.writeable=False
    return result


def compressed(points,plays,positions,starters,bench):
    points=np.asarray(points,float); plays=np.asarray(plays,bool)
    positions=np.asarray(positions)
    groups=[[i for i in starters if positions[i]==pos] for pos in FIELD]
    gk=next(i for i in starters if positions[i]=='GKP')
    reserve=next(i for i in bench if positions[i]=='GKP')
    subs=[i for i in bench if positions[i]!='GKP']
    table=lookup(tuple(map(len,groups)),tuple(FIELD.index(positions[i]) for i in subs))
    m=[(~plays[:,g]).sum(axis=1) for g in groups]
    q=plays[:,subs[0]].astype(np.uint8)+2*plays[:,subs[1]]+4*plays[:,subs[2]]
    mask=table[m[0],m[1],m[2],q]
    total=points[:,starters].sum(axis=1)
    total+=np.where(~plays[:,gk]&plays[:,reserve],points[:,reserve],0.)
    extra=np.zeros(len(points))
    for i,idx in enumerate(subs):
        extra+=np.where((mask&(1<<i))!=0,points[:,idx],0.)
    return total+extra


def patterns():
    for d in range(3,6):
        for m in range(2,6):
            f=10-d-m
            if not 1<=f<=3: continue
            positions=['GKP']+['DEF']*d+['MID']*m+['FWD']*f
            remainder=['DEF']*(5-d)+['MID']*(5-m)+['FWD']*(3-f)
            for b in sorted(set(itertools.permutations(remainder))):
                yield positions+list(b)+['GKP'],list(range(11)),list(range(11,15))


def run():
    rng=np.random.default_rng(20261212)
    ps=list(patterns())
    all_plays=((np.arange(2**15)[:,None]>>np.arange(15))&1).astype(bool)
    maxdiff=0.
    for p,s,b in ps:
        pts=rng.integers(-3,16,all_plays.shape)*all_plays
        ref=autosub_points(pts,all_plays,p,s,b)
        val=compressed(pts,all_plays,p,s,b)
        maxdiff=max(maxdiff,float(np.max(abs(ref-val))))
        assert np.array_equal(ref,val)
        # Also arbitrary floating-point inputs, including negative values.
        pts=rng.normal(size=all_plays.shape)*all_plays
        assert np.allclose(autosub_points(pts,all_plays,p,s,b),compressed(pts,all_plays,p,s,b),rtol=0,atol=1e-12)
    bytes_total=sum(lookup(tuple(p[:11].count(x) for x in FIELD),tuple(FIELD.index(x) for x in p[11:14])).nbytes for p,_,_ in ps)
    assert lookup.cache_info().currsize==len(ps)
    results=[]
    for n in (200,1000,4000):
        workloads=[]
        for p,s,b in ps:
            play=(rng.random((n,15))<rng.uniform(.5,1,(1,15))) & (rng.random((n,1))>.05)
            pts=rng.integers(-3,16,play.shape)*play
            workloads.append((pts,play,p,s,b))
        totals={k:[] for k in ('reference','cold','warm')}; per={k:[] for k in totals}
        def measure(k):
            if k=='cold': lookup.cache_clear()
            if k=='warm':
                for _,_,p,_,_ in workloads: lookup(tuple(p[:11].count(x) for x in FIELD),tuple(FIELD.index(x) for x in p[11:14]))
            fn=autosub_points if k=='reference' else compressed
            t=time.perf_counter(); times=[]
            for args in workloads:
                start=time.perf_counter(); fn(*args); times.append(time.perf_counter()-start)
            totals[k].append(time.perf_counter()-t); per[k].extend(times)
        for repeat in range(7):
            order=['reference','cold','warm']
            for k in order[repeat%3:]+order[:repeat%3]: measure(k)
        results.append({'draws':n,'median_total_s':{k:statistics.median(v) for k,v in totals.items()},'median_pattern_s':{k:statistics.median(v) for k,v in per.items()}})
    print(json.dumps({'python':platform.python_version(),'numpy':np.__version__,'platform':platform.platform(),'source_sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'patterns':len(ps),'appearance_cases':len(ps)*len(all_plays),'integer_max_diff':maxdiff,'float_tolerance':1e-12,'lookup_array_bytes':bytes_total,'timings':results,'assertions':'passed'},indent=2))


if __name__=='__main__': run()
