"""Bind the archived MM/PM output to the manager and decision contracts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from model_lab.mm.adapter import fingerprint
from model_lab.mm.conformance import read_gzip
from model_lab.ts.adapter import REVISION, check_checkout
from model_lab.ts.replay import synthetic_manager


def build(root, release, joint, operator, catalogue):
    root = check_checkout(root)
    manifest = json.loads((release / 'manifest.json').read_bytes())
    forecast = json.loads(read_gzip(release, manifest, 'forecast.json'))
    config_bytes = (release / 'ts-config.json').read_bytes()
    configuration_hash = sha256(config_bytes).hexdigest()
    if (manifest['files']['ts-config.json'] != configuration_hash
            or manifest['forecast_sha256'] != joint['forecast_sha256']
            or joint['forecast_sha256'] != forecast['forecast_sha256']
            or joint['scenario_configuration'] != forecast['scenario_contract']):
        raise ValueError('Archived TS configuration or upstream composition mismatch')

    state = synthetic_manager(forecast)
    ts_paths = {stage['source'] for stage in operator['stages'] if stage.get('revision') == REVISION}
    ts_paths.update(row['source']['file'] for group in catalogue['groups'] for row in group['variables']
                    if 'source' in row and row['source'].get('revision') == REVISION)
    record = dict(
        schema='fpl.model-lab.composition/2.0', track='model_lab',
        upstream_composition_sha256=joint['composition_sha256'], model_source=joint['model_source'],
        manager_source=REVISION, forecast_sha256=forecast['forecast_sha256'],
        input_archive_sha256=joint['input_archive_sha256'], archive_revision=manifest['revision_id'],
        information_cutoff=forecast['data_asof'], official_deadline=forecast['origin_deadline'],
        scenario_configuration=forecast['scenario_contract'], rng=joint['rng'],
        operators=joint['operators'] + [row['id'] + '@' + row['version'] for row in operator['components']],
        manager_source_sha256={path:sha256((root/path).read_bytes()).hexdigest() for path in sorted(ts_paths)},
        input_hashes=joint['input_hashes'],
        configuration_sha256=configuration_hash, configuration=json.loads(config_bytes),
        component_parameters={row['id']:row['parameters'] for row in operator['components']},
        external_inputs={
            'forecast': {'type':'B published forecast JSON', 'sha256':forecast['forecast_sha256']},
            'market': {'type':'official forecast-aligned FPL elements and fixture snapshot',
                       'bootstrap_sha256':manifest['files']['official-bootstrap.json.gz'],
                       'fixtures_sha256':manifest['files']['official-fixtures.json.gz']},
            'manager': {'type':'public synthetic ReplayState specification', 'sha256':fingerprint(state),
                        'rule':'weak legal £100m squad from archived prices and xP, zero FT, chips unused',
                        'observed_at': state['observed_at']},
            'decision_at': {'type':'historical UTC snapshot time for simulation', 'value':state['observed_at']},
            'tc': {'type':'separately verified full-half vFinal samples and receipt', 'status':'missing_for_this_origin'},
            'settlement': {'type':'official final outcome table and verified decision', 'status':'separate postdeadline stage'},
        },
        flow=[
            {'id':'mm', 'input':'archives, fixture/club/player identity and verified origin',
             'output':'minute trajectories [fixture, player, draw]', 'entry':'timeline'},
            {'id':'pm', 'input':'same fixture timeline and draw RNG',
             'output':'aligned FPL points [fixture, player, draw]', 'entry':'pm.scenarios'},
            {'id':'ts', 'input':'week sums in original draw order, market and manager snapshot',
             'output':'decision JSON with XI, C, VC, hits, moves and six-GW action/state path', 'entry':'ts.path'},
            {'id':'action', 'input':'first path step plus separately scored chip opportunities',
             'output':'recommended action with independent v4.1 chip-free comparison', 'entry':'ts.recommended_action'},
        ])
    record['composition_sha256'] = fingerprint(record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manager-runtime', type=Path, required=True)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent

    def read(path):
        return json.loads(path.read_bytes())

    record = build(args.manager_runtime, args.release, read(folder.parent/'composition-gw13.json'),
                   read(folder/'operator.json'), read(folder/'catalog.json'))
    args.out.write_text(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
