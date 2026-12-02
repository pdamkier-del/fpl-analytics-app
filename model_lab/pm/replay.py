"""Reproduce the original PM B jointly with MM and digest each event ledger."""
import argparse
from contextlib import contextmanager
from dataclasses import fields
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from model_lab.mm.adapter import fingerprint
from model_lab.mm.conformance import require
from model_lab.mm.replay import replay
from model_lab.pm.adapter import run_shared_point_batch


class MatchLedger:
    """Hash complete, ordered event and player-state vectors without keeping raw draws."""

    def __init__(self):
        self.arms = {}
        self.receipt = None

    @contextmanager
    def record(self, arm):
        import numpy as np
        from fpl_v1_1_model import b_event_simulator
        from fpl_v1_1_model.joint_simulator import PlayerSimResult
        from fpl_v1_1_model.point_accounting import point_components

        event = b_event_simulator.simulate_match
        fields_result = tuple(field.name for field in fields(PlayerSimResult))
        # Keep the point contract centralized. The keys are checked on each
        # run before any per-draw checksum is computed.
        points_names = tuple(point_components('GK', True, PlayerSimResult()))
        digest = {key: sha256() for key in [*fields_result, *points_names, 'ordered_match_events', 'identity']}
        totals = dict.fromkeys(fields_result, 0)
        coverage = {'draws': 0, 'player_draws': 0}

        def score(match, rng, *, trace=None, timeline=None):
            receipt = trace if trace is not None else {}
            output = event(match, rng, trace=receipt, timeline=timeline)
            players = tuple(match.players)
            raw = np.array([[getattr(output[p.player_id], f) for f in fields_result] for p in players], dtype='<i8').T
            points = np.array([tuple(point_components(p.position, p.is_keeper, output[p.player_id]).values())
                               for p in players], dtype='<i8').T
            for name, values in zip((*fields_result, *points_names), (*raw, *points), strict=True):
                digest[name].update(values.tobytes())
            for name, total in zip(fields_result, raw.sum(axis=1), strict=True):
                totals[name] += int(total)
            digest['ordered_match_events'].update(fingerprint([vars(e) for e in receipt['events']]).encode())
            digest['identity'].update(fingerprint([(p.player_id, p.team) for p in players]).encode())
            coverage['draws'] += 1
            coverage['player_draws'] += len(players)
            return output

        with patch.object(b_event_simulator, 'simulate_match', score):
            yield
        self.arms[arm] = dict(coverage=coverage, per_field_sha256={k: v.hexdigest() for k, v in digest.items()},
                              event_totals_including_keeper_pool=totals)

    def compare(self, forecast, original, audit):
        first, second = self.arms['original'], self.arms['adapter']
        require(first == second, 'PM per-draw events, bonus or scoring components differ')
        fixtures = {(f['fixture_uuid'], player['player_uuid']): f
                    for player in forecast['players'] for week in player['weeks'] for f in week['fixtures']}
        fields = sorted(next(iter(fixtures.values()))['components'])
        probabilities = sorted(next(iter(fixtures.values()))['penalty'].keys() - {'team_p_at_least_one'})
        archive_error = dict.fromkeys([*fields, *probabilities, 'xpts', 'penalty_miss_points', 'distribution'], 0.)
        matched = 0
        for row in original.itertuples():
            expected = fixtures[row.fixture_uuid, row.player_uuid]
            for name in fields:
                archive_error[name] = max(archive_error[name], abs(getattr(row, name)-expected['components'][name]))
            for name in probabilities:
                archive_error[name] = max(archive_error[name], abs(row.penalty_components[name]-expected['penalty'][name]))
            archive_error['distribution'] = max(archive_error['distribution'], float(row.distribution != expected['distribution']))
            archive_error['xpts'] = max(archive_error['xpts'], abs(row.xpts_fixture-expected['xpts']))
            archive_error['penalty_miss_points'] = max(archive_error['penalty_miss_points'],
                abs(row.penalty_miss_points-expected['penalty_miss_points_subset_of_negative']))
            matched += 1
        require(max(archive_error.values()) == 0, 'PM archive aggregate differs')
        reserves = sum(row['event_conservation']['unattributed'] for row in audit)
        require(reserves == 0, 'Unattributed fixture events')
        self.receipt = dict(**first, archived_max_abs=archive_error, matched_player_fixtures=matched,
                            actual_conditioned_draws=True, identical_fields=len(first['per_field_sha256']),
                            verified_zero_unattributed_events=True)


def run(frozen, origin, companion, forecast_release, fixtures=None):
    ledger = MatchLedger()
    result = replay(frozen, origin, companion, forecast_release, fixtures,
                    batch_runner=run_shared_point_batch, observe=ledger.record, compare=ledger.compare)
    require(result['archive_reproduction_passed'], 'Original shared minute/point vectors differ')
    return dict(**{**result, 'schema': 'fpl.pm.original-replay/1.0'},
                operator='pm.b.vfinal@1.0.0', pm=ledger.receipt,
                verification_boundary='Recompute PR9 and the frozen joint match kernel. PM rates, calibration, team means, BPS background and nonpenalty allocation weights are original archived upstream inputs.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for option in ('frozen', 'origin', 'companion', 'release', 'out'):
        p.add_argument('--' + option, type=Path, required=True)
    p.add_argument('--fixture', action='append')
    a = p.parse_args()
    result = run(a.frozen, a.origin, a.companion, a.release, a.fixture)
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
