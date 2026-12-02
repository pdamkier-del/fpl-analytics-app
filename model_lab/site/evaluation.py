"""Project verified completed original forecasts through the pinned MM/PM scorer."""
import argparse
from collections import Counter
from contextlib import contextmanager
import gzip
from hashlib import sha256
import importlib
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean
import subprocess
import sys
import tempfile

from model_lab.engine.contracts import require, timestamp
from model_lab.site.export_data import save

REVIEW = 'bd605c60bf35f0b39c1ceb1ac85561b5869fd1de'
REPORT_SHA = '03f78c09120721853cee63677841dc05d881b855f5d91c3b3354c889e4911506'
ISSUED_REVIEW = '8c1e33e9bc3cd05e01b95e382caf9a27beac603f'
ISSUED_REPORTS = {REVIEW: REPORT_SHA, ISSUED_REVIEW: '176c34fd5c8f3476b488e2544a74cdc636d9781a30aae3a33d3a615ad76b017b'}
EVALUATOR = 'a07e8f7aef0e9bdc9e5dfbb6a31f157c37826af9'
ARCHIVER = '161b67b6fb8786a38e78c245b92a03ad841575d8'
SCHEMA = 'fpl.model-lab.historical-scores/1.0'
REVIEW_PATH = 'app/mm-preview/weekly-review/'
SNAPSHOT = 'app/mm-preview/current/'
LEDGER = 'app/mm-preview/input-audit/'
TARGETS = {
    'start': {'label':'Start','definition':'physical.p','kind':'binary','unit':'probability','source':'p_start'},
    'zero': {'label':'0 minutter','definition':'p_play','kind':'binary','unit':'probability','source':'p_play'},
    'sixty': {'label':'Mindst 60 minutter','definition':'p60','kind':'binary','unit':'probability','source':'p60'},
    'ninety': {'label':'Præcis 90 minutter','definition':'p90','kind':'binary','unit':'probability','source':'p90'},
    'minutes': {'label':'Minutter','definition':'xmins','kind':'scalar','unit':'minute','source':'expected_minutes'},
    'points': {'label':'FPL-point','definition':'pm.xPts','kind':'scalar','unit':'fpl_point','source':'xp'},
}
METRICS = {'brier':'Brier score','log_loss':'Log-loss','mae':'MAE','rmse':'RMSE','bias':'Bias'}
ROW_FIELDS = ('id','uuid','team','position','role','gw','fixture','label_basis','values')
PINNED = {
    EVALUATOR: ('research/mm_pm_live/metrics.py','research/mm_pm_live/labels.py','research/mm_pm_live/evaluate.py',
                'research/mm_pm_maintenance/evaluate_roundoff.py','research/pm_defs/code/contracts.py',
                'research/pm_defs/catalog.v1.json'),
    ARCHIVER: ('analysis/archive_prospective_player_forecast.py','src/fpl_v1_1_model/forecast_snapshot.py'),
}


def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])


def blob(repo,commit,path):
    return git(repo,'show',f'{commit}:{path}')


def check_bytes(raw,expected,what):
    require(sha256(raw).hexdigest()==expected,'Historical checksum differs: '+what)
    return raw


def weekly_report(repo, revision):
    require(revision in ISSUED_REPORTS, 'Unknown official review revision')
    return json.loads(check_bytes(blob(repo,revision,REVIEW_PATH+'report.json'),ISSUED_REPORTS[revision],'weekly report'))


@contextmanager
def pinned_scorer(repo):
    # The offline export is a serial, standalone process. No patch to the
    # discovered weekly/registered evaluator or its protocol is installed.
    names = ('metrics','labels','evaluate','evaluate_roundoff','archive_prospective_player_forecast','forecast_snapshot')
    require(not any(name in sys.modules for name in names),'Run the historical export in a fresh process')
    with tempfile.TemporaryDirectory(prefix='lab-scoring-') as folder:
        folder = Path(folder)
        for commit,paths in PINNED.items():
            for path in paths:
                dest = folder/path
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(blob(repo,commit,path))
        dirs = [folder/p for p in ('research/mm_pm_live','research/mm_pm_maintenance','analysis','src/fpl_v1_1_model')]
        added = list(map(str,dirs))
        sys.path[:0] = added
        try:
            yield tuple(importlib.import_module(name) for name in
                        ('metrics','evaluate_roundoff','archive_prospective_player_forecast','forecast_snapshot'))
        finally:
            del sys.path[:len(added)]
            for name in names:
                sys.modules.pop(name,None)


