"""Verify the October B input capsules and replay their two reviewed role configurations."""

import argparse
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
from math import fsum
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
from zipfile import ZipFile

from model_lab.engine.archive import file_sha, read
from model_lab.engine.contracts import DRAWS, canonical, digest, require, timestamp, validate_vector
from model_lab.engine.dispatcher import worker_env
from model_lab.engine.historical_worker import ARMS

RUNTIME = '0b9a85436a6e4d89e757afa6431bb576d90b4b22'
MODEL = '03d5c4d4777b44bc1d37884a1cf4dde106b45cab'
INDEX = Path('analysis/results/current-season-b-backtest-20261027')
INDEX_SHA = '94c67ac3c10065c17d5c580ecbe8469506d3198dd38e1fe55b4f44593819b0d3'
BASE = Path('data_v1_1/derived/live_locked_inputs/2026-27-v1')
SOURCE_MANIFEST = Path('work/live-final-model/original-source-manifest.json')
ROLE_POLICY = Path('analysis/results/joint-role-candidate-20261022/policy.json')
ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 'fpl.model-lab.historical-replay/1.0'
GWS = (6,7,8)
COORDINATES = ('fixture_uuid','player_uuid','player_id','fpl_code','team_id','position','gw','kickoff')


def checked(path, expected):
    require(path.is_file() and file_sha(path)==expected,'Wrong historical archive bytes: '+str(path))
    return path


