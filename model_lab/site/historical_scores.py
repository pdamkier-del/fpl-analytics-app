"""Extend the existing evaluation projection with verified historical B replays."""

import argparse
import csv
import gzip
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from statistics import mean

from model_lab.engine.archive import file_sha, read
from model_lab.engine.contracts import DRAWS, canonical, digest, require, timestamp, validate_vector
from model_lab.engine.historical import (ARMS, BASE, COORDINATES, GWS, INDEX_SHA, MODEL, RUNTIME, SCHEMA as REPLAY,
                                         Origin, check_result, checked, keyed)
from model_lab.engine.workspace import signed_result
from model_lab.pm.archive_input import PRIVATE_FIELD, PRIVATE_TEXT
from model_lab.site.evaluation import (EVALUATOR, ISSUED_REVIEW, METRICS, REPORT_SHA, REVIEW, REVIEW_PATH, ROW_FIELDS,
                                      TARGETS, blob, check_bytes, issued_snapshot, losses, pinned_scorer, weekly_report)
from model_lab.site.export_data import save

SCHEMA = 'fpl.model-lab.historical-scores/2.0'
ROLE_SCHEMA = 'fpl.model-lab.historical-scores/3.0'
COVERAGE = 'fpl.model-lab.historical-coverage/1.0'
ROLE_FIELDS = ('fixture_uuid','player_uuid','expected_role')
PAIR_CONTEXT = ('season','origin','cutoff','target_gw','lead','grain','targets','label_revision','inputs','cohort')
LABEL_BASIS = {'verified_final_fixture_history','official_final_GW_all_zero'}
RECOVERY_FILES = {'target.csv.gz':Path('inputs/target.csv.gz'),
                  'reconstructed_training_features.csv.gz':Path('source')/BASE/'reconstructed_training_features.csv.gz'}


def gw6_recovery(path, name, source):
    """Publish the two retained public inputs required for exact GW6 recovery."""
    origin = source['receipt']['origin']
    require(origin['gw']==6 and name in RECOVERY_FILES,'Unknown historical recovery asset')
    expected = (origin['source_hashes']['target.csv.gz'] if name=='target.csv.gz' else
                origin['goal_head_sources']['reconstructed_training_features'])
    payload = checked(path,expected).read_bytes()
    raw = gzip.decompress(payload)
    require(not PRIVATE_TEXT.search(raw),'Private content in historical recovery data')
    rows = csv.DictReader(raw.decode().splitlines())
    require(not any(PRIVATE_FIELD.fullmatch(field) for field in rows.fieldnames),'Private historical field')
    cutoff = timestamp(origin['cutoff'])
    if name=='target.csv.gz':
        require(not {'y','started','minutes','actual_points','total_points'} & set(rows.fieldnames),
                'Outcome fields in the historical prediction target')
        require(all(timestamp(r['cutoff'])==cutoff and timestamp(r['target_kickoff'])>cutoff for r in rows),
                'Retained target has a different information clock')
    else:
        require(all(timestamp(r['outcome_known_at'])<cutoff and int(r['gw'])<6 for r in rows),
                'Historical role cache contains future labels')
    return payload


def align(reference, working, reference_scope, working_scope):
    require(reference_scope['class']==working_scope['class']=='retrospective_replay','Invalid evidence class for historical pairing')
    require(all(reference_scope[key]==working_scope[key] for key in PAIR_CONTEXT),'Historical arms use different input, cutoff, outcome or cohort')
    ref, work = keyed(reference),keyed(working)
    for key in sorted(ref.keys() | work.keys()):
        a,b = ref.get(key),work.get(key)
        if a is not None and b is not None:
            require(all(a[key]==b[key] for key in COORDINATES),'Historical arms use different fixture or player identities')
        yield a,b


def trusted_replay(runtime, origin, folder):
    receipt = read(folder/'receipt.json')
    info = {key:value for key,value in receipt.items() if key!='id'}
    require(receipt['schema']==REPLAY and receipt['id']==digest(info) and receipt['origin']==origin.metadata and
            receipt['runtime']['commit']==RUNTIME and receipt['runtime']['model']==MODEL and receipt['draws']==DRAWS,
            'Replay receipt does not identify this pinned origin')
    docs = {}
    for arm in ARMS:
        side = folder/arm
        hashes = receipt['arms'][arm]
        checked(side/'scenarios.json.gz',hashes['scenario_sha256'])
        checked(side/'audit.json',hashes['audit_sha256'])
        doc = check_result(origin,side,arm)
        require(hashes['forecast_sha256']==digest(doc),'Replay forecast differs from receipt')
        cfg = {'joint_role_assignment':arm=='reference','strength':.5 if arm=='reference' else None}
        require(hashes['configuration']==cfg and hashes['configuration_sha256']==digest(cfg),'Unexpected historical model configuration')
        docs[arm] = doc
    audit = read(folder/'reference/audit.json')
    from model_lab.engine.historical import INDEX, archive_index, decoded
    row = archive_index(runtime)['weeks'][origin.gw-1]
    require(audit==decoded(runtime/INDEX/row['audit_file']),'Historical audit differs from the original')
    return receipt,docs


