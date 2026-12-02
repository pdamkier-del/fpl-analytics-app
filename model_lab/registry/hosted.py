"""Bounded hosted jobs and immutable research records in the existing archive."""

from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe

from model_lab.engine.contracts import canonical, checksum, digest, require
from model_lab.registry.store import transaction


MIGRATION = Path(__file__).with_name('002_hosted_lab.sql')
KINDS = frozenset({'model', 'function', 'experiment', 'result', 'conclusion'})
FIELDS = 'job_id, status, attempt, started_at, finished_at, result_id'


def initialize(connection):
    raw = MIGRATION.read_bytes()
    expected = sha256(raw).hexdigest()
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '5s'")
        cur.execute("SELECT pg_advisory_xact_lock(229753912045), to_regclass('fpl_archive.contract_records')")
        require(cur.fetchone()[1] is not None, 'Install the existing contract registry first')
        cur.execute('CREATE TABLE IF NOT EXISTS fpl_archive.lab_migrations (version text PRIMARY KEY, checksum text NOT NULL)')
        cur.execute('SELECT checksum FROM fpl_archive.lab_migrations WHERE version=%s', (MIGRATION.name,))
        previous = cur.fetchone()
        if previous is None:
            cur.execute(raw.decode())
            cur.execute('INSERT INTO fpl_archive.lab_migrations VALUES (%s,%s)', (MIGRATION.name, expected))
        else:
            require(previous[0] == expected, 'Hosted Lab migration checksum differs')
    return expected


def decode(identity, raw):
    raw = bytes(raw)
    require(sha256(raw).hexdigest() == identity, 'Hosted record checksum differs')
    return json.loads(raw)


def write(cur, owner, kind, value):
    require(kind in KINDS and isinstance(value, dict), 'Invalid hosted object')
    payload = canonical(value)
    identity = sha256(payload).hexdigest()
    cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 11972))', (owner,))
    cur.execute('SELECT 1 FROM fpl_archive.lab_objects WHERE owner_hash=%s AND kind=%s AND object_id=%s',
                (owner, kind, identity))
    if cur.fetchone():
        return identity
    cur.execute('SELECT COALESCE(sum(octet_length(payload)),0) FROM fpl_archive.lab_objects WHERE owner_hash=%s', (owner,))
    if cur.fetchone()[0] + len(payload) > 64*1024*1024:
        raise BlockingIOError('Research archive byte limit reached')
    cur.execute('''INSERT INTO fpl_archive.lab_objects (owner_hash,kind,object_id,payload)
        VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING''', (owner, kind, identity, payload))
    return identity


def read(cur, owner, kind, identity):
    require(kind in KINDS and checksum(identity), 'Invalid hosted object identity')
    cur.execute('SELECT payload FROM fpl_archive.lab_objects WHERE owner_hash=%s AND kind=%s AND object_id=%s',
                (owner, kind, identity))
    found = cur.fetchone()
    if found is None:
        raise FileNotFoundError(identity)
    return decode(identity, found[0])


def status(cur, owner, identity, *, envelope=True):
    require(checksum(identity), 'Invalid hosted job identity')
    cur.execute(f'SELECT {FIELDS} FROM fpl_archive.lab_jobs WHERE owner_hash=%s AND job_id=%s', (owner, identity))
    found = cur.fetchone()
    if found is None:
        raise FileNotFoundError(identity)
    job, state, attempt, started, finished, result = found
    doc = {'id': job, 'status': state, 'attempt': attempt, 'result': result,
           'started_at': started.isoformat() if started else None}
    if finished and started:
        doc['elapsed_seconds'] = (finished-started).total_seconds()
    if result and envelope:
        doc.update(read(cur, owner, 'result', result))
    return doc


def submit(connection, owner, request, *, retry):
    identity = digest(request)
    with transaction(connection, owner, 'model_lab') as cur:
        cur.execute('SELECT pg_advisory_xact_lock(229753912046)')
        cur.execute('SET LOCAL ROLE fpl_lab_queue')
        expire(cur)
        cur.execute("SELECT count(*) FROM fpl_archive.lab_jobs WHERE status IN ('queued','running')")
        outstanding = cur.fetchone()[0]
        cur.execute('SET LOCAL ROLE fpl_contract_client')
        try:
            current = status(cur, owner, identity, envelope=False)
        except FileNotFoundError:
            current = None
        if current and (current['status'] in {'running','queued','complete'} or not retry or current['attempt'] >= 2):
            return status(cur, owner, identity), False
        cur.execute("""SELECT count(*) FILTER (WHERE status IN ('queued','running')),
            count(*) FILTER (WHERE queued_at >= clock_timestamp()-interval '1 day')
            FROM fpl_archive.lab_jobs WHERE owner_hash=%s""", (owner,))
        active, today = cur.fetchone()
        if outstanding >= 2 or active >= 2 or today >= 6:
            raise BlockingIOError('Hosted queue limit reached')
        if current:
            cur.execute("""UPDATE fpl_archive.lab_jobs SET status='queued', started_at=NULL, finished_at=NULL,
                queued_at=clock_timestamp() WHERE owner_hash=%s AND job_id=%s""", (owner, identity))
        else:
            cur.execute('INSERT INTO fpl_archive.lab_jobs(owner_hash,job_id,request) VALUES (%s,%s,%s)',
                        (owner, identity, canonical(request)))
        return status(cur, owner, identity), True


def expire(cur):
    cur.execute("""UPDATE fpl_archive.lab_jobs SET status='timeout', lease_hash=NULL, finished_at=clock_timestamp()
        WHERE (status='running' AND started_at < clock_timestamp()-interval '18 minutes')
           OR (status='queued' AND queued_at < clock_timestamp()-interval '40 minutes')""")


def claim(connection):
    lease = token_urlsafe(32)
    with connection() as db, db.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '8s'; SET LOCAL ROLE fpl_lab_queue")
        cur.execute('SELECT pg_advisory_xact_lock(229753912046)')
        expire(cur)
        cur.execute("""SELECT owner_hash,job_id,request FROM fpl_archive.lab_jobs WHERE status='queued'
            AND NOT EXISTS (SELECT 1 FROM fpl_archive.lab_jobs WHERE status='running')
            ORDER BY queued_at,job_id LIMIT 1 FOR UPDATE""")
        row = cur.fetchone()
        if row is None:
            return None
        owner, identity, raw = row
        cur.execute("""UPDATE fpl_archive.lab_jobs SET status='running', attempt=attempt+1,
            started_at=clock_timestamp(),lease_hash=%s WHERE owner_hash=%s AND job_id=%s""",
                    (sha256(lease.encode()).hexdigest(), owner, identity))
        return {'owner': owner, 'id': identity, 'request': decode(identity, raw), 'lease': lease}


def finish(connection, owner, identity, lease, result):
    with transaction(connection, owner, 'model_lab') as cur:
        cur.execute("""SELECT 1 FROM fpl_archive.lab_jobs WHERE owner_hash=%s AND job_id=%s
            AND status='running' AND lease_hash=%s FOR UPDATE""",
                    (owner, identity, sha256(lease.encode()).hexdigest()))
        if not cur.fetchone():
            raise FileNotFoundError(identity)
        reference = write(cur, owner, 'result', result) if result is not None else None
        cur.execute('''UPDATE fpl_archive.lab_jobs SET status=%s, result_id=%s, lease_hash=NULL,
            finished_at=clock_timestamp() WHERE owner_hash=%s AND job_id=%s''',
                    ('complete' if reference else 'failed', reference, owner, identity))
        return status(cur, owner, identity, envelope=False)
