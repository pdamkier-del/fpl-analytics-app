"""Replay both B TS arms using the original public forecast and a synthetic squad."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from model_lab.mm.adapter import fingerprint
from model_lab.mm.conformance import read_gzip
from model_lab.pm.archive_input import verify
from model_lab.ts import adapter


def synthetic_manager(forecast):
    counts = Counter()
    squad = []
    for position, limit in enumerate((2, 5, 5, 3), 1):
        candidates = sorted((p for p in forecast['players'] if p['position'] == position and p['price_tenths'] > 0),
                            key=lambda p: (sum(w['xpts'] for w in p['weeks']), p['price_tenths'], p['id']))
        for player in candidates:
            if not limit:
                break
            if counts[player['team_id']] >= 2:
                continue
            counts[player['team_id']] += 1
            limit -= 1
            squad.append({'id': player['id'], 'purchase_price_tenths': player['price_tenths']})
        if limit:
            raise ValueError('Archived market lacks enough players for public synthetic squad')
    bank = 1000 - sum(row['purchase_price_tenths'] for row in squad)
    if bank < 0:
        raise ValueError('Synthetic start exceeds initial £100m squad and cash')
    return dict(season=forecast['season'], gw=min(forecast['gws']), observed_at=forecast['data_asof'],
                source='public_synthetic_lab', validation_only=True, bank_tenths=bank, free_transfers=0,
                squad=squad, chips_used={k: [] for k in ('wildcard', 'free_hit', 'bench_boost', 'triple_captain')})


@contextmanager
def original_decision_clock(root, decision_at):
    """Replay the archived clock only in the original worker's deadline check."""
    adapter.bind(root)
    import run_live_locked_ts
    import pandas as pd

    class DecisionTimestamp(pd.Timestamp):
        @classmethod
        def now(cls, tz=None):
            instant = pd.Timestamp(decision_at)
            return instant.tz_convert(tz) if tz is not None else instant.tz_localize(None)

    class ReplayPandas:
        Timestamp = DecisionTimestamp

        def __getattr__(self, name):
            return getattr(pd, name)

    with patch.object(run_live_locked_ts, 'pd', ReplayPandas()):
        yield


def compare(root, forecast, raw):
    with original_decision_clock(root, raw['observed_at']):
        return compare_at_original_decision(root, forecast, raw)


