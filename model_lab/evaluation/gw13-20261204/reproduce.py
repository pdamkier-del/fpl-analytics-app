import collections as C
import csv
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np

def load(path):
    if str(path).endswith('.gz'):
        return json.loads(gzip.decompress(Path(path).read_bytes()))
    return json.loads(Path(path).read_bytes())

def verify(folder):
    m=load(folder/'manifest.json')
    for name,digest in m['files'].items():
        p=folder/name
        if p.exists():
            assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
    for name,digest in m['raw_sha256'].items():
        p=folder/(name+'.gz')
        if p.exists():
            assert hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()==digest,name
    s=load(folder/'selection.json')
    assert s['revision_id']==m['revision_id']
    assert s['forecast_sha256']==m['forecast_sha256']
    assert s['data_asof'] < s['selection_cutoff'] < s['official_deadline']
    assert s['completed_publication_at'] < s['selection_cutoff']

def quant(draws, actual):
    d=np.array(draws)
    sd=d.std()
    return dict(sd=round(float(sd),3), z=round(float((actual-d.mean())/sd),3) if sd else None,
                lower=round(float((1+(d<=actual).sum())/(len(d)+1)),5),
                upper=round(float((1+(d>=actual).sum())/(len(d)+1)),5),
                midpit=float(((d<actual).sum()+.5*(d==actual).sum())/len(d)),
                lo=int(np.quantile(d,.1,method='inverted_cdf')),hi=int(np.quantile(d,.9,method='inverted_cdf')))

def outcomes(folder, gw, rounds):
    verify(folder)
    old={x['id']:x for x in load(folder/'official-bootstrap.json.gz')['elements']}
    actual={x['id']:x for x in load(folder/f'live{gw}.json')['elements']}
    mm={(x['fpl_element'],x['fixture_id']):x for x in load(folder/'mm.json.gz')['players'] if x['gw']==gw}
    rows=[]
    for p in load(folder/'forecast.json.gz')['players']:
        i=p['id']
        w=next(w for w in p['weeks'] if w['gw']==gw)
        for f in w['fixtures']:
            fid=int(f['fixture_uuid'].split('-')[-1])
            a=actual.get(i,{})
            exp=next((x for x in a.get('explain',[]) if x['fixture']==fid),None)
            if exp is None:continue
            t=a['stats']
            assert len(a['explain'])==1 and sum(x['points'] for x in exp['stats'])==t['total_points']
            d={x['identifier']:x['points'] for x in exp['stats']}
            m=mm[i,f['fixture_uuid']]
            ms,ps=[np.array(w['scenarios'][v]) for v in ('minutes','points')]
            n=t['minutes']; y=t['total_points']
            assert abs(float(ps.mean())-f['xpts'])<1e-8
            same=ps[ms==n]
            prior=[q for q in rounds if q.get('kickoff_time') and q['kickoff_time']<f['kickoff'] and p['team_id'] in (q['team_h'],q['team_a'])]
            gap=(np.datetime64(f['kickoff'].rstrip('Z'))-np.datetime64(max(q['kickoff_time'] for q in prior).rstrip('Z')))/np.timedelta64(1,'h') if prior else None
            ep=old[i]['ep_next']
            rows.append(dict(id=i,fixture=fid,name=p['name'],team=p['team'],pos=p['position'],role=m['normal_role'],
                availability=m['availability'],status=old[i]['status'],news=old[i]['news'],rest=float(gap) if gap is not None else None,
                mins=n,xmins=m['xmins'],pm_xmins=f['xmins'],pts=y,xpts=f['xpts'],ep=float(ep) if ep is not None else None,
                start=t['starts'],played=int(n>0),pstart=m['p_start'],pplay=m['p_play'],p60=m['p_60_plus'],p90=m['p_90'],
                **{'min_'+k:v for k,v in quant(ms,n).items()},**{'pts_'+k:v for k,v in quant(ps,y).items()},
                cond=float(same.mean()) if len(same)>=20 else None,cond_draws=len(same),
                **{f'xp_{k}':v for k,v in f['components'].items()},**{f'actual_{k}':v for k,v in d.items()},
                xg=t['expected_goals'],xa=t['expected_assists'],starts_count=t['starts']))
    return rows,sorted(set(actual)-{r['id'] for r in rows})

