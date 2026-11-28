"""Private Neon storage foundation. No public routes or automatic manager capture."""
import hashlib
import json
import os
import secrets
from datetime import datetime, timezone
from service.private_ts_validation import canonical, clock, validate, require

SCHEMA = """
CREATE TABLE IF NOT EXISTS fpl_private_ts_capture (
 capture_id text PRIMARY KEY,
 owner_hash text NOT NULL,
 forecast_sha256 text NOT NULL,
 manager_state_sha256 text NOT NULL,
 gw integer NOT NULL CHECK (gw BETWEEN 1 AND 38),
 captured_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 deadline timestamptz NOT NULL,
 payload bytea NOT NULL,
 payload_sha256 text NOT NULL,
 CHECK (captured_at < deadline),
 UNIQUE(owner_hash, forecast_sha256, manager_state_sha256)
);
CREATE TABLE IF NOT EXISTS fpl_private_storage_probe (
 probe_id text PRIMARY KEY,
 digest text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
"""

def connect():
    if os.environ.get('GITHUB_ACTIONS') == 'true' or os.environ.get('CI') in ('true','1'):
        raise RuntimeError('Private database forbidden in CI')
    import psycopg
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise RuntimeError('Private storage unconfigured')
    return psycopg.connect(url, connect_timeout=10, sslmode='require', options='-c statement_timeout=10000')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def owner_digest(capability):
    require(isinstance(capability,str) and len(capability)>=43,'Owner capability required')
    return digest(capability.encode())

def initialize():
    with connect() as db:
        with db.cursor() as cur:
            cur.execute(SCHEMA)

def prepare(forecast,state,result,now):
    require(not state.get('validation_only') and not result.get('validation_only'),'Synthetic validation is not a real observation')
    record=validate(forecast,state,result,None,now)
    research=result.get('research_ts',{})
    require(research.get('schema')=='ts-v4.1-pr66-v1' and research.get('status')=='complete','Research plan missing')
    require(research.get('rho')==.9 and research.get('shortlist_rho')==.6 and research.get('chips_enabled') is False,'Research config mismatch')
    require(research.get('forecast_sha256')==record['forecast_sha256'] and research.get('manager_state_sha256')==record['manager_state_sha256'],'Research input mismatch')
    path=research['plan']['path']
    require([r['gw'] for r in path]==record['horizon_gws'],'Research horizon mismatch')
    weights=research['plan']['weights']
    require(len(weights)==len(path) and all(abs(w-.9**i)<1e-12 for i,w in enumerate(weights)),'Research weights mismatch')
    first=path[0]; control=result['plan']['path'][0]
    require(all(first[k]==control[k] for k in ('gw','bank_before','free_transfers_before')),'Starting state mismatch')
    record['research_recommendation']=research
    record['private_nonce']=secrets.token_hex(32)
    return record

def store(forecast,state,result,owner_capability,*,now=None):
    """Call only after explicit authenticated owner authorization and source gates."""
    owner=owner_digest(owner_capability)
    now=now or datetime.now(timezone.utc)
    record=prepare(forecast,state,result,now)
    raw=canonical(record); checksum=digest(raw); capture_id=secrets.token_hex(32)
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("""INSERT INTO fpl_private_ts_capture
              (capture_id,owner_hash,forecast_sha256,manager_state_sha256,gw,deadline,payload,payload_sha256)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
              ON CONFLICT (owner_hash,forecast_sha256,manager_state_sha256) DO NOTHING
              RETURNING capture_id""",(capture_id,owner,record['forecast_sha256'],record['manager_state_sha256'],record['gw'],clock(record['deadline']),raw,checksum))
            row=cur.fetchone()
            if row:
                return {'capture_id':row[0],'status':'recorded_private'}
            cur.execute("""SELECT capture_id FROM fpl_private_ts_capture
              WHERE owner_hash=%s AND forecast_sha256=%s AND manager_state_sha256=%s""",
              (owner,record['forecast_sha256'],record['manager_state_sha256']))
            return {'capture_id':cur.fetchone()[0],'status':'already_recorded_private'}

def recover(capture_id,owner_capability):
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("SELECT payload,payload_sha256 FROM fpl_private_ts_capture WHERE capture_id=%s AND owner_hash=%s",(capture_id,owner_digest(owner_capability)))
            row=cur.fetchone()
    if row is None:
        return None
    raw=bytes(row[0])
    require(digest(raw)==row[1],'Private checksum mismatch')
    return json.loads(raw)

def probe_write(probe_id):
    """Synthetic marker only; no private squad, capability or credential."""
    require(isinstance(probe_id,str) and len(probe_id)==64 and all(c in '0123456789abcdef' for c in probe_id),'Invalid probe')
    initialize()
    checksum=digest(('fpl-neon-storage-v1:'+probe_id).encode())
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("INSERT INTO fpl_private_storage_probe(probe_id,digest) VALUES (%s,%s) ON CONFLICT DO NOTHING",(probe_id,checksum))
    return checksum

def probe_read(probe_id):
    with connect() as db:
        with db.cursor() as cur:
            cur.execute("SELECT digest FROM fpl_private_storage_probe WHERE probe_id=%s",(probe_id,))
            row=cur.fetchone()
    return bool(row and row[0]==digest(('fpl-neon-storage-v1:'+probe_id).encode()))
