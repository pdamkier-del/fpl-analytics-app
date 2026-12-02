"""Verify and recover the exact public GW13 replay input artifact."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

ARTIFACT = 15282746401
SOURCE_RUN = 46191586235
ORIGINAL = 'b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164'
ZIP_SHA = '1c723a02214baf67df818d3e4514bc99b7b95bc6b0e3a54ddbcaa22236709375'
FORECAST_TAG = 'fpl-forecast-2026-27-gw13-' + ORIGINAL
INPUT_TAG = 'fpl-replay-input-2026-27-gw13-' + ORIGINAL
ZIP_NAME = 'gw13-original-public-b-inputs.zip'
FILES = {
    'data_v1_1/derived/live_locked_inputs/2026-27-v1/': '''
        player_fixture_observations.csv.gz verified_penalty_attempts.csv.gz
        verified_penalty_team_sides.csv.gz reconstructed_training_features.csv.gz classified_starters.csv.gz''',
    'work/current-B-inputs/': '''
        bootstrap.json bps-audit.json fixtures.json historical-physical-ledger.csv.gz history.csv.gz
        medical-return-training.csv.gz physical-ledger.csv.gz pm.csv.gz provenance.json report.json
        role-ledger.csv.gz roles.csv.gz target.csv.gz''',
    'work/current-B-role-training/': 'manifest.json feature-parity.json',
    'work/live-final-model/': 'source_manifest.json canonical_raw_rebuild.json',
    'work/joint-gk-current/': 'nonpenalty-goal-head.csv.gz role-squad-evidence.csv.gz',
    'work/gk-official-evidence/': '''
        chelsea_coach_update.html chelsea_everton_lineup.html chelsea_everton_report.html chelsea_injury.html
        chelsea_penders_profile.html chelsea_sharman_lowe_profile.html chelsea_slonina_profile.html
        chelsea_squad.html evidence.json fpl_bootstrap.json''',
}
PRIVATE_FIELD = re.compile(r'^(?:password|.*_password|access_token|auth_token|refresh_token|api[_-]?key|'
                           r'client_secret|database_url|credential[s]?|cookie[s]?|authorization|'
                           r'entry_id|manager_id|manager_state|bank_tenths|free_transfers|email)$', re.I)
PRIVATE_TEXT = re.compile(
    rb'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
    rb'(?:postgres(?:ql)?|redis|mongodb(?:\+srv)?):\/\/[^/\s:@]+:[^/\s@]+@|'
    rb'eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{8,}|(?i:my-team/\d|api/entry/\d+/|'
    rb'private-archive/|DATABASE_URL|FPL_ARCHIVE_OWNER_SHA256|X-Archive-Key|'
    rb'(?:X-Amz-Signature|[?&]sig)=[0-9a-z%+/]{20,}|'
    rb'(?:"|&quot;)(?:access_token|client_secret|refresh_token|api[_-]?key|password|authorization)(?:"|&quot;)\s*:\s*'
    rb'(?:"|&quot;)[^"\s]{12,})')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def check_json(value):
    if isinstance(value, dict):
        require(not any(PRIVATE_FIELD.fullmatch(str(key)) for key in value), 'Private JSON field in archive')
        for child in value.values():
            check_json(child)
    elif isinstance(value, list):
        for child in value:
            check_json(child)


def verify(path, forecast_manifest, extract=None):
    raw = path.read_bytes()
    require(digest(raw) == ZIP_SHA, 'Artifact byte checksum differs')
    require(forecast_manifest['revision_id'] == ORIGINAL, 'Wrong forecast manifest')
    expected = {prefix + name for prefix, names in FILES.items() for name in names.split()}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        require(len(items) == len(expected) and {i.filename for i in items} == expected, 'Artifact membership differs')
        members = {}
        for item in items:
            name = item.filename
            posix = PurePosixPath(name)
            require(not posix.is_absolute() and '..' not in posix.parts and not item.is_dir()
                    and not stat.S_ISLNK(item.external_attr >> 16), 'Unsafe artifact path')
            payload = archive.read(name)
            members[name] = {'sha256': digest(payload), 'bytes': len(payload)}
            text = gzip.decompress(payload) if name.endswith('.csv.gz') else payload
            require(not PRIVATE_TEXT.search(text), 'Credential or private route pattern in ' + name)
            if name.endswith('.csv.gz'):
                columns = next(csv.reader(io.StringIO(text.decode('utf-8'))))
                require(not any(PRIVATE_FIELD.fullmatch(col) for col in columns), 'Private CSV field in ' + name)
            elif name.endswith('.json'):
                check_json(json.loads(payload))
        for name, expected_hash in forecast_manifest['input_sha256'].items():
            require(members['work/current-B-inputs/' + name]['sha256'] == expected_hash, 'Forecast-linked input differs')
        if extract is not None:
            for item in items:
                out = extract / item.filename
                require(not out.exists(), 'Refusing to replace a local file')
            archive.extractall(extract)
    return dict(schema='fpl.public-replay-input/v1', original_tag=FORECAST_TAG, release_tag=INPUT_TAG,
                original_workflow_run=SOURCE_RUN, original_actions_artifact=ARTIFACT, asset=ZIP_NAME,
                sha256=ZIP_SHA, size_bytes=len(raw), forecast_inputs=forecast_manifest['input_sha256'],
                files=members, audit='confirmed producer allowlist, member types and structured fields, checked known credential and private route patterns')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--forecast-manifest', type=Path, required=True)
    parser.add_argument('--extract', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    receipt = verify(args.zip, json.loads(args.forecast_manifest.read_bytes()), args.extract)
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
