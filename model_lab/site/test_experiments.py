"""Exercise experiment contracts, recovery, and both actual frozen experiments."""

from math import isclose, log, log1p, sqrt
from pathlib import Path
from statistics import mean
from subprocess import TimeoutExpired
import os
from types import SimpleNamespace

import pytest

from model_lab.engine.archive import read
from model_lab.engine.contracts import digest
from model_lab.experiments import manifest, report
from model_lab.experiments.compare import sufficient_coverage, summarize
from model_lab.experiments.design import factorial, factorial_cells
from model_lab.experiments.log import Log, read_record
from model_lab.experiments.run import Transfers, run_batch
from model_lab.experiments.uncertainty import intervals
from model_lab.site.evaluation import RETROSPECTIVE_PAIR, pair_losses


def row(*, origin='O1', fixture='F1', loss=.25, y=1):
    return {'season':'S','origin':origin,'fixture':fixture,'uuid':'P','target':'start','unit':'probability',
            'grain':'player_fixture','label_revision':'L','metric':'brier','class':'retrospective_replay',
            'split':'development_diagnostic','lead':0,'cutoff':'2026-10-10T07:00:00Z',
            'deadline':'2026-10-10T09:00:00Z','inputs':'I','target_spec':'T','cohort':'C','actual':y,'loss':loss}


def test_explicit_retrospective_pair_contract_and_missingness():
    ref=row()
    assert pair_losses([ref],[row(loss=None)],contract=RETROSPECTIVE_PAIR)[0]['delta'] is None
    with pytest.raises(ValueError,match='ineligible'):
        pair_losses([ref],[ref])
    for key,value in [('class','original_as_issued'),('split','holdout'),('lead',1),('label_revision','L2'),
                      ('actual',0),('unit','minute'),('inputs','I2'),('cohort','C2'),('deadline','2026-10-10T12:00:00Z')]:
        with pytest.raises(ValueError):
            pair_losses([ref],[{**ref,key:value}],contract=RETROSPECTIVE_PAIR)


def paired(ref,working):
    return pair_losses(ref,working,contract=RETROSPECTIVE_PAIR)


def test_common_micro_macro_coverage_and_time_blocks():
    ref=[row(origin='O1' if i<3 else 'O2',fixture=f'F{i}',loss=.1) for i in range(4)]
    a=[{**r,'loss':v} for r,v in zip(ref,(.05,.05,.05,.2),strict=True)]
    p={'A':paired(ref,a)}
    assert isclose(summarize(p,metric='brier')['candidates']['A']['delta'],-.0125)
    assert isclose(summarize(p,metric='brier',aggregation='macro_origin')['candidates']['A']['delta'],.025)
    b=[{**r,'loss':v} for r,v in zip(ref,(.2,None,.1,.1),strict=True)]
    s=summarize({**p,'B':paired(ref,b)},metric='brier')
    assert s['common_n']==3 and s['origin_counts']=={'O1':2,'O2':1}
    assert not sufficient_coverage(s,.75)
    small=intervals(p,metric='brier',origin_order=['O1','O2'],block=3,seed=10,minimum_coverage=1)
    assert small['status']=='insufficient_origins' and small['intervals']=={}
    many=[row(origin=f'O{i+1}',loss=.1) for i in range(12)]
    good={'A':paired(many,[{**r,'loss':.2} for r in many])}
    boot=intervals(good,metric='brier',origin_order=[r['origin'] for r in many],block=3,seed=7,minimum_coverage=1)
    interval=boot['intervals']['A']
    assert all(isclose(interval[k],.1) for k in ('delta','lower','upper'))


