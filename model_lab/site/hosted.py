"""Hosted frontend for the existing Model Lab compute worker and Neon archive."""

import argparse
from email.message import Message
from http import HTTPStatus
from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from types import SimpleNamespace

from model_lab.engine.contracts import canonical, checksum, keys, require
from model_lab.engine.builder import REQUEST as BUILDER_REQUEST
from model_lab.engine.weight_expression import compile_weights
from model_lab.engine.workspace import REQUEST as WORKSPACE_REQUEST
from model_lab.experiments import manifest
from model_lab.registry import hosted
from model_lab.registry.store import transaction


API = '/model-lab-runner/v1/'
ORIGIN = 'https://pdamkier-del.github.io'
BINDINGS = {'workspace': ('schema', 'reference', 'origin', 'fixture_uuid', 'intervention'),
            'ts-function': ('schema', 'reference', 'origin', 'fixture_uuid', 'function')}
PUBLIC_KINDS = frozenset({'model', 'function', 'experiment'})


def checked_request(payload, revision):
    keys(payload, ('method', 'request', 'retry'), 'hosted job envelope')
    method, spec, retry = payload['method'], payload['request'], payload['retry']
    require(isinstance(spec, dict) and type(retry) is bool, 'Invalid request')
    if method == 'experiment':
        require(manifest._validate(spec) == 'ts', 'Hosted batches require the verified public TS reference')
        require(len(spec['candidates']) <= 5 and spec['budget_seconds'] <= 120, 'Hosted batch exceeds budget')
    else:
        require(method in BINDINGS, 'Unknown hosted operator')
        keys(spec, BINDINGS[method], 'hosted intervention')
        require(checksum(spec['reference']) and checksum(spec['origin']) and
                isinstance(spec['fixture_uuid'], str) and len(spec['fixture_uuid']) <= 80, 'Invalid frozen input identity')
        if method == 'ts-function':
            require(spec['schema'] == BUILDER_REQUEST, 'Invalid Builder request schema')
            compile_weights(spec['function'])
        else:
            require(spec['schema'] == WORKSPACE_REQUEST and isinstance(spec['intervention'], dict) and
                    spec['intervention'].get('kind') in {'reference', 'mm', 'pm', 'mm-pm', 'ts'},
                    'Unsupported Workspace intervention')
    return {'method': method, 'request': spec, 'runtime': revision}, retry


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def log_message(self, fmt, *args):
        pass

    def response(self, document):
        raw = canonical(document)
        headers = [('Content-Type', 'application/json'), ('Cache-Control', 'no-store'),
                   ('X-Content-Type-Options', 'nosniff'), ('Content-Length', str(len(raw))), ('Vary', 'Origin')]
        if self.headers.get('Origin') == self.server.origin:
            headers += [('Access-Control-Allow-Origin', self.server.origin),
                        ('Access-Control-Allow-Headers', 'Authorization, Content-Type'),
                        ('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')]
        return raw, headers

    def send(self, code, document):
        raw, headers = self.response(document)
        self.send_response(code)
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(raw)

    def body(self, maximum=65_536):
        size = int(self.headers.get('Content-Length', '0'))
        require(0 < size <= maximum and self.headers.get_content_type() == 'application/json', 'Invalid body')
        return json.loads(self.rfile.read(size))

    def worker(self, route):
        token = self.headers.get('Authorization', '').removeprefix('Bearer ')
        if self.command != 'POST' or self.headers.get('Origin') or not compare_digest(token.encode(), self.server.worker_token):
            return self.send(401, {'error': 'Worker credentials required'})
        if route == 'worker/claim':
            return self.send(200, {'job': hosted.claim(self.server.connection)})
        if route == 'worker/lease':
            body = self.body()
            keys(body, ('owner', 'id', 'lease'), 'worker lease')
            require(checksum(body['id']) and isinstance(body['lease'], str), 'Invalid job lease')
            with transaction(self.server.connection, body['owner'], 'model_lab') as cur:
                cur.execute("""SELECT 1 FROM fpl_archive.lab_jobs WHERE owner_hash=%s AND job_id=%s
                    AND status='running' AND lease_hash=%s""", (body['owner'], body['id'],
                    sha256(body['lease'].encode()).hexdigest()))
                return self.send(200, {'running': cur.fetchone() is not None})
        if route == 'worker/finish':
            body = self.body(maximum=8_388_608)
            keys(body, ('owner', 'id', 'lease', 'result'), 'worker receipt')
            require(checksum(body['id']) and isinstance(body['lease'], str), 'Invalid job lease')
            return self.send(200, hosted.finish(self.server.connection, **{
                'owner': body['owner'], 'identity': body['id'], 'lease': body['lease'], 'result': body['result']}))
        return self.send(404, {'error': 'Unknown worker route'})

    def owner_route(self, owner, route):
        connection = self.server.connection
        if route == 'info' and self.command == 'GET':
            with transaction(connection, owner, 'model_lab') as cur:
                cur.execute('SELECT 1 FROM fpl_archive.lab_objects LIMIT 1')
            return {'publicKey': self.server.public_key, 'historical': False}
        if route == 'jobs' and self.command == 'POST':
            spec, retry = checked_request(self.body(), self.server.revision)
            record, submitted = hosted.submit(connection, owner, spec, retry=retry)
            if submitted:
                try:
                    self.server.wake_worker()
                except URLError:
                    with transaction(connection, owner, 'model_lab') as cur:
                        cur.execute("""UPDATE fpl_archive.lab_jobs SET status='failed',finished_at=clock_timestamp(),
                            attempt=attempt+1 WHERE owner_hash=%s AND job_id=%s AND status='queued'""",
                                    (owner, record['id']))
                        return hosted.status(cur, owner, record['id'])
            return record
        with transaction(connection, owner, 'model_lab') as cur:
            if route == 'jobs' and self.command == 'GET':
                cur.execute('''SELECT job_id,request,finished_at FROM fpl_archive.lab_jobs
                    WHERE owner_hash=%s AND status='complete' ORDER BY finished_at DESC LIMIT 100''', (owner,))
                rows = [(job, hosted.decode(job, raw), at) for job, raw, at in cur.fetchall()]
                return [{'id': job, 'hypothesis': spec['request']['hypothesis'], 'at': at.isoformat()}
                        for job, spec, at in rows if spec['method'] == 'experiment']
            group, _, tail = route.partition('/')
            if group == 'jobs':
                identity, _, action = tail.partition('/')
                if action == 'notes':
                    job = hosted.status(cur, owner, identity, envelope=False)
                    require(job['status'] == 'complete', 'Notes require a completed job')
                    if self.command == 'POST':
                        note = self.body()
                        keys(note, ('key', 'decision', 'text'), 'research conclusion')
                        require(note['decision'] in ('further', 'continue', 'stop') and
                                isinstance(note['text'], str) and 1 <= len(note['text'].strip()) <= 512, 'Invalid conclusion')
                        hosted.write(cur, owner, 'conclusion', {'job': identity, **note})
                    cur.execute('''SELECT object_id,payload FROM fpl_archive.lab_objects WHERE owner_hash=%s
                        AND kind='conclusion' AND convert_from(payload,'UTF8')::jsonb->>'job'=%s
                        ORDER BY created_at LIMIT 100''', (owner, identity))
                    return [hosted.decode(key, raw) for key, raw in cur.fetchall()]
                if not action and self.command in ('GET', 'DELETE'):
                    if self.command == 'DELETE':
                        cur.execute("""UPDATE fpl_archive.lab_jobs SET status='cancelled',lease_hash=NULL,finished_at=clock_timestamp()
                            WHERE owner_hash=%s AND job_id=%s AND status IN ('queued','running')""", (owner, identity))
                    return hosted.status(cur, owner, identity)
            if group == 'records':
                kind, _, identity = tail.partition('/')
                require(kind in PUBLIC_KINDS, 'Unsupported research object')
                if identity and self.command == 'GET':
                    return hosted.read(cur, owner, kind, identity)
                if not identity and self.command == 'POST':
                    data = self.body()
                    return {'id': hosted.write(cur, owner, kind, data)}
                if not identity and self.command == 'GET':
                    cur.execute('''SELECT object_id,payload FROM fpl_archive.lab_objects WHERE owner_hash=%s
                        AND kind=%s ORDER BY created_at DESC LIMIT 100''', (owner, kind))
                    return [{'id': key, 'value': hosted.decode(key, raw)} for key, raw in cur.fetchall()]
        raise FileNotFoundError(route)

    def route(self):
        origin = self.headers.get('Origin')
        if origin not in (None, self.server.origin):
            return self.send(403, {'error': 'Origin is outside Model Lab'})
        path = urlsplit(self.path).path
        if path == '/health' and self.command == 'GET':
            return self.send(200, {'service': 'model-lab-hosted/v1'})
        if not path.startswith(API):
            return self.send(404, {'error': 'Unknown route'})
        if self.command == 'OPTIONS':
            return self.send(200, {})
        route = path.removeprefix(API)
        try:
            if route.startswith('worker/'):
                return self.worker(route)
            token = self.headers.get('Authorization', '').removeprefix('Bearer ')
            owner = self.server.owners.get(sha256(token.encode()).hexdigest())
            if owner is None:
                return self.send(401, {'error': 'Researcher credentials required'})
            self.send(200, self.owner_route(owner, route))
        except FileNotFoundError:
            self.send(404, {'error': 'Record not found'})
        except BlockingIOError:
            self.send(409, {'error': 'Hosted queue limit reached'})
        except (ValueError, KeyError, TypeError, RecursionError):
            self.send(400, {'error': 'Invalid research request'})
        except URLError:
            self.send(503, {'error': 'Job retained. Worker dispatch temporarily unavailable.'})
        except Exception:
            self.send(503, {'error': 'Research archive temporarily unavailable.'})

    do_GET = route
    do_POST = route
    do_DELETE = route
    do_OPTIONS = route


