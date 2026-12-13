"""Synthetic joint-score bounds, I13. No actual players or live forecasts."""
import hashlib,itertools,json,platform,statistics,time
import numpy as np
POS=np.array([0]*2+[1]*5+[2]*5+[3]*3)
MIN=np.array([3,2,1]); MAX=np.array([5,5,3]); EPS=1e-10
SUBSETS=sorted(itertools.product((0,1),repeat=3),key=lambda b:(sum(b),b),reverse=True)
FORMS=[(d,m,10-d-m) for d in range(3,6) for m in range(2,6) if 1<=10-d-m<=3]
ACTIVE=(2,7,12)

def autosub(p,a,pos,xi,bench):
    field=xi[1:]; g=xi[0]; reserve=bench[-1]; subs=bench[:3]
    total=p[:,xi].sum(axis=1)+np.where(~a[:,g]&a[:,reserve],p[:,reserve],0.)
    counts=np.array([sum(pos[i]==x for i in field) for x in (1,2,3)])
    missing=np.column_stack([(~a[:,[i for i in field if pos[i]==x]]).sum(axis=1) for x in (1,2,3)])
    available=(~a[:,field]).sum(axis=1)
    extra=np.zeros(len(p)); assigned=np.zeros(len(p),bool)
    for bits in SUBSETS:
        chosen=[i for i,b in zip(subs,bits) if b]; k=len(chosen)
        additions=np.array([sum(pos[i]==x for i in chosen) for x in (1,2,3)])
        low=np.maximum(0,counts+additions-MAX); high=np.minimum(missing,counts+additions-MIN)
        valid=(~assigned)&(available>=k)&a[:,chosen].all(axis=1)&(high>=low).all(axis=1)&(low.sum()<=k)&(high.sum(axis=1)>=k)
        extra[valid]=p[:,chosen].sum(axis=1)[valid]; assigned|=valid
    assert assigned.all()
    return total+extra

def prepare(p,a,pos):
    mu=p.mean(axis=0)
    by=[sorted(np.flatnonzero(pos==x),key=lambda i:(-mu[i],i)) for x in range(4)]
    xis=[by[0][:1]+by[1][:d]+by[2][:m]+by[3][:f] for d,m,f in FORMS]
    xi=max(xis,key=lambda ids:sum(mu[ids]))
    bench=sorted([i for i in range(15) if i not in xi and pos[i]!=0],key=lambda i:(-mu[i],i))+[i for i in by[0] if i not in xi]
    km=mu[:,None]+(~a).T@p/len(p); np.fill_diagonal(km,-np.inf)
    cap=float(km[np.ix_(xi,xi)].max())
    return xi,bench,cap,km

def bounds(p,a,pos,xi,bench,cap,km):
    g=xi[0]; reserve=bench[-1]; field=xi[1:]; subs=bench[:3]
    k=(~a[:,field]).sum(axis=1)
    eligible=np.maximum(0,np.where(a[:,subs],p[:,subs],0))
    best=np.sort(eligible,axis=1)[:,::-1]
    extra=(best*(np.arange(3)[None,:]<k[:,None])).sum(axis=1)
    fixed=float((p[:,xi].sum(axis=1)+np.where(~a[:,g]&a[:,reserve],p[:,reserve],0)+extra).mean()+cap)
    free=float((np.sort(np.maximum(0,p[:,pos!=0]),axis=1)[:,-10:].sum(axis=1)+np.maximum(0,p[:,pos==0].max(axis=1))).mean()+km.max())
    return fixed,free,float(p.sum(axis=1).mean()+cap),float(p.sum(axis=1).mean()+km.max())

def states():
    rng=np.random.default_rng(20261213)
    pos=np.r_[POS,[POS[i] for i in ACTIVE for _ in range(4)]]
    choices=[[i]+list(range(15+4*j,19+4*j)) for j,i in enumerate(ACTIVE)]
    for _ in range(80):
        clubs=np.r_[np.arange(15)%8,rng.integers(0,8,12)]
        sale=rng.integers(40,71,3); buy=rng.integers(30,86,(3,4))
        bank=int(rng.integers(16)); ft=int(rng.integers(6))
        a=(rng.random((2,64,27))<rng.uniform(.55,.99,(1,1,27))) & (rng.random((2,64,8))[:,:,clubs]>.09)
        p=(rng.integers(-3,16,(2,64,27))*a).astype(float)
        yield pos,choices,clubs,sale,buy,bank,ft,p,a