def test_factorial_cells_and_synthetic_contrast():
    levels={'role_strength':[.5,.75],'history':[30,90]}
    cells={code:{'role_strength':levels['role_strength'][int(code[0])],'history':levels['history'][int(code[1])],
                 'same_input':'immutable'} for code in ('00','10','01','11')}
    assert factorial_cells(cells,levels)['cells']==['00','10','01','11']
    for bad in ({k:v for k,v in cells.items() if k!='11'},{**cells,'11':{**cells['11'],'same_input':'changed'}}):
        with pytest.raises(ValueError):
            factorial_cells(bad,levels)
    before=[row(loss=2)]
    pairs={key:paired(before,[row(loss=value)]) for key,value in [('A',3),('B',3),('AB',1)]}
    result=factorial(pairs,a='A',b='B',both='AB',factors=list(levels),metric='brier',minimum_coverage=1)
    assert result['contrasts']['interaction']==-3


def fake_plan(n):
    arms=[]
    for i in range(n):
        request={'schema':'fpl.model-lab.role-ablation-request/1.0','case':i}
        arms.append({'ordinal':i,'label':str(i),'request':request,'request_id':digest(request)})
    return {'attempts':arms,'proposal':{'budget_seconds':2}}


def test_runs_preserve_all_transitions_and_explicit_retries(tmp_path):
    doc=fake_plan(5)
    log=Log(tmp_path,doc)
    def interrupted(arm,timeout):
        assert timeout==2
        if arm['ordinal']==1:
            raise TimeoutExpired('isolated-worker',2)
        if arm['ordinal']==2:
            raise RuntimeError('failed worker')
        if arm['ordinal']==3:
            raise KeyboardInterrupt
        return {'request':arm['request'],'numerical_result':1}, {}
    # Use the same error class raised by the actual isolated dispatcher.
    from model_lab.engine.dispatcher import WorkerError
    def execute(arm,timeout):
        try:
            return interrupted(arm,timeout)
        except RuntimeError as err:
            raise WorkerError(str(err)) from err
    run_batch(log,execute)
    reopened=Log(tmp_path,doc)
    assert [reopened.latest[i]['status'] for i in range(5)]==['complete','timeout','failed','cancelled','not_run']
    original=reopened.events.copy()
    run_batch(reopened,lambda arm,timeout:({'request':arm['request'],'numerical_result':2},{}),retry=True)
    again=Log(tmp_path,doc)
    assert again.events[:len(original)]==original
    assert [again.latest[i]['try'] for i in range(5)]==[0,1,1,1,1]
    assert all(event['status']=='complete' for event in again.latest.values())
    with pytest.raises(ValueError):
        again.append(doc['attempts'][0],'complete',artifact='a'*64)
    with pytest.raises(ValueError,match='immutable'):
        Log(tmp_path,{**doc,'proposal':{'budget_seconds':1}})
    event=next((tmp_path/'events').glob('00000-*.json'))
    event.write_bytes(event.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='checksum'):
        Log(tmp_path,doc)


def test_reference_failure_does_not_run_candidates(tmp_path):
    doc=fake_plan(2)
    log=Log(tmp_path,doc)
    def fail(arm,timeout):
        assert arm['ordinal']==0
        raise TimeoutExpired('reference',timeout)
    run_batch(log,fail)
    assert [log.latest[i]['status'] for i in range(2)]==['timeout','not_run']


@pytest.fixture
def evidence():
    root=os.environ.get('FPL_EXPERIMENT_EVIDENCE')
    history=os.environ.get('FPL_HISTORICAL_EVIDENCE')
    if not root or not history:
        pytest.skip('Requires the executed P4 presets and verified P2 score archive')
    return Path(root),Path(history)/'projection/scores.json'


def actual(root,study,history):
    path=root/study
    log=Log(path,read_record(path/'manifest.json'))
    return log,report.document(log,history)


