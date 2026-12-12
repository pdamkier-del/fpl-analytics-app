"""I09 synthetic two-slot search; not real FPL. See I09 protocol."""
import time, json, sys, hashlib
import numpy as np
import sklearn
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor

W=.9**np.arange(6)
FIXED=np.array([3,3,2,2,1,1,1,0])

def legal(clubs, prices, bank, i, j):
    return prices[0,i]+prices[1,j]<=110+bank and np.max(FIXED+np.bincount([clubs[0,i],clubs[1,j]],minlength=8))<=3

def state(o,s):
    rng=np.random.default_rng(20261212+1000*o+s)
    q=.05+.035*(o%8); bank=int(rng.integers(16)); ft=int(rng.integers(6))
    prices=rng.integers(35,81,(2,9)); prices[:,0]=[50,60]
    clubs=rng.integers(0,8,(2,9)); clubs[:,0]=[6,7]
    shock=rng.random((8,6,64))<q
    play=(rng.random((2,9,6,64))<rng.uniform(.65,.99,(2,9,1,1))) & ~shock[clubs]
    pts=rng.poisson(rng.uniform(1,7,(2,9,6,1)),(2,9,6,64))*play
    bc=np.array([4,5]); bp=(rng.random((2,6,64))<.85)&~shock[bc]
    bench=rng.poisson(rng.uniform(1,5,(2,6,1)),(2,6,64))*bp
    mu=pts.mean(-1); absent=(~play).mean(-1); bm=bench.mean(-1)
    pp=mu@W; ab=absent@W; bb=bm@W; ind=(absent*bm[:,None,:])@W
    X=[]; pairs=[]; funding=[]
    for i in range(9):
        for j in range(9):
            if not legal(clubs,prices,bank,i,j): continue
            n=int(i!=0)+int(j!=0); cost=5*max(0,n-ft)
            h=pp[0,i]+pp[1,j]-cost; hi=h+ind[0,i]+ind[1,j]
            X.append([h,hi,pp[0,i],pp[1,j],ab[0,i],ab[1,j],*bb,ind[0,i],ind[1,j],int(clubs[0,i]==bc[0]),int(clubs[1,j]==bc[1]),prices[0,i],prices[1,j],n,ft,110+bank-prices[0,i]-prices[1,j],q]); pairs.append((i,j,n))
            gain=pp[0,i]-pp[0,0]; gain2=pp[1,j]-pp[1,0]
            if n==2 and gain+gain2>0 and ((gain<0 and prices[0,i]<50 and prices[1,j]>60+bank) or (gain2<0 and prices[1,j]<60 and prices[0,i]>50+bank)): funding.append(len(pairs)-1)
    X=np.asarray(X); P=np.array(pairs)
    protect=max(funding,key=lambda k:(X[k,0],-k)) if funding else None
    assert legal(clubs,prices,bank,0,0) and len(P)==len({tuple(p) for p in P})
    def score(k):
        i,j,n=P[k]; return float(W@((pts[0,i]+(~play[0,i])*bench[0]+pts[1,j]+(~play[1,j])*bench[1]).mean(-1))-5*max(0,n-ft))
    return X,P,protect,score

def select(X,P,protect,pred):
    chosen=[]
    for n in range(3):
        inds=np.flatnonzero(P[:,2]==n); top=sorted(inds,key=lambda k:(-pred[k],k))[:3]
        if n==2 and protect is not None and protect not in top: top[-1]=protect
        chosen.extend(top)
    assert protect is None or protect in chosen
    return chosen

def make(o,s):
    X,P,p,score=state(o,s); y=np.array([score(k) for k in range(len(P))]); return X,P,p,score,y

def run():
    assert 4+7-(5+3)==3 and 40+70==110
    assert not legal(np.array([[6,0],[7,7]]),np.array([[50,40],[60,70]]),0,1,1)
    assert np.array_equal(np.array([0,5])+np.array([True,False])*np.array([3,9]),[3,5])
    t=time.perf_counter(); sets=[[make(o,s) for o in range(a,b) for s in range(12)] for a,b in [(0,12),(12,16),(16,20),(20,36)]]; gen=time.perf_counter()-t
    X=np.concatenate([g[0] for g in sets[0]]); y=np.concatenate([g[4]-g[0][:,0] for g in sets[0]]); sw=np.concatenate([np.full(len(g[0]),1/len(g[0])) for g in sets[0]])
    models={'ridge':make_pipeline(StandardScaler(),Ridge(alpha=1)), 'hgb':HistGradientBoostingRegressor(max_leaf_nodes=7,max_iter=50,learning_rate=.05,min_samples_leaf=20,early_stopping=False,random_state=20261212)}
    def predict(g,kind):
        X=g[0]; return X[:,0] if kind=='h' else X[:,1] if kind=='h_ind' else X[:,0]+models[kind].predict(X)
    def evaluate(gs,kind):
        regrets=[]; count=0; total=0; t=time.perf_counter()
        for g in gs:
            X,P,p,score,y=g; inds=select(X,P,p,predict(g,kind)); z=max(score(k) for k in inds); gap=float(y.max()-z); assert gap>=-1e-9; regrets.append(max(0,gap)); count+=len(inds); total+=len(y)
        return {'recall':float(np.mean(np.array(regrets)<1e-9)),'mean_regret':float(np.mean(regrets)),'p95_regret':float(np.quantile(regrets,.95)),'max_regret':max(regrets),'evaluated':count,'universe':total,'seconds':time.perf_counter()-t}
    t=time.perf_counter(); models['ridge'].fit(X,y,ridge__sample_weight=sw); models['hgb'].fit(X,y,sample_weight=sw); train=time.perf_counter()-t
    val={k:evaluate(sets[1],k) for k in models}; winner=min(models,key=lambda k:(val[k]['mean_regret'],-val[k]['recall'],list(models).index(k)))
    cal=np.concatenate([abs(g[4]-predict(g,winner)) for g in sets[2]])
    test={k:evaluate(sets[3],k) for k in ['h','h_ind',winner]}; t=time.perf_counter(); exact=[max(g[3](k) for k in range(len(g[0]))) for g in sets[3]]; et=time.perf_counter()-t
    assert all(abs(z-g[4].max())<1e-9 for z,g in zip(exact,sets[3]))
    print(json.dumps({'python':sys.version.split()[0],'numpy':np.__version__,'sklearn':sklearn.__version__,'source_sha256':hashlib.sha256(open(__file__,'rb').read()).hexdigest(),'states':[len(g) for g in sets],'rows':[sum(len(g[0]) for g in z) for z in sets],'generation_seconds':gen,'fit_seconds':train,'validation':val,'selected':winner,'calibration_mae':float(cal.mean()),'calibration_abs_p90':float(np.quantile(cal,.9)),'test':test,'exhaustive_seconds':et,'test_protected_financing_states':sum(g[2] is not None for g in sets[3]),'assertions':'passed'},indent=2))

if __name__=='__main__': run()
