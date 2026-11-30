"""Builder contracts and acceptance receipts from the actual pinned workers."""
from hashlib import sha256
from math import exp, isclose
import os
from pathlib import Path
from statistics import mean

import pytest

from model_lab.engine.archive import read
from model_lab.engine.contracts import PORTS
from model_lab.engine.historical_worker import role_configuration
from model_lab.engine.math_contracts import Operator, validate_graph
from model_lab.engine.operators import MATCH, PLAN, WEEK, WEIGHTED_PLAN, builder_graph
from model_lab.engine.weight_expression import FROZEN_V3, blend, compile_weights, power


EVIDENCE = os.environ.get('FPL_BUILDER_EVIDENCE')
P2 = os.environ.get('FPL_HISTORICAL_EVIDENCE')
P1 = os.environ.get('FPL_WORKSPACE_EVIDENCE')


def test_reference_and_blend_on_fixed_path():
    for spec, expected in ((power(.6), FROZEN_V3), (power(.9), tuple(.9**k for k in range(6)))):
        assert compile_weights(spec)['weights'] == expected
    candidate = compile_weights(blend())
    assert candidate['weights'] == tuple(.4*exp(-k/2)+.6*exp(-k/12) for k in range(6))
    scores, hits, buffer = [50,45,40,55,48,42], [4,0,0,4,0,0], [1,0,0,1,0,0]
    for config, expected in ((power(.6),102.76672),(power(.9),209.28838),(blend(),173.79610393115954)):
        weights = compile_weights(config)['weights']
        assert isclose(sum(w*p-h-b for w,p,h,b in zip(weights,scores,hits,buffer,strict=True)),expected,
                       abs_tol=1e-12,rel_tol=0.)


def symbol(name):
    return {'op':'symbol','name':name}


def operation(op,*args):
    return {'op':op,'args':list(args)}


def test_math_contract_rejects_bad_domain_dimensions_and_dependencies():
    ref = power(.6)
    one = {'op':'const','value':1}
    cases = [
        ({**ref,'schema':'new-version'},'version'),
        ({**ref,'expression':{'op':'import','args':[]}},'operation'),
        ({**ref,'parameters':{'rho':.6,'extra':1},'units':{'rho':{},'extra':{}}},'Unused'),
        ({**ref,'units':{'rho':{'physical_minute':1}}},'integer literal'),
        ({**ref,'units':{'rho':{'invented':1}}},'unit base'),
        ({**ref,'parameters':{'rho':float('nan')}},'finite'),
        (power(-.2),'nonincreasing'),
        (power(1.01),'nonincreasing'),
        (power(True),'finite'),
        ({**ref,'expression':symbol('future_label')},'Unknown symbol'),
    ]
    fn = {**ref,'parameters':{},'units':{}}
    cases.extend(({**fn,'expression':expression},message) for expression,message in (
        (operation('log',symbol('k')),'domain'),(operation('div',one,symbol('k')),'domain'),
        (operation('exp',{'op':'const','value':1000}),'domain'),
        (operation('mul',one,{'op':'const','value':2}),'nonincreasing'),
    ))
    for config, message in cases:
        with pytest.raises(ValueError,match=message):
            compile_weights(config)
    dimless = {**fn,'expression':operation('exp',operation('div',symbol('fast'),symbol('slow'))),
               'parameters':{'fast':1,'slow':2},'units':{'fast':{'physical_minute':1},'slow':{'official_minute':1}}}
    with pytest.raises(ValueError,match='dimensionless argument'):
        compile_weights(dimless)


def test_graph_rejects_bad_ports_cycles_versions_and_outcome_edges():
    stages, sources, register = builder_graph(WEIGHTED_PLAN)
    assert validate_graph(stages,sources,register,PORTS)==('fixture','weekly','plan')
    for test,message in [
        ({**stages['plan'],'operator':WEIGHTED_PLAN+'-other'}, 'Unknown operator/version'),
        ({**stages['plan'],'inputs':{'weekly_samples':'fixture','manager_state':'manager'}}, 'semantic port'),
    ]:
        with pytest.raises(ValueError,match=message):
            validate_graph({**stages,'plan':test},sources,register,PORTS)
    with pytest.raises(ValueError,match='label'):
        validate_graph(stages,{**sources,'archive':('archive_forecast','evaluation')},register,PORTS)
    with pytest.raises(ValueError,match='cycle'):
        validate_graph({'a':{'operator':'same','inputs':{'sample':'b'}},'b':{'operator':'same','inputs':{'sample':'a'}}},
                       {},{'same':Operator((('sample','weekly_samples'),),'weekly_samples','forecast')},PORTS)


