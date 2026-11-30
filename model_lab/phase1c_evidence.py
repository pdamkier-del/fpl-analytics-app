"""Independent mathematical probes and a per-row evidence inventory for Phase 1C."""
import argparse
from collections import Counter, deque
import json
from math import floor, fsum, isclose
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

from model_lab.audit_phase1 import audit_match
from model_lab.catalog import load_public_library
from model_lab.catalog_contracts import PORT_LINKS
from model_lab.engine.archive import LAB, Original, RuntimePaths, read
from model_lab.engine.contracts import canonical, require, timestamp
from model_lab.engine.dispatcher import worker_env


def quantile(values, probability):
    ordered = sorted(values)
    i = probability*(len(ordered)-1)
    j = floor(i)
    return ordered[j]+(i-j)*(ordered[min(j+1,len(ordered)-1)]-ordered[j])


def verify_archive(paths):
    archive = Original(paths)
    archive.verify_prepared()
    forecast = archive.forecast
    archive.validate_weekly(forecast)
    times = forecast['component_source_asof']
    require(max(map(timestamp,times.values())) == timestamp(forecast['data_asof']) and
            timestamp(times['original_B_PM']) < timestamp(times['official_GK_roster']), 'Wrong origin cutoff')

    indexed = {(row['fixture_id'],row['player_id']):row for row in read(paths.companion/'gk-mm.json')['players']}
    moments = distributions = 0
    for player in forecast['players']:
        for week in player['weeks']:
            require(len(week['fixtures']) == 1, 'GW13–18 mathematical probe expects a single fixture per player week')
            fixture = week['fixtures'][0]
            row = indexed[fixture['fixture_uuid'],player['player_uuid']]
            probs = row['minute_pmf']
            require(len(probs) == 91 and min(probs) >= 0 and isclose(fsum(probs),1,abs_tol=1e-12), 'Invalid probability mass')
            for key, expected in {'xmins':fsum(i*p for i,p in enumerate(probs)), 'p_60_plus':fsum(probs[60:]),
                                  'p_90':probs[90], 'p_play':1-probs[0]}.items():
                require(abs(row[key]-expected) <= 1e-8, f'Wrong physical MM moment: {key}')
            require(abs(row['xmins']-week['xmins']) <= 1e-8 and abs(row['p_play']-week['p_play']) <= 1e-8,
                    'Wrong physical MM projection')
            moments += 1

            minutes,points = (week['scenarios'][name] for name in ('minutes','points'))
            distribution = fixture['distribution']
            n = len(points)
            minute_bins = Counter(0 if m == 0 else 1 if m < 60 else 2 if m < 90 else 3 for m in minutes)
            probability = {f'p_{level}_plus':sum(x>=level for x in points)/n for level in (2,5,10)}
            calculated = {'draws':n,'p_zero':minute_bins[0]/n,'p_90':minute_bins[3]/n,
                          'p_60_plus':(minute_bins[2]+minute_bins[3])/n,'pm_expected_minutes':sum(minutes)/n,
                          **probability}
            require(all(distribution[name] == val for name,val in calculated.items()), 'Published PM summary differs from its draws')
            require(distribution['minute_bins'] == [minute_bins[k]/n for k in range(4)], 'Wrong minute bin')
            require(all(abs(quantile(points,q)-value) < 1e-9
                        for q,value in zip((.1,.9),distribution['points_interval80'],strict=True)), 'Wrong PM quantile')
            require(abs(fsum(fixture['components'].values())-sum(points)/n) < 1e-9 and
                    abs(fixture['xpts']-sum(points)/n) < 1e-9, 'Score component reconciliation fails')
            distributions += 1

    require(moments == distributions == len(indexed) == 4044, 'Incomplete archive mathematical probes')
    return {'cohort':len(archive.players),'fixtures':len(archive.fixtures),'physical_pmfs':moments,
            'pm_point_and_minute_summaries':distributions,'source_asof':times,
            'forecast_sha256':archive.sha, 'projection_coverage':'every published player × week, one fixture per week'}


