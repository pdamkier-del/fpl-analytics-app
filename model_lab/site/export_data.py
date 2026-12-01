"""Export searchable public views of the original GW13 archive for GitHub Pages."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import io
import json
from math import fsum, isfinite
from pathlib import Path
from zipfile import ZipFile

from model_lab.engine.archive import LAB, Original, RuntimePaths, file_sha, read
from model_lab.engine.contracts import DRAWS, require, timestamp, validate_vector
from model_lab.pm.archive_input import PRIVATE_TEXT, check_json, verify

REPO = 'https://github.com/pdamkier-del/fpl-analytics-app'
INPUT = 'work/current-B-inputs/'
HISTORY = 'data_v1_1/derived/live_locked_inputs/2026-27-v1/player_fixture_observations.csv.gz'
ROLES = INPUT+'roles.csv.gz'
PM = INPUT+'pm.csv.gz'
GOAL = 'work/joint-gk-current/nonpenalty-goal-head.csv.gz'

# Field bindings name a column or stored statistic. Definitions, types and units
# are resolved from the library so the same entry is used on every screen.
OBSERVATIONS = {
    'minutes': ('Officielle minutter','minutes'), 'started': ('Startede','started'),
    'xg': ('xG','pm.xg'), 'xa': ('xA','pm.xa'), 'goals': ('Mål','goals'),
    'fpl_assists': ('FPL-assists','fpl_assists'), 'defcon_count': ('Defensive aktioner','pm.defcon_count'),
    'yellow_cards': ('Gule kort','pm.yellow_cards'), 'fpl_red_cards': ('Røde kort','pm.fpl_red_cards'),
    'saves': ('Redninger','source.official_history'), 'bps': ('Officiel BPS','source.official_history'),
    'total_points': ('Officielle kamppoint','source.official_history'),
    'own_goals': ('Selvmål','source.official_history'),
    'penalties_saved': ('Strafferedninger','source.official_history'),
    'penalties_missed': ('Straffemissere','source.official_history'),
}
ROLES_FIELDS = {'formation': ('Formation','formation'), 'final_role': ('Rolle','final_role')}
ESTIMATES = {
    'control_xmins': ('PM-kontroleksponering','pm.control.expected_minutes'),
    'goal_rate90': ('Målrate pr. 90','pm.goal_rate90'), 'assist_rate90': ('Assistrate pr. 90','pm.assist_rate90'),
    'goal_mu': ('Inklusivt målgennemsnit','pm.goal_mu'), 'assist_mu': ('Assistgennemsnit','pm.assist_mu'),
    'dc_rate90': ('DefCon-rate pr. 90','pm.dc_rate90'), 'mu_dc': ('Forventede defensive aktioner','pm.mu_dc'),
    'lambda_saves': ('Redningsintensitet','pm.lambda_saves'), 'bg_mean_rate90': ('BPS-baggrund pr. 90','pm.bg_mean_rate90'),
    'bg_sd90': ('BPS-spredning pr. 90','pm.bg_sd90'), 'p_yellow': ('Sandsynlighed for gult','pm.p_yellow'),
    'p_red': ('Sandsynlighed for rødt','pm.p_red'), 'p_own_goal': ('Selvmålssandsynlighed','pm.p_own_goal'),
    'pen_conversion': ('Straffekonvertering','pm.pen_conversion'), 'pen_weight': ('Straffevægt','pm.pen_weight'),
    'expected_role': ('Upstream rolle','upstream.expected_role'), 'xi_selected_map': ('Upstream XI','xi_selected_map'),
    **{f'perf_{lag}_{key}': (f'{label} · {period}',f'perf_{lag}_{key}')
       for lag,period in [('last','seneste'),('r3','vægtede seneste tre')]
       for key,label in [('minutes','Minutter'),('goal_assist','Mål + assists'),('xgi','xGI'),('sot','Skud på mål'),
                         ('chances','Chancer'),('dribbles','Driblinger'),('def_actions','Defensive aktioner'),
                         ('pass_acc','Præcise afleveringer'),('gk_actions','Målmandsaktioner'),
                         ('goals_prevented','Forhindrede mål'),('goals_conceded','Indkasserede mål'),
                         ('dispossessed','Boldtab'),('rating_proxy','Præstationsscore')]},
}
NONPENALTY = {
    'inclusive_rate90': ('Inklusiv xG-rate pr. 90','pm.np.inclusive_rate90'),
    'nonpenalty_rate90': ('Åben spil xG-rate pr. 90','pm.np.nonpenalty_rate90'),
    'nonpenalty_role_prior90': ('Rolleprior pr. 90','pm.np.nonpenalty_role_prior90'),
    'np_last_xg': ('Seneste nonpenalty xG','pm.np_last_xg'),
    'np_recent3_xg': ('Vægtet nonpenalty xG','pm.np_recent3_xg'),
    'ordinary_goal_weight': ('Vægt for ordinære mål','pm.ordinary_goal_weight'),
}
GOAL_RATES = {
    'lambda_home_goals': ('Hjemmeholdets målintensitet','pm.lambda_home_goals'),
    'lambda_away_goals': ('Udeholdets målintensitet','pm.lambda_away_goals'),
    'assist_probability_per_goal': ('Assist pr. mål','pm.assist_probability_per_goal'),
    'lambda_pen': ('Straffesparksintensitet','pm.lambda_pen'),
}
MOMENTS = {
    'xmins': ('Forventede fysiske minutter','xmins'), 'p_start': ('Startchance','physical.p'),
    'p_sub_given_not_start': ('Indskiftning givet bænk','physical.q'),
    'start_minutes': ('Minutter givet start','physical.s'), 'sub_minutes': ('Minutter givet indskiftning','physical.c'),
    'p_play': ('Spillechance','p_play'), 'p_60_plus': ('Sandsynlighed for mindst 60 minutter','p60'),
    'p_90': ('Sandsynlighed for 90 minutter','p90'),
}
SCORE = {
    'appearance_points': ('Fremmøde','pm.appearance_pts'), 'goal_points': ('Mål','pm.goal_pts'),
    'assist_points': ('Assists','pm.assist_pts'), 'cs_points': ('Clean sheet','pm.cs_pts'),
    'gc_points': ('Indkasserede mål','pm.gc_pts'), 'save_points': ('Redninger','pm.save_pts'),
    'penalty_save_points': ('Strafferedninger','pm.penalty_save_pts'), 'dc_points': ('DefCon','pm.dc_pts'),
    'negative_points': ('Negative point','pm.negative_pts'), 'expected_bonus': ('Bonus','pm.expected_bonus'),
}
FORECAST = {
    'xpts': ('xP fra 400 træk','pm.xPts'), 'mean_minutes': ('Gennemsnitlige trækminutter','pm.expected_minutes'),
    'p_start': ('Empirisk startchance','pm.p_start'), 'p_10_plus': ('Sandsynlighed for mindst 10 point','pm.p_10_plus'),
    'p10': ('Pointfordelingens 10 %-kvantil','pm.p10'), 'p90': ('Pointfordelingens 90 %-kvantil','pm.p90'),
    'penalty_miss_points': ('Straffemissere · indeholdt i negative point','pm.penalty_miss_pts'),
}
WEEKLY = {
    'xpts': ('TS-input · xP','ts.xpts_mean'), 'p_play': ('TS-input · spillechance','ts.p_play'),
    'xmins': ('Forventede fysiske minutter','xmins'),
    'price_tenths': ('Snapshotpris · £0,1m','ts.price_tenths'),
    'shortlist_value': ('TS-værdi i shortlist fra denne GW','ts.weighted_player_value'),
}
FORMATION = {'distribution': ('Arkiveret formationsfordeling','lineup_components'),
             'expected_xi': ('XI fra største komponent','lineup_components')}
EVENT_COUNTS = {'team_goals':('Alle mål','pm.goal_event'),'ordinary':('Ordinære mål','pm.ordinary_goal_event'),
                'penalty':('Straffemål','pm.penalty_goals'),'own_goal':('Selvmål','pm.goal_event'),
                'unattributed':('Mål uden attribution','pm.goal_event')}
IDENTITY = {'id':('Sæsonens FPL-ID','fpl_element'),'team':('Klub','team_id'),
            'position':('Officiel position','official_element_type'),'price':('Snapshotpris · £0,1m','ts.price_tenths')}
SCHEDULE = {'id':('Officielt kamp-ID','source.fixtures'),'gw':('Gameweek','gw'),'kickoff':('Kickoff','kickoff_at'),
            'score':('Slutresultat','source.fixtures')}
PMF = {'mass':('Fysisk minut-PMF','minute_pmf')}
SCENARIOS = {'minutes': ('Fysiske minutter pr. draw','weekly.minutes'), 'points': ('FPL-point pr. draw','weekly.points')}
FIELD_SETS = {name.lower():value for name,value in (
    ('OBSERVATIONS',OBSERVATIONS),('ROLES',ROLES_FIELDS),('ESTIMATES',ESTIMATES),('NONPENALTY',NONPENALTY),
    ('GOAL_RATES',GOAL_RATES),('MOMENTS',MOMENTS),('SCORE',SCORE),('FORECAST',FORECAST),('WEEKLY',WEEKLY),
    ('FORMATION',FORMATION),('EVENT_COUNTS',EVENT_COUNTS),('IDENTITY',IDENTITY),('SCHEDULE',SCHEDULE),
    ('PMF',PMF),('SCENARIOS',SCENARIOS))}


def asset(base, name):
    return json.loads(gzip.decompress((base/name).read_bytes()))


def csv_rows(archive, name):
    with archive.open(name) as raw, gzip.open(raw,mode='rt',encoding='utf-8',newline='') as decoded:
        yield from csv.DictReader(decoded)


def scalar(value):
    if value in ('','nan','NaN','None',None):
        return None
    if value in ('True','False'):
        return value == 'True'
    try:
        number = float(value)
    except (ValueError,TypeError):
        return value
    require(isfinite(number), 'Unexpected non-finite numeric input')
    return int(number) if number.is_integer() else number


def select(row, binding):
    return {k:scalar(row[k]) for k in binding}


def indexed(rows, fields):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        require(key not in result, 'Duplicate archived row: '+str(fields))
        result[key] = row
    return result


def save(out, relative, document, assets):
    check_json(document)
    encoded = (json.dumps(document,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
    require(not PRIVATE_TEXT.search(encoded), 'Private content in public extractor output')
    target = out/relative
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(encoded)
    assets[relative] = {'sha256':sha256(encoded).hexdigest(),'bytes':len(encoded)}


def public_sources(paths, manifest, input_receipt):
    release = f'{REPO}/releases/tag/{input_receipt["original_tag"]}'
    input_url = f'{REPO}/releases/tag/{input_receipt["release_tag"]}'
    provenance = asset(paths.release,'official-provenance.json.gz')
    frozen_date = provenance['data_at']
    companion = 'https://raw.githubusercontent.com/pdamkier-del/fpl-analytics-app/8c61c34f6df75f5382dc9b8294b47cb7c5fae76c/app/mm-preview/gk/gk-mm.json'
    selected = {
        'forecast':('Originalt samlet forecast', 'forecast.json.gz',manifest['data_cutoff']),
        'formations':('Taktisk MM-snapshot','mm.json.gz',frozen_date),
        'bootstrap':('Officielle spiller- og holdidentiteter samt pris','official-bootstrap.json.gz',provenance['bootstrap_observed_at']),
        'fixtures':('Officielt kampprogram','official-fixtures.json.gz',provenance['fixtures_observed_at']),
    }
    result = {key:dict(label=label,asset=name,sha256=manifest['files'][name],url=release,version=manifest['revision_id'],cutoff=cut)
              for key,(label,name,cut) in selected.items()}
    result['minutes'] = dict(label='Fysiske minut-PMF’er',asset='gk-mm.json',sha256=file_sha(paths.companion/'gk-mm.json'),
                             url=companion,version=manifest['revision_id'],cutoff=manifest['data_cutoff'])
    for key,label,name in (('observations','Officielle spiller–kamp-observationer',HISTORY),
                           ('roles','Historisk rolleklassifikation',ROLES),('estimates','Arkiverede PM-input',PM),
                           ('nonpenalty','Arkiverede nonpenalty-vægte',GOAL)):
        result[key] = dict(label=label,asset=name,sha256=input_receipt['files'][name]['sha256'],
                           url=input_url,version=input_receipt['sha256'],cutoff=frozen_date)
    return result


def read_inputs(bundle, players, fixtures, cutoff):
    histories, roles = defaultdict(list), defaultdict(list)
    included = Counter()
    for source,file,columns,target,clock,kickoff in (
            ('observations',HISTORY,OBSERVATIONS,histories,'available_at','kickoff_at'),
            ('roles',ROLES,ROLES_FIELDS,roles,'available_at','kickoff')):
        for row in csv_rows(bundle,file):
            included[source+'_source_rows'] += 1
            uid = row['player_uuid']
            if uid not in players or not row[clock] or not row[kickoff] or timestamp(row[clock]) >= cutoff:
                continue
            game = row['fixture_uuid'] or row.get('match_id','')
            target[uid].append({'fixture':game,'team':scalar(row['team_id']),'season':row['season'],
                                'gw':scalar(row.get('gw')),'kickoff':row[kickoff],'known':row[clock],
                                'values':select(row,columns)})
            included[source] += 1
        for series in target.values():
            series.sort(key=lambda row:(timestamp(row['kickoff']),row['fixture']))
    estimates = indexed(csv_rows(bundle,PM),('fixture_uuid','player_uuid'))
    cp = indexed(csv_rows(bundle,GOAL),('fixture_uuid','player_uuid'))
    require({k[0] for k in estimates} == set(fixtures) and estimates.keys() == cp.keys(),
            'Prepared inputs disagree on the fixture and player identities')
    require(all(timestamp(r['cutoff']) <= cutoff for r in estimates.values()), 'Prepared input after archive cutoff')
    return histories, roles, estimates, cp, dict(included)


def catalogue_for_ts(library, forecast):
    registered = next(r for r in library['compositions'] if 'flow' in r and r['forecast_sha256']==forecast['forecast_sha256'])
    weights = registered['configuration']['weights']
    require(len(weights)==len(forecast['gws']), 'Shortlist horizon differs from original')
    return weights


def workspace_assets(out, assets, forecast, models, runs, history, replay=None):
    from model_lab.engine.contracts import digest
    from model_lab.engine.workspace import PUBLIC_INDEX, RESULT, reference_for
    from model_lab.site.evaluation import ISSUED_REPORTS, REVIEW

    if runs is None and history is None and replay is None:
        return None
    require(runs is not None and history is not None,'Publish runs with their separate historical dataset')
    index = read(runs/'index.json')
    reference = reference_for(forecast)
    require(index['schema']==PUBLIC_INDEX and index['reference']==reference,'Workspace and Explorer use different references')
    require(all(v['definition'] in models for v in index['capabilities'].values()),'Unknown intervention definition')
    for spec in index['examples']:
        name = spec['request']['intervention']['kind']+'.json'
        require(spec['file']=='workspace/'+name and name in {'reference.json','mm.json','pm.json','ts.json'},
                'Unknown curated run path')
        run = read(runs/name)
        require(run['schema']==RESULT and run['request']==spec['request'] and run['request']['reference']==reference['id'] and
                run['id']==spec['run']==digest({k:v for k,v in run.items() if k!='id'}), 'Run receipt differs from the publication index')
        save(out,spec['file'],run,assets)
    history = read(history)
    require(history['schema']=='fpl.model-lab.historical-scores/1.0' and history['season']==forecast['season'] and
            ISSUED_REPORTS.get(history['review'])==history['report_sha256'] and
            history['class']=='original_as_issued' and all(v['definition'] in models for v in history['targets'].values()),
            'Historical evaluation cannot be attributed to this library')
    save(out,'workspace/index.json',index,assets)
    save(out,'workspace/historical.json',history,assets)
    result = {'index':'workspace/index.json','history':'workspace/historical.json','reference':reference}
    if replay is not None:
        from model_lab.site.historical_scores import COVERAGE, RECOVERY_FILES, SCHEMA, gw6_recovery
        scores, coverage = (read(replay/name) for name in ('scores.json','coverage.json'))
        require(scores['schema']==SCHEMA and coverage['schema']==COVERAGE and scores['class']=='retrospective_replay' and
                scores['season']==coverage['season']==forecast['season'] and scores['targets']==history['targets'] and
                scores['evaluator']==history['evaluator'] and scores['review']==REVIEW and coverage['review']==history['review'],
                'Historical replay uses an incompatible scorer or archive')
        require({(s['target_gw'],s['forecast']) for s in scores['sources']}==
                {(s['gw'],s['forecast']) for s in coverage['origins'] if s['class']=='retrospective_replay'},
                'Historical replay and coverage origins differ')
        for key,name,doc in (('replay','workspace/replay-scores.json',scores),('coverage','workspace/coverage.json',coverage)):
            save(out,name,doc,assets)
            result[key] = name
        gw6 = next((source for source in scores['sources'] if source['gw']==6),None)
        if gw6:
            for name in RECOVERY_FILES:
                payload = gw6_recovery(replay/'gw6-recovery'/name,name,gw6)
                relative = 'workspace/gw6-recovery/'+name
                dest = out/relative
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(payload)
                assets[relative] = {'sha256':sha256(payload).hexdigest(),'bytes':len(payload)}
    return result


def builder_assets(out, assets, paths, workspace, folder, historical, replay):
    from model_lab.engine.builder import INDEX, RESULT, REQUEST, builder_runtime
    from model_lab.engine.contracts import digest
    from model_lab.engine.operators import MATCH, WEEK
    from model_lab.engine.weight_expression import blend, compile_weights, power
    from model_lab.engine.workspace import runtime_key
    from model_lab.site.historical_scores import ROLE_SCHEMA

    require(workspace and replay and folder and historical,'Builder requires the established Workspace and Historical Engine')
    index = read(folder/'index.json')
    common = runtime_key(paths,workspace['reference'])
    require(index['schema']==INDEX and index['reference']==workspace['reference'] and
            index['workspace_runtime']==common and index['runtime']==builder_runtime(common),
            'Builder export uses another reference or execution runtime')
    baseline = read(folder/'reference.json')
    for label, fn in (('reference',power(.6)),('v41',power(.9)),('blend',blend())):
        run = read(folder/f'{label}.json')
        compiled = compile_weights(fn)
        relative = f'builder/{label}.json'
        require(index['examples'][label]=={'path':relative,'id':run['id']} and run['schema']==RESULT and
                run['request']['schema']==REQUEST and run['request']['reference']==index['reference']['id'] and
                run['request']['origin']==index['reference']['origin'] and run['runtime']==index['runtime'] and
                run['id']==digest({k:v for k,v in run.items() if k!='id'}) and run['function_id']==compiled['sha256'] and
                run['plan']['weights']==list(compiled['weights']) and run['shortlist']==baseline['shortlist'] and
                all(run['artifacts'][op]==baseline['artifacts'][op] for op in (MATCH,WEEK)) and
                run['plan']['forecast']==baseline['plan']['forecast'] and run['plan']['manager']==baseline['plan']['manager'],
                'Builder run or fixed upstream evidence differs from the index')
        save(out,relative,run,assets)
    old, candidate = read(replay/'scores.json'), read(historical)
    require(candidate['schema']==ROLE_SCHEMA and candidate['analysis']['configuration']['strength']==.75 and
            all(candidate[k]==old[k] for k in ('targets','evaluator','season','review','label_revision','players','row_fields')) and
            [row[:-1] for row in candidate['rows']]==[row[:-1] for row in old['rows']] and
            [{k:v for k,v in s.items() if k!='candidate_receipt'} for s in candidate['sources']]==old['sources'],
            'Role-strength scores use another reference, cohort or evaluator')
    require(all(s['candidate_receipt']['runtime']['adapter_sha256']==file_sha(LAB/'engine/historical_worker.py')
                for s in candidate['sources']), 'Role-strength scores use another adapter revision')
    graph = index['graph']
    # Port names are public contract metadata. Keep them as values so the
    # shared archive guard continues to reject private manager_state objects.
    public_graph = {'ports':list(graph['ports'].items()),'external':graph['external'],
                    'stages':{name:{'operator':stage['operator'],'inputs':list(stage['inputs'].items())}
                              for name,stage in graph['stages'].items()}}
    save(out,'builder/index.json',{**index,'graph':public_graph},assets)
    save(out,'builder/role-scores.json',candidate,assets)
    return {'index':'builder/index.json','role_scores':'builder/role-scores.json',
            'workspace_runtime':index['workspace_runtime']}


def experiment_assets(out, assets, root, paths, workspace, builder, replay, role_scores, forecast):
    from model_lab.engine.contracts import digest
    from model_lab.experiments import manifest, report
    from model_lab.experiments.log import Log, read_record
    from model_lab.ts.replay import synthetic_manager

    require(workspace and builder and replay and role_scores,'Experiment Lab extends the existing Builder and Historical Engine')
    raw=synthetic_manager(forecast)
    synthetic=sorted(p['id'] for p in raw['squad'])
    builder_index=read(builder/'index.json')
    archived_role=read(role_scores)
    index={'schema':'fpl.model-lab.experiment-index/1.0','examples':{},
           'proposals':{kind:manifest.example(kind) for kind in ('mm','ts')},'synthetic_start':synthetic}
    for label in ('mm','ts','invalid'):
        home=root/label
        spec=read_record(home/'manifest.json')
        log=Log(home,spec)
        document=report.document(log,replay/'scores.json')
        check_json(spec)
        require(len(log.latest)==(2 if label=='invalid' else 6) and
                [e['status'] for _,e in sorted(log.latest.items())]==
                (['complete','rejected'] if label=='invalid' else ['complete']*6),'Incomplete public experiment or rejection')
        if label=='mm':
            require(spec['proposal']==index['proposals']['mm'] and spec['dataset']['source']==manifest.HISTORY_SHA and
                    spec['binding']['runtime']==archived_role['sources'][0]['candidate_receipt']['runtime'],
                    'Public MM experiment uses another data or source version')
            shared=[s['candidate_receipt']['forecast_sha256'] for s in archived_role['sources']]
            require([s['forecast_sha256'] for s in document['output']['3']['sources']]==shared,
                    'Public MM strength 0.75 differs from Builder')
            index['historical_binding']=spec['binding']
        else:
            require(spec['proposal']['kind']=='ts' and spec['binding']['runtime']==builder_index['runtime'] and
                    spec['dataset']['origin']==workspace['reference']['origin'] and spec['dataset']['start_sha256']==digest(raw)
                    and spec['dataset']['start_players']==synthetic,'Public TS experiment uses another archive or synthetic state')
            require(document['output']['0']['run']==read(builder/'reference.json'),'Experiment reference differs from Builder')
            if label=='ts':
                require(spec['proposal']==index['proposals']['ts'] and document['output']['3']['run']==read(builder/'v41.json')
                        and document['output']['5']['run']==read(builder/'blend.json'),'TS sweep differs from the verified Builder cases')
            else:
                require(log.latest[1]['reason']=='invalid_config' and '1' not in document['output'],'Invalid control unexpectedly ran')
        relative=f'experiments/{label}.json'
        save(out,relative,document,assets)
        index['examples'][label]={'file':relative,'id':document['id']}
    save(out,'experiments/index.json',index,assets)
    return {'index':'experiments/index.json'}


def export(paths, inputs, library, out, *, runs=None, history_path=None, replay=None, builder=None, role_scores=None,
           experiments=None):
    archive = Original(paths)
    forecast = archive.forecast
    archive.validate_weekly(forecast)
    manifest = read(paths.release/'manifest.json')
    original_cutoff = timestamp(archive.cutoff)
    receipt = verify(inputs, manifest)
    models = {row['id']:row for row in library['variables']}
    for binding in FIELD_SETS.values():
        require(all(definition in models for _,definition in binding.values()), 'Missing registered field for public values')
    sources = public_sources(paths,manifest,receipt)
    with ZipFile(inputs) as bundle:
        histories,roles,estimates,cp,coverage = read_inputs(bundle,archive.players,archive.fixtures,original_cutoff)
    bootstrap = asset(paths.release,'official-bootstrap.json.gz')
    teams = {r['id']:{'id':r['id'],'name':r['name'],'short':r['short_name']} for r in bootstrap['teams']}
    positions = {r['id']:r['singular_name_short'] for r in bootstrap['element_types']}
    all_fixtures = asset(paths.release,'official-fixtures.json.gz')
    schedule = [{'id':r['id'],'gw':r['event'],'kickoff':r['kickoff_time'],'home':r['team_h'],'away':r['team_a'],
                 'final':r['finished'],'score':[r['team_h_score'],r['team_a_score']] if r['finished'] else None}
                for r in all_fixtures]
    mm = asset(paths.release,'mm.json.gz')
    formations = indexed(mm['teams'],('fixture_id','club_id'))
    team_audit = indexed(forecast['gk_team_fixtures'],('fixture_uuid','team'))
    xis = indexed(mm['players'],('fixture_id','player_id'))
    pmfs = indexed(read(paths.companion/'gk-mm.json')['players'],('fixture_id','player_id'))
    weights = catalogue_for_ts(library,forecast)
    players, players_by_fixture = [],defaultdict(list)
    files = {}
    for p in forecast['players']:
        uid = p['player_uuid']
        weeks = p['weeks']
        fixtures = []
        for i,w in enumerate(weeks):
            require(len(w['fixtures'])==1,'Original publication needs one fixture per player-GW for exact draw export')
            fixture = w['fixtures'][0]
            fx = fixture['fixture_uuid']
            fixtures.append(fx)
            history = pmfs[fx,uid]
            origin = estimates[fx,uid]
            assignment = xis[fx,uid]
            require(int(origin['fpl_element']) == p['id'] and int(origin['team_id']) == p['team_id'] and
                    int(assignment['fpl_element']) == p['id'] and assignment['club_id'] == p['team_id'],
                    'Roster join identity differs')
            pmf = history['minute_pmf']
            require(len(pmf)==91 and min(pmf)>=0 and abs(fsum(pmf)-1)<1e-10, 'Invalid physical minute PMF')
            require(abs(fsum(i*mass for i,mass in enumerate(pmf))-w['xmins'])<1e-8, 'PMF moment mismatch')
            draws = w['scenarios']
            validate_vector(draws['minutes'], draws['points'])
            require(set(fixture['components'])==SCORE.keys() and
                    abs(fsum(fixture['components'].values())-fixture['xpts'])<1e-9, 'Points components mismatch')
            role_q = {key[2:-5]: scalar(value) for key,value in origin.items() if key.startswith('q_') and key.endswith('_slow')}
            assignment_values = {k:assignment[k] for k in ('expected_xi','primary_role','role_probabilities','formation','xi_selection_rule')}
            players_by_fixture[fx].append({
                'id':p['id'],'team':p['team_id'],'points':draws['points'],'minutes':draws['minutes'],'pmf':pmf,
                'moments':{k:history[k] for k in MOMENTS},'score':fixture['components'],
                'forecast':{'xpts':fixture['xpts'],'mean_minutes':fixture['simulated_minutes'],
                            'p_start':fixture['distribution']['p_start'],'p_10_plus':fixture['distribution']['p_10_plus'],
                            'p10':fixture['distribution']['points_interval80'][0],'p90':fixture['distribution']['points_interval80'][1],
                            'penalty_miss_points':fixture['penalty_miss_points_subset_of_negative']},
                'estimated':select(origin,ESTIMATES),'prepared_at':origin['cutoff'],
                'nonpenalty':select(cp[fx,uid],NONPENALTY),'upstream_role_q':role_q,'assignment':assignment_values,
                'weekly':{'xpts':w['xpts'],'xmins':w['xmins'],'p_play':w['p_play'],'price_tenths':p['price_tenths'],
                          'shortlist_value':fsum(week['xpts']*weight for week,weight in zip(weeks[i:],weights[i:],strict=True))},
            })
        players.append({'id':p['id'],'uuid':uid,'name':p['name'],'team':p['team_id'],'position':p['position'],
                        'price':p['price_tenths'],'first_points':weeks[0]['xpts'],'first_minutes':weeks[0]['xmins'],
                        'fixtures':fixtures,'history':len(histories[uid])})
        save(out,f'players/{p["id"]}.json',{'id':p['id'],'origin':archive.sha,'observations':histories[uid],
                                             'roles':roles[uid]},files)

    fixture_index = []
    for fx,ordinal in archive.fixtures.items():
        team_ids = archive.clubs[fx]
        code = int(fx.rsplit('-',1)[-1])
        matches = [r for r in schedule if r['id']==code]
        require(len(matches)==1,'Unknown official fixture')
        row = dict(matches[0],uuid=fx,ordinal=ordinal)
        fixture_index.append(row)
        side_values = {}
        for team in team_ids:
            entries = [r for (match,uid),r in estimates.items() if match==fx and int(r['team_id'])==team]
            values = {k:{scalar(r[k]) for r in entries} for k in GOAL_RATES}
            require(entries and all(len(v)==1 for v in values.values()), 'Team rate is not constant across its archived side')
            f = formations[fx,team]
            audit = team_audit[fx,str(team)]
            event_counts = {k:audit['event_conservation'][k] for k in EVENT_COUNTS}
            require(audit['event_conservation']['draws']==DRAWS and
                    event_counts['ordinary']+event_counts['penalty']+event_counts['own_goal']==event_counts['team_goals'],
                    'Archived team event inventory differs')
            side_values[str(team)] = {'rates':{k:next(iter(v)) for k,v in values.items()},
                                      'known':entries[0]['cutoff'],'formation':f['formation'],
                                      'distribution':f['formation_distribution'],'formation_known':f['last_role_known_at'],
                                      'selection_rule':f['xi_selection_rule'],'event_counts':event_counts}
        draws = players_by_fixture[fx]
        require(len(draws)==len(archive.rosters[fx]), 'Incomplete forecast sample')
        save(out,f'matches/{code}.json',{'origin':archive.sha,'fixture':row,'draw_count':DRAWS,'teams':side_values,
                                       'players':draws},files)

    histories_by_team = defaultdict(list)
    for r in schedule:
        if r['final'] and r['kickoff'] and timestamp(r['kickoff']) < original_cutoff:
            for i,club in enumerate((r['home'],r['away'])):
                histories_by_team[club].append({'fixture':r['id'],'gw':r['gw'],'kickoff':r['kickoff'],
                                                'opponent':r['away'] if i==0 else r['home'],
                                                'for':r['score'][i],'against':r['score'][1-i]})
    require(len(players)==len(archive.players) and len(fixture_index)==len(archive.fixtures) and
            len(pmfs)==sum(map(len,players_by_fixture.values())),'Incomplete projection coverage')
    coverage.update(players=len(players),teams=len(teams),matches=len(fixture_index),player_fixtures=len(pmfs),
                    draws=DRAWS,role_players=sum(bool(v) for v in roles.values()),
                    historical_players=sum(bool(v) for v in histories.values()))
    days = [(r['kickoff'],r['known']) for series in histories.values() for r in series]
    role_dates = [r['kickoff'] for series in roles.values() for r in series]
    period = lambda values: [min(values),max(values)] if values else []
    reports = {
        'forecast':(len(pmfs),period([r['kickoff'] for r in fixture_index]),['weekly','forecast','score','scenarios','event_counts']),
        'minutes':(len(pmfs),period([r['kickoff'] for r in fixture_index]),['moments','pmf']),
        'formations':(len(formations),period([r['kickoff'] for r in fixture_index]),['formation']),
        'fixtures':(len(schedule),period([r['kickoff'] for r in schedule if r['kickoff']]),['schedule']),
        'bootstrap':(len(players),[sources['bootstrap']['cutoff']],['identity']),
        'observations':(coverage.get('observations',0),period([t[0] for t in days]),['observations']),
        'roles':(coverage.get('roles',0),period(role_dates),['roles']),
        'estimates':(len(estimates),period([r['kickoff'] for r in fixture_index]),['estimates','goal_rates']),
        'nonpenalty':(len(cp),period([r['kickoff'] for r in fixture_index]),['nonpenalty']),
    }
    for name,(n,window,groups) in reports.items():
        sources[name].update(rows=n,period=window,groups=groups,missing={field:0 for group in groups for field in FIELD_SETS[group]})
    sources['fixtures']['missing'] = {field:sum(row[field] is None for row in schedule) for field in SCHEDULE}
    for name,records,binding in (
            ('observations',(r['values'] for v in histories.values() for r in v),OBSERVATIONS),
            ('roles',(r['values'] for v in roles.values() for r in v),ROLES_FIELDS),
            ('estimates',(r['estimated'] for batch in players_by_fixture.values() for r in batch),ESTIMATES),
            ('nonpenalty',(r['nonpenalty'] for batch in players_by_fixture.values() for r in batch),NONPENALTY)):
        missing = dict.fromkeys(binding,0)
        for row in records:
            for field in missing:
                missing[field] += row[field] is None
        sources[name]['missing'] = missing
    workspace = workspace_assets(out,files,forecast,models,runs,history_path,replay)
    public = {
        'schema':'fpl.model-lab.explorer-data/1.0','origins':[
            {'id':manifest['revision_id'],'label':f'{forecast["season"]} · GW{manifest["origin_gw"]}',
             'season':forecast['season'],'gws':forecast['gws'],'cutoff':archive.cutoff,
             'publication':read(paths.companion/'publication.json')['publication_at'],'deadline':forecast['origin_deadline'],
             'sha256':archive.sha,'models':manifest['model_versions'],'scenario':forecast['scenario_contract']}],
        'players':players,'teams':list(teams.values()),'positions':positions,'fixtures':fixture_index,
        'schedule':schedule,'team_history':dict(histories_by_team),'sources':sources,
        'fields':{key:{col:{'label':label,'definition':definition} for col,(label,definition) in fields.items()}
                  for key,fields in FIELD_SETS.items()},
        'input_archive':{'url':sources['observations']['url'],'sha256':receipt['sha256'],
                         'files':receipt['files'],'bytes':receipt['size_bytes']},
        'shortlist_weights':weights,'coverage':coverage,'assets':files.copy(),
    }
    if workspace:
        public['workspace'] = workspace
    if builder or role_scores:
        public['builder'] = builder_assets(out,files,paths,workspace,builder,role_scores,replay)
        if experiments:
            public['experiments'] = experiment_assets(out,files,experiments,paths,workspace,builder,replay,role_scores,forecast)
        public['assets'] = files.copy()
    require(not experiments or 'experiments' in public,'Experiment export requires Builder assets')
    save(out,'index.json',public,files)
    return coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('paths','inputs','library','out'):
        parser.add_argument('--'+option,required=True,type=Path)
    parser.add_argument('--runs',type=Path)
    parser.add_argument('--history',type=Path)
    parser.add_argument('--historical-replay',type=Path)
    parser.add_argument('--builder',type=Path)
    parser.add_argument('--role-scores',type=Path)
    parser.add_argument('--experiments',type=Path)
    options = parser.parse_args()
    result = export(RuntimePaths.from_document(read(options.paths)),options.inputs,read(options.library),options.out,
                    runs=options.runs,history_path=options.history,replay=options.historical_replay,
                    builder=options.builder,role_scores=options.role_scores,experiments=options.experiments)
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
