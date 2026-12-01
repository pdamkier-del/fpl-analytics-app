"""Serve the checked Model Lab and bounded compute on this computer only."""

import argparse
import base64
from datetime import datetime, timezone
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import sha256
from hmac import compare_digest
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from mimetypes import guess_type
import os
import re
from pathlib import Path
from secrets import token_urlsafe
import signal
import subprocess
import sys
from threading import RLock, Thread
from time import perf_counter
from urllib.parse import urlsplit

from model_lab.engine.archive import read
from model_lab.engine.contracts import canonical, checksum, digest, keys, require
from model_lab.experiments import manifest
from model_lab.experiments.log import put, read_record
from model_lab.site.local_compute import JOB_SECONDS, METHODS
from model_lab.site.publish import check_lab

ROOT = Path(__file__).resolve().parents[2]
API = '/model-lab-runner/v1/'
MAX_REQUEST = 65_536


def now():
    return datetime.now(timezone.utc).isoformat()


class Jobs:
    """One numerical job per owner store. Each attempt is retained on disk."""

    def __init__(self, path, config, key, lease):
        self.path, self.config, self.key, self.lease = path, config, key, lease
        self.lock = RLock()
        self.process = None
        self.thread = None
        self.active = None
        self.cancelled = False
        for pending in path.glob('*/attempts/*/started.json'):
            if not (pending.parent/'finished.json').exists():
                put(pending.parent/'finished.json', {'status':'interrupted', 'at':now()})

    def _folder(self, identity):
        require(checksum(identity), 'Invalid job identity')
        folder = self.path/identity
        if not (folder/'job.json').is_file():
            raise FileNotFoundError(identity)
        read_record(folder/'job.json', identity)
        return folder

    def _latest(self, folder):
        attempts = (folder/'attempts').glob('*/started.json')
        return max((entry.parent for entry in attempts if entry.parent.name.isdecimal()),
                   key=lambda attempt: int(attempt.name), default=None)

    def start(self, spec, *, allow_history):
        keys(spec, ('method','request','retry'), 'browser request envelope')
        method, request, retry = spec['method'], spec['request'], spec['retry']
        require(method in METHODS and isinstance(request,dict) and type(retry) is bool,
                'Invalid browser request')
        if method == 'experiment':
            kind = manifest._validate(request)
            require(kind!='mm' or allow_history, 'Verified historical inputs must be configured')
        job = {'schema':'fpl.model-lab.browser-job/1.0','method':method,'request':request,
               'runner':self.config.parent.name}
        identity = digest(job)
        with self.lock:
            folder = self.path/identity
            if (folder/'job.json').exists():
                self._folder(identity)
                response = self.get(identity)
                if response['status'] in ('running','complete') or not retry:
                    return response
            if self.active is not None:
                raise BlockingIOError('One calculation is already running')
            put(folder/'job.json',job)
            previous = self._latest(folder) if (folder/'attempts').is_dir() else None
            attempt = folder/'attempts'/f'{1 if previous is None else int(previous.name)+1:06d}'
            put(attempt/'started.json',{'at':now()})
            command = [sys.executable,'-m','model_lab.site.local_compute','--config',str(self.config),
                       '--job',str(folder/'job.json'),'--out',str(folder),'--key',str(self.key),
                       '--receipt',str(attempt/'result.json')]
            if retry:
                command.append('--retry')
            with (attempt/'worker.log').open('wb') as output:
                try:
                    self.process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                        stdout=output, stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(self.lease,))
                except OSError:
                    put(attempt/'finished.json', {'status':'failed','at':now()})
                    raise
            self.active, self.cancelled = identity, False
            self.thread = Thread(target=self._complete, args=(attempt,), daemon=True)
            self.thread.start()
            return self.get(identity)

    def _complete(self, attempt):
        started = perf_counter()
        status = 'failed'
        try:
            code = self.process.wait(timeout=JOB_SECONDS)
            if code==0 and (attempt/'result.json').is_file():
                status = 'complete'
        except subprocess.TimeoutExpired:
            self._stop()
            status = 'timeout'
        finally:
            with self.lock:
                try:
                    final = 'cancelled' if self.cancelled else status
                    result = None
                    if final=='complete':
                        result = sha256((attempt/'result.json').read_bytes()).hexdigest()
                    put(attempt/'finished.json', {'status':final,'at':now(),'result':result,
                                                 'elapsed_seconds':round(perf_counter()-started,3)})
                finally:
                    self.active, self.process = None, None

    def _stop(self):
        process = self.process
        if process is None or process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()

    def cancel(self, identity):
        with self.lock:
            self._folder(identity)
            if identity==self.active and self.process.poll() is None:
                self.cancelled = True
                self._stop()
            return self.get(identity)

    def get(self, identity):
        folder = self._folder(identity)
        attempt = self._latest(folder)
        if attempt is None:
            return dict(id=identity, attempt=0, started_at=None, status='interrupted')
        final = attempt/'finished.json'
        response = dict(id=identity, attempt=int(attempt.name), started_at=read_record(attempt/'started.json')['at'])
        if not final.exists():
            return {**response,'status':'running'}
        response.update(read_record(final))
        if response['status']=='complete':
            response.update(read_record(attempt/'result.json',response['result']))
        return response

    def experiments(self):
        rows = []
        for about in self.path.glob('*/job.json'):
            identity = about.parent.name
            job = read_record(about,identity)
            if job['method']!='experiment':
                continue
            attempt = self._latest(about.parent)
            if attempt is None:
                continue
            final = attempt/'finished.json'
            if final.is_file() and read_record(final)['status']=='complete':
                rows.append({'id':identity,'hypothesis':job['request']['hypothesis'],
                             'at':read_record(final)['at']})
        return sorted(rows,key=lambda row:row['at'],reverse=True)

    def notes(self, identity, note=None):
        folder = self._folder(identity)
        job = read_record(folder/'job.json',identity)
        attempt = self._latest(folder)
        require(job['method']=='experiment' and attempt is not None,
                'Notes require a completed experiment')
        finish = attempt/'finished.json'
        require(finish.is_file() and
                read_record(finish)['status']=='complete','Notes require a completed experiment')
        target = folder/'notes'
        if note is not None:
            keys(note, ('key','decision','text'), 'research conclusion')
            require(isinstance(note['key'],str) and re.fullmatch(r'[0-9a-f-]{36}',note['key']) and
                    note['decision'] in ('further','continue','stop') and
                    isinstance(note['text'],str) and 1<=len(note['text'].strip())<=512,
                    'Invalid research conclusion')
            entry = {'job':identity,**note}
            file = target/(note['key']+'-'+digest(entry)+'.json')
            with self.lock:
                require(all(old==file for old in target.glob(note['key']+'-*.json')),
                        'A saved conclusion cannot be replaced')
                put(file,entry)
        result = [read_record(file,file.stem.rsplit('-',1)[-1]) for file in sorted(target.glob('*.json'))]
        require(all(item['job']==identity for item in result),'Conclusion belongs to another job')
        return result

    def close(self):
        with self.lock:
            if self.active is not None:
                self.cancelled = True
                self._stop()
            thread = self.thread
        if thread:
            thread.join()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def log_message(self, fmt, *args):
        pass

    def send(self, code, payload, mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(payload)

    def error(self, code, message):
        self.send(code,canonical({'error':message}))

    def local(self):
        return (self.headers.get('Host')==self.server.host and
                self.headers.get('Origin') in (None,self.server.origin) and
                self.headers.get('Sec-Fetch-Site') in (None,'none','same-origin'))

    def read_json(self):
        size = int(self.headers.get('Content-Length','0'))
        require(self.headers.get_content_type()=='application/json' and 1<=size<=MAX_REQUEST,
                'Expected a bounded JSON request')
        return json.loads(self.rfile.read(size))

    def handle_api(self, path):
        if not compare_digest(self.headers.get('Authorization','').encode(),self.server.authorization):
            return self.error(HTTPStatus.UNAUTHORIZED,'Open Lab with the link printed by your runner.')
        jobs = self.server.jobs
        try:
            if path=='info' and self.command=='GET':
                doc = {'publicKey':self.server.public_key,'historical':self.server.historical}
            elif path=='jobs' and self.command=='GET':
                doc = jobs.experiments()
            elif path=='jobs' and self.command=='POST':
                doc = jobs.start(self.read_json(),allow_history=self.server.historical)
            elif path.startswith('jobs/') and path.endswith('/notes') and self.command in ('GET','POST'):
                identity = path.removeprefix('jobs/').removesuffix('/notes')
                doc = jobs.notes(identity,self.read_json() if self.command=='POST' else None)
            elif path.startswith('jobs/') and self.command in ('GET','DELETE'):
                identity = path.removeprefix('jobs/')
                doc = jobs.get(identity) if self.command=='GET' else jobs.cancel(identity)
            else:
                return self.error(HTTPStatus.NOT_FOUND,'Unknown runner route.')
        except FileNotFoundError:
            return self.error(HTTPStatus.NOT_FOUND,'Job not found.')
        except BlockingIOError:
            return self.error(HTTPStatus.CONFLICT,'Another job is running in this workspace.')
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
            return self.error(HTTPStatus.BAD_REQUEST,'The request or receipt failed validation.')
        self.send(HTTPStatus.OK,canonical(doc))

    def dispatch(self):
        if not self.local():
            return self.error(HTTPStatus.FORBIDDEN,'This runner requires its loopback origin.')
        path = urlsplit(self.path).path
        if path.startswith(API):
            return self.handle_api(path.removeprefix(API))
        if self.command=='GET' and path.startswith('/model-lab/'):
            name = path.removeprefix('/model-lab/')
            if path.endswith('/'):
                name += 'index.html'
            if name in self.server.assets:
                content = (self.server.site/name).read_bytes()
                if sha256(content).hexdigest()!=self.server.assets[name]:
                    return self.error(HTTPStatus.CONFLICT,'An approved site asset changed.')
                return self.send(HTTPStatus.OK,content,guess_type(name)[0] or 'application/octet-stream')
        self.error(HTTPStatus.NOT_FOUND,'Use /model-lab/ on this runner.')

    do_GET = dispatch
    do_POST = dispatch
    do_DELETE = dispatch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site',required=True,type=Path,help='Built model-lab directory')
    parser.add_argument('--state',required=True,type=Path,help='Separate private workspace folder')
    parser.add_argument('--paths',required=True,type=Path,help='Verified Workspace runtime paths.json')
    parser.add_argument('--history-config',type=Path,help='Optional verified October paths')
    parser.add_argument('--port',type=int,default=18113)
    args = parser.parse_args()
    os.umask(0o077)
    site, state = args.site.resolve(), args.state.resolve()
    require(not state.is_relative_to(site) and not site.is_relative_to(state),'Keep state out of the site tree')
    revision = read(site/'publication.json')['source']
    assets = check_lab(site,revision)
    state.mkdir(parents=True,exist_ok=True)
    require(state.stat().st_uid==os.getuid() and not state.stat().st_mode&0o077,'Workspace must be private to this owner')
    with (state/'.runner.lock').open('a') as lock:
        flock(lock, LOCK_EX|LOCK_NB)
        key = state/'signing.pem'
        if not key.exists():
            temp = state/'signing.pending'
            subprocess.run(['openssl','genpkey','-algorithm','Ed25519','-out',str(temp)],check=True)
            temp.replace(key)
        require(not key.is_symlink() and not key.stat().st_mode&0o077,'Signing key must be private')
        public = subprocess.check_output(['openssl','pkey','-in',str(key),'-pubout','-outform','DER'])
        historical = read(args.history_config) if args.history_config else None
        if historical is not None:
            keys(historical,('runtime','capsules','references','history','repo'),'historical paths')
            historical = {name:str(Path(value).resolve()) for name,value in historical.items()}
        config = {'paths':str(args.paths.resolve()),'historical':historical,'site_revision':revision,
                  'paths_sha256':sha256(args.paths.read_bytes()).hexdigest(),
                  'history_receipt_sha256':sha256(Path(historical['history']).read_bytes()).hexdigest() if historical else None,
                  'server_code':sha256(Path(__file__).read_bytes()).hexdigest(),
                  'worker_code':sha256((Path(__file__).parent/'local_compute.py').read_bytes()).hexdigest()}
        folder = state/'runtimes'/digest(config)
        put(folder/'config.json',config)
        jobs = Jobs(state/'jobs',folder/'config.json',key,lock.fileno())
        with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
            token = token_urlsafe(32)
            server.host = f'127.0.0.1:{server.server_port}'
            server.origin = f'http://{server.host}'
            server.authorization = ('Bearer '+token).encode()
            server.jobs, server.assets, server.site = jobs, assets, site
            server.public_key = base64.b64encode(public).decode()
            server.historical = historical is not None
            print(f'{server.origin}/model-lab/#runner={token}',flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                jobs.close()


if __name__ == '__main__':
    main()
