"""Phase 1C acceptance evidence from public fixtures and local worker processes."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from uuid import uuid4

import pytest

from model_lab.catalog import load_public_library
from model_lab.engine.archive import RuntimePaths, read
from model_lab.engine.contracts import (PORTS, ContractError, canonical, digest, no_future_fields, timestamp,
                                        validate_port, validate_vector)
from model_lab.engine.dispatcher import Artifact, Dispatcher, WorkerError
from model_lab.engine.operators import MATCH, PLAN, validate_composition
from model_lab.ts.replay import synthetic_manager

FIXTURE = 'live-2026-27-fpl-121'
TARGET = '3f25f3e8-deb4-5121-abaf-e0c9f890735f'


@pytest.fixture(scope='module')
def paths():
    value = os.environ.get('FPL_PHASE1C_PATHS')
    if not value:
        pytest.skip('Requires the pinned worktrees and audited public archive')
    return RuntimePaths.from_document(read(Path(value)))


@pytest.fixture(scope='module')
def engine(paths):
    return Dispatcher(paths)


def reseal(forecast):
    copy = deepcopy(forecast)
    del copy['forecast_sha256']
    copy['forecast_sha256'] = digest(copy)
    return copy


def test_incompatible_mathematics_rejected_before_worker(engine, monkeypatch):
    def spawned(*_args, **_kwargs):
        raise AssertionError('Invalid input started a process')

    monkeypatch.setattr(subprocess,'Popen',spawned)
    original = engine.archived()
    forecast = engine.read(original,'archive_forecast')
    manifest = engine.manifest(fixture_id=FIXTURE)

    stages = manifest['stages']
    with pytest.raises(ContractError, match='Unknown operator'):
        engine.start('b.mm-pm.fixture@9.1.0',stages[0]['parameters'],original)
    with pytest.raises(ContractError, match='ordinal'):
        engine.start(MATCH,{**stages[0]['parameters'],'ordinal':42},original)
    with pytest.raises(ContractError, match='duration'):
        engine.start(MATCH,{**stages[0]['parameters'],'mm_override':{'player_uuid':TARGET,'start_minutes_mean':90.1}},original)
    with pytest.raises(ContractError, match='discount'):
        engine.start(PLAN,{'rho':-2.,'shortlist_rho':.6},original)
    invalid = deepcopy(manifest)
    invalid['stages'][2]['selector'] = '6.no_output'
    with pytest.raises(ContractError, match='stage'):
        validate_composition(invalid,engine._original)
    invalid = deepcopy(manifest)
    invalid['rng_profile'] = 'unsupported-independent-forecast'
    with pytest.raises(ContractError, match='RNG'):
        validate_composition(invalid,engine._original)

    wrong = PORTS['weekly_samples'].document()
    wrong['unit'] = 'kilogram'
    with pytest.raises(ContractError, match='unit'):
        validate_port(wrong,'weekly_samples')
    wrong = PORTS['weekly_samples'].document()
    wrong['dimensions'] = ['draw','player']
    with pytest.raises(ContractError, match='shape'):
        validate_port(wrong,'weekly_samples')
    with pytest.raises(ContractError, match='400'):
        validate_vector([1]*399,[2]*399)
    with pytest.raises(ContractError, match='physical minutes'):
        validate_vector([.5]*400,[2]*400)

    changed = deepcopy(forecast)
    week = next(w for p in changed['players'] for w in p['weeks'] if len(set(w['scenarios']['minutes']))>2)
    for vector in week['scenarios'].values():
        vector[:] = vector[1:] + vector[:1]
    with pytest.raises(ContractError, match='pinned original'):
        engine.archived(reseal(changed))

    changed = deepcopy(forecast)
    changed['units'] = {'minutes':'hours','price_tenths':'EUR'}
    with pytest.raises(ContractError, match='pinned original'):
        engine.archived(reseal(changed))

    wrong_receipt = json.loads(original.body)
    wrong_receipt['port']['unit'] = 'kilogram'
    wrong_bytes = canonical(wrong_receipt)
    with pytest.raises(ContractError, match='authenticated'):
        engine.read(Artifact(wrong_bytes,sha256(wrong_bytes).hexdigest()),'archive_forecast')

    state = synthetic_manager(forecast)
    with pytest.raises(ContractError, match='outside'):
        engine.manager_state(state,forecast['origin_deadline'])
    state['observed_at'] = '2030-01-01T00:00:00Z'
    with pytest.raises(ContractError, match='outside'):
        engine.manager_state(state,forecast['data_asof'])
    with pytest.raises(ContractError, match='Future source label'):
        no_future_fields({'derived':{'known_at':'2030-01-01T00:00:00Z'}},timestamp(forecast['data_asof']))
    with pytest.raises(ContractError, match='Actual outcome'):
        no_future_fields({'result':{'actual_points':[1.,2.]}},timestamp(forecast['data_asof']))


@pytest.mark.parametrize(('category','subject','error'),[
    ('drop','pm.appearance_pts','dependency'),
    ('unit','pm.regular_save_lambda','unit'),
    ('future','pm.lambda_home_goals','Future outcome'),
    ('selector','ts.b.v3','Unavailable TS operator'),
    ('endpoint','pm.appearance_pts','Dangling'),
    ('layer','pm.appearance_pts','Undefined time layer'),
    ('cycle','pm.clean_sheet','nodes are in a cycle'),
])
def test_catalogue_rejects_audit_mutants(paths, category, subject, error):
    from model_lab import catalog
    original = catalog.read

    def change(relative):
        data = original(relative)
        if category == 'selector':
            if relative == 'ts/operator.json':
                row = next(r for r in data['components'] if r['id']==subject)
                row['selector'] = '6.no_output'
        elif relative == 'pm/catalog.json':
            row = next(r for g in data['groups'] for r in g['variables'] if r.get('id')==subject)
            if category == 'drop':
                row['direct_dependencies'] = []
            elif category == 'unit':
                row['unit'] = 'kg'
            else:
                ref, layer = {'future':('ts.actual.minutes','ts_outcome'),
                              'endpoint':('phase1c.missing','joint_draw'),
                              'cycle':('pm.cs_pts','joint_draw'),
                              'layer':('team_id','phase1c.future')}[category]
                row['direct_dependencies'].append({'id':ref,'layer':layer})
        return data

    with patch.object(catalog,'read',change),pytest.raises(ValueError,match=error):
        load_public_library(paths.frozen,paths.manager)


@pytest.fixture(scope='module')
def experiment(engine, paths, tmp_path_factory):
    archived = engine.archived()
    native = engine.read(archived,'archive_forecast')
    state = engine.manager_state(synthetic_manager(native),native['data_asof'])
    manifest = engine.manifest(fixture_id=FIXTURE)
    match_config = manifest['stages'][0]['parameters']
    plan_config = manifest['stages'][2]['parameters']
    baseline, original_week, serial_plan = engine.execute(manifest,state,timeout=360)
    variant = engine.manifest(fixture_id=FIXTURE,override={'player_uuid':TARGET,'start_minutes_mean':44})
    scoring_change = engine.manifest(fixture_id=FIXTURE,appearance_bonus=1)
    parallel = [
        engine.start(MATCH,match_config,archived),
        engine.start(MATCH,match_config,archived),
        engine.start(MATCH,variant['stages'][0]['parameters'],archived),
        engine.start(MATCH,scoring_change['stages'][0]['parameters'],archived),
    ]
    try:
        assert len({job.pid for job in parallel})==4
        parallel[0].cancel()
        with pytest.raises(WorkerError, match='exited'):
            parallel[0].result(30)
        repeat, changed, rescored = [job.result(240) for job in parallel[1:]]
    finally:
        for job in parallel:
            job.cancel()
    assert repeat.identity == baseline.identity
    with pytest.raises(subprocess.TimeoutExpired):
        engine.start(MATCH,match_config,archived).result(.01)

    fault_interpreter = tmp_path_factory.mktemp('worker')/'fault-interpreter'
    fault_interpreter.write_text(f'''#!{sys.executable}
import os
import sys
from unittest.mock import patch
sys.path.insert(0, os.getcwd())
from model_lab.engine import worker
def fail(origin, config, payload):
    from model_lab.mm.adapter import assert_runtime
    from model_lab.pm import adapter
    assert_runtime(origin.paths.frozen)
    def abort(*args, **kwargs):
        raise RuntimeError("injected after PM alias installation")
    with patch.object(adapter, 'run_shared_match_batch', abort):
        return adapter.run_shared_point_batch(origin.paths.frozen,None,None,None,[])
worker.CALLS[worker.MATCH] = fail
worker.main()
''')
    fault_interpreter.chmod(0o700)
    before = (tuple(sys.path),'fpl_v1_1_model.b_event_simulator' in sys.modules)
    fault = Dispatcher(paths,interpreter=fault_interpreter)
    with pytest.raises(WorkerError, match='injected after PM alias installation'):
        fault.start(MATCH,match_config,fault.archived()).result(60)
    assert before == (tuple(sys.path),'fpl_v1_1_model.b_event_simulator' in sys.modules)

    first, second, third = [engine.read(item,'fixture_samples') for item in (baseline,changed,rescored)]
    assert first['timeline_sha256'] != second['timeline_sha256']
    assert first['events_sha256'] != second['events_sha256']
    assert all(first[key] == third[key] for key in ('timeline_sha256','events_sha256','bonus_bps_sha256'))
    affected = 0
    changed_point_vectors = 0
    for before_mm, after_mm in zip(first['players'],second['players'],strict=True):
        assert before_mm['player_uuid'] == after_mm['player_uuid']
        changed_point_vectors += before_mm['point'] != after_mm['point']
    assert changed_point_vectors > 0
    for a,b in zip(first['players'],third['players'],strict=True):
        assert a['player_uuid'] == b['player_uuid'] and a['minute'] == b['minute']
        assert [p+int(m>0) for p,m in zip(a['point'],a['minute'],strict=True)] == b['point']
        affected += sum(m>0 for m in a['minute'])
    assert affected > 0

    altered_week = engine.weekly(archived,changed)
    assert engine.read(original_week,'weekly_samples') == native
    assert engine.read(altered_week,'weekly_samples')['forecast_sha256'] != native['forecast_sha256']
    invalid = json.loads(altered_week.body)
    changed_players = invalid['value']['players']
    somebody = next(p for p in changed_players if p['player_uuid']==TARGET)
    week = next(w for w in somebody['weeks'] if w['gw']==13)
    week['scenarios']['points'] = week['scenarios']['points'][1:]+week['scenarios']['points'][:1]
    forged_bytes = canonical(invalid)
    with pytest.raises(ContractError, match='authenticated'):
        engine.start(PLAN,plan_config,Artifact(forged_bytes,sha256(forged_bytes).hexdigest()),state)
    plans = [
        engine.start(PLAN,plan_config,original_week,state),
        engine.start(PLAN,{'rho':.9,'shortlist_rho':.6},original_week,state),
        engine.start(PLAN,plan_config,altered_week,state),
    ]
    try:
        control, v41, altered = [job.result(360) for job in plans]
    finally:
        for job in plans:
            job.cancel()

    assert control.identity == serial_plan.identity
    a,b,c = [engine.read(item,'recommendation') for item in (control,v41,altered)]
    assert a['forecast_sha256'] == b['forecast_sha256'] == native['forecast_sha256']
    assert a['manager_state_sha256'] == b['manager_state_sha256'] == c['manager_state_sha256']
    assert b['shortlist_rho'] == .6 and a['plan']['weights'] != b['plan']['weights']
    assert a['plan']['path'] != b['plan']['path']
    assert c['forecast_sha256'] != native['forecast_sha256']
    assert before == (tuple(sys.path),'fpl_v1_1_model.b_event_simulator' in sys.modules)

    artifacts = changed,altered_week,altered
    proof = engine.certify(variant,artifacts)
    with pytest.raises(ContractError, match='different compositions'):
        engine.certify(variant,(changed,altered_week,control))
    evidence = {'fixture':FIXTURE,'identical_archived_checksum':a['forecast_sha256'],
                'first_ts_objectives':[result['plan']['objective'] for result in (a,b,c)],
                'ts_weights':[a['plan']['weights'], b['plan']['weights']],'shortlist_rho':b['shortlist_rho'],
                'mm_override':variant['stages'][0]['parameters']['mm_override'],
                'original_timeline_sha256':first['timeline_sha256'], 'modified_timeline_sha256':second['timeline_sha256'],
                'player_point_vectors_changed_by_mm':changed_point_vectors,
                'changed_ts_path':a['plan']['path'] != c['plan']['path'],
                'points_only_appearances':affected,'events_and_bps_unchanged':True,'certified_variant':proof,
                'simultaneous_worker_count':4,'cancelled_worker':True,'timed_out_worker':True,
                'failed_after_alias_installation':True,
                'serial_parallel_exact':True,'restoration':True}
    output = os.environ.get('FPL_PHASE1C_EVIDENCE')
    if output:
        Path(output).write_bytes(canonical(evidence)+b'\n')
    return variant, artifacts


def test_c1_c2_c3_c5_c6_reproduce(experiment):
    assert len(experiment[1])==3


def test_postgresql_registry(paths, engine, experiment):
    """Run only on a disposable loopback PostgreSQL instance."""
    url = os.environ.get('FPL_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Requires disposable local PostgreSQL')
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from model_lab.registry.store import get, initialize, put, register_run, transaction

    assert conninfo_to_dict(url).get('host') in {'127.0.0.1','localhost','::1'}
    driver_path = os.environ.get('PYTHONPATH','')
    legacy_check = '''
import os
from hashlib import sha256
from uuid import uuid4
import psycopg
from service.neon_private_archive import get, initialize, put, transaction
def connection():
    return psycopg.connect(os.environ['FPL_TEST_POSTGRES_URL'])
initialize(connection)
owner = sha256(uuid4().bytes).hexdigest()
with transaction(owner,connection) as cur:
    rid = put(cur,owner,'observation','virtual_team',{'state':'synthetic'})['record_id']
    assert get(cur,owner,'observation','virtual_team',rid) == {'state':'synthetic'}
'''
    subprocess.run([sys.executable,'-c',legacy_check],
                   cwd=paths.manager,env={**os.environ,'PYTHONPATH':os.pathsep.join(['.','src','scripts',driver_path])},
                   check=True, capture_output=True, text=True)

    def connection():
        return psycopg.connect(url)

    def owner():
        return digest(str(uuid4()))

    schema = initialize(connection)
    assert initialize(connection) == schema
    first,second = owner(),owner()
    track = 'model_lab'
    manifest,artifacts = experiment
    inserted = register_run(connection,first,engine,manifest,artifacts)
    repeat = register_run(connection,first,engine,manifest,artifacts)
    assert all(row['inserted'] for row in inserted.values())
    assert all(not row['inserted'] and row['record_id']==inserted[kind]['record_id'] for kind,row in repeat.items())
    identity = inserted['result']['record_id']
    with transaction(connection,first,track) as cur:
        result = get(cur,first,track,'result',identity)
        trial = get(cur,first,track,'experiment',result['experiment_ref'])
        chain = get(cur,first,track,'composition',trial['composition_ref'])
        for stage,step in zip(manifest['stages'],chain['steps'],strict=True):
            config = get(cur,first,track,'configuration',step['configuration_ref'])
            version = get(cur,first,track,'operator_version',config['operator_ref'])
            assert version['operator_id'] == stage['operator'] and config['parameters'] == stage['parameters']
        assert digest(result) == identity and result['recommendation_sha256'] == engine.certify(manifest,artifacts)['recommendation_sha256']

    def visible(owner_hash, scope):
        with transaction(connection,owner_hash,scope) as cur:
            cur.execute('SELECT count(*) FROM fpl_archive.contract_records')
            return cur.fetchone()[0]

    assert visible(first,track) == 9
    assert visible(first,'production') == visible(first,'observation') == visible(second,track) == 0
    other_version = {'operator_id':'synthetic.control@1.0.0','source_revision':'a'*40,
                     'port_sha256':'b'*64,'adapter_sha256':'c'*64}
    with transaction(connection,first,'production') as cur:
        production_id = put(cur,first,'production','operator_version',other_version)['record_id']
    with transaction(connection,second,track) as cur:
        other_id = put(cur,second,track,'operator_version',{**other_version,'operator_id':'synthetic.other@1.0.0'})['record_id']
    for ref in (production_id,other_id,'f'*64):
        with pytest.raises(psycopg.errors.ForeignKeyViolation),transaction(connection,first,track) as cur:
            put(cur,first,track,'configuration',{'operator_ref':ref,'parameters':{}})
    assert visible(first,track) == 9 and visible(first,'production') == 1 and visible(second,track) == 1

    wrong_chain = deepcopy(chain)
    wrong_chain['steps'][0]['operator_id'] = manifest['stages'][1]['operator']
    with pytest.raises(psycopg.errors.ForeignKeyViolation),transaction(connection,first,track) as cur:
        put(cur,first,track,'composition',wrong_chain)
    with pytest.raises(psycopg.errors.ForeignKeyViolation),transaction(connection,first,track) as cur:
        put(cur,first,track,'result',{**result,'experiment_ref':'d'*64})
    pending = {**other_version,'operator_id':'synthetic.atomic@1.0.0'}
    with pytest.raises(psycopg.errors.ForeignKeyViolation),transaction(connection,first,track) as cur:
        put(cur,first,track,'operator_version',pending)
        put(cur,first,track,'experiment',{**trial,'composition_ref':'e'*64})
    with transaction(connection,first,track) as cur:
        assert get(cur,first,track,'operator_version',digest(pending)) is None

    query = ('INSERT INTO fpl_archive.contract_records (owner_hash, track, kind, record_id, payload, operator_key) '
             'VALUES (%s,%s,%s,%s,%s,%s)')
    with pytest.raises(psycopg.errors.CheckViolation),transaction(connection,first,track) as cur:
        cur.execute(query,(first,track,'operator_version','d'*64,canonical(pending),pending['operator_id']))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),transaction(connection,first,track) as cur:
        cur.execute(query,(second,'production','operator_version',digest(pending),canonical(pending),pending['operator_id']))
    for sql in ('UPDATE fpl_archive.contract_records SET created_at = now()', 'DELETE FROM fpl_archive.contract_records'):
        with pytest.raises(psycopg.errors.InsufficientPrivilege),transaction(connection,first,track) as cur:
            cur.execute(sql)
    with connection() as db, db.cursor() as cur:
        cur.execute('SET LOCAL ROLE fpl_contract_client')
        cur.execute('SELECT count(*) FROM fpl_archive.contract_records')
        assert cur.fetchone()[0] == 0

    def write_same_version(_):
        with transaction(connection,first,track) as cur:
            return put(cur,first,track,'operator_version',pending)['inserted']

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(write_same_version, range(2))) == [False,True]
    with pytest.raises(psycopg.errors.UniqueViolation),transaction(connection,first,track) as cur:
        put(cur,first,track,'operator_version',{**pending,'port_sha256':'a'*64})
    assert visible(first,track) == 10
    evidence = {'postgresql_server_version':None,'migration_sha256':schema,'records_read_back_of_9':9,
                'owner_and_track_rls':True,'valid_stage_and_reference_chain':True,'rollback':True,
                'raw_checksum_rejected':True,'immutable_write_role':True,'successful_concurrent_inserts_of_2':1,
                'version_conflict_rejected':True,'legacy_virtual_team_independent_of_execution':True,
                'unscoped_rows':0,'live_test':False}
    with connection() as db:
        evidence['postgresql_server_version'] = db.info.server_version
    output = os.environ.get('FPL_PHASE1C_DB_EVIDENCE')
    if output:
        Path(output).write_bytes(canonical(evidence)+b'\n')