def candidates(state):
    pos,choices,clubs,sale,buy,bank,ft,p,a=state
    for ids in itertools.product(range(5),repeat=3):
        cost=sum(int(buy[j,k-1]-sale[j]) for j,k in enumerate(ids) if k)
        if cost>bank:continue
        squad=list(range(15))
        for j,k in enumerate(ids):squad[ACTIVE[j]]=choices[j][k]
        if np.bincount(clubs[squad],minlength=8).max()>3:continue
        k=sum(x!=0 for x in ids); penalty=5*max(0,k-ft)
        yield ids,k,penalty,[(p[w][:,squad],a[w][:,squad],pos[squad]) for w in range(2)]

def prep(item,with_bounds):
    ids,k,penalty,ws=item; data=[]; b=[]
    for p,a,pos in ws:
        xi,bench,cap,km=prepare(p,a,pos);data.append((p,a,pos,xi,bench,cap))
        if with_bounds:b.append(bounds(p,a,pos,xi,bench,cap,km))
    if with_bounds:
        return ids,k,penalty,data,(b[0][0]+.9*b[1][0]-penalty,b[0][2]+.9*b[1][0]-penalty),(b[0][1]+.9*b[1][1]-penalty,b[0][3]+.9*b[1][1]-penalty)
    return ids,k,penalty,data,None,None

def score(item,arm):
    ids,k,penalty,data,_,_=item; values=[]
    for w,(p,a,pos,xi,bench,cap) in enumerate(data):
        v=p.sum(axis=1).mean() if w==0 and arm==1 else autosub(p,a,pos,xi,bench).mean()
        values.append(float(v+cap))
    return values[0]+.9*values[1]-penalty

def search(state,bounded,audit=False):
    groups=[[] for _ in range(4)]
    for raw in candidates(state):
        row=prep(raw,bounded or audit);groups[row[1]].append(row)
    best={};calls=0;feasible=0;slack=[];free=[];skipped=0
    for k,group in enumerate(groups):
        for arm in range(2):
            feasible+=len(group);inc=None
            ordered=sorted(group,key=lambda row:(-row[4][arm],row[0])) if bounded else group
            for i,row in enumerate(ordered):
                if bounded and inc is not None and row[4][arm]<inc[0]-EPS:
                    skipped+=len(ordered)-i;break
                value=score(row,arm);calls+=1
                if audit:
                    assert row[4][arm]>=value-EPS and row[5][arm]>=value-EPS
                    slack.append(row[4][arm]-value);free.append(row[5][arm]-value)
                if inc is None or value>inc[0]+EPS or (abs(value-inc[0])<=EPS and row[0]<inc[1]):inc=(value,row[0])
            best[(k,arm)]=inc
    return best,calls,feasible,skipped,slack,free

def edges():
    for v in (0,-2,3):
        p=np.full((2,15),float(v));a=np.ones_like(p,dtype=bool);a[0,:]=False;p[0,:]=0
        xi,b,c,km=prepare(p,a,POS);y=autosub(p,a,POS,xi,b).mean()+c
        fb,ub,bb,ubb=bounds(p,a,POS,xi,b,c,km)
        assert fb>=y-EPS and ub>=y-EPS and ubb>=bb-EPS
    p=np.zeros((2,15));a=np.zeros_like(p,dtype=bool);xi,b,c,km=prepare(p,a,POS)
    assert c==0 and bounds(p,a,POS,xi,b,c,km)[0]==0
    p=np.zeros((2,15));a=np.ones_like(p,dtype=bool);a[0,0]=False;p[1,0]=4;p[:,1]=[-2,5]
    _,_,_,km=prepare(p,a,POS);assert km[0,1]==1

def run():
    edges();ss=list(states());audit=[search(s,False,True) for s in ss];timings={False:[],True:[]}
    for repeat in range(3):
        for mode in ([False,True] if repeat%2==0 else [True,False]):
            t=time.perf_counter();result=[search(s,mode) for s in ss];timings[mode].append(time.perf_counter()-t)
            assert all(x[0]==y[0] for x,y in zip(result,audit))
            if mode:fast=result
    slack=np.concatenate([x[4] for x in audit]);free=np.concatenate([x[5] for x in audit])
    print(json.dumps({'python':platform.python_version(),'numpy':np.__version__,'platform':platform.platform(),'sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'states':len(ss),'cells':len(ss)*8,'infeasible_cells':sum(v is None for x in audit for v in x[0].values()),'feasible_arm_candidates':sum(x[2] for x in audit),'exact_calls_bounded':sum(x[1] for x in fast),'skipped':sum(x[3] for x in fast),'fixed_slack_mean':float(slack.mean()),'fixed_slack_max':float(slack.max()),'free_slack_mean':float(free.mean()),'free_slack_max':float(free.max()),'timings':{'reference':timings[False],'bounded':timings[True]},'medians':{'reference':statistics.median(timings[False]),'bounded':statistics.median(timings[True])},'assertions':'passed'},indent=2))

if __name__=='__main__':run()