def make_server(address, *, connection, owners, worker_token, revision, public_key, wake_worker, origin=ORIGIN):
    server = ThreadingHTTPServer(address, Handler)
    server.connection, server.owners, server.public_key = connection, owners, public_key
    server.worker_token, server.revision, server.origin = worker_token, revision, origin
    server.wake_worker = wake_worker
    return server


def wake():
    headers = {'Authorization': 'Bearer '+os.environ['MODEL_LAB_ACTIONS_TOKEN'], 'Accept': 'application/vnd.github+json',
               'Content-Type': 'application/json', 'X-GitHub-Api-Version': '2022-11-28'}
    dispatch = 'https://api.github.com/repos/pdamkier-del/fpl-analytics-app/actions/workflows/model-lab-release-validation.yml/dispatches'
    ref = os.environ.get('MODEL_LAB_WORKER_REF', 'model-lab/release-readiness')
    with urlopen(Request(dispatch, canonical({'ref': ref, 'inputs': {'mode': 'hosted'}}), headers), timeout=8):
        pass


def configured_connection():
    import psycopg

    url = os.environ['DATABASE_URL']
    return lambda: psycopg.connect(url, connect_timeout=5)


def configuration(connection):
    owners = json.loads(os.environ['MODEL_LAB_OWNERS'])
    token = os.environ['MODEL_LAB_WORKER_TOKEN'].encode()
    revision = os.environ['MODEL_LAB_RUNTIME_REVISION']
    key = os.environ['MODEL_LAB_PUBLIC_KEY']
    require(owners and all(checksum(token) and checksum(owner) for token, owner in owners.items()), 'Invalid researcher registry')
    require(len(token) >= 43 and re.fullmatch(r'[0-9a-f]{40}', revision) and key and
            os.environ.get('MODEL_LAB_ACTIONS_TOKEN'), 'Incomplete hosted runtime configuration')
    return dict(connection=connection, owners=owners, worker_token=token, revision=revision,
                public_key=key, wake_worker=wake, origin=ORIGIN)


