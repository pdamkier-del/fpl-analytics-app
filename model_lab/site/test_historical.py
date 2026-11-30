"""Historical adapter, pairing and archive coverage contracts."""

import json
from math import fsum, log
import os
from pathlib import Path

import pytest

from model_lab.engine.contracts import ContractError, DRAWS, digest
from model_lab.engine.historical import ARMS, GWS, Origin, check_result, checked
from model_lab.site.evaluation import pinned_scorer
from model_lab.site.historical_scores import align, measured_pair, six_week_cells, trusted_replay

SCOPE = {'class':'retrospective_replay','season':'synthetic','origin':'O6','cutoff':'predeadline',
         'target_gw':6,'lead':0,'grain':'player_fixture','targets':'probability-targets','label_revision':'L1',
         'inputs':'fixed-capsule','cohort':'frozen-reference'}


def row(player,club,kickoff='2026-10-10T11:30:00Z'):
    return {'fixture_uuid':'F101' if club==1 else 'F102','player_uuid':str(player),'player_id':player,
            'fpl_code':100+player,'team_id':club,'position':2,'gw':6,'kickoff':kickoff}


def test_shared_population_matches_the_handoff_oracle():
    oracle = [(row(1,1),.8,.9,1),(row(2,1),.3,.4,0),(row(3,2),.2,.6,1)]
    ref = [{**r,'p':p} for r,p,_,_ in oracle]
    work = [{**r,'p':p} for r,_,p,_ in oracle][::-1]
    labels = {r['player_id']:y for r,_,_,y in oracle}
    with pinned_scorer(Path(__file__).resolve().parents[2]) as (metrics,*_):
        def measure(a,b,club=None,player=None):
            sectors = [(a,b) for a,b in align(a,b,SCOPE,SCOPE) if a and b and
                       (club is None or a['team_id']==club) and (player is None or a['player_id']==player)]
            return [[fsum(metrics.bernoulli(row[i]['p'],labels[row[i]['player_id']])[m] for row in sectors)/len(sectors)
                     for i in range(2)] for m in ['brier','log_loss']]
        brier, ll = measure(ref,work)
        assert brier==pytest.approx([.77/3,.33/3])
        assert ll==pytest.approx([-log(.8*.7*.2)/3,-log(.9*.6*.6)/3])
        assert measure(ref,work,club=1)[0]==pytest.approx([.065,.085])
        assert measure(ref,work,club=2)[0]==pytest.approx([.64,.16])
        assert measure(ref,work,player=1)[0]==pytest.approx([.04,.01])
        assert measure(ref,work[1:])[0]==pytest.approx([.065,.085])
        assert measure(ref,ref)[0][0]==measure(ref,ref)[0][1]
    added = row(4,2)
    missing = list(align(ref,work[1:]+[added],SCOPE,SCOPE))
    assert sum(a is None for a,b in missing)==1 and sum(b is None for a,b in missing)==1
    assert measured_pair([[{'start':{}} if a else None,{'start':{}} if b else None] for a,b in missing],['start'])=={'start':2}


@pytest.mark.parametrize('bad',[{'origin':'O7'},{'lead':1},{'label_revision':'L2'},{'cutoff':'later'},
                               {'grain':'player_gw'},{'targets':'minutes'},{'inputs':'other'},
                               {'cohort':'candidate'},{'class':'hypothetical'}])
def test_pairing_rejects_mixed_information_and_units(bad):
    with pytest.raises(ContractError):
        list(align([row(1,1)],[row(1,1)],SCOPE,{**SCOPE,**bad}))


def test_duplicate_and_retimed_fixtures_are_rejected():
    data = row(1,1)
    with pytest.raises(ContractError,match='duplicated'):
        list(align([data,data],[data],SCOPE,SCOPE))
    with pytest.raises(ContractError,match='different fixture'):
        list(align([data],[{**data,'kickoff':'2026-10-12T10:00:00Z'}],SCOPE,SCOPE))