def verify_roles():
    """Known role shares and feature products on the frozen numerical functions."""
    import pandas as pd
    from fpl_v1_1_model.role_history import RoleHistory
    from run_soft_role_defcon import AXES, BASE_FEATURES, ROLES, add_axes, design

    history = RoleHistory()
    history.add_game(1,1,'one',[{'player_uuid':'A','role':'CB','minutes':90,'started':True,'disagreement':True}])
    history.add_game(1,2,'two',[{'player_uuid':'A','role':'DM','minutes':45,'started':True},
                                {'player_uuid':'G','role':'GK','minutes':90,'started':True},
                                {'player_uuid':'B','role':'ST','minutes':30,'started':False}])
    history.add_game(1,3,'cutoff',[{'player_uuid':'A','role':'ST','minutes':90,'started':True}])
    state, capacities, games = history.state(1,3,half_life=1)
    outfield = set(ROLES)-{'GK'}
    weights = {role:(.5 if role in ('CB','DM') else 0)+.05 for role in outfield}
    require(len(games) == 2 and set(state['A']['q']) == outfield and
            all(isclose(state['A']['q'][role],weight/fsum(weights.values())) for role,weight in weights.items()) and
            state['G']['q'] == {'GK':1.} and state['B']['q'] == {}, 'Wrong support or smoothing in tactical role law')
    require(isclose(capacities['CB'],1/3) and isclose(capacities['DM'],2/3) and isclose(capacities['GK'],2/3) and
            isclose(state['A']['H']['CB'],1/3) and isclose(state['A']['H']['DM'],2/3) and
            isclose(state['A']['evidence'],1.) and isclose(state['A']['disagreement_share'],1/3),
            'Wrong hierarchical role weights or evidence')

    samples = {f'q_{role}_slow':[1/len(outfield) if role in outfield else 0.,float(role=='CM')] for role in ROLES}
    features = {name:[v,2*v] for name,v in zip(BASE_FEATURES,(7.,61.,3.5),strict=True)}
    table = add_axes(pd.DataFrame({**samples,**features}))
    matrix = design(table,'soft')
    axes, products = [],[]
    for axis,roles in AXES.items():
        name = f'axis_{axis}'
        expected = [len(roles)/len(outfield),float('CM' in roles)]
        require(all(isclose(a,b) for a,b in zip(table[name],expected,strict=True)), 'Role-axis contraction differs')
        axes.append('pm.'+name)
        for feature,row in features.items():
            column = f'{feature}__{name}'
            require(all(isclose(value,x*q) for value,x,q in zip(matrix[column],row,expected,strict=True)),
                    'Role × performance changes the physical input unit or the value')
            products.append('pm.'+column)
    return {'axes':axes,'products':products,'tactical_cutoff_excludes_exact_timestamp':True,
            'role_support_cases':['all outfield roles with mass smoothing','GK-only support','no role for unstarted player']}