def compare_at_original_decision(root, forecast, raw):
    adapter.verify_forecast(forecast)
    import numpy as np
    import pandas as pd
    import scipy
    import b_preview_ts
    from fpl_xpts import season_replay, transfer_planner
    from run_live_locked_ts import parse_state, project
    from service import preview_manager_job

    decision_at = raw['observed_at']

    def run_and_trace(calculate):
        ranks = []

        def observe_sorted(iterable, *, key=None, reverse=False):
            ordered = sorted(iterable, key=key, reverse=reverse)
            if ordered and isinstance(ordered[0], transfer_planner.PlannerNode):
                ranks.append(fingerprint([
                    (row.rank_score, row.objective, transfer_planner._state_key(row.state))
                    for row in ordered
                ]))
            return ordered

        started = perf_counter()
        with patch.object(transfer_planner, 'sorted', observe_sorted, create=True):
            result = calculate()
        return result, ranks, perf_counter() - started

    reference, reference_ranks, direct_seconds = run_and_trace(
        lambda: preview_manager_job.calculate(forecast, raw, snapshot_at=decision_at))
    adapted, adapter_ranks, adapter_seconds = run_and_trace(
        lambda: adapter.recommend(root, forecast, raw, decision_at=decision_at))
    assert reference_ranks and reference_ranks == adapter_ranks

    for result in (reference, adapted):
        result.pop('computed_at')
        if (result['research_ts']['status'] != 'complete' or not result['chips_ran']
                or not result.get('wildcard_followup', {}).get('bench_boost')
                or not all(result['chip_assessment']['candidate_lineups'][key] for key in ('free_hit', 'wildcard'))):
            raise ValueError('Required original B path or chip coverage unavailable: ' + str(result.get('chip_error')))
    if adapted != reference:
        raise AssertionError('Unequal B manager output')

    metadata, _ = project(forecast)
    state = parse_state(raw, metadata, raw['gw'], decision_at)
    baseline = adapted['plan']
    variants = {'ts_v3': baseline, 'ts_v4_1': adapted['research_ts']['plan']}
    source_scorer = b_preview_ts.ScenarioScorer(forecast)
    evidence = {}
    categories = set()
    for name, plan in variants.items():
        live_state = state
        scores = []
        actions = plan['path']
        assert [a['gw'] for a in actions] == forecast['gws']
        for i, action in enumerate(actions):
            assert (live_state.bank, live_state.free_transfers) == (action['bank_before'], action['free_transfers_before'])
            selected = (set(live_state.squad) - set(action['outgoing'])) | set(action['incoming'])
            control = transfer_planner._apply_selected_squad(live_state, selected, metadata)
            transition = adapter.apply_squad(root, live_state, selected, metadata)
            assert transition == control
            next_state = transition[0]
            assert next_state.bank == action['bank_after']
            expected_ft = transfer_planner.next_free_transfers(live_state.free_transfers, action['transfers'])
            assert expected_ft == action['free_transfers_after']
            next_state.free_transfers = expected_ft
            live_state = next_state
            score = source_scorer.decision(action['gw'], tuple(sorted(selected)))
            assert action['projected_manager_score'] == score[-1]
            scores.append(plan['weights'][i] * score[-1] - action['official_hit_points'] - action['uncertainty_penalty'])
            categories.add('roll' if not action['transfers'] else 'paid' if action['official_hit_points'] else 'ordinary')
        assert sum(scores) == plan['objective']
        evidence[name] = dict(objective=plan['objective'], path_sha256=fingerprint(actions), weights=plan['weights'],
                              first_transfers=actions[0]['transfers'], first_hits=actions[0]['official_hit_points'],
                              total_transfers=sum(a['transfers'] for a in actions),
                              total_hits=sum(a['official_hit_points'] for a in actions),
                              banks=[a['bank_after'] for a in actions], free_transfers=[a['free_transfers_after'] for a in actions])

    lineup = pd.DataFrame(adapted['lineup'])
    ids = tuple(sorted(lineup.id))
    gw = raw['gw']
    assert adapter.score_shared(root, forecast, ids, gw) == source_scorer.decision(gw, ids)
    xi, bench, captain, vice, xp = source_scorer.decision(gw, ids)
    assert (set(xi), list(bench[:3]), captain, vice, xp) == (
        set(lineup.loc[lineup.role.isin(('C', 'VC', 'XI')), 'id']),
        [int(lineup.loc[lineup.role == f'Bench {i}', 'id'].iloc[0]) for i in (1, 2, 3)],
        int(lineup.loc[lineup.role == 'C', 'id'].iloc[0]), int(lineup.loc[lineup.role == 'VC', 'id'].iloc[0]),
        baseline['path'][0]['projected_manager_score'])
    # This checks the settlement arithmetic against 400 archived draws as
    # test inputs. Future GW13 outcomes are neither fabricated nor asserted.
    pts = np.asarray([source_scorer.weeks[pid, gw]['scenarios']['points'] for pid in ids]).T
    minutes = np.asarray([source_scorer.weeks[pid, gw]['scenarios']['minutes'] for pid in ids]).T
    positions = [source_scorer.players[pid]['position'] for pid in ids]
    args = (pts, minutes > 0, [b_preview_ts.POSITIONS[pos] for pos in positions],
            [ids.index(pid) for pid in xi], [ids.index(pid) for pid in bench])
    controlled = b_preview_ts.autosub_points(*args)
    with adapter.scoring(root, forecast) as scorer:
        assert scorer.decision(gw, ids) == (xi, bench, captain, vice, xp)
        assert np.array_equal(b_preview_ts.autosub_points(*args), controlled)
        assert scorer.bench_boost(lineup) == source_scorer.bench_boost(lineup)
    settling = []
    for i, draw in enumerate(minutes):
        outcome = pd.DataFrame({'id': ids, 'minutes': draw, 'points': pts[i]})
        for chip in (None, 'bench_boost', 'triple_captain'):
            initial_hits = baseline['path'][0]['official_hit_points']
            actual = season_replay.actual_team_points(lineup, outcome, chip, initial_hits)
            assert adapter.settled_points(root, lineup, outcome, chip, initial_hits) == actual
            settling.append(actual)

    assessment = adapted['chip_assessment']
    followup = adapted['wildcard_followup']
    from run_live_locked_ts import run
    lineup_ids = assessment['candidate_lineups']['wildcard']['squad_ids']
    prices = {p['id']: p['price_tenths'] for p in forecast['players']}
    roll_input = dict(raw, bank_tenths=assessment["candidate_lineups"]["wildcard"]["bank_after"], squad=[
        {'id': pid, 'purchase_price_tenths': prices[pid]} for pid in lineup_ids])
    with b_preview_ts.preview_scoring(forecast):
        roll_baseline = run(forecast, roll_input, snapshot_at=decision_at)
        roll_alternative = preview_manager_job.research_plan(forecast, roll_input, decision_at, roll_baseline)
    assert adapter.plan_chip_free(root, forecast, roll_input, decision_at=decision_at) == (roll_baseline, roll_alternative)
    roll_paths = [arm['plan'] for arm in (roll_baseline, roll_alternative)]
    rolls = [[a['gw'] for a in arm['path'] if not a['transfers']] for arm in roll_paths]
    for arm in roll_paths:
        for action in arm['path']:
            categories.add('roll' if not action['transfers'] else 'paid' if action['official_hit_points'] else 'ordinary')
    if categories != {'roll', 'ordinary', 'paid'}:
        raise AssertionError('Incomplete transfer type coverage: ' + str(categories))
    return dict(schema='fpl.ts.replay/1.0', manager_revision=adapter.REVISION, forecast_sha256=forecast['forecast_sha256'],
                manager_state_sha256=fingerprint(raw), information_cutoff=forecast['data_asof'],
                decision_at=decision_at, scenario_configuration=forecast['scenario_contract'],
                comparison='strict structural/float equality excluding runtime-generated computed_at; no numeric epsilon',
                runtime_seconds={'reference': direct_seconds, 'adapter': adapter_seconds},
                runtime={'numpy': np.__version__, 'scipy': scipy.__version__, 'pandas': pd.__version__},
                cases=evidence, roll_case=dict(state_sha256=fingerprint(roll_input), roll_gws=rolls,
                    path_hashes=[fingerprint(arm['path']) for arm in roll_paths]), transfer_categories=sorted(categories), lineup_sha256=fingerprint(adapted['lineup']),
                rank_trace=dict(ordered_candidate_sets=len(adapter_ranks), sha256=fingerprint(adapter_ranks)),
                comparison_sha256=fingerprint(adapted), active_autosub_draws=len(controlled),
                historical_scorer_draw_checks=len(settling), settlement_labels='archived simulated draws; not observed game outcomes',
                fh_gain=assessment['fh_gain'], wc_gain=assessment['wc_gain'], bb_gain=assessment['bb_gain'],
                wc_bb_followup_gws=[row['gw'] for row in followup['bench_boost']['candidates']],
                wc_bb_selected_gws=followup['bench_boost']['selected_gws'],
                chip_choice=assessment['provisional_choice_without_missing_tc'],
                tc={'status': 'blocked_missing_original_full_half', 'required_gws': list(range(gw, 20)),
                    'release_has_receipt': bool(forecast.get('tc_scenarios'))})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manager-runtime', type=Path, required=True)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.release / 'manifest.json').read_text())
    archive = verify(args.inputs, manifest)
    forecast = json.loads(read_gzip(args.release, manifest, 'forecast.json'))
    state = synthetic_manager(forecast)
    receipt = compare(args.manager_runtime, forecast, state)
    receipt['input_archive_sha256'] = archive['sha256']
    receipt['release_revision'] = manifest['revision_id']
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