def origin_roles(origin):
    # Freeze cohort roles from the archived predictive PM input for both arms.
    with gzip.open(origin.inputs/'pm.csv.gz','rt') as file:
        reader = csv.DictReader(file)
        if not set(ROLE_FIELDS)<=set(reader.fieldnames):
            return {}
        return {(r['fixture_uuid'],r['player_uuid']):r['expected_role'] or None for r in reader if int(r['gw'])==origin.gw}


def outcomes(repo, report):
    historical = report['historical_backtest']
    require(historical['manifest_sha256']==INDEX_SHA and historical['model_source']==MODEL,'Outcome receipt refers to another historical B archive')
    revision = historical['outcomes_sha256']
    data = json.loads(check_bytes(blob(repo,REVIEW,REVIEW_PATH+'backtest-outcomes.json'),revision,'historical final outcomes'))
    return revision,data['observed_at'],keyed(data['records'])


def measured_pair(rows, targets):
    """The only score population used for either model is the intersection."""
    return {target:sum(row[-2] is not None and row[-1] is not None and target in row[-2] and target in row[-1]
                       for row in rows) for target in targets}


def score(runtime, capsules, replay, repo, weeks, *, role_replays=None, role_request=None):
    report = json.loads(check_bytes(blob(repo,REVIEW,REVIEW_PATH+'report.json'),REPORT_SHA,'weekly report'))
    revision,observed,labels = outcomes(repo,report)
    rows,sources,players,exclusions = [], [], {}, {}
    audit = {'normalized':0,'max_correction':0.}
    require(role_request is None or role_replays is not None,'A research request requires candidate replays')
    study = role_request
    with pinned_scorer(repo) as (metrics,roundoff,*_):
        for gw in weeks:
            origin = Origin.recover(runtime,capsules,gw)
            preset,arms = trusted_replay(runtime,origin,replay/f'gw{gw}')
            candidate = None
            alternative = arms['no-joint-roles']
            if role_replays is not None:
                from model_lab.engine.historical_role import load_candidate
                candidate,alternative = load_candidate(runtime,origin,role_replays/f'gw{gw}',preset)
                if role_request is None:
                    require(study is None or study==candidate['request'],'Role scores mix different requests')
                    study = candidate['request']
                else:
                    require(role_request['schema']==candidate['request']['schema'] and
                            role_request['configuration']==candidate['configuration'] and
                            {'gw':gw,'id':origin.metadata['id']} in role_request['origins'],
                            'Cached replay is incompatible with the experiment request')
            boot = {p['id']:p for p in read(origin.inputs/'bootstrap.json')['elements']}
            roles = origin_roles(origin)
            control = arms['reference']['players']
            frozen = {key:tuple(r[v] for v in COORDINATES)+(roles.get(key),) for key,r in keyed(control).items()}
            scope = {'class':'retrospective_replay','season':origin.metadata['season'],'origin':origin.metadata['id'],
                     'cutoff':origin.metadata['cutoff'],'deadline':origin.metadata['deadline'],'target_gw':gw,'lead':0,
                     'grain':'player_fixture','targets':digest(TARGETS),'label_revision':revision,
                     'inputs':digest({'capsule':origin.metadata['id'],'keeper':preset['keeper_sources'],
                                      'core':preset['runtime']['core_sha256'],'roles':preset['runtime']['role_cache']}),
                     'cohort':digest([frozen[k] for k in sorted(frozen)])}
            fixture_metadata = {r['id']:r for r in read(origin.inputs/'fixtures.json')}
            batch = []
            for a,b in align(control,alternative['players'],scope,scope):
                row = a or b
                key = (row['fixture_uuid'],row['player_uuid'])
                player_id,uid = row['player_id'],row['player_uuid']
                require(boot[player_id]['code']==row['fpl_code'] and boot[player_id]['team']==row['team_id'] and
                        boot[player_id]['element_type']==row['position'],'Retrospective roster does not match archived bootstrap')
                identity = {'name':boot[player_id]['web_name'],'uuid':uid,'code':row['fpl_code']}
                require(player_id not in players or (identity['uuid'],identity['code'])==(players[player_id]['uuid'],players[player_id]['code']),
                        'Reused player ID changed historical identity')
                players[player_id] = identity
                f = fixture_metadata[int(key[0].rsplit('-',1)[-1])]
                require(row['gw']==gw==f['event'] and row['team_id'] in (f['team_a'],f['team_h']) and not f['started'] and
                        timestamp(scope['cutoff'])<timestamp(row['kickoff'])==timestamp(f['kickoff_time']),
                        'Origin schedule or kickoff differs')
                label = labels.get(key)
                prior,after = None,None
                if label is not None:
                    require(all(row[k]==label[k] for k in COORDINATES if k!='kickoff') and
                            timestamp(label['kickoff'])==timestamp(row['kickoff'])<timestamp(observed) and
                            label['label_basis'] in LABEL_BASIS,'Historical label differs from frozen fixture or identity')
                    truth = {'started':label['actual_starts'],'minutes':label['actual_minutes'],'total_points':label['actual_points']}
                    require(type(truth['minutes']) is int and 0<=truth['minutes']<=90 and truth['started'] in (0,1) and
                            type(truth['total_points']) is int,'Invalid official outcome')
                    prior = losses(a,truth,metrics,roundoff,audit) if a is not None else None
                    after = losses(b,truth,metrics,roundoff,audit) if b is not None else None
                else:
                    exclusions['missing_final_label'] = exclusions.get('missing_final_label',0)+1
                batch.append([player_id,uid,row['team_id'],row['position'],roles.get(key),gw,key[0],
                              label['label_basis'] if label else 'missing_final_label',scope['origin'],prior,after])
            matches = measured_pair(batch,TARGETS)
            archived = next(source for source in report['historical_backtest']['weeks'] if source['gw']==gw)
            require(archived['status']=='complete' and archived['scored_rows']==matches['start'],'Historical label coverage differs from verified season report')
            require(isclose(mean(r[-2]['start']['brier'] for r in batch if r[-2]),archived['start_brier'],abs_tol=1e-12) and
                    isclose(mean(r[-2]['points']['mae'] for r in batch if r[-2]),archived['xp_mae'],abs_tol=1e-12),
                    'Retrospective score does not match the season report')
            rows.extend(batch)
            sources.append({**scope, 'gw':gw,'forecast':preset['arms']['reference']['forecast_sha256'],
                            'receipt':preset,'fixtures':len({r[6] for r in batch}),'eligible':len(batch),'matched':matches['start']})
            if candidate is not None:
                sources[-1]['candidate_receipt'] = candidate
    result = {'schema':SCHEMA,'season':report['season'],'class':'retrospective_replay','split':'development_diagnostic',
            'review':REVIEW,'report_sha256':REPORT_SHA,'label_revision':revision,'label_observed_at':observed,
            'evaluator':EVALUATOR,'log_loss_epsilon':metrics.EPS,'roundoff_tolerance':roundoff.TOLERANCE,
            'roundoff':audit,'row_fields':[*ROW_FIELDS[:-1],'origin','values','working'],'sources':sources,
            'targets':TARGETS,'metrics':METRICS,'exclusions':exclusions,'players':players,'rows':rows,
            'scored':sum(r['matched'] for r in sources)}
    if study is not None:
        require(study['origins']==[{'gw':s['gw'],'id':s['origin']} for s in sources],
                'Scored origins differ from the candidate request')
        result.update(schema=ROLE_SCHEMA,analysis=study)
    return result


