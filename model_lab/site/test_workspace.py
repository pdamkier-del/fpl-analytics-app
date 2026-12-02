"""Check real intervention receipts and the compatible evaluation boundary."""

import base64
import json
from math import isclose, log
import os
from pathlib import Path
import subprocess

import pytest

from model_lab.engine.contracts import timestamp
from model_lab.engine.operators import MATCH, PLAN, WEEK
from model_lab.site.evaluation import joined, losses, pair_losses, pinned_scorer


def read(path):
    return json.loads(path.read_bytes())


def test_original_errors_use_pinned_scorer_and_roundoff():
    with pinned_scorer(Path(__file__).resolve().parents[2]) as (metrics,roundoff,*_):
        forecast = {'p_start':.8,'p_play':1+3e-15,'p60':.7,'p90':.6,'xp':5.,'expected_minutes':85.}
        known = {'started':1,'minutes':90,'total_points':6}
        audit = {'normalized':0,'max_correction':0}
        result = losses(forecast,known,metrics,roundoff,audit)
        assert isclose(result['start']['brier'],.04)
        assert isclose(result['start']['log_loss'],-log(.8))
        assert result['minutes']['mae']==5 and result['points']['mae']==1
        assert result['zero']['p']==0 and forecast['p_play']>1
        assert audit['normalized']==1 and audit['max_correction']<1e-12
        with pytest.raises(ValueError):
            losses({**forecast,'p_start':1+2e-12},known,metrics,roundoff,audit)


def test_final_label_join_rejects_duplicate_wrong_scope_and_time():
    record = {'fixture_uuid':'fixture1','player_uuid':'test-player','kickoff':'2026-11-30T09:00:00Z',
              'team_id':1,'eligible_for_pre_match_validation':True,'fpl_code':10}
    manifest = {'season':'2026-27','recorded_at':'2026-11-30T07:00:00Z','origin_deadline':'2026-11-30T08:00:00Z'}
    key=('2026-27','fixture1','test-player')
    label = {'is_final':True,'kickoff':record['kickoff'],'known_at':'2026-11-30T11:00:00Z',
             'team_id':1,'total_points':0,'minutes':0,'started':0}
    observed=timestamp('2026-11-30T12:00:00Z')
    assert list(joined([record],{key:label},manifest,observed))==[(record,label,None)]
    assert list(joined([record],{},manifest,observed))[0][-1]=='missing_final_label'
    assert list(joined([record],{key:label},{**manifest,'recorded_at':record['kickoff']},observed))[0][-1]=='ineligible_cutoff_or_identity'
    with pytest.raises(ValueError,match='Duplicate'):
        list(joined([record,record],{key:label},manifest,observed))
    for wrong in ({'team_id':2},{'known_at':'2026-11-30T15:00:00Z'},{'kickoff':'2026-11-30T07:00:00Z'}):
        with pytest.raises(ValueError,match='Official label'):
            list(joined([record],{key:{**label,**wrong}},manifest,observed))


def test_paired_losses_require_the_reference_cohort_and_same_label_revision():
    row = {'class':'original_as_issued','season':'2026-27','origin':'forecast','fixture':'fixture1','uuid':'test-player',
           'target':'physical.p','unit':'probability','grain':'player_fixture','label_revision':'one','cohort':'frozen',
           'metric':'brier','loss':0.,'actual':1}
    assert pair_losses([row],[row])[0]['delta']==0
    for other in ({'loss':None},{'unit':'minute'},{'grain':'player_gw'},{'fixture':'blank_or_dgw'},{'label_revision':'two'}):
        assert pair_losses([row],[{**row,**other}])[0]['delta'] is None
    for other in ({'actual':0},{'cohort':'candidate'},{'class':'hypothetical'}):
        with pytest.raises(ValueError):
            pair_losses([row],[{**row,**other}])
    with pytest.raises(ValueError,match='Duplicate'):
        pair_losses([row],[row,row])


@pytest.fixture(scope='module')
def evidence():
    folder = os.environ.get('FPL_WORKSPACE_EVIDENCE')
    if not folder:
        pytest.skip('Requires the verified workspace export')
    return Path(folder)


def test_real_ts_keeps_mm_pm_and_cost_rules(evidence):
    control,working = [read(evidence/'computed'/f'{kind}.json') for kind in ('reference','ts')]
    for stage in (MATCH,WEEK):
        assert control['artifacts'][stage]==working['artifacts'][stage]
    assert control['fixture']==working['fixture']
    assert control['plan']['manager']==working['plan']['manager']
    assert working['plan']['weights']==[.9**i for i in range(6)]
    assert working['manifest']['stages'][-1]['parameters']=={'rho':.9,'shortlist_rho':.6}
    assert working['artifacts'][PLAN]!=control['artifacts'][PLAN]
    assert any(b['incoming']!=a['incoming'] for a,b in zip(control['plan']['path'],working['plan']['path'],strict=True))
    for run in (control,working):
        assert all(row['official_hit_points']==4*max(0,row['transfers']-row['free_transfers_before']) for row in run['plan']['path'])
    index=read(evidence/'computed'/'index.json')
    assert index['numerical_starts']=={MATCH:3,WEEK:0,PLAN:4}
    assert all(next(row for row in index['examples'] if row['run']==working['id'])['reused'][key] for key in (MATCH,WEEK))


def test_real_pm_is_exact_and_mm_changes_the_correct_downstream_fields(evidence):
    control,mm,pm = [read(evidence/'computed'/f'{kind}.json') for kind in ('reference','mm','pm')]
    orig = read(evidence/'data'/'matches'/'121.json')
    roster = {row['id']:row for row in orig['players']}
    for key in ('timeline','events','bonus_bps'):
        assert pm['fixture'][key]==control['fixture'][key]
        assert mm['fixture'][key]!=control['fixture'][key]
    for row in pm['fixture']['rows']:
        original = roster[row['id']]
        assert original['minutes']==row.get('minutes',original['minutes'])
        assert row.get('points',original['points'])==[p+int(m>0) for p,m in zip(original['points'],original['minutes'],strict=True)]
        assert isclose(row['xmin'],original['weekly']['xmins'],abs_tol=1e-8)
    key=mm['request']['intervention']['player_uuid']
    player = next(row for row in mm['fixture']['rows'] if row['uuid']==key)
    assert roster[player['id']]['weekly']['xmins']!=player['xmin'] and roster[player['id']]['weekly']['xpts']!=player['xp']
    assert mm['plan']['manager']==control['plan']['manager']
    assert mm['plan']['forecast']!=control['plan']['forecast']
    assert len(mm['fixture']['affected'])==49


def test_signed_offline_result_matches_the_request_and_pinned_runtime(evidence, tmp_path):
    folder=evidence/'offline'
    signed=read(folder/'signed.json')
    payload=tmp_path/'payload.json'
    payload.write_bytes(base64.b64decode(signed['payload']))
    signature=tmp_path/'sig.bin'
    signature.write_bytes(base64.b64decode(signed['signature']))
    subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-inkey',str(folder/'public.pem'),
                    '-in',str(payload),'-sigfile',str(signature)],check=True)
    run=read(payload)
    assert run['request']==read(folder/'browser-request.json')
    assert run['runtime']==read(evidence/'computed'/'reference.json')['runtime']
    assert run['fixture']['affected']