def test_historical_role_strength_is_an_explicit_version_and_domain():
    assert role_configuration(0)['joint_role_assignment'] is True
    assert role_configuration(.5)['strength'] == .5
    for value in (True, None, '0', -1e-16, 1+1e-15, float('inf')):
        with pytest.raises(ValueError,match='strength'):
            role_configuration(value)


@pytest.mark.skipif(not(EVIDENCE and P1), reason='Requires the real Builder and Workspace TS receipts')
def test_real_ts_parity_economics_and_stage_reuse():
    root = Path(EVIDENCE)/'ts-examples'
    ref, v41, twin = [read(root/f'{name}.json') for name in ('reference','v41','blend')]
    frozen = [read(Path(P1)/'computed'/f'{name}.json') for name in ('reference','ts')]
    assert [r['plan'] for r in (ref,v41)] == [r['plan'] for r in frozen]
    assert len({r['id'] for r in (ref,v41,twin)}) == 3
    for r in (ref,v41,twin):
        assert r['shortlist']==ref['shortlist'] and len(r['shortlist'])==6
        assert r['plan']['manager']==ref['plan']['manager'] and r['plan']['forecast']==ref['plan']['forecast']
        assert all(r['artifacts'][key]==ref['artifacts'][key] for key in (MATCH,WEEK))
        total = 0.
        for gw,row,weight,buffer in zip(range(13,19),r['plan']['path'],r['plan']['weights'],
                                       r['uncertainty_penalties'],strict=True):
            assert row['gw']==gw and len(row['outgoing'])==len(row['incoming'])==row['transfers']
            assert row['official_hit_points']==4*buffer==4*max(0,row['transfers']-row['free_transfers_before'])
            assert row['free_transfers_after']==min(5,max(0,row['free_transfers_before']-row['transfers'])+1)
            total += weight*row['projected_manager_score']-row['official_hit_points']-buffer
        assert total==r['plan']['objective']
    assert v41['plan']['path']!=ref['plan']['path']
    idx = read(root/'index.json')
    assert idx['numerical_starts']=={MATCH:1,WEEK:0,PLAN:2,WEIGHTED_PLAN:3}
    assert idx['timings']['blend']['reused']=={MATCH:True,WEEK:True,WEIGHTED_PLAN:False}
    assert all(idx['timings']['repeat']['reused'].values())


@pytest.mark.skipif(not(EVIDENCE and P2), reason='Requires the actual archived and reconstructed October forecasts')
def test_role_replay_preserves_reference_and_zero_is_not_the_disabled_arm():
    path = Path(EVIDENCE)
    incumbent = Path(P2)/'replay'
    results = read(path/'role-projection/scores.json')
    prior = read(Path(P2)/'projection/scores.json')
    assert [r[:-1] for r in results['rows']]==[r[:-1] for r in prior['rows']]
    assert results['label_revision']==prior['label_revision'] and results['scored']==2002
    for s in results['sources']:
        gw = s['gw']
        archived = read(incumbent/f'gw{gw}'/'receipt.json')
        half = read(path/('role-.5' if gw==7 else 'role-.5-other')/f'gw{gw}'/'receipt.json')
        assert half['reference_replay']==s['receipt']['id']==archived['id']
        for field in ('forecast_sha256','scenario_sha256','audit_sha256'):
            assert half[field]==archived['arms']['reference'][field]
        assert s['candidate_receipt']['forecast_sha256']!=half['forecast_sha256']
        assert s['candidate_receipt']['scenario_sha256']!=half['scenario_sha256']
        assert s['candidate_receipt']['keeper_sources']==half['keeper_sources']
    off = read(incumbent/'gw7/receipt.json')['arms']['no-joint-roles']
    zero = read(path/'role-0/gw7/receipt.json')
    assert zero['configuration']['strength']==0 and zero['configuration']['joint_role_assignment']
    assert all(zero[field]!=off[field] for field in ('forecast_sha256','scenario_sha256'))
    assert sha256((path/'role-0/gw7/scenarios.json.gz').read_bytes()).hexdigest()==zero['scenario_sha256']
    for j in (-2,-1):
        p = [row[j]['start'] for row in results['rows']]
        assert mean((r['p']-r['y'])**2 for r in p)==mean(r['brier'] for r in p)
    assert sum(a['points']['p']!=b['points']['p'] for *_,a,b in results['rows'])>0