def six_week_cells(forecast, official, schedule):
    by_id = {r['id']:r for r in official}
    cells = []
    for gw in forecast['gws']:
        fixtures = {r['id']:r for r in schedule if r['gw']==gw}
        players = forecast['players']
        require(all(p['id'] in by_id for p in players),'Forecast contains unknown players')
        prices,roster = 0,0
        seen_players,covered = 0,set()
        for p in players:
            prices += int(p['price_tenths']==by_id[p['id']]['now_cost'])
            roster += int(p['team_id']==by_id[p['id']]['team'] and
                          p['position']==by_id[p['id']]['element_type'])
            week, = [w for w in p['weeks'] if w['gw']==gw]
            expected = {key for key,fx in fixtures.items() if p['team_id'] in (fx['home'],fx['away'])}
            actual = {int(fx['fixture_uuid'].rsplit('-',1)[-1]):fx for fx in week['fixtures']}
            require(len(week['fixtures'])==len(actual),'Duplicate fixture in forecast horizon')
            if expected==actual.keys() and all(timestamp(actual[key]['kickoff'])==timestamp(fixtures[key]['kickoff']) for key in expected):
                covered.update(expected)
                validate_vector(week['scenarios']['minutes'],week['scenarios']['points'],max_minutes=90*len(expected))
                seen_players += 1
        cells.append({'target_gw':gw,'players':len(players),'player_rows':seen_players,'fixtures':len(fixtures),
                      'forecast_fixtures':len(covered),'draws':DRAWS,'price_matches':prices,'roster_matches':roster})
    return cells