def test_actual_plan_bounds_and_numerical_axis(evidence):
    root,_=evidence
    config=os.environ.get('FPL_EXPLORER_RUNTIME')
    if not config:
        pytest.skip('Requires the original Workspace runtime paths')
    runtime=Transfers(SimpleNamespace(paths=Path(config)))
    proposed=manifest.example('ts')
    assert runtime.plan(proposed)==read_record(root/'ts/manifest.json')
    with pytest.raises(ValueError,match='eleven'):
        runtime.plan({**proposed,'candidates':[manifest.weight_arm(i/20) for i in range(12)]})
    with pytest.raises(ValueError,match='duplicate'):
        runtime.plan({**proposed,'candidates':[manifest.weight_arm(.6)]})
    changed=manifest.weight_arm(.75)
    changed['function']['expression']={'op':'const','value':1}
    with pytest.raises(ValueError,match='same function'):
        runtime.plan({**proposed,'candidates':[manifest.weight_arm(.4),changed]})


def test_actual_historical_scores_and_reuse(evidence):
    root,history=evidence
    journal,data=actual(root,'mm',history)
    assert all(e['status']=='complete' for e in journal.latest.values())
    assert journal.latest[1]['reuse']=={'archive_origins':[7],'worker_origins':[6,8]}
    assert journal.latest[3]['reuse']=={'archive_origins':[6,7,8],'worker_origins':[]}
    assert sum(len(e['reuse']['worker_origins']) for e in journal.latest.values())==8
    stats=data['evaluation']['analysis']
    assert stats['metrics']['start.brier']['uncertainty']['status']=='insufficient_origins'
    assert stats['metrics']['start.brier']['ablation']['status']=='descriptive'
    assert stats['factorial']=='blocked_no_combined_operator'
    original=read(history)
    eps=original['log_loss_epsilon']
    for selected,target,metric in [('start.brier','start','brier'),('start.log_loss','start','log_loss'),
                                  ('zero.probability','zero','probability'),('minutes.rmse','minutes','rmse'),('points.mae','points','mae')]:
        info=stats['metrics'][selected]['summary']
        assert info['common_n']==2002 and list(info['origin_counts'].values())==[667,667,668]
        for i,arm in data['output'].items():
            p=[row[data['targets'].index(target)] for row in arm['probabilities_and_means']]
            y=[row[-2][target]['y'] for row in original['rows']]
            if metric=='log_loss':
                q=[max(eps,min(1-eps,v)) for v in p]
                value=mean(-log(v) if a else -log1p(-v) for v,a in zip(q,y,strict=True))
            elif metric=='probability':
                value=mean(p)
            else:
                value=mean(abs(a-b) if metric=='mae' else (a-b)**2 for a,b in zip(p,y,strict=True))
                if metric=='rmse': value=sqrt(value)
            assert isclose(value,info['reference'] if i=='0' else info['candidates'][i]['score'],abs_tol=1e-14)
    zero,off=data['output']['1'],data['output']['5']
    assert all(a['scenario_sha256']!=b['scenario_sha256'] for a,b in zip(zero['sources'],off['sources'],strict=True))


def test_actual_ts_shortlist_paths_rejection_and_cache(evidence):
    root,history=evidence
    log,data=actual(root,'ts',history)
    assert data['cache']['cold_seconds']>data['cache']['warm_seconds']
    assert set(data['cache']['numerical_starts'].values())=={0,1,6}
    assert all(data['cache']['reused'].values())
    assert all(e['status']=='complete' for e in log.latest.values())
    sp=data['evaluation']['analysis']['stability']
    assert [sp[str(i)]['hits'] for i in range(6)]==[32,20,32,36,36,32]
    assert [sp[str(i)]['same_actions'] for i in range(6)]==[6,1,6,2,2,6]
    for arm in data['output'].values():
        assert all(len(set(gw['squad']))==15 for gw in arm['path'])
    failed,out=actual(root,'invalid',history)
    assert failed.latest[1]['status']=='rejected' and failed.latest[1]['reason']=='invalid_config'
    assert not any(e['ordinal']==1 and e['status']=='running' for e in failed.events)
    assert set(out['output'])=={'0'} and out['evaluation']['analysis']['stability']=={}