def issued_snapshot(repo,week,snapshot):
    commit = week['publication_commit']
    require(type(commit) is str and len(commit)==40 and all(c in '0123456789abcdef' for c in commit), 'Bad publication revision')
    published = git(repo,'show','-s','--format=%cI',commit).decode().strip()
    require(timestamp(published)==timestamp(week['published_at']), 'Report publication date mismatch')
    index = json.loads(blob(repo,commit,SNAPSHOT+'index.json'))
    def checked(filename,field):
        return json.loads(check_bytes(blob(repo,commit,SNAPSHOT+filename),index[field],filename))
    f = checked(index['forecast_file'],'forecast_file_sha256')
    mm = checked(index['mm_file'],'mm_file_sha256')
    require(f['forecast_sha256']==index['forecast_sha256']==week['forecast_sha256'] and
            timestamp(f['data_asof'])<=timestamp(published)<timestamp(f['origin_deadline']), 'No verified pre-deadline forecast')
    snapshot.require_snapshot(f)
    require(f['gws'][0]==week['gw'],'Forecast was not issued for this origin')
    docs = checked('existing-app-data.json','existing_app_data_sha256')
    require(docs['forecast_sha256']==f['forecast_sha256'],'Catalogue belongs to another forecast')
    return f,mm,docs,published


def recovered_forecast(repo,week,archiver,snapshot):
    f,mm,docs,published = issued_snapshot(repo,week,snapshot)
    commit = week['publication_commit']
    declared = week['archive_basis']=='prospective_ledger'
    if declared:
        manifest = json.loads(blob(repo,commit,LEDGER+'prospective-ledger-manifest.json'))
        require(manifest['file']=='prospective-ledger.jsonl.gz','Unknown archived ledger path')
        raw = check_bytes(blob(repo,commit,LEDGER+manifest['file']),manifest['sha256'],'prediction ledger')
        rows = [json.loads(row) for row in gzip.decompress(raw).splitlines()]
    else:
        require(week['archive_basis']=='original_public_forecast_snapshot','Unknown prediction origin class')
        manifest,rows = archiver.build_records(f,mm,recorded_at=published,
                                               catalogue=docs['documents']['current-players.json']['players'])
    require(manifest['records']==len(rows) and manifest['forecast_sha256']==f['forecast_sha256'] and
            manifest['season']==f['season'] and timestamp(manifest['data_asof'])==timestamp(f['data_asof']) and
            timestamp(manifest['origin_deadline'])==timestamp(f['origin_deadline']) and
            timestamp(f['data_asof'])<=timestamp(manifest['recorded_at'])<=timestamp(published), 'Ledger identity differs')
    roles = {(r['player_id'],r['fixture_id']):r for r in mm['players']}
    ids = {p['id']:p for p in f['players']}
    return manifest,[r for r in rows if r['gw']==week['gw']],roles,ids


def joined(predictions,labels,manifest,observed):
    seen = set()
    for p in predictions:
        key = (manifest['season'],p['fixture_uuid'],p['player_uuid'])
        require(key not in seen,'Duplicate archived prediction')
        seen.add(key)
        kickoff = timestamp(p['kickoff'])
        if not (p['eligible_for_pre_match_validation'] and type(p.get('fpl_code')) is int and
                timestamp(manifest['recorded_at']) < min(kickoff,timestamp(manifest['origin_deadline']))):
            yield p,None,'ineligible_cutoff_or_identity'
            continue
        label = labels.get(key)
        if not label or label['is_final'] is not True:
            yield p,None,'missing_final_label'
            continue
        require(timestamp(label['kickoff'])==kickoff and label['team_id']==p['team_id'] and
                kickoff<=timestamp(label['known_at'])<=observed,'Official label keys or time changed')
        require(type(label['minutes']) is int and 0<=label['minutes']<=90 and label['started'] in (0,1) and
                type(label['total_points']) is int,'Invalid official outcome')
        yield p,label,None


