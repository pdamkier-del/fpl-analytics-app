"""Verify original public Releases before writing a private reference."""
import gzip
import io
import json
import re
from urllib.request import Request, urlopen

from service.neon_private_archive import digest
from service.private_ts_validation import canonical, clock, require

REPOSITORY = 'pdamkier-del/fpl-analytics-app'
RELEASE_TAG = re.compile(r'fpl-forecast-20\d\d-\d\d-gw(?:0[1-9]|[12]\d|3[0-8])-[0-9a-f]{64}')
ASSET_NAME = re.compile(r'[a-z-]+\.json(?:\.gz)?')


def fetch(url, limit):
    with urlopen(Request(url, headers={'User-Agent': 'FPLPrivateArchive/1'}), timeout=15) as response:
        raw = response.read(limit + 1)
    require(len(raw) <= limit, 'Archive asset too large')
    return raw


def verify_reference(tag, forecast=None, read=fetch):
    require(isinstance(tag, str) and RELEASE_TAG.fullmatch(tag), 'Invalid original release tag')
    release = json.loads(read(f'https://api.github.com/repos/{REPOSITORY}/releases/tags/{tag}', 524288))
    require(release.get('tag_name') == tag and release.get('draft') is False, 'Unexpected release')
    assets = {asset['name']: asset for asset in release['assets']}
    require(len(assets) == len(release['assets']), 'Duplicate release assets')

    def load(name, limit):
        require(ASSET_NAME.fullmatch(name), 'Invalid archive asset')
        require(assets[name]['state'] == 'uploaded', 'Archive asset incomplete')
        return read(f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}', limit)

    raw_manifest = load('manifest.json', 262144)
    manifest = json.loads(raw_manifest)
    proof_bytes = load('publication.json', 262144)
    proof = json.loads(proof_bytes)
    require(manifest['schema'] == 'fpl-permanent-public-forecast/v1' and
            proof['schema'] == 'fpl-publication-receipt/v1' and
            proof['eligibility'] == 'original_predeadline_publication' and proof['private_data'] is False,
            'Original archive contract mismatch')
    identities = {key: manifest[key] for key in ('season', 'origin_gw', 'gws', 'forecast_sha256', 'model_source', 'files')}
    revision = digest(canonical(identities))
    require(tag == f'fpl-forecast-{manifest["season"]}-gw{manifest["origin_gw"]:02}-{revision}' and
            revision == proof['revision_id'] == manifest['revision_id'] and
            manifest['forecast_sha256'] == proof['forecast_sha256'] and
            release['id'] == proof['release_id'] and tag == proof['tag'], 'Archive identity mismatch')
    cutoff, deadline = clock(manifest['data_cutoff']), clock(manifest['official_deadline'])
    publication = clock(proof['publication_at'])
    require(clock(proof['official_deadline']) == deadline and
            cutoff <= publication <= clock(assets['publication.json']['created_at']) < deadline,
            'Archive completed outside decision window')
    checksums = {**manifest['files'], 'manifest.json': digest(raw_manifest)}
    require(set(checksums) == set(proof['assets']), 'Archive receipt is incomplete')
    for name, sha in checksums.items():
        observed, attested = assets[name], proof['assets'][name]
        require(observed['state'] == 'uploaded' and observed['id'] == attested['id'] and
                attested['sha256'] == sha and clock(observed['created_at']) == clock(attested['created_at']) and
                cutoff <= clock(attested['created_at']) <= publication, 'Invalid original asset receipt')
    compressed = load('forecast.json.gz', 8388608)
    require(digest(compressed) == checksums['forecast.json.gz'], 'Forecast asset checksum mismatch')
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        original_bytes = stream.read(33554433)
    require(len(original_bytes) <= 33554432 and digest(original_bytes) == manifest['raw_sha256']['forecast.json'],
            'Original forecast bytes mismatch')
    original = json.loads(original_bytes)
    extracted = original.pop('forecast_sha256')
    require(digest(canonical(original)) == extracted == manifest['forecast_sha256'], 'Forecast content mismatch')
    original['forecast_sha256'] = extracted
    if forecast is not None:
        require(canonical(original) == canonical(forecast), 'Plan used a different forecast')
    reference = {key: proof[key] for key in ('tag', 'release_id', 'revision_id', 'forecast_sha256', 'official_deadline')}
    reference.update(publication_at=assets['publication.json']['created_at'], receipt_sha256=digest(proof_bytes),
                     cutoff=manifest['data_cutoff'], model_source=manifest['model_source'],
                     model_versions=manifest['model_versions'], config_sha256=checksums['ts-config.json'])
    return reference, original
