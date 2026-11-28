"""Private opt-in at the existing plan boundary and a safe startup receipt."""
import hmac
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

from flask import jsonify, request

from service import neon_private_archive as archive
from service.archive_forecast_reference import RELEASE_TAG, verify_reference
from service.private_ts_validation import clock, require, validate_intention

STATUS = {'status': 'unconfigured'}
PROBE_OWNER = archive.digest(b'fpl-neon-phase1-probe-owner')
PROBE_ID = archive.digest(b'fpl-neon-phase1-persistence-probe')


class ProbeRollback(Exception):
    pass


def run_probe(connection=archive.connect):
    version = archive.initialize(connection)
    payload = {'schema': 'fpl-archive-storage-probe/v1', 'synthetic': True}
    with archive.transaction(PROBE_OWNER, connection) as cur:
        cur.execute('SELECT NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls FROM pg_roles WHERE rolname=current_user')
        require(cur.fetchone() == (True,), 'Archive role can bypass isolation')
        receipt = archive.put(cur, PROBE_OWNER, 'observation', 'storage_probe', payload, record_id=PROBE_ID)
    with archive.transaction(PROBE_OWNER, connection) as cur:
        dupe = archive.put(cur, PROBE_OWNER, 'observation', 'storage_probe', payload, record_id=PROBE_ID)
        require(not dupe['inserted'], 'Probe duplicate')
        require(archive.get(cur, PROBE_OWNER, 'observation', 'storage_probe', PROBE_ID) == payload, 'Probe not recovered')
    with archive.transaction(archive.digest(b'fpl-neon-phase1-other-owner'), connection) as cur:
        # Intentionally bypass the Python owner filter to exercise the SQL policy.
        cur.execute('SELECT 1 FROM fpl_archive.records WHERE record_id=%s', (PROBE_ID,))
        require(cur.fetchone() is None, 'Probe visible to another owner')
    rollback_id = archive.digest(b'fpl-neon-phase1-rollback')
    try:
        with archive.transaction(PROBE_OWNER, connection) as cur:
            archive.put(cur, PROBE_OWNER, 'observation', 'storage_probe', payload, record_id=rollback_id)
            raise ProbeRollback
    except ProbeRollback:
        pass
    with archive.transaction(PROBE_OWNER, connection) as cur:
        require(archive.get(cur, PROBE_OWNER, 'observation', 'storage_probe', rollback_id) is None, 'Rollback did not clear probe')
    return {'status': 'ready', 'migration_version': version,
            'persisted_probe': 'written' if receipt['inserted'] else 'recovered',
            'owner_isolation': True, 'duplicate_protected': True, 'rollback_verified': True}


def initialize_background():
    global STATUS
    if not os.environ.get('DATABASE_URL'):
        return
    boot_id = secrets.token_hex(12)
    STATUS = {'status': 'connecting', 'boot_id': boot_id}

    def work():
        global STATUS
        try:
            STATUS = {**run_probe(), 'boot_id': boot_id}
        except Exception as error:
            state = getattr(error, 'sqlstate', None)
            STATUS = {'status': 'unavailable', 'boot_id': boot_id,
                      'database_code': state if isinstance(state, str) and re.fullmatch(r'[A-Z0-9]{5}', state) else None}
    threading.Thread(target=work, name='neon-archive-readiness', daemon=True).start()


def authorize(capability):
    owner = archive.owner_digest(capability)
    require(any(hmac.compare_digest(owner, key) for key in grants()), 'Archive owner not authorized')
    return owner


def grants():
    return [key for value in os.environ.get('FPL_ARCHIVE_OWNER_SHA256', '').split(',')
            if archive.RECORD_ID.fullmatch(key := value.strip())]


def public_status():
    return {**STATUS, 'owner_grant_configured': bool(grants())}


def save_plan(tag, forecast, state, result, owner):
    try:
        commit = os.environ.get('RENDER_GIT_COMMIT', '')
        require(re.fullmatch('[a-f0-9]{40}', commit), 'Missing runtime commit')
        ref, _ = verify_reference(tag, forecast)
        require(clock(ref['publication_at']) <= clock(result['computed_at']), 'Original receipt postdates computation')
        folder = Path(__file__).resolve().parent
        workers = {name: archive.digest((folder / name).read_bytes())
                   for name in ('manager_job.py', 'preview_manager_job.py')}
        return archive.store(forecast, state, result, owner, ref, {'code_commit': commit, 'workers': workers})
    except Exception:
        return {'status': 'not_captured', 'reason_code': 'private_archive_rejected'}


def register(app, origin):
    @app.route('/private-archive/<record_id>', methods=['GET', 'OPTIONS'])
    @app.route('/private-archive/<record_id>/events', methods=['POST', 'OPTIONS'])
    def private_archive(record_id):
        if request.method == 'OPTIONS':
            return '', 204
        try:
            require(request.headers.get('Origin') == origin, 'Invalid origin')
            owner = authorize(request.headers.get('X-Archive-Key'))
        except ValueError:
            return jsonify(error='Private archive access denied'), 403
        try:
            record = archive.recover(record_id, owner)
            if record is None:
                return jsonify(error='Private archive record unavailable'), 404
            if request.method == 'GET':
                return jsonify(record)
            body = request.get_json(silent=True)
            require(isinstance(body, dict), 'Missing private event')
            kind = body.get('kind')
            now = datetime.now(timezone.utc)
            if kind == 'user_intention':
                reference, forecast = verify_reference(record['forecast_reference']['tag'])
                require(reference == record['forecast_reference'], 'Archive reference changed')
                decision = validate_intention(forecast, record['manager_state'], record['recommendation'], body['decision'], now)
                decision['rows'] = [{key: row[key] for key in ('id', 'role')} for row in decision['rows']]
                decision['source'] = 'authorized_owner'
                event = {'capture_id': record_id, 'decision': decision, 'verified_official': False}
                deadline = clock(record['deadline'])
            else:
                require(kind == 'reported_execution' and now >= clock(record['deadline']), 'Invalid execution event')
                transfers = body.get('transfers')
                require(isinstance(transfers, list) and len(transfers) <= 30 and all(
                    isinstance(row, dict) and set(row) == {'element_in', 'element_out'} and
                    all(type(value) is int and 1 <= value <= 1000000 for value in row.values())
                    for row in transfers), 'Invalid execution transfers')
                event = {'capture_id': record_id, 'transfers': transfers, 'verified_official': False}
                deadline = None
            with archive.transaction(owner) as cur:
                receipt = archive.put(cur, owner, 'production', kind, event, deadline=deadline)
            return jsonify(status='recorded_private', **receipt), 201
        except Exception:
            return jsonify(error='Private archive operation rejected'), 422