def losses(prediction,label,metrics,roundoff,audit):
    corrected = {}
    for key in ('p_start','p_play','p60','p90'):
        old = prediction[key]
        value = roundoff.canonical_probability(old)
        if value!=old:
            audit['normalized'] += 1
            audit['max_correction'] = max(audit['max_correction'],abs(value-old))
        corrected[key] = value
    require(corrected['p90']<=corrected['p60']<=corrected['p_play']+1e-10,'Inconsistent archived probabilities')
    binary = {'start':(corrected['p_start'],int(label['started'])), 'zero':(1-corrected['p_play'],int(label['minutes']==0)),
              'sixty':(corrected['p60'],int(label['minutes']>=60)), 'ninety':(corrected['p90'],int(label['minutes']==90))}
    result = {}
    for target,(p,y) in binary.items():
        loss = metrics.bernoulli(p,y)
        binned = metrics.calibration([(p,y)])
        result[target] = {'p':p,'y':y,**loss,'bin':next(i for i,row in enumerate(binned) if row['count'])}
    require(isfinite(prediction['expected_minutes']) and 0<=prediction['expected_minutes']<=90 and isfinite(prediction['xp']),
            'Invalid original expected value')
    for target,(key,actual) in {'minutes':('expected_minutes','minutes'),'points':('xp','total_points')}.items():
        p,y = prediction[key],label[actual]
        summary = metrics.error_summary([(p,y)])
        result[target] = {'p':p,'y':y,**{k:summary[k] for k in ('mae','mse','bias')}}
    return result


RETROSPECTIVE_PAIR = 'fpl.model-lab.paired-retrospective/1.0'
RETROSPECTIVE_CONTEXT = ('split','lead','cutoff','deadline','inputs','target_spec','cohort')


def pair_losses(reference, working, *, contract=None):
    """Align already-scored arms on the frozen cohort and same final revision."""
    require(contract in (None,RETROSPECTIVE_PAIR),'Unknown scoring pairing contract')
    historical = contract==RETROSPECTIVE_PAIR

    def index(rows):
        found = {}
        for row in rows:
            if historical:
                require(row['class']=='retrospective_replay' and row['split']=='development_diagnostic'
                        and row['lead']==0 and row['grain']=='player_fixture' and
                        timestamp(row['cutoff'])<timestamp(row['deadline']),'Wrong retrospective pairing scope')
            else:
                require(row['class'] in {'original_as_issued','admissible_historical_replay'}, 'Hypothetical scores are ineligible')
            key = tuple(row[k] for k in ('season','origin','fixture','uuid','target','unit','grain','label_revision','metric'))
            require(key not in found,'Duplicate scoring key')
            found[key] = row
        return found
    ref,work = index(reference),index(working)
    if historical:
        require(work.keys()<=ref.keys(),'Working rows introduce another origin, unit, label revision or cohort')
    result = []
    for k,row in ref.items():
        other = work.get(k)
        if historical and other is not None:
            require(all(row[key]==other[key] for key in RETROSPECTIVE_CONTEXT) and row['actual']==other['actual'],
                    'Retrospective arms differ in time, input, target, cohort or outcome')
        r,w = row['loss'], other['loss'] if other else None
        if not other or r is None or w is None:
            result.append({'key':k,'reference':r,'working':w,'delta':None,'reason':'unmatched_or_missing'})
            continue
        require(row['actual']==other['actual'] and row['cohort']==other['cohort'],'Different labels or cohort')
        result.append({'key':k,'reference':r,'working':w,'delta':w-r,'reason':None})
    return result


