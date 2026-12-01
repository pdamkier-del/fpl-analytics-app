"""Submit or inspect a typed Lab job on the same local runner as the browser."""

import argparse
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import subprocess

from model_lab.engine.contracts import canonical, checksum, require
from model_lab.experiments.log import put
from model_lab.site.local import API
from model_lab.site.local_compute import JOB_SECONDS, METHODS


class RunnerClient:
    def __init__(self, path, hosted_origin=None):
        url = urlsplit(path.read_text().splitlines()[0])
        token = url.fragment.removeprefix('runner=')
        root = f'{url.scheme}://{url.netloc}'
        local = url.scheme=='http' and url.hostname=='127.0.0.1' and url.port is not None
        hosted = bool(hosted_origin and root==hosted_origin and url.scheme=='https' and url.hostname
                      and url.hostname.endswith('.onrender.com') and url.port is None)
        require((local or hosted) and not (url.username or url.password or url.query)
                and url.fragment.startswith('runner=') and len(token)==43 and token.isascii(),
                'Expected the private address of the selected runner')
        self.url = root+API
        self.auth = 'Bearer '+token
        self.hosted = hosted

    def request(self, route, *, method='GET', value=None):
        headers = {'Authorization':self.auth,'Content-Type':'application/json'}
        request = Request(self.url+route, headers=headers, method=method,
                          data=canonical(value) if value is not None else None)
        try:
            with urlopen(request,timeout=12) as result:
                return json.load(result)
        except HTTPError as error:
            raise ValueError(json.load(error)['error']) from None

    def wait(self, job):
        cutoff = monotonic()+(2400 if self.hosted else JOB_SECONDS+15)
        while job['status'] in {'running','queued'} and monotonic()<cutoff:
            sleep(4 if self.hosted else .75)
            job = self.request('jobs/'+job['id'])
        return job

    def verify(self, job):
        key = b64decode(self.request('info')['publicKey'],validate=True)
        record = job['envelope']
        require(record['schema']=='fpl.model-lab.workspace-signed/1.0' and
                record['key_sha256']==sha256(key).hexdigest(),'Result has another signing key')
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder/'public.der').write_bytes(key)
            (folder/'payload').write_bytes(b64decode(record['payload'],validate=True))
            (folder/'signature').write_bytes(b64decode(record['signature'],validate=True))
            verify = subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-keyform','DER',
                '-inkey',str(folder/'public.der'),'-sigfile',str(folder/'signature'),
                '-in',str(folder/'payload')],capture_output=True)
            require(verify.returncode==0,'Result signature verification failed')
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url-file',type=Path,required=True)
    parser.add_argument('--hosted-origin',help='Approved HTTPS origin for a hosted private address')
    commands = parser.add_subparsers(dest='operation',required=True)
    run = commands.add_parser('run')
    run.add_argument('--method',choices=sorted(METHODS),required=True)
    run.add_argument('--request',type=Path,required=True)
    run.add_argument('--retry',action='store_true')
    for operation in ('status','cancel'):
        commands.add_parser(operation).add_argument('id')
    run.add_argument('--out',type=Path,help='Save the signed envelope')
    args = parser.parse_args()
    client = RunnerClient(args.url_file,args.hosted_origin)
    if args.operation=='run':
        spec = json.loads(args.request.read_bytes())
        initial = client.request('jobs',method='POST',value={'method':args.method,'request':spec,'retry':args.retry})
        job = client.wait(initial)
        if job['status']=='complete':
            record = client.verify(job)
            if args.out:
                put(args.out,record)
    else:
        require(checksum(args.id),'Invalid job identity')
        job = client.request('jobs/'+args.id,method='DELETE' if args.operation=='cancel' else 'GET')
    print(json.dumps({key:job[key] for key in ('id','status','attempt','elapsed_seconds','result','reuse','peak_worker_rss_kib')
                      if key in job},sort_keys=True),flush=True)
    return int(args.operation=='run' and job['status']!='complete')


if __name__ == '__main__':
    raise SystemExit(main())
