"""Overlay the Model Lab on the verified, currently served Pages artifact."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from time import sleep, time_ns
from urllib.request import Request, urlopen

REPO = 'pdamkier-del/fpl-analytics-app'
PAGES = 'https://pdamkier-del.github.io/fpl-analytics-app/'
BRANCH = 'free-github-static-20261010'
MODEL_PATH = 'model-lab'
PREVIEW_PATH = 'model-lab-preview'
PRODUCTION = (
    'index.html', 'vfinal-diagnostic.json', 'mm-preview/chain-publication-sources.json',
    'mm-preview/current/forecast.json', 'mm-preview/gk/forecast.json', 'mm-preview/app/transfers-classic.html',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def get(path):
    request = Request(PAGES+path+'?lab-validation='+str(time_ns()),headers={'Cache-Control':'no-cache'})
    with urlopen(request,timeout=40) as response:
        return response.read()


def hash_bytes(payload):
    return sha256(payload).hexdigest()


def hash_file(path):
    with path.open('rb') as source:
        return file_digest(source,'sha256').hexdigest()


def live_production():
    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(zip(PRODUCTION,pool.map(get,PRODUCTION),strict=True))


def inventory(folder, exclude=None):
    result = {}
    for path in folder.rglob('*'):
        relative = path.relative_to(folder)
        if relative.parts[0] == exclude:
            continue
        require(not path.is_symlink(),'Unexpected symlink in Pages directory')
        if path.is_file():
            result[relative.as_posix()] = hash_file(path)
    return result


def check_lab(path, revision):
    require(re.fullmatch('[a-f0-9]{40}',revision) is not None, 'Expected an exact Model Lab source revision')
    raw = (path/'publication.json').read_bytes()
    document = json.loads(raw)
    require(document['schema']=='fpl.model-lab.site/1.0' and document['source']==revision,'Model Lab source identity differs')
    actual = inventory(path)
    expected = {name:value['sha256'] for name,value in document['assets'].items()}
    expected['publication.json'] = hash_bytes(raw)
    require(expected==actual,'Model Lab assets differ from their build manifest')
    return expected


def artifact_name(run):
    require(re.fullmatch('[0-9]+',run) is not None,'Production run must be numeric')
    endpoint = 'repos/'+REPO+'/actions/runs/'+run
    receipt = json.loads(subprocess.check_output(['gh','api',endpoint]))
    require(receipt['name']=='Refresh isolated current B preview' and receipt['conclusion']=='success',
            'Served production manifest has no successful validated Pages run')
    return 'mm-current-preview-pages-'+run


def publication_artifact(run, work):
    name = artifact_name(run)
    subprocess.run(['gh','run','download',run,'--repo',REPO,'--name',name,'--dir',str(work)],check=True)
    tar = work/'artifact.tar'
    require(tar.is_file(),'Validated production Pages tar is missing')
    return tar


def prepare(out, asset_root, revision, receipt_path, existing_tar=None, *, preview=False):
    wanted = check_lab(asset_root,revision)
    served = live_production()
    run = str(json.loads(served[PRODUCTION[2]])['publication_run'])
    target = PREVIEW_PATH if preview else MODEL_PATH
    active_manifest = f'{MODEL_PATH}/publication.json'
    if preview:
        require(existing_tar is not None, 'Preview needs the current verified Pages artifact')
        served[active_manifest] = get(active_manifest)
    tar_path = existing_tar or publication_artifact(run,out.parent/'production-artifact')
    out.mkdir(parents=True,exist_ok=False)
    with tarfile.open(tar_path) as package:
        package.extractall(out,filter='data')
    original = inventory(out,exclude=target)
    require(all(original.get(name)==hash_bytes(value) for name,value in served.items()),
            'Currently served production differs from the base Pages artifact')
    if preview:
        check_lab(out/MODEL_PATH,json.loads(served[active_manifest])['source'])
    old = out/target
    if old.exists():
        shutil.rmtree(old)
    shutil.copytree(asset_root,old)
    require(check_lab(old,revision)==wanted,'Overlay altered Model Lab assets')
    require(inventory(out,exclude=target)==original,'Overlay affected a production file')
    current=live_production()
    if preview:
        current[active_manifest]=get(active_manifest)
    require(all(hash_bytes(value)==original[name] for name,value in current.items()),
            'Production advanced while preparing the overlay')
    result = {'source':revision,'site_manifest_sha256':wanted['publication.json'],'lab_files':len(wanted),
              'b_publication_run':run,'retained_files':len(original),
              'production':{name:original[name] for name in PRODUCTION}}
    if preview:
        result.update(path=target,active_lab_manifest_sha256=original[active_manifest])
    receipt_path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


def verify_live(asset_root, receipt_path, attempts=132):
    expected = json.loads(receipt_path.read_text())
    assets = check_lab(asset_root,expected['source'])
    target = expected.get('path',MODEL_PATH)
    require(target in {MODEL_PATH,PREVIEW_PATH}, 'Unrecognized Pages target')
    require(assets['publication.json']==expected['site_manifest_sha256'],'Wrong publication receipt')
    # Pages can retain the previous manifest for its advertised 600-second
    # cache lifetime after returning a successful deployment status.
    for _ in range(attempts):
        try:
            if hash_bytes(get(target+'/publication.json')) == expected['site_manifest_sha256']:
                break
        except OSError:
            pass
        sleep(5)
    else:
        raise ValueError('Pages has not served the tested Model Lab manifest')
    wanted = [name for name in assets if name.startswith(('archive/workspace/','archive/builder/','archive/experiments/','data-lab/')) or name.endswith((
        'index.html','lab.js','lab.css','plots.js','workspace.js','builder_math.js','builder.js',
        'experiment_contracts.js','experiments.js','library.json','archive/index.json',
        'formula.css','formula-analysis.js','formula-workspace.js','minimal-mm.js','data-lab.js','data-lab-worker.js','mm-generator.js'))]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for name,value in zip(wanted,pool.map(lambda name:get(target+'/'+name),wanted),strict=True):
            require(hash_bytes(value)==assets[name],'Served Model Lab asset differs: '+name)
    actual = {name:hash_bytes(value) for name,value in live_production().items()}
    require(actual==expected['production'],'Served production checksums differ from the pre-release baseline')
    if target==PREVIEW_PATH:
        require(hash_bytes(get(MODEL_PATH+'/publication.json'))==expected['active_lab_manifest_sha256'],
                'Preview altered the active Model Lab manifest')
    print(json.dumps({'served_lab_assets':len(wanted),'production_identical':len(actual),'revision':expected['source']}),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='operation',required=True)
    make = subs.add_parser('prepare')
    make.add_argument('--out',required=True,type=Path)
    make.add_argument('--revision',required=True)
    make.add_argument('--existing-tar',type=Path)
    make.add_argument('--preview',action='store_true')
    verify = subs.add_parser('verify')
    locate = subs.add_parser('locate')
    locate.add_argument('--github-env',required=True,type=Path)
    for sub in (make,verify):
        sub.add_argument('--assets',required=True,type=Path)
        sub.add_argument('--receipt',required=True,type=Path)
    args = parser.parse_args()
    if args.operation=='locate':
        run = str(json.loads(get(PRODUCTION[2]))['publication_run'])
        name = artifact_name(run)
        with args.github_env.open('a') as output:
            output.write(f'MODEL_LAB_PRODUCTION_RUN={run}\nMODEL_LAB_PRODUCTION_ARTIFACT={name}\n')
    elif args.operation=='prepare':
        prepare(args.out,args.assets,args.revision,args.receipt,args.existing_tar,preview=args.preview)
    else:
        verify_live(args.assets,args.receipt)


if __name__=='__main__':
    main()
