from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from retain_model_lab_pages import retain


def fixture(tmp_path):
    repo = tmp_path/'repo'
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
    git('init','-q')
    git('config','user.name','Pages test')
    git('config','user.email','pages-test@example.invalid')
    lab = repo/'app/model-lab'
    lab.mkdir(parents=True)
    (lab/'index.html').write_bytes(b'validated lab')
    manifest = {'schema':'fpl.model-lab.site/1.0','source':'a'*40,
                'assets':{'index.html':{'sha256':sha256(b'validated lab').hexdigest()}}}
    served = json.dumps(manifest).encode()
    (lab/'publication.json').write_bytes(served)
    git('add','app')
    git('commit','-qm','Reviewed published assets')
    first = git('rev-parse','HEAD')
    (lab/'index.html').write_bytes(b'unpublished staging')
    manifest['source'] = 'b'*40
    manifest['assets']['index.html']['sha256'] = sha256(b'unpublished staging').hexdigest()
    (lab/'publication.json').write_bytes(json.dumps(manifest).encode())
    git('add','app')
    git('commit','-qm','Staged but not served')
    site = tmp_path/'site'
    (site/'model-lab').mkdir(parents=True)
    (site/'model-lab/index.html').write_bytes(b'older base artifact')
    (site/'mm-preview').mkdir()
    (site/'mm-preview/forecast.json').write_bytes(b'production')
    return repo, first, site, served


def test_retain_exact_served_revision(tmp_path):
    repo, first, site, served = fixture(tmp_path)
    receipt = retain(repo,site,'HEAD',served)
    # An unserved newer build must stay in staging.
    assert receipt['asset_commit'] == first
    assert (site/'model-lab/index.html').read_bytes() == b'validated lab'
    assert (site/'mm-preview/forecast.json').read_bytes() == b'production'


def test_reject_unknown_release_before_touching_site(tmp_path):
    repo, first, site, served = fixture(tmp_path)
    with pytest.raises(ValueError,match='no matching published asset'):
        retain(repo,site,'HEAD',served+b'\n')
    assert (site/'model-lab/index.html').read_bytes() == b'older base artifact'