def issued_coverage(repo,report):
    origins = []
    with pinned_scorer(repo) as (*_,snapshot):
        for week in report['weeks']:
            if not week.get('publication_commit'):
                continue
            forecast,_,docs,published = issued_snapshot(repo,week,snapshot)
            players=docs['documents']['current-players.json']; fixtures=docs['documents']['live-fixtures.json']
            require(all(d['snapshot_sha256']==forecast['forecast_sha256'] and timestamp(d['fetched_at'])<=timestamp(forecast['data_asof'])
                        for d in (players,fixtures)),'Official roster/fixture archive differs from forecast')
            cells=six_week_cells(forecast,players['players'],fixtures['fixtures'])
            origins.append({'class':'original_as_issued','gw':week['gw'],'cutoff':forecast['data_asof'],'published':published,
                            'deadline':forecast['origin_deadline'],'forecast':forecast['forecast_sha256'],
                            'commit':week['publication_commit'],'model':forecast.get('model_revision') or forecast['model'],
                            'targets':cells,'matched':week.get('scored_rows',0),'evaluation':week['status'],
                            'rolling_ts_state':'unverified_independent_arm_history'})
    return origins


def coverage(repo,runtime,capsules,score_doc,legacy):
    report = weekly_report(repo,ISSUED_REVIEW)
    origins = issued_coverage(repo,report)
    for source in score_doc['sources']:
        origin=Origin.recover(runtime,capsules,source['target_gw'])
        players = [r for r in read(origin.inputs/'bootstrap.json')['elements'] if r['element_type']!=5]
        fixtures = read(origin.inputs/'fixtures.json')
        count=source['eligible'];gw=origin.gw
        cells=[{'target_gw':t,'players':len(players),'player_rows':count if t==gw else None,
                'fixtures':sum(r.get('event')==t for r in fixtures),'forecast_fixtures':source['fixtures'] if t==gw else None,
                'draws':DRAWS if t==gw else None,'price_matches':len(players),'roster_matches':len(players)} for t in range(gw,gw+6)]
        origins.append({'class':'retrospective_replay','gw':gw,'cutoff':source['cutoff'],'deadline':source['deadline'],
                        'forecast':source['forecast'],'commit':RUNTIME,'model':MODEL,'targets':cells,'matched':source['matched'],
                        'evaluation':'complete','rolling_ts_state':'origin_gw_forecasts_only'})
    keys=('required_origin_target_cells','present_origin_target_cells','missing_origin_target_cells','missing_verified_price_snapshots','gates')
    return {'schema':COVERAGE,'season':report['season'],'review':ISSUED_REVIEW,'origins':origins,'warmup_gws':report['historical_backtest']['unsupported_gws'],
            'legacy_2025_26':{key:legacy[key] for key in keys}}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('runtime','capsules','replays','out'):
        cli.add_argument('--'+name,type=Path,required=True)
    cli.add_argument('--legacy',type=Path)
    cli.add_argument('--role-replays',type=Path)
    cli.add_argument('--repo',type=Path,default=Path.cwd())
    cli.add_argument('--gw',type=int,choices=GWS,action='append')
    cli.add_argument('--signing-key',type=Path)
    args=cli.parse_args()
    if args.role_replays is None and args.legacy is None:
        cli.error('--legacy is required for the Historical Engine coverage export')
    document=score(args.runtime,args.capsules,args.replays,args.repo,args.gw or GWS,role_replays=args.role_replays)
    assets={}
    save(args.out,'scores.json',document,assets)
    if args.role_replays is None:
        save(args.out,'coverage.json',coverage(args.repo,args.runtime,args.capsules,document,read(args.legacy)),assets)
    gw6 = next((source for source in document['sources'] if source['gw']==6),None)
    if gw6 and args.role_replays is None:
        recovery = args.out/'gw6-recovery'
        recovery.mkdir(exist_ok=True)
        for name,path in RECOVERY_FILES.items():
            (recovery/name).write_bytes(gw6_recovery(args.capsules/'gw6'/path,name,gw6))
    if args.signing_key:
        (args.out/'signed-scores.json').write_bytes(canonical(signed_result(document,args.signing_key))+b'\n')
    print(json.dumps({'scored':document['scored'],'assets':assets}),flush=True)


if __name__=='__main__':
    main()
