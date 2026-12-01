"""Preserve the exact served Model Lab when publishing other Pages paths."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from time import sleep, time_ns
from urllib.request import Request, urlopen

PUBLIC = 'https://pdamkier-del.github.io/fpl-analytics-app/model-lab/publication.json'
ASSETS = 'app/model-lab'
LIVE_BRANCH = 'free-github-static-20261010'
MARKER = 'publication.json'
HEX = re.compile(r'[a-f0-9]{64}')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def fingerprint(path):
    with path.open('rb') as file:
        return file_digest(file,'sha256').hexdigest()


def inventory(root, *, skip_lab=False):
    found = {}
    for path in root.rglob('*'):
        label = path.relative_to(root)
        if skip_lab and label.parts[0]=='model-lab':
            continue
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink in Pages package: {label}')
        if path.is_file():
            found[label.as_posix()] = fingerprint(path)
    return found


def anchored_commit(repo, revision, served):
    commits = git(repo, 'log', '--diff-filter=AM', '-n', '30', '--format=%H', revision, '--', f'{ASSETS}/{MARKER}')
    for commit in commits.decode().splitlines():
        content = git(repo, 'show', f'{commit}:{ASSETS}/{MARKER}')
        if content == served:
            return commit
    raise ValueError('The served Model Lab manifest has no matching published asset revision')


def retain(repo, site, revision, served):
    record = json.loads(served)
    source = record.get('source') or ''
    assets = record.get('assets')
    valid_assets = isinstance(assets,dict) and bool(assets) and all(
        isinstance(value,dict) and isinstance(value.get('sha256'),str) and HEX.fullmatch(value['sha256'])
        for value in assets.values())
    if record.get('schema')!='fpl.model-lab.site/1.0' or not re.fullmatch(r'[a-f0-9]{40}',source) or not valid_assets:
        raise ValueError('Invalid served Model Lab manifest')
    if not site.is_dir():
        raise ValueError('Expected the prepared Pages package')
    expected = {name:value['sha256'] for name,value in assets.items()}
    expected[MARKER] = sha256(served).hexdigest()
    commit = anchored_commit(repo, revision, served)
    original = inventory(site, skip_lab=True)
    with TemporaryDirectory(prefix='model-lab-pages-', dir=site.parent) as work:
        staging = Path(work)
        bundle = staging/'assets.tar'
        with bundle.open('wb') as file:
            subprocess.run(['git', '-C', str(repo), 'archive', commit, ASSETS], stdout=file, check=True)
        with tarfile.open(bundle) as archive:
            archive.extractall(staging,filter='data')
        lab = staging/ASSETS
        if inventory(lab)!=expected:
            raise ValueError('Published Model Lab asset bytes differ from the served manifest')
        target = site/'model-lab'
        if target.is_symlink():
            raise ValueError('Unexpected Model Lab path')
        if target.exists():
            shutil.rmtree(target)
        lab.rename(target)
    if inventory(target)!=expected or inventory(site,skip_lab=True)!=original:
        raise ValueError('Retaining Model Lab changed unrelated Pages content')
    return {'source':source,'asset_commit':commit,'manifest_sha256':expected[MARKER],
            'lab_files':len(expected),'other_files_unchanged':len(original)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--readback', action='store_true')
    args = parser.parse_args()
    if args.readback:
        expected = inventory(args.site/'model-lab')
        if not expected:
            raise ValueError('Missing Lab package for readback')
        paths = ('publication.json', 'index.html', 'archive/workspace/historical.json',
                 'archive/experiments/index.json', 'local_runner.js')
        for attempt in range(24):
            try:
                for path in paths:
                    if path not in expected and path != 'publication.json':
                        continue
                    request = Request(f'{PUBLIC.removesuffix(MARKER)}{path}?retain={time_ns()}',
                                      headers={'Cache-Control': 'no-cache'})
                    with urlopen(request, timeout=12) as response:
                        if sha256(response.read()).hexdigest() != expected[path]:
                            raise ValueError(f'Pages asset differs: {path}')
                print(json.dumps({'readback': 'match', 'manifest_sha256': expected[MARKER]}), flush=True)
                return
            except (OSError, ValueError):
                if attempt == 23:
                    raise
                sleep(4)
    # Called inside the same Pages concurrency group as the Model Lab deploy.
    request = Request(f'{PUBLIC}?retain={time_ns()}',headers={'Cache-Control':'no-cache'})
    with urlopen(request,timeout=40) as response:
        served = response.read(2_000_000)
    git(args.repo,'fetch','--no-tags','origin',LIVE_BRANCH)
    revision = git(args.repo,'rev-parse','FETCH_HEAD').decode().strip()
    print(json.dumps(retain(args.repo,args.site.resolve(),revision,served),sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
