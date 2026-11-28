import os
import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest

from service import neon_archive_hooks as hooks
from service import neon_private_archive as archive


def test_owner_grant_and_archive_routes_fail_closed(monkeypatch):
    from service.app import ORIGIN, app

    key, other = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    monkeypatch.setenv('FPL_ARCHIVE_OWNER_SHA256', archive.owner_digest(key))
    monkeypatch.setattr(hooks, 'STATUS', {'status': 'ready'})
    owner = archive.owner_digest(key)
    monkeypatch.setattr(archive, 'recover', lambda capture, caller: {'fixture': True} if caller == owner else None)
    path = '/private-archive/' + 'a' * 64
    client = app.test_client()
    headers = {'Origin': ORIGIN, 'X-Archive-Key': key}
    assert client.get(path, headers=headers).json == {'fixture': True}
    assert client.get(path, headers={'Origin': ORIGIN, 'X-Archive-Key': other}).status_code == 403
    assert client.get(path, headers={'X-Archive-Key': key}).status_code == 403
    assert 'X-Archive-Key' in client.options(path, headers={'Origin': ORIGIN}).headers['Access-Control-Allow-Headers']


def test_capability_cannot_be_taken_from_plan_key(monkeypatch):
    from service.app import ORIGIN, app

    key = secrets.token_urlsafe(32)
    monkeypatch.setenv('FPL_ARCHIVE_OWNER_SHA256', archive.owner_digest(key))
    response = app.test_client().post('/preview/plans', headers={'Origin': ORIGIN, 'X-Plan-Key': key}, json={
        'state': {}, 'forecast_cutoff': '2026-11-27T10:00:00Z', 'forecast_sha256': '1' * 64,
        'forecast_policy': 'latest_verified_snapshot_v1',
        'archive_tag': 'fpl-forecast-2026-27-gw13-' + '0' * 64,
    })
    assert response.status_code == 403


def test_ci_cannot_connect_to_private_database(monkeypatch):
    monkeypatch.setenv('GITHUB_ACTIONS', 'true')
    with pytest.raises(RuntimeError, match='forbidden in CI'):
        archive.connect()


def test_postgres_transaction_isolation_and_recovery():
    url = os.environ.get('FPL_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('requires a disposable local PostgreSQL instance')
    import psycopg

    def connection():
        return psycopg.connect(url)

    assert hooks.run_probe(connection)['rollback_verified']
    assert hooks.run_probe(connection)['persisted_probe'] == 'recovered'
    owner = archive.digest(secrets.token_bytes(32))
    other = archive.digest(secrets.token_bytes(32))
    payload = {'schema': 'operator/v1', 'name': 'synthetic-test', 'version': '1'}

    def insert():
        with archive.transaction(owner, connection) as cur:
            return archive.put(cur, owner, 'model_lab', 'operator_version', payload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(lambda _: insert(), range(2))
    assert a['record_id'] == b['record_id']
    assert sorted([a['inserted'], b['inserted']]) == [False, True]
    with archive.transaction(other, connection) as cur:
        assert archive.get(cur, owner, 'model_lab', 'operator_version', a['record_id']) is None
        cur.execute('SELECT owner_hash FROM fpl_archive.records')
        assert cur.fetchall() == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with archive.transaction(other, connection) as cur:
            archive.put(cur, owner, 'observation', 'manager_state', {'synthetic': True})
    with archive.transaction(owner, connection) as cur:
        assert archive.get(cur, owner, 'model_lab', 'operator_version', a['record_id']) == payload
        assert archive.get(cur, owner, 'production', 'operator_version', a['record_id']) is None
    with pytest.raises(ValueError, match='Conflicting'):
        with archive.transaction(owner, connection) as cur:
            archive.put(cur, owner, 'model_lab', 'operator_version', {'synthetic': True}, record_id=a['record_id'])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with archive.transaction(owner, connection) as cur:
            cur.execute('DELETE FROM fpl_archive.records WHERE record_id=%s', (a['record_id'],))


def test_authorized_capture_links_original_without_copying_forecast():
    from datetime import datetime, timedelta, timezone

    url = os.environ.get('FPL_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('requires a disposable local PostgreSQL instance')
    import psycopg

    def connection():
        return psycopg.connect(url)

    archive.initialize(connection)
    origin = datetime.now(timezone.utc)
    cutoff = (origin - timedelta(minutes=3)).isoformat()
    deadline = (origin + timedelta(hours=3)).isoformat()
    gws = list(range(13, 19))
    positions = [1, 1] + [2] * 5 + [3] * 5 + [4] * 3
    forecast = {'season': '2026-27', 'gws': gws, 'data_asof': cutoff, 'origin_deadline': deadline,
                'players': [{'id': i, 'position': position, 'team_id': i//3, 'price_tenths': 50,
                             'weeks': [{'gw': gw, 'xpts': 2.0} for gw in gws]}
                            for i, position in enumerate(positions, 1)]}
    forecast['forecast_sha256'] = archive.digest(archive.canonical(forecast))
    state = {'season': forecast['season'], 'gw': 13, 'source': 'synthetic_fixture', 'observed_at': cutoff,
             'bank_tenths': 250, 'free_transfers': 2,
             'squad': [{'id': p['id'], 'purchase_price_tenths': 50} for p in forecast['players']],
             'chips_used': {name: [] for name in ('wildcard', 'free_hit', 'bench_boost', 'triple_captain')}}
    state_sha = archive.digest(archive.canonical(state))
    roles = ['XI', 'BGK', 'C', 'XI', 'XI', 'XI', 'B1', 'VC', 'XI', 'XI', 'XI', 'B2', 'XI', 'XI', 'B3']
    lineup = [{'id': i, 'role': role} for i, role in enumerate(roles, 1)]
    path = [{'gw': gw, 'bank_before': 250, 'free_transfers_before': 2} for gw in gws]
    baseline = {'forecast_sha256': forecast['forecast_sha256'], 'manager_state_sha256': state_sha, 'ts_ran': True,
                'gw': 13, 'computed_at': origin.isoformat(), 'lineup': lineup,
                'plan': {'weights': [1., .6, .36, .216, .1296, .07776], 'path': path},
                'comparison': {'hold_squad_without_transfers': [{'gw': gw, 'expected_score': 30.} for gw in gws]}}
    baseline['research_ts'] = {'schema': 'ts-v4.1-pr66-v1', 'status': 'complete', 'rho': .9,
                               'shortlist_rho': .6, 'chips_enabled': False, 'forecast_sha256': forecast['forecast_sha256'],
                               'manager_state_sha256': state_sha, 'plan': {'weights': [.9**i for i in range(6)], 'path': path}}
    reference = {'forecast_sha256': forecast['forecast_sha256'], 'publication_at': cutoff, 'revision_id': 'a' * 64}
    runtime = {'code_commit': 'a' * 40}
    owner = archive.digest(secrets.token_bytes(32))
    assert archive.store(forecast, state, baseline, owner, reference, runtime, connection=connection)['status'] == 'recorded_private'
    duplicate = archive.store(forecast, state, baseline, owner, reference, runtime, connection=connection)
    assert duplicate['status'] == 'already_recorded_private'
    record = archive.recover(duplicate['capture_id'], owner, connection)
    assert record['original_manager_input'] == state
    assert record['original_model_output'] == baseline
    assert record['forecast_reference'] == reference and 'forecast' not in record
    assert archive.recover(duplicate['capture_id'], archive.digest(secrets.token_bytes(32)), connection) is None
