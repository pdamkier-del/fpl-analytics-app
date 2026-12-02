from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from threading import Thread
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from model_lab.engine.contracts import canonical
from model_lab.experiments.manifest import example, weight_arm
from model_lab.registry import hosted, store
from model_lab.site.hosted import API, make_server, mount, mount_from_environment
from model_lab.site.hosted_worker import run_one
from model_lab.site.local_client import RunnerClient


def test_optional_wsgi_mount_preserves_manager_traffic(monkeypatch):
    def manager(environ, start):
        start('202 Accepted', [('Content-Type', 'text/plain')])
        return [environ['PATH_INFO'].encode()]

    def request(app, path, *, origin=None, auth=None):
        receipt = []
        environ = {'PATH_INFO': path, 'REQUEST_METHOD': 'GET', 'wsgi.input': BytesIO()}
        if origin is not None:
            environ['HTTP_ORIGIN'] = origin
        if auth is not None:
            environ['HTTP_AUTHORIZATION'] = auth
        body = b''.join(app(environ, lambda status, headers: receipt.extend((status,dict(headers)))))
        return (*receipt, body)

    def never_connect():
        raise AssertionError('An unrelated or unauthorised request reached PostgreSQL')

    settings = {'connection': never_connect, 'owners': {}, 'worker_token': b'w'*43,
                'revision': '4'*40, 'public_key': '', 'wake_worker': never_connect,
                'origin': 'https://pdamkier-del.github.io'}
    mounted = mount(manager, settings)
    for path in ('/health', '/preview/plans', '/archive/health'):
        assert request(mounted, path) == request(manager, path)
    allowed = request(mounted, API+'info', origin=settings['origin'])
    assert allowed[0].startswith('401') and allowed[1]['Access-Control-Allow-Origin'] == settings['origin']
    assert 'Access-Control-Allow-Origin' not in request(mounted, API+'info', origin='https://invalid.example')[1]
    monkeypatch.delenv('DATABASE_URL', raising=False)
    unavailable = mount_from_environment(manager)
    assert request(unavailable, '/health') == request(manager, '/health')
    assert request(unavailable, API+'info')[0].startswith('503')


def test_hosted_worker_and_owner_restart(tmp_path):
    db_url = os.environ.get('FPL_TEST_POSTGRES_URL')
    runtime = os.environ.get('FPL_EXPLORER_RUNTIME')
    if not db_url or not runtime:
        pytest.skip('Requires local PostgreSQL, the private archive schema and the verified original runtime')
    import psycopg
    from psycopg.conninfo import conninfo_to_dict

    assert conninfo_to_dict(db_url)['host'] in {'127.0.0.1', 'localhost', '::1'}

    def connection():
        return psycopg.connect(db_url)

    store.initialize(connection)
    assert hosted.initialize(connection) == hosted.initialize(connection)
    owner_a, owner_b = 'a'*64, 'b'*64
    token_a, token_b, worker = 'a'*43, 'b'*43, 'w'*43
    owners = {sha256(token.encode()).hexdigest(): owner for token, owner in ((token_a, owner_a), (token_b, owner_b))}
    revision = '4'*40
    origin = 'https://pdamkier-del.github.io'
    key = tmp_path/'signing.pem'
    subprocess.run(['openssl', 'genpkey', '-algorithm', 'Ed25519', '-out', str(key)], check=True)
    public = b64encode(subprocess.check_output(['openssl', 'pkey', '-in', str(key), '-pubout', '-outform', 'DER'])).decode()
    calls = []

    @contextmanager
    def service():
        with make_server(('127.0.0.1', 0), connection=connection, owners=owners, worker_token=worker.encode(),
                         revision=revision, public_key=public, wake_worker=lambda: calls.append('dispatch')) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                yield f'http://127.0.0.1:{server.server_port}'
            finally:
                server.shutdown()
                thread.join()

    def call(base, route, body=None, token=token_a, remote_origin=origin):
        headers = {'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'}
        if remote_origin:
            headers['Origin'] = remote_origin
        data = canonical(body) if body is not None else None
        with urlopen(Request(base+API+route, data, headers), timeout=12) as response:
            assert response.headers.get('Cache-Control') == 'no-store'
            if remote_origin:
                assert response.headers.get('Access-Control-Allow-Origin') == remote_origin
            return json.load(response)

    proposal = example('ts')
    proposal['candidates'] = [weight_arm(.73)]
    proposal['budget_seconds'] = 120
    spec = {'method': 'experiment', 'request': proposal, 'retry': False}
    settings = {'schema': 'fpl.model-lab.saved-model/1.0', 'reference': 'demo', 'state': {'formula': '0.73^k'}}
    with service() as base:
        with pytest.raises(HTTPError, match='403'):
            call(base, 'info', remote_origin='https://invalid.example')
        with pytest.raises(HTTPError, match='401'):
            call(base, 'worker/claim', {}, remote_origin=None)
        model = call(base, 'records/model', settings)['id']
        assert call(base, 'records/model', settings)['id'] == model
        entry = call(base, 'jobs', spec)
        identity = entry['id']
        assert entry['status'] == 'queued'
        assert call(base, 'jobs', spec) == entry and calls == ['dispatch']
        with pytest.raises(HTTPError, match='404'):
            call(base, 'jobs/'+identity, token=token_b)
        assert run_one(lambda route, body: call(base, 'worker/'+route, body, worker, None),
                       Path(runtime), key, revision, tmp_path/'worker-state')
        record = call(base, 'jobs/'+identity)
        assert record['status'] == 'complete' and record['attempt'] == 1
        note = {'key': 'synthetic', 'decision': 'further', 'text': 'Synthetic regression conclusion'}
        assert call(base, 'jobs/'+identity+'/notes', note) == [{'job': identity, **note}]

    with service() as base:
        assert call(base, 'records/model/'+model) == settings
        assert call(base, 'records/model', token=token_b) == []
        assert call(base, 'jobs/'+identity+'/notes') == [{'job': identity, **note}]
        persisted = call(base, 'jobs/'+identity)
        assert persisted == record
        client = object.__new__(RunnerClient)
        client.request = lambda route: call(base, route)
        assert client.verify(persisted) == record['envelope']
        assert call(base, 'jobs', spec) == record and calls == ['dispatch']

        browser_site = os.environ.get('FPL_HOSTED_BROWSER_SITE')
        if browser_site:
            browser = subprocess.Popen(['node', str(Path(__file__).with_name('test_hosted_browser.cjs')),
                                        browser_site, base, token_a, token_b])
            try:
                while browser.poll() is None:
                    if not run_one(lambda route, body: call(base, 'worker/'+route, body, worker, None),
                                   Path(runtime), key, revision, tmp_path/'worker-state'):
                        sleep(.5)
                assert browser.returncode == 0
            finally:
                if browser.poll() is None:
                    browser.terminate()
                    browser.wait(timeout=10)
