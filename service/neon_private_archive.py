"""Checksummed, append-only records in a private PostgreSQL schema."""
import hashlib
import json
import os
import re
import ssl
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from service.private_ts_validation import canonical, clock, require, validate

MIGRATIONS = Path(__file__).with_name('archive_migrations')
TRACKS = {'production', 'observation', 'model_lab'}
KINDS = {'operator_version', 'composition', 'forecast_reference', 'input_reference', 'output_reference',
         'experiment', 'manager_state', 'recommendation', 'user_intention', 'reported_execution',
         'verified_execution', 'official_outcomes', 'evaluation', 'virtual_team', 'storage_probe'}
RECORD_ID = re.compile(r'[0-9a-f]{64}')
CAPABILITY = re.compile(r'[A-Za-z0-9_-]{43}')


def connect():
    if os.environ.get('GITHUB_ACTIONS') == 'true' or os.environ.get('CI') in ('true', '1'):
        raise RuntimeError('Private database forbidden in CI')
    import psycopg
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise RuntimeError('Private storage unconfigured')
    return psycopg.connect(url, connect_timeout=8, sslmode='verify-full',
                           sslrootcert=ssl.get_default_verify_paths().cafile)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def owner_digest(capability):
    require(isinstance(capability, str) and CAPABILITY.fullmatch(capability), 'Owner capability required')
    return digest(capability.encode())


def initialize(connection=connect):
    """Apply ordered, immutable migrations under a transaction-scoped lock."""
    versions = {path.name: path.read_bytes() for path in sorted(MIGRATIONS.glob('*.sql'))}
    require(bool(versions), 'No archive migrations')
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '8s'; SET LOCAL lock_timeout = '4s'")
        cur.execute('SELECT pg_advisory_xact_lock(229753912043)')
        cur.execute('CREATE SCHEMA IF NOT EXISTS fpl_archive')
        cur.execute('''CREATE TABLE IF NOT EXISTS fpl_archive.migrations (
            version text PRIMARY KEY, checksum text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT clock_timestamp())''')
        cur.execute('SELECT version, checksum FROM fpl_archive.migrations ORDER BY version')
        installed = dict(cur.fetchall())
        require(list(installed) == list(versions)[:len(installed)], 'Unexpected archive migration history')
        for version, raw in versions.items():
            checksum = digest(raw)
            if version in installed:
                require(installed[version] == checksum, 'Archive migration checksum mismatch')
                continue
            cur.execute(raw.decode())
            cur.execute('INSERT INTO fpl_archive.migrations(version, checksum) VALUES (%s, %s)',
                        (version, checksum))
    return len(versions)


@contextmanager
def transaction(owner, connection=connect):
    require(isinstance(owner, str) and RECORD_ID.fullmatch(owner), 'Invalid archive owner')
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '8s'; SET LOCAL lock_timeout = '4s'")
        cur.execute('SET LOCAL ROLE fpl_archive_client')
        cur.execute("SELECT set_config('fpl_archive.owner', %s, true)", (owner,))
        yield cur


def get(cur, owner, track, kind, record_id):
    require(track in TRACKS and kind in KINDS and RECORD_ID.fullmatch(record_id), 'Invalid archive identity')
    cur.execute('''SELECT payload, payload_sha256 FROM fpl_archive.records
        WHERE owner_hash=%s AND track=%s AND kind=%s AND record_id=%s''',
                (owner, track, kind, record_id))
    row = cur.fetchone()
    if row is None:
        return None
    raw = bytes(row[0])
    require(digest(raw) == row[1], 'Archive checksum mismatch')
    return json.loads(raw)


def put(cur, owner, track, kind, payload, *, record_id=None, deadline=None):
    require(track in TRACKS and kind in KINDS, 'Unknown archive track or kind')
    raw = canonical(payload)
    checksum = digest(raw)
    record_id = record_id or checksum
    require(RECORD_ID.fullmatch(record_id), 'Invalid archive identity')
    cur.execute('''INSERT INTO fpl_archive.records
        (owner_hash, track, kind, record_id, payload, payload_sha256, expires_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (owner_hash, track, kind, record_id) DO NOTHING RETURNING record_id''',
                (owner, track, kind, record_id, raw, checksum, deadline))
    inserted = cur.fetchone() is not None
    if not inserted:
        previous = get(cur, owner, track, kind, record_id)
        require(previous is not None and canonical(previous) == raw, 'Conflicting archive record')
    return {'record_id': record_id, 'inserted': inserted}


def prepare(forecast, state, result, now):
    require(not state.get('validation_only') and not result.get('validation_only'), 'Synthetic validation is not an observation')
    record = validate(forecast, state, result, None, now)
    research = result.get('research_ts', {})
    require(research.get('schema') == 'ts-v4.1-pr66-v1' and research.get('status') == 'complete', 'Research plan missing')
    require(research.get('rho') == .9 and research.get('shortlist_rho') == .6 and research.get('chips_enabled') is False,
            'Research config mismatch')
    require(research.get('forecast_sha256') == record['forecast_sha256'] and
            research.get('manager_state_sha256') == record['manager_state_sha256'], 'Research input mismatch')
    path = research['plan']['path']
    require([row['gw'] for row in path] == record['horizon_gws'], 'Research horizon mismatch')
    weights = research['plan']['weights']
    require(len(weights) == len(path) and all(abs(weight - .9**i) < 1e-12 for i, weight in enumerate(weights)),
            'Research weights mismatch')
    first, control = path[0], result['plan']['path'][0]
    require(all(first[key] == control[key] for key in ('gw', 'bank_before', 'free_transfers_before')), 'Starting state mismatch')
    require(result.get('computed_at'), 'Calculation clock required')
    record['research_recommendation'] = research
    del record['forecast'], record['issued_at']
    return record


def store(forecast, state, result, owner, reference, runtime, *, connection=connect):
    """Store the exact authorized state and plan while referencing the archived forecast."""
    record = prepare(forecast, state, result, datetime.now(timezone.utc))
    require(reference.get('forecast_sha256') == record['forecast_sha256'] and
            clock(reference.get('publication_at')) <= datetime.now(timezone.utc), 'Original reference mismatch')
    record.update(forecast_reference=reference, runtime=runtime)
    with transaction(owner, connection) as cur:
        put(cur, owner, 'production', 'forecast_reference', reference)
        put(cur, owner, 'production', 'manager_state', record['original_manager_input'])
        receipt = put(cur, owner, 'production', 'recommendation', record, deadline=clock(record['deadline']))
    return {'capture_id': receipt['record_id'], 'status': 'recorded_private' if receipt['inserted'] else 'already_recorded_private'}


def recover(capture_id, owner, connection=connect):
    with transaction(owner, connection) as cur:
        return get(cur, owner, 'production', 'recommendation', capture_id)
