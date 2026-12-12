"""Synthetic fixed-XI captain matrix benchmark; no real manager data."""
import hashlib
import json
import platform
import statistics
import time
import numpy as np


def reference(p, a, xi):
    z = p[:, xi]
    k = z.mean(axis=0)[:, None] + (~a[:, xi]).T @ z / len(p)
    np.fill_diagonal(k, -np.inf)
    return k


def build(p, a):
    if p.ndim != 2 or p.shape != a.shape or p.shape[0] == 0 or p.shape[1] < 2 or a.dtype != np.bool_:
        raise ValueError('invalid shapes or appearance dtype')
    if not np.isfinite(p).all() or np.any(p[~a] != 0):
        raise ValueError('invalid points or absent nonzero')
    k = p.mean(axis=0)[:, None] + (~a).T @ p / len(p)
    np.fill_diagonal(k, -np.inf)
    k.flags.writeable = False
    return k


def query(k, xi):
    return k[np.ix_(xi, xi)]


def selection(k):
    c, v = np.unravel_index(np.argmax(k), k.shape)
    return int(c), int(v), float(k[c, v])


def parity(p, a, xi, k, integer=True):
    r, q = reference(p, a, xi), query(k, xi)
    assert np.allclose(r, q, rtol=0, atol=1e-12)
    if integer:
        assert selection(r) == selection(q)
    return float(np.max(np.abs(r[~np.eye(len(xi), dtype=bool)] - q[~np.eye(len(xi), dtype=bool)])))


def inputs(n):
    rng = np.random.default_rng(20261212+n)
    club = rng.integers(0,20,680)
    a = (rng.random((n,680)) < rng.uniform(.6,.99,680)) & (rng.random((n,20))[:,club] > .07)
    p = (rng.integers(-3,16,(n,680))*a).astype(float)
    groups = [np.arange(60),np.arange(60,290),np.arange(290,530),np.arange(530,680)]
    counts = [1,4,4,2]
    random = [np.concatenate([rng.choice(g,c,replace=False) for g,c in zip(groups,counts)]) for _ in range(1000)]
    assert len({tuple(x) for x in random}) == 1000
    anchor = random[0]; overlap=[]
    for _ in range(1000):
        xi = anchor.copy(); j=int(rng.integers(11)); g=next(g for g in groups if xi[j] in g)
        xi[j]=rng.choice(np.setdiff1d(g,xi)); overlap.append(xi)
    return p,a,random,overlap


def timed(fn):
    start=time.perf_counter(); fn(); return time.perf_counter()-start


def edges():
    p=np.array([[0.,-2.,0.],[4.,5.,0.]])
    a=np.array([[False,True,False],[True,True,False]])
    k=build(p,a)
    assert k[0,1]==1 and k[0,2]==2 and k[2,0]==2 and k[2,1]==1.5
    assert np.all(np.isneginf(np.diag(k))) and not k.flags.writeable
    for xi in [np.array([0,1,2]),np.array([2,0,1])]: parity(p,a,xi,k)
    p=np.zeros((2,3)); a=np.ones_like(p,dtype=bool); k=build(p,a)
    assert selection(query(k,np.array([2,0,1])))==(0,1,0.)
    # Weekly DGW: appearance in either fixture prevents vice fallback.
    a=np.array([[True,True],[False,True]]); p=np.array([[3.,8.],[0.,4.]])
    assert build(p,a)[0,1]==3.5
    for p,a in [(np.empty((0,2)),np.empty((0,2),bool)),(np.ones((2,2)),np.zeros((2,2),bool)),(np.array([[np.inf,0.]]),np.ones((1,2),bool)),(np.ones((2,2)),np.ones((2,3),bool))]:
        try: build(p,a)
        except ValueError: pass
        else: raise AssertionError('invalid input accepted')


def run():
    edges(); results=[]; maxdiff=0.; floatdiff=0.; comparisons=0
    for n in (200,1000,4000):
        p,a,r,o=inputs(n); k=build(p,a)
        for xi in r+o:
            maxdiff=max(maxdiff,parity(p,a,xi,k)); comparisons+=1
        if n==200:
            rng=np.random.default_rng(20261212); fp=rng.normal(size=p.shape)*a; fk=build(fp,a)
            for xi in r[:100]: floatdiff=max(floatdiff,parity(fp,a,xi,fk,integer=False))
        build_times=[timed(lambda:build(p,a)) for _ in range(7)]
        row={'draws':n,'build_ms':1000*statistics.median(build_times),'matrix_bytes':k.nbytes,'input_bytes':p.nbytes+a.nbytes,'workloads':[]}
        for name,xis in [('random',r),('overlap',o)]:
            for count in (1,10,100,1000):
                batch=xis[:count]; ref=[]; warm=[]
                def rfn():
                    for xi in batch: selection(reference(p,a,xi))
                def wfn():
                    for xi in batch: selection(query(k,xi))
                for rep in range(7):
                    if rep%2: warm.append(timed(wfn)); ref.append(timed(rfn))
                    else: ref.append(timed(rfn)); warm.append(timed(wfn))
                rm=1000*statistics.median(ref); wm=1000*statistics.median(warm)
                row['workloads'].append({'sequence':name,'queries':count,'reference_ms':rm,'warm_ms':wm,'cold_estimate_ms':row['build_ms']+wm})
        results.append(row)
    print(json.dumps({'python':platform.python_version(),'numpy':np.__version__,'platform':platform.platform(),'source_sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'integer_xi_comparisons':comparisons,'integer_max_diff':maxdiff,'float_xi_comparisons':100,'float_max_diff':floatdiff,'results':results,'assertions':'passed'},indent=2))


if __name__=='__main__': run()
