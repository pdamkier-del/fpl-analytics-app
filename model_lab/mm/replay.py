"""Replay the reviewed MM/PM match runner on recovered, immutable origin files."""
import argparse
from contextlib import nullcontext
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import time
from unittest.mock import patch

from model_lab.mm.adapter import REVISION, Scenario, assert_runtime, fingerprint, prepare_origin, run_shared_match_batch
from model_lab.mm.conformance import bytes_sha256, document, require

MOMENTS = dict(p='p_start', q='p_sub_given_not_start', s='start_minutes', c='sub_minutes',
               x='xmins', p60='p_60_plus', p90='p_90', p_play='p_play', pmf='minute_pmf')


def recover_prepared(frozen, origin, companion, archive, *, verify_adapter=False):
    """Recover the original PR9 and fixture inputs before the shared draw loop."""
    frozen = assert_runtime(frozen)
    from gk_joint_bridge import observations
    from gk_solo_role import mark_horizon_absences, SoloRolePolicy
    from joint_role_bridge import load_assignment_policy
    from mm_candidate_forecast import infer_B
    from mm_locked_bridge import attach_mm
    import pandas as pd

    manifest = document(archive / 'manifest.json')
    require(manifest['model_source'] == REVISION, 'Unexpected numerical source')
    fc_raw = gzip.decompress((archive / 'forecast.json.gz').read_bytes())
    require(bytes_sha256(fc_raw) == manifest['raw_sha256']['forecast.json'], 'Original forecast file differs')
    fc = json.loads(fc_raw)
    require(fc['forecast_sha256'] == manifest['forecast_sha256'] and fc_raw == (companion / 'forecast.json').read_bytes(),
            'Original forecast identity mismatch')
    pmf_path = companion / 'gk-mm.json'
    require(bytes_sha256(pmf_path.read_bytes()) == document(companion / 'index.json')['mm_sha256'], 'PMF reference differs')
    released = {(p['fixture_id'], p['player_id']): p for p in document(pmf_path)['players']}
    inputs = origin / 'work/current-B-inputs'
    for name, expected in manifest['input_sha256'].items():
        require(bytes_sha256((inputs / name).read_bytes()) == expected, 'Original input differs: ' + name)
    gk_evidence = origin / 'work/gk-official-evidence'
    gk_report = document(gk_evidence / 'evidence.json')
    require(gk_report == fc['official_gk_evidence'], 'Official keeper evidence differs')
    require(bytes_sha256((gk_evidence / 'fpl_bootstrap.json').read_bytes()) ==
            gk_report['sources']['fpl_bootstrap']['sha256'], 'Official keeper bootstrap differs')
    provenance = document(inputs / 'provenance.json')
    require(datetime.fromisoformat(provenance['data_at']) <= datetime.fromisoformat(fc['data_asof']), 'Forecast origin differs')
    h = pd.read_csv(inputs / 'history.csv.gz', low_memory=False)
    t = pd.read_csv(inputs / 'target.csv.gz', low_memory=False)
    keeper_bootstrap = document(gk_evidence / 'fpl_bootstrap.json')
    pred, fit = infer_B(h, t, provenance)
    pred = mark_horizon_absences(pred, keeper_bootstrap)
    pm = pd.read_csv(inputs / 'pm.csv.gz', low_memory=False)
    frame = attach_mm(pm, pred)
    adapter_frame, adapter_pred = frame, pred
    if verify_adapter:
        from pandas.testing import assert_frame_equal
        adapter_frame, adapter_pred, adapter_fit = prepare_origin(frozen, h, t, provenance, keeper_bootstrap, pm)
        assert_frame_equal(frame, adapter_frame, check_exact=True)
        assert_frame_equal(pred, adapter_pred, check_exact=True)
        require(fit == adapter_fit, 'PR9 fit metadata differs')
    pool = (gk_report['team_id'],) if gk_report['unlisted_competitors'] else ()
    catalogue = {p.player_uuid: p.fpl_element for p in frame.itertuples()}
    bootstrap = {p['id']: p for p in document(inputs / 'bootstrap.json')['elements']}
    catalogue = {pid: bootstrap[int(element)] for pid, element in catalogue.items()}
    original_evidence = origin / 'work/joint-gk-current'
    raw_squad = gzip.decompress((original_evidence / 'role-squad-evidence.csv.gz').read_bytes())
    require(bytes_sha256(raw_squad) == fc['goalkeeper_role_fit']['squad_evidence_sha256'], 'Role-squad bytes differ')
    squads = pd.read_csv(original_evidence / 'role-squad-evidence.csv.gz', low_memory=False)
    for key in ('clock', 'kick'):
        squads[key] = pd.to_datetime(squads[key], utc=True, format='mixed')
    role_policy = SoloRolePolicy(h, squads)
    require(all(fc['goalkeeper_role_fit'].get(k) == v for k, v in role_policy.receipt.items()), 'Rebuilt goalkeeper fit differs')
    keeper_obs = observations(origin)
    from fpl_v1_1_model.experimental_role_assignment_history import AssignmentHistory
    assignment_path = frozen / 'analysis/results/joint-role-candidate-20261022/policy.json'
    assignment = load_assignment_policy(frozen, assignment_path)
    strength = assignment['strength']
    require(strength == fc['role_assignment']['strength'], 'Original role policy differs')
    assignments = AssignmentHistory(pd.read_csv(inputs / 'roles.csv.gz'))
    goal_path = original_evidence / 'nonpenalty-goal-head.csv.gz'
    require(bytes_sha256(goal_path.read_bytes()) == fc['nonpenalty_goal_head']['goal_head_audit_sha256'], 'Goal weights differ')
    goal = pd.read_csv(goal_path, float_precision='round_trip')
    goal_weights = {(r.fixture_uuid, r.player_uuid): float(r.ordinary_goal_weight) for r in goal.itertuples()}

    shared = dict(season=fc['season'], incomplete_teams=pool, role_policy=role_policy, catalogue=catalogue,
                  assignment_history=assignments, assignment_strength=strength, ordinary_goal_weights=goal_weights)
    return manifest, fc, released, frame, pred, adapter_frame, adapter_pred, keeper_obs, shared