def export(repo,out,revision=ISSUED_REVIEW):
    report = weekly_report(repo,revision)
    label_revision = report['outcomes_sha256']
    original_labels = json.loads(check_bytes(blob(repo,revision,REVIEW_PATH+'outcomes.json'),label_revision,'official outcomes'))
    observed = timestamp(original_labels['observed_at'])
    require(observed==timestamp(report['updated_at']),'Report and final labels differ in capture time')
    labels = {(r['season'],r['fixture_uuid'],r['player_uuid']):r for r in original_labels['records']}
    require(len(labels)==len(original_labels['records']),'Duplicate final label')
    games, all_rows, players, warnings = [],[],{},Counter()
    audit = {'normalized':0,'max_correction':0}
    with pinned_scorer(repo) as (metrics,roundoff,archiver,snapshot):
        for week in report['weeks']:
            if week['status']!='complete':
                continue
            gw = week['gw']
            manifest,predictions,roles,ids = recovered_forecast(repo,week,archiver,snapshot)
            seen = set()
            rows = []
            for p,label,problem in joined(predictions,labels,manifest,observed):
                player_id,uid,fixture = p['player_id'],p['player_uuid'],p['fixture_uuid']
                ident = ids[player_id]
                require((ident['player_uuid'],ident['team_id'],ident['position'])==(uid,p['team_id'],p['position']),
                        'Archived forecast roster identity differs')
                archived_role = roles.get((uid,fixture))
                require(archived_role is None or archived_role.get('club_id',p['team_id'])==p['team_id'], 'Role belongs to another club')
                role = archived_role.get('primary_role') if archived_role else None
                if player_id in players:
                    require(players[player_id]['uuid']==uid and players[player_id]['code']==p['fpl_code'],'Player changed stable code')
                players[player_id] = {'name':ident['name'],'uuid':uid,'code':p['fpl_code']}
                values = None if problem else losses(p,label,metrics,roundoff,audit)
                if problem:
                    warnings[problem] += 1
                rows.append([player_id,uid,p['team_id'],p['position'],role,gw,fixture,
                             label.get('label_basis') if label else problem,values])
                seen.add(fixture)
            complete = [row[-1] for row in rows if row[-1] is not None]
            require(len(complete)==week['scored_rows'],'Scored population differs from the original weekly review')
            require(all(isclose(mean(r[k]['mae'] for r in complete),week[old],abs_tol=1e-10)
                        for k,old in [('minutes','minute_mae'),('points','xp_mae')]), 'Historical MAE failed parity')
            require(isclose(mean(r['start']['brier'] for r in complete),week['metrics'][0]['brier'],abs_tol=1e-10),'Historical Brier failed parity')
            all_rows.extend(rows)
            games.append({'gw':gw,'forecast':manifest['forecast_sha256'],'cutoff':manifest['data_asof'],
                          'deadline':manifest['origin_deadline'],'published':week['published_at'],'commit':week['publication_commit'],
                          'class':'original_as_issued','fixtures':len(seen),'eligible':len(rows),'matched':len(complete)})
        doc = {'schema':SCHEMA,'season':report['season'],'class':'original_as_issued','review':revision,'report_sha256':ISSUED_REPORTS[revision],
               'label_revision':label_revision,'label_observed_at':original_labels['observed_at'],'evaluator':EVALUATOR,
               'log_loss_epsilon':metrics.EPS,'roundoff_tolerance':roundoff.TOLERANCE,'roundoff':audit,
               'row_fields':ROW_FIELDS,'sources':games,'targets':TARGETS,'metrics':METRICS,'exclusions':dict(warnings),
               'players':players,'rows':all_rows,'scored':sum(x['matched'] for x in games)}
    assets = {}
    save(out.parent,out.name,doc,assets)
    return {'scored':doc['scored'],'gws':[row['gw'] for row in games],'roundoff':audit,'players':len(players),'file':assets[out.name]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path.cwd())
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--review',choices=ISSUED_REPORTS,default=ISSUED_REVIEW)
    args = parser.parse_args()
    print(json.dumps(export(args.repo,args.out,args.review)),flush=True)


if __name__=='__main__':
    main()