def coverage(library, archive, match, roles, ts):
    old = read(LAB/'PHASE_1_AUDIT.json')
    by_id = {row['id']:row for row in library['variables']}
    aliases = library['aliases']
    latest = {(row['id'],d['id'],d['layer']) for row in by_id.values() for d in row['direct_dependencies'] or []}
    prior_edges = {tuple(row[:3]):row for row in old['direct_edges']}

    direct = {row['id']:[d['id'] for d in row['direct_dependencies'] or []] for row in library['variables']}
    priority = {}
    queue = deque((node,0) for node in PORT_LINKS)
    while queue:
        node,distance = queue.popleft()
        if node not in priority:
            priority[node] = distance
            queue.extend((upstream,distance+1) for upstream in direct[node])

    proved = {r['id']:r['evidence'] for r in old['definitions'] if r['semantic_status'] == 'PASS'}
    verified_edges = {e:r[5] for e,r in prior_edges.items() if r[4] == 'PASS' and e in latest}

    def record(evidence, ids, pairs=()):
        for ident in ids:
            require(ident in by_id, 'Proof refers to an absent field: '+ident)
            proved[ident] = evidence
        for consumer, upstream in pairs:
            edge = next((e for e in by_id[consumer]['direct_dependencies'] if e['id']==upstream),None)
            require(edge is not None,'Proof refers to an absent dependency: '+consumer+' / '+upstream)
            verified_edges[consumer,upstream,edge['layer']] = evidence

    require(archive['cohort'] == 674 and match['accounting_oracle']['nonzero_negative_intensity_rejected'] and
            match['independent_feature_oracle']['excludes_exact_cutoff'], 'Missing independent accounting/cutoff evidence')
    rolling = [r['id'] for r in old['definitions'] if r['evidence']=='A-PERF-UNIT']
    bps = [r['id'] for r in old['definitions'] if r['evidence']=='A-BPS-UNIT']
    for row in rolling:
        unit = by_id[row.replace('perf_r3_','perf_last_')]['unit']
        require(by_id[row]['unit'] == unit, 'Weighted feature changes the unit')
    for row in bps:
        require(by_id[row]['unit'] == ('count' if row.endswith('_n') else 'BPS/90 min'), 'Wrong BPS history unit')

    bps_parents = [(row, 'pm.' + row.rsplit('_',1)[1] + '_rate90') for row in bps if not row.endswith('_n')]
    record('A-PERF-UNIT',rolling,[(row,base) for row in rolling for base in ('player_uuid','cutoff')
                                if base in direct[row]])
    record('A-BPS-UNIT',bps,bps_parents+[(row,base) for row in bps for base in ('player_uuid','pm.available_at','cutoff')])
    for ident in roles['products']:
        base,axis = ident.removeprefix('pm.').split('__')
        require(by_id[ident]['unit'] == by_id[base]['unit'] and by_id['pm.'+axis]['unit'] == 'fraction',
                'Wrong role × performance unit')
        record('A-PRODUCT-UNIT',[ident],[(ident,base),(ident,'pm.'+axis)])
    record('A-ROLE-LAWS',roles['axes']+['tactical.q','tactical.H','tactical.capacity','tactical.evidence',
                                     'tactical.disagreement_share'],[(axis,'role.q_slow') for axis in roles['axes']])
    record('A-IDENTITY',['fpl_element','team_id','official_element_type','ts.position','ts.price_tenths'],
           [('fpl_element','source.bootstrap'),('team_id','source.bootstrap'),('official_element_type','source.bootstrap'),
            ('ts.position','official_element_type'),('ts.price_tenths','fpl_element')])
    record('A-PORT-SEMANTICS',['ts.data_asof','ts.goalkeeper_evidence_at','pm.expected_minutes','pm.p_10_plus',
                               'xmins','p_play','p60','p90','pm.p10','pm.p90','pm.xPts','weekly.minutes','weekly.points'],
           [('ts.data_asof','cutoff'),('ts.data_asof','ts.goalkeeper_evidence_at'),('pm.expected_minutes','timeline'),
            ('pm.p_10_plus','pm.points'),('pm.p10','pm.points'),('pm.p90','pm.points'),('pm.xPts','pm.points'),
            *[(key,'minute_pmf') for key in ('xmins','p_play','p60','p90')]])
    record('A-SEMANTIC-MISMATCH',['pm.ordinary_intensity','pm.p_red','pm.p_yellow','ts.snapshot.valid','ts.guard.virtual_team'],
           [('pm.ordinary_intensity',key) for key in ('pm.lambda_pen','pm.conditional_penalty_conversion','pm.own_goal_expected_mass')])
    require(ts['draws'] == 400 and ts['captain_pairs'] == 110 and ts['reserve_keeper_replacements']>0,
            'Incomplete TS scorer test')
    record('A-TS-SCORER',['ts.xi','ts.bench','ts.play','ts.autosub.gk','ts.autosub.base','ts.autosub.extra',
                         'ts.captain_matrix','ts.captain','ts.vice','ts.projected_manager_score'],
           [('ts.play','weekly.minutes'),('ts.captain','ts.captain_matrix'),('ts.vice','ts.captain_matrix'),
            ('ts.bench','ts.xi'),('ts.bench','ts.xpts_mean'),('ts.xi','ts.xpts_mean'),
            ('ts.xi','ts.position'),('ts.autosub.gk','ts.play'),('ts.autosub.gk','ts.bench'),
            ('ts.autosub.extra','weekly.points'),('ts.autosub.base','weekly.points'),
            *[('ts.captain_matrix',parent) for parent in ('ts.xi','ts.play','weekly.points')],
            *[('ts.projected_manager_score',parent) for parent in ('ts.autosub.base','ts.captain_matrix','ts.captain','ts.vice')]])

    fail = {r['id'] for r in old['definitions'] if r['semantic_status']=='FAIL'}
    removed_edges = [list(e) for e,r in prior_edges.items() if r[4]=='FAIL' and e not in latest]
    require(fail <= proved.keys() | aliases.keys() and len(removed_edges) == 3, 'Documented corrections are not all evidenced')

    definition_rows = []
    for ident,row in sorted(by_id.items()):
        status = 'BLOCKED' if row['status']=='unknown' else 'PASS' if ident in proved else 'NOT TESTED'
        evidence = 'A-UNKNOWNS' if status=='BLOCKED' else proved.get(ident,'A-SEMANTIC-COVERAGE')
        definition_rows.append([ident,status,evidence,priority.get(ident),row['origin'],row['lifecycle']])
    edge_rows = [[*e,'PASS' if e in verified_edges else 'NOT TESTED',
                  verified_edges.get(e,'A-SEMANTIC-COVERAGE'),priority.get(e[0])] for e in sorted(latest)]
    pending_def = {r['id'] for r in old['definitions'] if r['semantic_status']=='NOT TESTED'}
    pending_edge = {tuple(r[:3]) for r in old['direct_edges'] if r[4]=='NOT TESTED'}
    require(pending_def <= by_id.keys(), 'A prior undecided definition disappeared without a decision')
    rewritten = pending_edge-latest
    superseded = {
        ('ts.guard.virtual_team','ts.guard.manager_state','ts_observation'):
            'Legacy v1 stores a self-contained JSON record. PR66 start-state and transition protocol is separate.',
        ('ts.position','ts.id','ts_deadline'):
            'The projected position value is decoded directly from the official element type.',
    }
    resolved = []
    for c,d,layer in sorted(rewritten):
        new = (aliases.get(c,c),aliases.get(d,d),layer)
        if new in latest:
            resolved.append({'old':[c,d,layer],'replacement':list(new)})
        else:
            require(c in aliases or (c,d,layer) in superseded, 'Missing reason for retired edge: '+c+' / '+d)
            resolved.append({'old':[c,d,layer], 'reason':superseded.get((c,d,layer),'Identity alias retired in favour of its canonical definition.')})
    return {'definition_columns':['id','status','evidence','distance_from_shipped_port','origin','lifecycle'],
            'edge_columns':['consumer','input','time_layer','status','evidence','distance_from_shipped_port'],
            'definitions':definition_rows, 'direct_edges':edge_rows,
            'counts':{'definitions':dict(Counter(row[1] for row in definition_rows)),
                      'edges':dict(Counter(row[3] for row in edge_rows)),
                      'corrected_prior_definitions':len(fail),'removed_erroneous_edges':len(removed_edges),
                      'prior_untested_definitions_reviewed':len(pending_def),'prior_untested_edges_reviewed':len(pending_edge),
                      'prior_untested_now_verified_definitions':len(pending_def & proved.keys()),
                      'prior_untested_now_verified_edges':len(pending_edge & verified_edges.keys()),
                      'reachable_definitions':len(priority),
                      'reachable_definitions_verified':sum(row[3] is not None and row[1]=='PASS' for row in definition_rows),
                      'reachable_edges':sum(row[5] is not None for row in edge_rows),
                      'reachable_edges_verified':sum(row[5] is not None and row[3]=='PASS' for row in edge_rows)},
            'alias_replacements':aliases,'corrected_prior_fields':sorted(fail),'removed_edges':removed_edges,
            'previously_untested_edges_rewritten':resolved}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    paths = RuntimePaths.from_document(read(args.paths))
    library = load_public_library(paths.frozen,paths.manager)
    archive = verify_archive(paths)
    match = audit_match(SimpleNamespace(frozen=paths.frozen))
    roles = verify_roles()
    ts = json.loads(subprocess.check_output([sys.executable,'-m','model_lab.engine.scorer_probe',
                                            '--paths',str(args.paths.resolve())],
                                           cwd=LAB.parent,env=worker_env('manager'),timeout=90))
    result = {'coverage':coverage(library,archive,match,roles,ts), 'fixtures':archive,
              'legacy_kernel_math':{name:match[name] for name in ('accounting_oracle','independent_feature_oracle')},
              'role_interactions':roles,'ts_scorer':ts,'static_counts':library['statistics']}
    args.out.write_bytes(canonical(result)+b'\n')


if __name__ == '__main__':
    main()
