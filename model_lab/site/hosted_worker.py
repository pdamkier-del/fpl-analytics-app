"""Take one leased hosted job and run the same isolated worker as the local Lab."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from model_lab.engine.archive import read
from model_lab.engine.contracts import canonical, checksum, require
from model_lab.experiments.log import put
from model_lab.site.hosted import API
from model_lab.site.local_compute import JOB_SECONDS


def run_one(call, paths, key, revision, state):
    job = call('claim', {})['job']
    if job is None:
        return False
    claim = {name: job[name] for name in ('owner', 'id', 'lease')}
    result = None
    try:
        request = job['request']
        require(request['runtime'] == revision and checksum(job['owner']), 'Worker runtime differs from queued request')
        owner_state = state/job['owner']
        owner_state.mkdir(parents=True, exist_ok=True, mode=0o700)
        with TemporaryDirectory(dir=owner_state) as scratch:
            folder = Path(scratch)
            config, spec, receipt = (folder/name for name in ('config.json', 'request.json', 'receipt.json'))
            put(config, {'paths': str(paths.resolve()), 'historical': None})
            put(spec, request)
            command = [sys.executable, '-m', 'model_lab.site.local_compute', '--config', str(config), '--job', str(spec),
                       '--out', str(folder/'run'), '--key', str(key.resolve()), '--receipt', str(receipt)]
            deadline = monotonic()+JOB_SECONDS
            worker_env = {name: value for name, value in os.environ.items() if not name.startswith('MODEL_LAB_')}
            child = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=worker_env)
            try:
                while True:
                    try:
                        if child.wait(timeout=4) == 0:
                            result = read(receipt)
                        break
                    except subprocess.TimeoutExpired:
                        if monotonic() >= deadline or not call('lease', claim)['running']:
                            break
            finally:
                if child.poll() is None:
                    child.send_signal(signal.SIGINT)
                    try:
                        child.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
    finally:
        if call('lease', claim)['running']:
            call('finish', {**claim, 'result': result})
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths', required=True, type=Path)
    parser.add_argument('--key', required=True, type=Path)
    parser.add_argument('--state', required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    base = os.environ['MODEL_LAB_HOSTED_API'].rstrip('/')
    parts = urlsplit(base)
    require(parts.scheme=='https' and parts.netloc and not any((parts.path,parts.username,parts.query,parts.fragment)),
            'Worker requires a configured HTTPS origin')
    headers = {'Authorization': 'Bearer '+os.environ['MODEL_LAB_WORKER_TOKEN'], 'Content-Type': 'application/json'}

    def call(route, value):
        with urlopen(Request(base+API+'worker/'+route, canonical(value), headers), timeout=12) as response:
            return json.load(response)

    for _ in range(2):
        if not run_one(call, args.paths, args.key, os.environ['GITHUB_SHA'], args.state):
            break


if __name__ == '__main__':
    main()