def err(rows,x,y):
    a=np.array([r[y]-r[x] for r in rows])
    return dict(n=len(a),mae=round(float(abs(a).mean()),4),rmse=round(float(np.sqrt((a*a).mean())),4),bias=round(float(a.mean()),4))
def prob(rows,p,y):
    pp=np.array([r[p] for r in rows]); yy=np.array([r[y] if y in r else int(r['mins']>=int(y)) for r in rows])
    assert min(pp)>=-1e-12 and max(pp)<=1+1e-12
    adjusted=int(((pp<0)|(pp>1)).sum())
    pp=pp.clip(0,1); q=pp.clip(1e-12,1-1e-12)
    return dict(brier=round(float(((pp-yy)**2).mean()),5), logloss=round(float(-(yy*np.log(q)+(1-yy)*np.log1p(-q)).mean()),5),
        adjusted=adjusted,bins=[dict(n=int(i.sum()),pred=round(float(pp[i].mean()),4),obs=round(float(yy[i].mean()),4)) if i.any() else None
        for i in [(pp>=a)&(pp<(a+.1 if a<.9 else 1.01)) for a in np.arange(10)/10]])
def scores(rows):
    paired=[r for r in rows if r['ep'] is not None]; cond=[r for r in rows if r['cond'] is not None]
    return dict(mm=err(rows,'xmins','mins'), pm=err(rows,'xpts','pts'),
       paired_pm=err(paired,'xpts','pts'),official_ep_next=err(paired,'ep','pts'),
       start=prob(rows,'pstart','start'),play=prob(rows,'pplay','played'),p60=prob(rows,'p60','60'),p90=prob(rows,'p90','90'),
       min_coverage=float(np.mean([r['min_lo']<=r['mins']<=r['min_hi'] for r in rows])),
       pts_coverage=float(np.mean([r['pts_lo']<=r['pts']<=r['pts_hi'] for r in rows])),
       pts_pit=list(map(int,np.histogram([r['pts_midpit'] for r in rows],bins=np.linspace(0,1,11))[0])),
       min_pit=list(map(int,np.histogram([r['min_midpit'] for r in rows],bins=np.linspace(0,1,11))[0])),
       conditional_pm=err(cond,'cond','pts'),unconditional_same_rows=err(cond,'xpts','pts'),
       mins_points_error_correlation=float(np.corrcoef([r['mins']-r['xmins'] for r in rows],[r['pts']-r['xpts'] for r in rows])[0,1]),
       components={k:err([{**r,'outcome':r.get('actual_'+v,0)} for r in (rows if k!='save_points' else [s for s in rows if s['pos']==1])],'xp_'+k,'outcome')
          for k,v in dict(goal_points='goals_scored',assist_points='assists',cs_points='clean_sheets',save_points='saves',expected_bonus='bonus',dc_points='defensive_contribution').items()})
def groups(rows,key):
    return {str(k):dict(mm=err(v,'xmins','mins'),pm=err(v,'xpts','pts')) for k,v in sorted(C.defaultdict(list, {k:[r for r in rows if key(r)==k] for k in {key(r) for r in rows}}).items())}

if __name__=='__main__':
    rounds=load('fixtures.json')
    rows,missing=outcomes(Path('.'),13,rounds)
    earlier,missing12=outcomes(Path('baseline12'),12,rounds)
    out=dict(gw13=scores(rows),gw12=scores(earlier),missing13=missing,missing12=missing12,
       by={k:groups(rows,f) for k,f in dict(position=lambda r:r['pos'],team=lambda r:r['team'],role=lambda r:r['role'],
               status=lambda r:r['status'],availability=lambda r:r['availability'],
               pl_rest=lambda r:'≤96h' if r['rest']<=96 else '>96h').items()})
    Path('audit.json').write_text(json.dumps(out,indent=2))
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with open('observations.csv','w') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print(json.dumps({k:out[k] for k in ('gw13','gw12','missing13','missing12')},indent=2))
