"""Project verified public-football archives to a bounded research dataset.

Historical Core projections are local import files. The browser reuses the already
published current-season archive. The public registry and report contain aggregates.
"""

import argparse
import csv
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

SCHEMA = 'fpl.model-lab.minute-observations/1.0'
DAY = 86400000
FIELDS = {
    'minutes': 'officielle FPL-minutter', 'started': '0/1', 'position': 'kategori', 'role': 'taktisk kategori',
    'age': 'hele år', 'formation': 'opstilling', 'sub_on': 'minut', 'sub_off': 'minut', 'availability': 'status',
    'injury_duration': 'kalenderdage', 'return_state': 'status', 'suspension': 'status',
    'club_change': '0/1', 'registration': 'status', 'rest_days': 'kalenderdage',
    'extra_competitions': 'kampe', 'international': 'kampe', 'manager_change': '0/1', 'past_performance': 'FPL-point',
}


def clock(value):
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('Naive archive clock')
    return int(dt.timestamp() * 1000)


def digest(path):
    with path.open('rb') as stream:
        from hashlib import file_digest
        return file_digest(stream, 'sha256').hexdigest()


def read_jsonl(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        for line in stream:
            yield json.loads(line)


def strict_news(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        yield from csv.DictReader(stream)


def historical_roles(archive):
    if archive is None:
        return {}, {}
    fixtures = {str(row['provider_match_id']): row['fpl_fixture_id'] for row in read_jsonl(archive/'all_competition_match_actuals.jsonl.gz')
                if row['competition'] == 'prem' and row['fpl_fixture_id'] is not None}
    roles, audit = {}, {'raw': 0, 'linked_formation': 0, 'final_roles': 0}
    for row in read_jsonl(archive/'raw_role_inputs.jsonl.gz'):
        audit['raw'] += 1
        fixture = fixtures.get(str(row['provider_match_id']))
        if fixture is not None and row['player_uuid'] and row['identity_status'] == 'mapped' and row['formation']:
            identity = (fixture, row['player_uuid'])
            value = {'formation': row['formation'], 'role': row['final_role']}
            previous = roles.setdefault(identity, value)
            if previous != value:
                raise ValueError('Conflicting role observations')
    audit['linked_formation'] = len(roles)
    audit['final_roles'] = sum(bool(row['role']) for row in roles.values())
    return roles, audit


def set_cutoffs(rows, original=None):
    ends = {}
    for row in rows:
        week = row['gw']
        ends[week] = min(ends.get(week, row['kickoff']), row['kickoff'])
    for row in rows:
        row['cutoff'] = (original or {}).get(row['gw'], ends[row['gw']] - 90 * 60_000)
    return rows


def core_datasets(db, roles, news):
    ddl = '''SELECT obs.season, obs.player_uuid, obs.fixture_uuid, obs.gw, obs.team_id, obs.fpl_position,
        obs.minutes, obs.started, obs.kickoff_at, obs.observed_at, player.canonical_name, player.birth_date,
        obs.total_points,
        f.fpl_fixture_id
        FROM player_fixture_observations obs JOIN players player USING(player_uuid)
        JOIN fixtures f USING(fixture_uuid) WHERE obs.is_final=1
        ORDER BY obs.season, obs.kickoff_at, obs.fixture_uuid, obs.player_uuid'''
    by_season = {}
    with sqlite3.connect(f'{db.resolve().as_uri()}?mode=ro', uri=True) as con:
        for season, uuid, fixture, gw, team, position, minutes, started, kickoff, observed, name, born, points, fpl_id in con.execute(ddl):
            t = clock(kickoff)
            row = dict(season=season, kind='empirical', player=uuid, fixture=fixture, gw=gw, name=name,
                       team=f'{season}/{team}', position=position, minutes=minutes, started=started, kickoff=t,
                       observed_at=clock(observed), known=t+DAY, timing='postmatch_24h_proxy', past_performance=points)
            if born:
                birth = datetime.fromisoformat(born).date()
                match = datetime.fromisoformat(kickoff).date()
                row['age'] = match.year-birth.year-((match.month, match.day)<(birth.month,birth.day))
            if season == '2024-25' and (fpl_id, uuid) in roles:
                row.update(roles[(fpl_id, uuid)])
            by_season.setdefault(season, []).append(row)
    for season, rows in by_season.items():
        set_cutoffs(rows)
        for row in rows:
            entry = news.get((season, row['gw'], row['player']))
            if entry and entry[0] < row['cutoff']:
                row['availability'] = entry[1]
                row['availability_at'] = entry[0]
        yield season, rows


def open_public(path):
    manifest_path = path.parent/'publication.json'
    manifest = json.loads(manifest_path.read_bytes())
    def read(name):
        file = path/name
        entry = manifest['assets']['archive/'+name]
        if file.stat().st_size != entry['bytes'] or digest(file) != entry['sha256']:
            raise ValueError('Published archive checksum differs: '+name)
        return json.loads(file.read_bytes())
    return manifest, read


def live_dataset(path):
    _, read = open_public(path)
    index = read('index.json')
    history = read(index['workspace']['history'])
    origins = {row['gw']: clock(row['cutoff']) for row in history['sources']}
    refs = {(r[1], r[6].split('-')[-1]): r[-1] for r in history['rows']}
    rows = []
    season = history['season']
    for player in index['players']:
        if not player['history']:
            continue
        profile = read(f"players/{player['id']}.json")
        profile_roles = {}
        for role in profile['roles']:
            identity = (clock(role['kickoff']), role['team'])
            profile_roles[identity] = role['values'] if identity not in profile_roles else None
        for observation in profile['observations']:
            if observation['season'] != season:
                continue
            v = observation['values']
            if v.get('minutes') is None or observation.get('gw') is None:
                continue
            t = clock(observation['kickoff'])
            row = dict(season=season, kind='empirical', player=player['uuid'], fixture=observation['fixture'], name=player['name'],
                       gw=observation['gw'], team=f"{season}/{observation['team']}", kickoff=t,
                       known=max(clock(observation['known']), t+DAY), minutes=v['minutes'], started=v.get('started'),
                       timing='postmatch_24h_proxy', position=['','GK','DEF','MID','FWD'][player['position']],
                       past_performance=v.get('total_points'))
            role = profile_roles.get((t, observation['team']))
            if role:
                row.update(role=role['final_role'], formation=role['formation'])
            ref = refs.get((row['player'], row['fixture'].split('-')[-1]))
            if ref and ref['minutes']['y'] == row['minutes'] and ref['start']['y'] == row['started']:
                row['reference'] = {'minutes': row['minutes'], 'expected': ref['minutes']['p'], 'cutoff': origins[row['gw']],
                                    'p': {'start': ref['start']['p'], 'play': 1-ref['zero']['p'], 'sixty': ref['sixty']['p']}}
            rows.append(row)
    return season, set_cutoffs(rows, origins)


def metadata(season, rows, out, *, source, browser):
    count = len(rows)
    identity = {(r['player'], r['fixture']) for r in rows}
    if len(identity) != count or any(not 0 <= r['minutes'] <= 90 for r in rows):
        raise ValueError('Invalid or duplicate minute rows')
    payload = {'schema': SCHEMA, 'dataset': 'minutes-'+season, 'kind': 'empirical', 'rows': rows}
    document = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode()
    projected = out/f'minutes-{season}.json.gz'
    projected.write_bytes(gzip.compress(document, mtime=0))
    return {'id':payload['dataset'], 'season':season, 'class':'empirical_outcomes', 'availability':browser,
            'source':source, 'projected_file':projected.name, 'sha256':digest(projected), 'bytes':projected.stat().st_size,
            'rows':count, 'players':len({r['player'] for r in rows}), 'fixtures':len({r['fixture'] for r in rows}),
            'first':min(r['kickoff'] for r in rows), 'last':max(r['kickoff'] for r in rows),
            'coverage':{field:sum(r.get(field) is not None for r in rows) for field in FIELDS},
            'identity':'Canonical UUID from verified archive; lag history reset per player and season',
            'timing':'Retrospective labels; +24h availability proxy; first archived kickoff −90 min except attached original origins',
            'reuse':'Development data. Earlier model work inspected these seasons; no claim of untouched holdout.',
            'operators':['MM-A','MM-B','MM-C','MM-D']}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--core',type=Path,required=True)
    cli.add_argument('--core-manifest',type=Path,required=True)
    cli.add_argument('--historical-2024',type=Path)
    cli.add_argument('--availability',type=Path)
    cli.add_argument('--public-archive',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    args = cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    seal = json.loads(args.core_manifest.read_bytes())['sqlite_sha256']
    if digest(args.core) != seal:
        raise ValueError('Core checkpoint checksum differs')
    roles, role_audit = historical_roles(args.historical_2024)
    news, stats = {}, {}
    if args.availability:
        for row in strict_news(args.availability):
            season = row['season']; audit = stats.setdefault(season,{'raw':0,'strict':0}); audit['raw'] += 1
            if row['strict_eligible'].lower() not in {'1','true'} or row['timing_verified'].lower() not in {'1','true'} or not row['player_uuid']:
                continue
            received = max(clock(row['observed_at']),clock(row['effective_at']))
            if received > clock(row['cutoff']):
                continue
            audit['strict'] += 1
            key = (season,int(row['gw']),row['player_uuid'])
            if key not in news or news[key][0]<received:
                news[key] = (received,row['normalized_availability_state'])
    data = [metadata(season,rows,args.out,source={'archive':'phase5e_core','sha256':seal,
             'class':'retrospective FPL outcomes via existing Vaastav Core'},browser='local_import')
            for season, rows in core_datasets(args.core,roles,news)]
    season, rows = live_dataset(args.public_archive)
    data.append(metadata(season,rows,args.out,source={'archive':'published Model Lab observations',
                         'manifest_sha256':digest(args.public_archive.parent/'publication.json')},browser='published_archive'))
    registry = {'schema':'fpl.model-lab.dataset-registry/1.0','datasets':data,'fields':FIELDS,'role_audit':role_audit,
                'availability_audit':stats,
                'classes':['empirical_outcomes','original_predeadline_forecasts','retrospective_reconstruction','estimates','synthetic','hidden_generator_state'],
                'external':{'vaastav':{'seasons':'2016/17–2026/27','license':'MIT software; FPL and Understat own data','new_redistribution':'unverified'},
                            'withqwerty':{'seasons':'PL 2015/16–2025/26','license':'no grant found; upstream Transfermarkt','clock':'scrape time, not match-week knowledge'},
                            'injury_paper':{'doi':'10.1111/sms.70378','purpose':'aggregate exposure rates; individual hazards are scenarios'}}}
    (args.out/'registry.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2)+'\n')
    print([(d['season'],d['rows'],d['players'],d['fixtures']) for d in data],role_audit,stats)


if __name__ == '__main__':
    main()
