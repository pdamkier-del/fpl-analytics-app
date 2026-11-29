"""Compare the published MM B fields and document the boundary of the replay."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

from model_lab.mm.adapter import assert_runtime, composition, fingerprint


def bytes_sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def document(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_gzip(folder, manifest, name):
    file = folder / (name + '.gz')
    raw = gzip.decompress(file.read_bytes())
    require(bytes_sha256(raw) == manifest['raw_sha256'][name], 'Archive bytes differ: ' + name)
    return raw


def assess(root, folder, companion):
    assert_runtime(root)
    # Reuse the checked public-release contract after the original provider readback.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'integration/research-data'))
    from archive import verify
    from b_chain_contract import validate_forecast
    from fpl_v1_1_model.forecast_snapshot import require_snapshot
    import numpy as np

    manifest = document(folder / 'manifest.json')
    verify(folder)
    receipt = document(companion / 'publication.json')
    require(receipt['revision_id'] == manifest['revision_id'], 'Archive publication differs')
    forecast_bytes = read_gzip(folder, manifest, 'forecast.json')
    fc = json.loads(forecast_bytes)
    require_snapshot(fc)
    validate_forecast(fc)
    mm = json.loads(read_gzip(folder, manifest, 'mm.json'))
    cfg = composition(fc, manifest['revision_id'])
    for path, expected in cfg['source_hashes'].items():
        local = (Path(root) / path).resolve()
        require(local.is_relative_to(Path(root).resolve()) and bytes_sha256(local.read_bytes()) == expected,
                'Frozen numerical source mismatch: ' + path)
    index = document(companion / 'index.json')
    require(index['forecast_sha256'] == bytes_sha256(forecast_bytes)
            and (companion / 'forecast.json').read_bytes() == forecast_bytes, 'Companion forecast differs')
    pmf_file = companion / 'gk-mm.json'
    stage_file = companion / 'evidence.json'
    require(bytes_sha256(pmf_file.read_bytes()) == index['mm_sha256']
            and bytes_sha256(stage_file.read_bytes()) == index['evidence_sha256'], 'Companion bytes differ')
    moments = {(p['fixture_id'], p['player_id']): p for p in document(pmf_file)['players']}
    published = {(p['fixture_id'], p['player_id']): p for p in mm['players']}
    fixtures = {(f['fixture_uuid'], p['player_uuid']): (p['position'], f)
                for p in fc['players'] for w in p['weeks'] for f in w['fixtures']}
    require(len(moments) == manifest['player_fixture_rows']
            and fixtures.keys() == moments.keys() == published.keys(), 'MM/PM fixture identity mismatch')

    fields = ('p_start', 'xmins', 'p_sub_given_not_start', 'start_minutes', 'sub_minutes', 'p_60_plus', 'p_90', 'p_play')
    error = dict.fromkeys(fields, 0.0)
    gk_error = dict.fromkeys(fields, 0.0)
    identity_error = dict.fromkeys(('p_start', 'xmins', 'p_sub_given_not_start', 'p_60_plus', 'p_90'), 0.0)
    pmf_error = dict.fromkeys(('sum', 'xmins', 'p_play', 'p_60_plus', 'p_90', 'conditional_mean'), 0.0)

    def record(errors, key, a, b):
        errors[key] = max(errors[key], abs(float(a) - float(b)))

    for key, p in moments.items():
        position, other = fixtures[key]
        for fld in fields:
            record(error, fld, p[fld], published[key][fld])
            if position == 1:
                record(gk_error, fld, p[fld], published[key][fld])
        for fld in identity_error:
            record(identity_error, fld, p[fld], other['q_sub' if fld == 'p_sub_given_not_start' else fld])
        mass = np.asarray(p['minute_pmf'])
        require(mass.shape == (91,) and np.isfinite(mass).all() and mass.min() >= -1e-12, 'Invalid minute PMF')
        record(pmf_error, 'sum', mass.sum(), 1)
        record(pmf_error, 'xmins', mass @ np.arange(91), p['xmins'])
        record(pmf_error, 'p_play', 1 - mass[0], p['p_play'])
        record(pmf_error, 'p_60_plus', mass[60:].sum(), p['p_60_plus'])
        record(pmf_error, 'p_90', mass[90], p['p_90'])
        record(pmf_error, 'conditional_mean', p['p_start']*p['start_minutes']
               + (1-p['p_start'])*p['p_sub_given_not_start']*p['sub_minutes'], p['xmins'])

    xi_groups = {}
    for row in mm['players']:
        if row['expected_xi']:
            xi_groups.setdefault((row['fixture_id'], row['club_id']), set()).add(row['player_id'])
    audited_xis = 0
    for team in fc['gk_team_fixtures']:
        role = team.get('outfield_role_assignment', {})
        if role.get('applied'):
            f = team['fixture_uuid']
            displayed = xi_groups[f, int(team['team'])]
            actual = {p for p in displayed if fixtures[f, p][0] != 1}
            require(len(displayed) == 11 and actual == set(role['representative_lineup']['players']),
                    'Published representative XI differs')
            audited_xis += 1

    tolerances = {'archive_moments_abs': 0, 'mm_to_pm_moments_abs': 1e-7, 'pmf_and_moments_abs': 1e-8}
    require(max(error.values()) <= tolerances['archive_moments_abs'], 'Archived MM publication and PMF moments differ')
    require(max(identity_error.values()) <= tolerances['mm_to_pm_moments_abs'], 'MM/PM analytic moments differ')
    require(max(pmf_error.values()) <= tolerances['pmf_and_moments_abs'], 'PMF normalization or moments differ')
    series = [(p['player_uuid'], w['gw'], w['scenarios']['minutes'], w['scenarios']['points'])
              for p in fc['players'] for w in p['weeks']]
    required_inputs = sorted(manifest['input_sha256'])
    missing_inputs = [name for name in required_inputs if name not in manifest['files']]
    fixtures_count = len({key[0] for key in fixtures})
    return dict(
        scope='verified_archived_output_boundary',
        forecast_reference=receipt['tag'], provider_release_id=receipt['release_id'],
        publication_at=receipt['publication_at'], forecast_sha256=fc['forecast_sha256'],
        forecast_file_sha256=bytes_sha256(forecast_bytes), pmf_file_sha256=index['mm_sha256'],
        companion_evidence_sha256=index['evidence_sha256'], composition_sha256=cfg['composition_sha256'],
        code_hashes_verified=len(cfg['source_hashes']), archive_input_hashes=len(required_inputs),
        original_stage_reproducibility=document(stage_file)['stages'],
        comparisons=dict(player_fixtures=len(fixtures), fixtures=fixtures_count, representative_xis=audited_xis,
                         gk_player_fixtures=sum(pos == 1 for pos, _ in fixtures.values()),
                         team_fixture_timeline_audits=len(fc['gk_team_fixtures']),
                         aligned_player_gw_vectors=len(series), draws=cfg['rng']['draws'],
                         shared_scenarios_sha256=fingerprint(series)),
        archived_mm_moments_max_abs=error, goalkeeper_moments_max_abs=gk_error,
        mm_to_pm_moments_max_abs=identity_error, pmf_internal_max_abs=pmf_error,
        tolerances=tolerances,
        full_replay=dict(status='requires_origin_artifact', absent_named_origin_files=missing_inputs,
                         required_additional_state=['as-issued goalkeeper duration observations and roster verification',
                                                    'historical goalkeeper fit and exact rules', 'full joint per-match prepared runtime inputs'],
                         unarchived_output_fields=['per-draw on/off intervals', 'full probability-weighted XI support'],
                         note='The public Release verifies the publication boundary. The separate replay verifies numerical execution using the matching original producer input artifact.'),
        source_revision=cfg['model_source'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--companion', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    payload = assess(args.frozen, args.release, args.companion)
    args.out.write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