def replay(frozen, origin, companion, archive, fixture_ids=None, *,
           batch_runner=run_shared_match_batch, observe=None, compare=None):
    frozen = assert_runtime(frozen)
    from fpl_v1_1_model.experimental_physical_timeline import PhysicalKernel
    from run_joint_gk_preview import run
    import numpy as np
    from pandas.testing import assert_frame_equal

    (manifest, fc, released, frame, pred, adapter_frame, adapter_pred, keeper_obs,
     shared) = recover_prepared(frozen, origin, companion, archive, verify_adapter=True)

    all_ids = sorted(frame.fixture_uuid.unique())
    ids = sorted(fixture_ids) if fixture_ids else all_ids
    require(len(ids) == len(set(ids)) and set(ids) <= set(all_ids), 'Need unique original fixture identities')
    frames = frame[frame.fixture_uuid.isin(ids)]
    scenarios = [Scenario.for_fixture_order(f, all_ids) for f in ids]

    init = PhysicalKernel.__init__
    sample = PhysicalKernel.sample

    def instrument(call):
        timelines = hashlib.sha256()
        lineup_sets = hashlib.sha256()
        counts = {'draws': 0, 'kernels': 0}

        def record_init(self, *args, **kwargs):
            init(self, *args, **kwargs)
            contents = [(team, sorted(data['weights'].items()),
                         [(p.player_id, p.p_start, p.goalkeeper_start_pmf, p.p_cameo_given_bench) for p in data['keepers']])
                        for team, data in sorted(self.teams.items())]
            lineup_sets.update(fingerprint(contents).encode())
            counts['kernels'] += 1

        def record_sample(self, rng):
            timeline = sample(self, rng)
            timelines.update(fingerprint(timeline).encode())
            counts['draws'] += 1
            return timeline

        started = time.monotonic()
        with patch.object(PhysicalKernel, '__init__', record_init), patch.object(PhysicalKernel, 'sample', record_sample):
            value = call()
        require(counts == {'draws': len(ids)*400, 'kernels': len(ids)}, 'Incomplete shared timeline replay')
        return value, dict(**counts, timeline_sha256=timelines.hexdigest(), joint_xi_gk_sha256=lineup_sets.hexdigest()), time.monotonic()-started

    with observe('original') if observe else nullcontext():
        direct, direct_trace, direct_seconds = instrument(lambda: run(
            frames, pred, keeper_obs, distributions=True, chain=True, conditional_penalties=True, physical_minutes=True,
            event_conservation=True, offsets={s.fixture_id: s.ordinal for s in scenarios}, **shared))
    with observe('adapter') if observe else nullcontext():
        candidate, candidate_trace, candidate_seconds = instrument(lambda: batch_runner(
            frozen, adapter_frame[adapter_frame.fixture_uuid.isin(ids)], adapter_pred, keeper_obs, scenarios, **shared))
    require(direct_trace == candidate_trace and direct[1] == candidate[1] and direct[2] == candidate[2],
            'Operator trace or MM/GK audit mismatch')
    assert_frame_equal(direct[0], candidate[0], check_exact=True)
    if compare is not None:
        compare(fc, direct[0], direct[2])
    errors = dict.fromkeys(MOMENTS.values(), 0.0)
    for key, moments in direct[1].items():
        for short, field in MOMENTS.items():
            errors[field] = max(errors[field], float(np.max(np.abs(np.asarray(moments[short]) - np.asarray(released[key][field])))))
    published_vectors = {(w['fixtures'][0]['fixture_uuid'], p['player_uuid']): w['scenarios']
                         for p in fc['players'] for w in p['weeks'] if len(w['fixtures']) == 1}
    differing = {'points': 0, 'minutes': 0}
    independent_vectors = 0
    for row in direct[0].itertuples():
        values = published_vectors.get((row.fixture_uuid, row.player_uuid))
        if values is None:
            continue
        independent_vectors += 1
        for field in differing:
            differing[field] += sum(a != b for a, b in zip(values[field], row.scenarios[field], strict=True))
    archive_tolerance = 1e-8
    return dict(schema='fpl.mm.original-replay/1.0', status='adapter_exact_on_original_inputs',
                release=manifest['revision_id'], forecast_sha256=fc['forecast_sha256'],
                origin_inputs_verified=len(manifest['input_sha256']), fixtures=len(ids), player_fixtures=len(direct[1]),
                pr9_origin_preparation_exact=True,
                source_revision=manifest['model_source'], exact_tolerance=0, archive_moment_tolerance=archive_tolerance,
                archive_reproduction_passed=max(errors.values()) <= archive_tolerance and not any(differing.values()),
                adapter_minus_original_max_abs=dict.fromkeys(MOMENTS.values(), 0.0),
                shared_trace=direct_trace, archived_mm_max_abs=errors,
                archived_scenario_vector_comparisons=independent_vectors, archived_scenario_values_differing=differing,
                seconds={'original': round(direct_seconds, 3), 'adapter': round(candidate_seconds, 3)},
                fixture_ids=ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for directory in ('frozen', 'origin', 'companion', 'release', 'out'):
        parser.add_argument('--' + directory, required=True, type=Path)
    parser.add_argument('--fixture', action='append')
    args = parser.parse_args()
    result = replay(args.frozen, args.origin, args.companion, args.release, args.fixture)
    args.out.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()