def test_blank_double_and_no_appearance_have_distinct_coverage():
    fixtures = [{'id':k,'home':1,'away':2,'gw':7,'kickoff':f'2026-10-{date}T19:00:00Z'}
                for k,date in [(1,17),(2,20)]]
    doubles = [{'fixture_uuid':f'F-{f["id"]}','kickoff':f['kickoff']} for f in fixtures]
    def week(gw, fixtures, played):
        return {'gw':gw,'fixtures':fixtures,'scenarios':{'minutes':[played]*DRAWS,'points':[7 if played else 0]*DRAWS}}
    packed = {'gws':[6,7],'players':[{'id':1,'team_id':1,'position':2,'price_tenths':55,
              'weeks':[week(6,[],0),week(7,doubles,142)]}]}
    boot = [{'id':1,'team':1,'element_type':2,'now_cost':55}]
    blank,double = six_week_cells(packed,boot,fixtures)
    assert blank['fixtures']==blank['forecast_fixtures']==0
    assert double['fixtures']==double['forecast_fixtures']==2 and double['player_rows']==1
    packed['players'][0]['weeks'][1]=week(7,doubles,0)
    assert six_week_cells(packed,boot,fixtures)[-1]['player_rows']==1
    packed['players'][0]['weeks'][1]=week(7,doubles[:1],71)
    assert six_week_cells(packed,boot,fixtures)[-1]['player_rows']==0


@pytest.fixture(scope='module')
def evidence():
    path=os.environ.get('FPL_HISTORICAL_EVIDENCE')
    if not path:
        pytest.skip('Requires verified GW6–8 replay and scored publication')
    return Path(path)


def test_recovered_reference_reproduces_archive_and_real_working_arm(evidence):
    runtime=Path(os.environ['FPL_HISTORICAL_RUNTIME'])
    for gw in GWS:
        origin=Origin.recover(runtime,evidence/'capsules',gw)
        folder=evidence/'replay'/f'gw{gw}'
        receipt,docs=trusted_replay(runtime,origin,folder)
        assert receipt['reference_parity']=='exact_scalars_and_match_audits'
        assert receipt['draws']==DRAWS and receipt['rng']['across_arms']=='marginals_only'
        assert receipt['arms']['reference']['forecast_sha256']!=receipt['arms']['no-joint-roles']['forecast_sha256']
        assert docs['reference']['code_hashes']==docs['no-joint-roles']['code_hashes']
        assert any(a['p_start']!=b['p_start'] or a['xp']!=b['xp']
                   for a,b in zip(docs['reference']['players'],docs['no-joint-roles']['players'],strict=True))
        for arm in ARMS:
            paths=folder/arm
            assert check_result(origin,paths,arm)['gw']==gw
            checked(paths/'scenarios.json.gz',receipt['arms'][arm]['scenario_sha256'])


def test_scored_publication_keeps_originals_and_diagnostic_coverage_separate(evidence):
    folder=evidence/'projection'
    data=json.loads((folder/'scores.json').read_bytes())
    coverage=json.loads((folder/'coverage.json').read_bytes())
    assert data['scored']==2002 and all(r[-2]['start']['y']==r[-1]['start']['y'] for r in data['rows'])
    assert sorted(s['matched'] for s in data['sources'])==[667,667,668]
    assert all(s['class']=='retrospective_replay' and s['targets']==digest(data['targets']) for s in data['sources'])
    originals=[o for o in coverage['origins'] if o['class']=='original_as_issued']
    assert [o['gw'] for o in originals]==[8,9,10,11,12,13]
    assert all(len(o['targets'])==6 and all(cell['player_rows']==cell['players'] for cell in o['targets']) for o in originals)
    assert [o['matched'] for o in originals if o['evaluation']=='pending_results']==[0,0]
    replays=[o for o in coverage['origins'] if o['class']=='retrospective_replay']
    assert all(o['targets'][0]['draws']==400 and all(t['draws'] is None for t in o['targets'][1:]) for o in replays)
    assert coverage['legacy_2025_26']['missing_origin_target_cells']==196
