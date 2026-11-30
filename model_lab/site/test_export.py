"""Verify the generated Explorer against the original archive and overlay boundary."""
import gzip
from hashlib import sha256
import json
from math import fsum
import os
from pathlib import Path
import tarfile

import pytest

from model_lab.site import publish


def read(path):
    return json.loads(path.read_bytes())


def test_original_archive_exports_without_resampling():
    paths = os.environ.get('FPL_EXPLORER_RUNTIME')
    folder = os.environ.get('FPL_EXPLORER_DATA')
    if not paths or not folder:
        pytest.skip('Requires the verified original and the generated explorer data')
    base = Path(folder)
    exported = read(base/'index.json')
    release = Path(read(Path(paths))['release'])
    with gzip.open(release/'forecast.json.gz','rt') as stream:
        original = json.load(stream)
    assert len(exported['players']) == len(original['players']) == 674
    assert exported['origins'][0]['sha256'] == original['forecast_sha256']
    assert {p['id'] for p in exported['players']} == {p['id'] for p in original['players']}
    fixture_ids = {row['uuid']:row['id'] for row in exported['fixtures']}
    matches = {uuid:read(base/f'matches/{number}.json') for uuid,number in fixture_ids.items()}
    assert len(matches) == len(original['gk_team_fixtures'])//2 == 60
    check = {(uuid,row['id']):row for uuid,match in matches.items() for row in match['players']}
    counts = {(row['fixture_uuid'],row['team']):row['event_conservation'] for row in original['gk_team_fixtures']}
    for uuid,batch in matches.items():
        assert batch['origin'] == original['forecast_sha256'] and batch['draw_count'] == 400
        for club,side in batch['teams'].items():
            assert all(value == counts[uuid,club][name] for name,value in side['event_counts'].items())
    for player in original['players']:
        for week in player['weeks']:
            [fixture] = week['fixtures']
            row = check[fixture['fixture_uuid'],player['id']]
            assert row['minutes'] == week['scenarios']['minutes']
            assert row['points'] == week['scenarios']['points']
            assert row['weekly']['xpts'] == week['xpts'] == sum(row['points'])/400
            assert abs(fsum(i*p for i,p in enumerate(row['pmf']))-week['xmins']) < 1e-8
    assert len(check) == 4044
    assert exported['coverage']['observations'] == sum(len(read(base/f'players/{row["id"]}.json')['observations']) for row in exported['players'])
    assert all(sha256((base/path).read_bytes()).hexdigest()==row['sha256'] for path,row in exported['assets'].items())


def test_publication_changes_only_the_explorer(tmp_path, monkeypatch):
    base = tmp_path/'base'
    base.mkdir()
    produced = {name:(b'Published input' if 'chain-publication-sources' not in name else b'{"publication_run":"123456"}')
                for name in publish.PRODUCTION}
    for name,data in produced.items():
        target = base/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    (base/'preserved-extras.txt').write_text('Original extras')
    old = base/'model-lab'
    old.mkdir()
    (old/'index.html').write_text('Previous Model Lab')
    tar = tmp_path/'original.tar'
    with tarfile.open(tar,'w') as archive:
        archive.add(base,arcname='.')
    lab = tmp_path/'assets'
    lab.mkdir()
    data = b'New Model Lab'
    (lab/'index.html').write_bytes(data)
    revision = 'a'*40
    (lab/'publication.json').write_text(json.dumps({'schema':'fpl.model-lab.site/1.0','source':revision,
                                                    'assets':{'index.html':{'sha256':sha256(data).hexdigest()}}}))
    monkeypatch.setattr(publish,'live_production',lambda: produced)
    out = tmp_path/'pages'
    receipt = tmp_path/'audit.json'
    publish.prepare(out,lab,revision,receipt,existing_tar=tar)
    assert (out/'model-lab'/'index.html').read_bytes() == data
    assert (out/'preserved-extras.txt').read_bytes() == b'Original extras'
    assert read(receipt)['retained_files'] == len(produced)+1
    corrupted = dict(produced)
    corrupted[publish.PRODUCTION[1]] = b'Different production forecast'
    monkeypatch.setattr(publish,'live_production',lambda:corrupted)
    with pytest.raises(ValueError,match='differs from the base'):
        publish.prepare(tmp_path/'stale',lab,revision,receipt,existing_tar=tar)