def mount(app, settings):
    """Keep the manager WSGI app on the same instance and route only the Lab prefix."""
    server = SimpleNamespace(**settings)

    def mounted(environ, start_response):
        path = environ.get('PATH_INFO', '')
        if not path.startswith(API):
            return app(environ, start_response)
        handler = object.__new__(Handler)
        handler.path, handler.command = path, environ['REQUEST_METHOD']
        handler.server, handler.rfile = server, environ['wsgi.input']
        handler.headers = Message()
        for name, value in (('Origin', environ.get('HTTP_ORIGIN')),
                            ('Authorization', environ.get('HTTP_AUTHORIZATION')),
                            ('Content-Type', environ.get('CONTENT_TYPE')),
                            ('Content-Length', environ.get('CONTENT_LENGTH'))):
            if value is not None:
                handler.headers[name] = value
        response = []

        def send(code, document):
            raw, headers = handler.response(document)
            start_response(f'{code} {HTTPStatus(code).phrase}', headers)
            response.append(raw)

        handler.send = send
        handler.route()
        return response

    return mounted


def mount_from_environment(app, *, connection=None):
    try:
        if connection is None:
            connection = configured_connection()
        settings = configuration(connection)
        if os.environ.get('MODEL_LAB_MIGRATE') == '1':
            from model_lab.registry.store import initialize

            initialize(connection)
            hosted.initialize(connection)
        return mount(app, settings)
    except Exception:
        # A failed optional configuration or migration must leave FPL serving.
        def unavailable(environ, start_response):
            if not environ.get('PATH_INFO', '').startswith(API):
                return app(environ, start_response)
            start_response('503 Service Unavailable', [('Content-Type', 'application/json'), ('Cache-Control', 'no-store')])
            return [b'{"error":"Hosted research archive is unavailable"}']
        return unavailable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--migrate', action='store_true')
    args = parser.parse_args()
    connection = configured_connection()
    if args.migrate:
        print(hosted.initialize(connection))
        return
    with make_server(('0.0.0.0', int(os.environ.get('PORT','10000'))), **configuration(connection)) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
