"""Owner- and track-scoped Model Lab records on the existing PostgreSQL schema."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path

from model_lab.engine.contracts import PORTS, canonical, checksum, digest, require
from model_lab.engine.operators import MATCH, OPERATORS, PLAN, WEEK
from model_lab.mm.adapter import REVISION as MATCH_REVISION
from model_lab.ts.adapter import REVISION as TS_REVISION

MIGRATION = Path(__file__).with_name('001_contract_records.sql')
TRACKS = frozenset({'production','observation','model_lab'})
KINDS = frozenset({'operator_version','configuration','composition','experiment','result'})
LAB = MIGRATION.parents[1]
ADAPTER_SOURCES = {
    MATCH: ('engine/archive.py','engine/worker.py','mm/adapter.py','mm/replay.py','pm/adapter.py'),
    WEEK: ('engine/archive.py','engine/dispatcher.py'),
    PLAN: ('engine/worker.py','ts/adapter.py','ts/replay.py'),
}


def initialize(connection):
    """Install only in an explicitly selected archive, using its migration role."""
    raw = MIGRATION.read_bytes()
    calculated = sha256(raw).hexdigest()
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '5s'")
        cur.execute("SELECT pg_advisory_xact_lock(229753912044), to_regclass('fpl_archive.records')")
        require(cur.fetchone()[1] is not None, 'Install the existing archive schema before the contract registry')
        cur.execute('''CREATE TABLE IF NOT EXISTS fpl_archive.contract_migrations (
            version text PRIMARY KEY, checksum text NOT NULL)''')
        cur.execute('SELECT version, checksum FROM fpl_archive.contract_migrations ORDER BY version')
        applied = cur.fetchall()
        if applied:
            require(applied == [(MIGRATION.name,calculated)], 'Unexpected contract migration identity')
        else:
            cur.execute(raw.decode())
            cur.execute('INSERT INTO fpl_archive.contract_migrations VALUES (%s,%s)',(MIGRATION.name,calculated))
    return calculated


@contextmanager
def transaction(connection, owner, track):
    require(checksum(owner) and isinstance(track,str) and track in TRACKS, 'Invalid authenticated archive scope')
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '8s'; SET LOCAL lock_timeout = '4s'")
        cur.execute('SET LOCAL ROLE fpl_contract_client')
        cur.execute("SELECT set_config('fpl_archive.owner',%s,true), set_config('fpl_archive.track',%s,true)", (owner,track))
        yield cur


def get(cur, owner, track, kind, record_id):
    require(checksum(owner) and track in TRACKS and kind in KINDS and checksum(record_id),'Invalid contract record identity')
    cur.execute('''SELECT payload FROM fpl_archive.contract_records
                   WHERE owner_hash=%s AND track=%s AND kind=%s AND record_id=%s''',
                (owner,track,kind,record_id))
    found = cur.fetchone()
    if found is None:
        return None
    raw = bytes(found[0])
    require(sha256(raw).hexdigest() == record_id,'Stored contract record checksum differs')
    value = json.loads(raw)
    require(canonical(value) == raw, 'Stored contract record is not canonical JSON')
    return value


def put(cur, owner, track, kind, payload):
    require(checksum(owner) and track in TRACKS and kind in KINDS and isinstance(payload,dict),
            'Invalid contract record')
    raw = canonical(payload)
    record_id = sha256(raw).hexdigest()
    version = payload.get('operator_id') if kind == 'operator_version' else None
    cur.execute('''INSERT INTO fpl_archive.contract_records
        (owner_hash,track,kind,record_id,payload,operator_key) VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT (owner_hash,track,kind,record_id) DO NOTHING RETURNING record_id''',
                (owner,track,kind,record_id,raw,version))
    inserted = cur.fetchone() is not None
    if not inserted:
        previous = get(cur,owner,track,kind,record_id)
        require(previous is not None and canonical(previous) == raw,'Conflicting stored contract record')
    return {'record_id':record_id,'inserted':inserted}


def register_run(connection, owner, dispatcher, manifest, artifacts):
    """Commit metadata for a completed authenticated offline experiment."""
    manifest = json.loads(canonical(manifest))
    proof = dispatcher.certify(manifest,artifacts)
    track = 'model_lab'
    with transaction(connection,owner,track) as cur:
        steps = []
        for index, item in enumerate(manifest['stages']):
            operator = item['operator']
            spec = OPERATORS[operator]
            port_sha = digest({name:PORTS[name].document() for name in (*spec.inputs,*spec.outputs,*spec.internal)})
            revision = TS_REVISION if spec.runtime == 'manager' else MATCH_REVISION
            source_files = ('engine/contracts.py','engine/operators.py',*ADAPTER_SOURCES[operator])
            adapter_sha = digest({path:sha256((LAB/path).read_bytes()).hexdigest() for path in source_files})
            version = put(cur,owner,track,'operator_version',
                          {'operator_id':operator,'source_revision':revision,'port_sha256':port_sha,
                           'adapter_sha256':adapter_sha})
            config = put(cur,owner,track,'configuration',
                         {'operator_ref':version['record_id'],'parameters':item['parameters']})
            steps.append({'role':str(index),'operator_id':operator,'configuration_ref':config['record_id']})
        composition = put(cur,owner,track,'composition',
                          {'steps':steps,'origin_forecast_sha256':manifest['origin_forecast_sha256'],'rng_profile':manifest['rng_profile']})
        experiment = put(cur,owner,track,'experiment',
                         {'composition_ref':composition['record_id'],'synthetic_manager_sha256':proof['manager_state_sha256']})
        result = put(cur,owner,track,'result',
                     {'experiment_ref':experiment['record_id'],'recommendation_sha256':proof['recommendation_sha256'],
                      'output_forecast_sha256':proof['forecast_sha256'],'decision_gw':proof['gw']})
    return {'composition':composition,'experiment':experiment,'result':result}