def decoded(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def archive_index(runtime):
    return read(checked(runtime/INDEX/'manifest.json',INDEX_SHA))


def verify_runtime(runtime):
    git = lambda *args: subprocess.check_output(['git','-C',str(runtime),*args],text=True).strip()
    require(git('rev-parse','HEAD')==RUNTIME,'Historical model requires the pinned October checkout')
    status = git('status','--porcelain','--','scripts','src','model','analysis/results').splitlines()
    restored = {'?? analysis/results/season-2024-25-data-audit-v1/'+name
                for name in ('fotmob_selected_inventory.json','source_manifest.json')}
    require(set(status)<=restored,'Historical numerical checkout differs from the pin')
    core = read(runtime/'model/checkpoints/phase5e_core/PARTS_MANIFEST.json')
    checked(runtime/'work/core.sqlite3',core['sqlite_sha256'])
    role_cache = runtime/'work/current-B-role-training'
    role = read(role_cache/'manifest.json')
    require(role['reference_parity_passed'] is True,'Original role fit failed parity')
    for key,value in role['source_sha256'].items():
        checked(runtime/key,value)
    for key,value in role['outputs_sha256'].items():
        checked(role_cache/key,value)
    return {'commit':RUNTIME,'model':MODEL,'core_sha256':core['sqlite_sha256'],
            'role_cache':role['outputs_sha256'],'role_policy_sha256':file_sha(runtime/ROLE_POLICY),
            'launcher_sha256':file_sha(runtime/'scripts/locked_numerical_runtime.py'),
            'backtest_sha256':file_sha(runtime/'scripts/backtest_current_season_b.py'),
            'adapter_sha256':file_sha(Path(__file__).with_name('historical_worker.py'))}


@dataclass(frozen=True)
class Origin:
    """One verified origin, with October prepared-source and fixture granularity."""

    gw: int
    folder: Path
    archived: dict
    metadata: dict

    @classmethod
    def recover(cls, runtime, capsules, gw):
        require(gw in GWS,'October B replay requires a verified GW6–8 capsule')
        row = next(item for item in archive_index(runtime)['weeks'] if item['gw']==gw)
        folder = capsules/f'gw{gw}'
        archived = decoded(checked(runtime/INDEX/row['file'],row['sha256']))
        checked(runtime/INDEX/row['audit_file'],row['audit_sha256'])
        require(archived['gw']==gw and archived['season']=='2026-27' and archived['model_source']==MODEL and
                archived['draws']==DRAWS and archived['source_hashes']==row['source_hashes'], 'Wrong retrospective origin')
        for path,h in row['source_hashes'].items():
            checked(folder/'inputs'/path,h)
        for path,h in archived['code_hashes'].items():
            checked(runtime/path,h)
        for name,h in archived['goal_head_sources'].items():
            checked(folder/'source'/BASE/(name+'.csv.gz'),h)
        provenance = read(folder/'inputs/provenance.json')
        cutoff = timestamp(row['cutoff'])
        require(timestamp(provenance['data_at'])==cutoff and cutoff<timestamp(archived['origin_deadline']),
                'Wrong historical input clock')
        # The producer altered only its local adapter manifest. The captured
        # clocks and original receipts are still authoritative for source time.
        original = read(folder/'source'/SOURCE_MANIFEST)
        require(original['target_gw']==gw and timestamp(original['deadline'])==timestamp(archived['origin_deadline']) and
                all(timestamp(record['observed_at'])<cutoff for record in original['sources']),
                'Historical source capture follows the cutoff')
        snapshot = folder/'source/work/live-final-model/source_manifest.json'
        require(file_sha(snapshot)==provenance['source_manifest_sha256'],'Rebuilt source manifest differs')
        if 'release_witness' in row:
            witness_file = checked(runtime/INDEX/row['release_witness'],row['release_witness_sha256'])
            witness = read(witness_file)
            # The original preparer validates the ZIP and membership. Check all
            # archived raw member bytes again before using a restored directory.
            stored = folder/'source'
            zip_path = checked(folder/'release.zip',witness['archive_sha256'])
            manifest_name = snapshot.relative_to(stored).as_posix()
            with ZipFile(zip_path) as packed:
                names = packed.namelist()
                require(len(set(names))==len(names) and set(names)==witness['files'].keys() and
                        witness['origin_gw']==gw,'Historical release has different members')
                raw = packed.read(manifest_name)
                require(sha256(raw).hexdigest()==witness['files'][manifest_name] and json.loads(raw)==original,
                        'Wrong original source manifest')
            for name,h in witness['files'].items():
                if name!=manifest_name:
                    checked(stored/name,h)
            source = {'archive':witness['archive_url'],'archive_sha256':witness['archive_sha256'],
                      'witness_sha256':row['release_witness_sha256']}
        else:
            manifest = read(runtime/'model/checkpoints/live_inputs_20261010_v1/PARTS_MANIFEST.json')
            simulator = read(runtime/'model/checkpoints/live_vfinal_20261010_v1/manifest.json')
            source = {'checkpoint':'live_inputs_20261010_v1 + live_vfinal_20261010_v1',
                      'input_archive_sha256':manifest['archive_sha256'],'archive_sha256':simulator['archive_sha256']}
        meta = {'class':'retrospective_replay','split':'development_diagnostic','season':'2026-27','gw':gw,
                'target_gw':gw,'lead':0,'grain':'player_fixture','cutoff':row['cutoff'],
                'deadline':archived['origin_deadline'],'archive':source,'archived_forecast_sha256':row['sha256'],
                'archived_audit_sha256':row['audit_sha256'],'source_hashes':row['source_hashes'],
                'goal_head_sources':archived['goal_head_sources'],'code_hashes':archived['code_hashes']}
        return cls(gw,folder,archived,{**meta,'id':digest(meta)})

    @property
    def inputs(self):
        return self.folder/'inputs'

    @property
    def source(self):
        return self.folder/'source'


def keyed(rows):
    index = {(r['fixture_uuid'],r['player_uuid']):r for r in rows}
    require(len(index)==len(rows),'Historical player–fixture identity is duplicated')
    return index


def check_result(origin, output, arm):
    forecast = read(output/'forecast.json')
    data = {k:v for k,v in forecast.items() if k!='generated_at'}
    expected = {k:v for k,v in origin.archived.items() if k not in ('generated_at','probability_roundoff_export')}
    require({k:v for k,v in data.items() if k!='players'}=={k:v for k,v in expected.items() if k!='players'},
            'Historical forecast metadata mismatch')
    current,old = keyed(data['players']),keyed(expected['players'])
    require(current.keys()==old.keys(),'Historical coverage differs from archived forecast')
    require(all(tuple(before[k] for k in COORDINATES)==tuple(current[key][k] for k in COORDINATES)
                for key,before in old.items()),'Historical player coordinates changed')
    if arm=='reference':
        mismatches = sorted({field for key,archived in old.items() for field in archived.keys()|current[key].keys()
                             if archived.get(field)!=current[key].get(field)})
        require(not mismatches,'Replayed scalar fields differ from the archive: '+', '.join(mismatches))
    scenario = decoded(output/'scenarios.json.gz')
    require((scenario['gw'],scenario['cutoff'],scenario['draws'])==(origin.gw,origin.metadata['cutoff'],DRAWS),
            'Historical scenario envelope differs')
    samples = keyed(scenario['records'])
    require(samples.keys()==current.keys(),'Historical scenario roster differs')
    for key,row in samples.items():
        minutes,points = (row['scenarios'][unit] for unit in ('minutes','points'))
        validate_vector(minutes,points)
        require(abs(fsum(points)/DRAWS-current[key]['xp'])<1e-10,'Scenario mean differs from published xP')
    return data


def shared_sources(runtime, origin):
    """Bind the additional inputs used by the archived keeper-role reader."""
    source = origin.source
    for name in ('core.sqlite3','current-B-role-training'):
        require((source/'work'/name).resolve()==(runtime/'work'/name).resolve(),
                'Replay must use the restored shared numerical checkpoint')
    paths = [source/'work/live-final-model/match_actuals.jsonl.gz',
             source/'data_v1_1/raw/all-competitions-2026-27/lineups.csv']
    paths.extend(sorted(source.glob('data_v1_1/raw/live-captures/*/fotmob/details/*.json')))
    return {p.relative_to(source).as_posix():file_sha(p) for p in paths}


def run_arm(runtime, origin, output, arm, *, strength=None, timeout=420):
    env = worker_env('mm_pm')
    env['PYTHONPATH'] = os.pathsep.join(map(str,(ROOT,runtime/'src',runtime/'scripts',runtime/'analysis')))
    argv = [sys.executable,'-m','model_lab.engine.historical_worker','--inputs',str(origin.inputs),
            '--source',str(origin.source),'--arm',arm,'--out',str(output)]
    if strength is not None:
        argv.extend(('--strength',str(strength)))
    start = monotonic()
    subprocess.run(argv,cwd=runtime,env=env,check=True,timeout=timeout)
    return round(monotonic()-start,3)


def replay(runtime, capsules, destination, weeks):
    identity = verify_runtime(runtime)
    destination.mkdir(parents=True,exist_ok=True)
    for gw in weeks:
        origin = Origin.recover(runtime,capsules,gw)
        shared = shared_sources(runtime,origin)
        out = destination/f'gw{gw}'
        require(not out.exists(),'Use a new historical replay output directory')
        with tempfile.TemporaryDirectory(dir=destination,prefix=f'gw{gw}-') as work:
            stage = Path(work)/'verified'
            arms, seconds = {},{}
            for arm in ARMS:
                arm_path = stage/arm
                seconds[arm] = run_arm(runtime,origin,arm_path,arm)
                forecast = check_result(origin,arm_path,arm)
                configuration = {'joint_role_assignment':arm=='reference','strength':.5 if arm=='reference' else None}
                arms[arm] = {'configuration':configuration,'configuration_sha256':digest(configuration),
                             'forecast_sha256':digest(forecast),'scenario_sha256':file_sha(arm_path/'scenarios.json.gz'),
                             'audit_sha256':file_sha(arm_path/'audit.json'),'rows':len(forecast['players'])}
                if arm=='reference':
                    historic = archive_index(runtime)['weeks'][gw-1]
                    require(read(arm_path/'audit.json')==decoded(runtime/INDEX/historic['audit_file']),
                            'Reference fixture audit does not reproduce the archive')
                (arm_path/'forecast.json').write_bytes(canonical(forecast)+b'\n')
            require(shared_sources(runtime,origin)==shared,'A replay changed shared source bytes')
            require(Origin.recover(runtime,capsules,gw).metadata==origin.metadata,'A replay changed its input capsule')
            doc = {'schema':SCHEMA,'origin':origin.metadata,'runtime':identity,'keeper_sources':shared,
                   'arms':arms,'draws':DRAWS,'archive_export_roundoff':origin.archived['probability_roundoff_export'],
                   'reference_parity':'exact_scalars_and_match_audits','rng':{'base_seed':93000000,'offset':'sorted six-GW fixture UUID order',
                                                   'across_arms':'marginals_only'}}
            (stage/'receipt.json').write_bytes(canonical({**doc,'id':digest(doc)})+b'\n')
            (stage/'timings.json').write_bytes(canonical(seconds)+b'\n')
            stage.rename(out)
            print('Verified replay',gw,arms['reference']['rows'],seconds,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('runtime','capsules','out'):
        parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--gw',type=int,choices=GWS,action='append')
    args = parser.parse_args()
    replay(args.runtime.resolve(),args.capsules.resolve(),args.out.resolve(),args.gw or GWS)


if __name__=='__main__':
    main()
