"""Prepare the public Workspace reference and browser assets in an empty directory."""

import argparse
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

from model_lab.engine.archive import Original, RuntimePaths, read
from model_lab.engine.contracts import require
from model_lab.experiments.log import put
from model_lab.pm.archive_input import verify as verify_capsule
from model_lab.site.evaluation import EVALUATOR, ISSUED_REVIEW, export, weekly_report
from model_lab.site.export_data import save
from model_lab.site.historical_scores import issued_coverage
from model_lab.site.publish import check_lab

ROOT = Path(__file__).resolve().parents[2]
REPO = 'pdamkier-del/fpl-analytics-app'
COMPANION = '8c61c34f6df75f5382dc9b8294b47cb7c5fae76c'
BROWSER = '68326f3c9555405490699797e187478d3ea5afaa'


def git(repository,*args):
    return subprocess.check_output(['git','-C',str(repository),*args])


def ensure_commit(repository, revision):
    call = ['git','-C',str(repository),'cat-file','-e',revision+'^{commit}']
    if subprocess.run(call,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        # The numerical revisions and browser data are public immutable commits.
        git(repository,'fetch','--no-tags','https://github.com/'+REPO+'.git',revision)


def release(tag, folder):
    folder.mkdir(exist_ok=True)
    call = ['gh','release','download',tag,'--repo',REPO,'--dir',str(folder)]
    if subprocess.run(call,capture_output=True).returncode:
        raise RuntimeError(f'Could not download the verified public Release {tag}')


def prepare_archive(repo, source, target):
    for revision in (EVALUATOR,ISSUED_REVIEW):
        ensure_commit(repo,revision)
    shutil.copytree(source,target)
    index = read(target/'index.json')
    history = index['workspace']['history']
    coverage = index['workspace']['coverage']
    document = read(source/history)
    index['assets'][history] = export(repo,target/history)['file']
    updated = read(target/history)
    require(document['row_fields']==updated['row_fields'],'Original evaluation row schema changed')
    old_weeks = {entry['gw'] for entry in document['sources']}
    require([entry for entry in updated['sources'] if entry['gw'] in old_weeks]==document['sources'],
            'The already published origin receipts differ')
    gw = document['row_fields'].index('gw')
    basis = document['row_fields'].index('label_basis')
    prior = [row for row in updated['rows'] if row[gw] in old_weeks]
    for old,new in zip(document['rows'],prior,strict=True):
        # A later final label capture can replace an all-zero team absence with
        # the official fixture-history row, with the same observations and scores.
        require(old[:basis]==new[:basis] and old[basis+1:]==new[basis+1:] and (old[basis]==new[basis] or
                (old[basis],new[basis])==('official_final_GW_all_zero','official_fixture_history')),
                'The already published rows or their reporting basis differ')

    matrix = read(source/coverage)
    original = issued_coverage(repo,weekly_report(repo,ISSUED_REVIEW))
    matrix['review'] = ISSUED_REVIEW
    matrix['origins'] = original+[row for row in matrix['origins'] if row['class']=='retrospective_replay']
    save(target,coverage,matrix,index['assets'])
    save(target,'index.json',index,{})


def prepare(destination):
    composition = read(ROOT/'model_lab/ts/composition-gw13.json')
    anchor = read(ROOT/'model_lab/pm/input-archive.json')
    destination.mkdir(parents=True,exist_ok=False)
    frozen,manager = destination/'frozen',destination/'manager'
    release_dir,origin,companion = (destination/name for name in ('release','origin','companion'))
    for checkout,commit in ((frozen,composition['model_source']),(manager,composition['manager_source'])):
        ensure_commit(ROOT,commit)
        git(ROOT,'worktree','add','--detach',str(checkout),commit)
    release(anchor['original_tag'],release_dir)
    release(anchor['release_tag'],destination)
    require(verify_capsule(destination/anchor['asset'],read(release_dir/'manifest.json'),extract=origin)==
            read(destination/'input-manifest.json'),'The public input receipt differs')
    ensure_commit(ROOT,COMPANION)
    companion.mkdir()
    for name in ('forecast.json','gk-mm.json','index.json','evidence.json'):
        (companion/name).write_bytes(git(ROOT,'show',f'{COMPANION}:app/mm-preview/gk/{name}'))
    (companion/'publication.json').write_bytes((release_dir/'publication.json').read_bytes())
    subprocess.run([sys.executable,str(frozen/'scripts/restore_core_checkpoint.py'),
                    '--out',str(origin/'work/core.sqlite3')],check=True)
    paths = RuntimePaths(frozen,manager,release_dir,origin,companion)
    original = Original(paths)
    original.verify_prepared()
    put(destination/'paths.json',paths.document())

    ensure_commit(ROOT,BROWSER)
    public = destination/'public'
    public.mkdir()
    with tarfile.open(fileobj=io.BytesIO(git(ROOT,'archive',BROWSER,'app/model-lab'))) as archive:
        archive.extractall(public,filter='data')
    source = public/'app/model-lab'
    check_lab(source,read(source/'publication.json')['source'])
    prepared = destination/'archive'
    prepare_archive(ROOT,source/'archive',prepared)
    revision = git(ROOT,'rev-parse','HEAD').decode().strip()
    site = destination/'model-lab'
    subprocess.run(['node',str(ROOT/'model_lab/site/build.cjs'),str(source/'library.json'),str(site),
                    str(prepared)],env={**os.environ,'LAB_SOURCE_REVISION':revision},check=True)
    check_lab(site,revision)
    return site,destination/'paths.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path,help='A new private directory')
    args = parser.parse_args()
    os.umask(0o077)
    for result in prepare(args.destination.resolve()):
        print(result)


if __name__ == '__main__':
    main()
