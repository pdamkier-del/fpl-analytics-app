"""Measure the existing appearance-point intervention on verified October replays."""

import argparse
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path

from model_lab.engine.contracts import DRAWS, require
from model_lab.engine.historical import ARMS, GWS, Origin, decoded, keyed
from model_lab.site.historical_scores import trusted_replay


PUBLISHED_REPLAY = '69c2cdbee1a517b52016dfa166f65c56fecf2b0da899313b15759e549feb823f'


def interaction(runtime, capsules, replays, anchor):
    raw = anchor.read_bytes()
    require(sha256(raw).hexdigest() == PUBLISHED_REPLAY, 'Expected the frozen public replay projection')
    source = json.loads(raw)
    require(source['class'] == 'retrospective_replay' and [r['gw'] for r in source['sources']] == list(GWS),
            'Expected the verified October cohort')
    weeks = []
    for selected in source['sources']:
        week = selected['gw']
        origin = Origin.recover(runtime, capsules, week)
        folder = replays/f'gw{week}'
        receipt, base = trusted_replay(runtime, origin, folder)
        require(receipt == selected['receipt'], 'Replay differs from the publication receipt')
        stems = {}
        for arm in ARMS:
            forecasts = keyed(base[arm]['players'])
            samples = keyed(decoded(folder/arm/'scenarios.json.gz')['records'])
            effects = {}
            for coordinates, forecast in forecasts.items():
                scenario = samples[coordinates]['scenarios']
                minutes, points = scenario['minutes'], scenario['points']
                # The same approved fixture intervention as engine/worker.py.
                later = fsum(p + int(m > 0) for m, p in zip(minutes, points, strict=True))/DRAWS
                before = forecast['xp']
                appearance = sum(m > 0 for m in minutes)/DRAWS
                require(isclose(later-before, appearance, rel_tol=0, abs_tol=1e-10), 'Appearance response differs')
                effects[coordinates] = (before, later)
            stems[arm] = effects
        first, second = (stems[arm] for arm in ARMS)
        require(first.keys() == second.keys() and len(first) == selected['matched'], 'The archived paired cohort changed')
        scores = {arm: {str(bonus): fsum(values[bonus] for values in stems[arm].values())/len(first)
                        for bonus in (0, 1)} for arm in ARMS}
        contrasts = [(first[key][1]-first[key][0])-(second[key][1]-second[key][0]) for key in first]
        weeks.append({'gw': week, 'rows': len(first), 'cutoff': selected['cutoff'], 'receipt': receipt['id'],
                      'mean_xp': scores, 'mean_interaction': fsum(contrasts)/len(contrasts),
                      'minimum_interaction': min(contrasts), 'maximum_interaction': max(contrasts)})
    n = sum(row['rows'] for row in weeks)
    return {'schema': 'fpl.model-lab.historical-appearance-response/1.0', 'class': 'retrospective_hypothetical_response',
            'unit': 'fpl_point_per_player_fixture', 'source_sha256': PUBLISHED_REPLAY, 'rows': n, 'weeks': weeks,
            'mean_interaction': fsum(row['rows']*row['mean_interaction'] for row in weeks)/n}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('runtime', 'capsules', 'replays', 'anchor'):
        parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(interaction(**vars(args)), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
