"""Reproduce the Phase 1 audit probes against the unchanged PR #79 runtimes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import datetime
import gzip
from hashlib import sha256
import json
from math import exp
import os
from pathlib import Path
import runpy
from secrets import token_hex
import sys
from threading import Event
from unittest.mock import patch
import zipfile

from model_lab.mm.adapter import fingerprint
from model_lab.mm.conformance import read_gzip

LAB = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def reject(operation, exceptions=(ValueError,)):
    try:
        operation()
    except exceptions as error:
        return type(error).__name__
    return None


def original_forecast(release):
    manifest = read(release / 'manifest.json')
    return json.loads(read_gzip(release, manifest, 'forecast.json'))


def audit_match(args):
    from model_lab.mm import adapter as mm
    from model_lab.pm import adapter as pm

    path_before = tuple(sys.path)
    root = mm.assert_runtime(args.frozen)
    import numpy as np
    from fpl_v1_1_model import b_event_simulator as events
    from fpl_v1_1_model import joint_simulator as joint
    from fpl_v1_1_model.experimental_physical_timeline import physical_sampler, validate_timeline

    inp = runpy.run_path(str(root / 'tests/test_physical_timeline.py'))['fixture']()
    inp = replace(inp, experimental_conditional_penalties=True)
    uid = 'H00'
    changed = replace(inp, players=tuple(replace(p, start_minutes_mean=44) if p.player_id == uid else p for p in inp.players))
    draws = 48

    def compute(match, *, scorer=None):
        kernel = mm.prepare_kernel(root, match, {})
        rng = np.random.default_rng(93000000)
        timelines, scores, fixtures = [], [], []
        for _ in range(draws):
            tl = kernel.sample(rng)
            trace = {}
            result = pm.score_shared_draw(match, rng, tl, trace=trace, kernel=scorer)
            timelines.append(tl)
            scores.append({pid: asdict(record) for pid, record in result.items()})
            fixtures.append({**trace, 'events': [asdict(event) for event in trace['events']]})
        return dict(timelines=timelines, scores=scores, events=fixtures, moments=kernel.moments, rng=rng.bit_generator.state)

    base = compute(inp)
    components = joint.point_components
    positions = {player.player_id: player.position for player in inp.players}
    point_goals = {'GKP': 10, 'DEF': 6, 'MID': 5, 'FWD': 4}
    point_cs = {'GKP': 4, 'DEF': 4, 'MID': 1, 'FWD': 0}
    bps_goals = {'GKP': 12, 'DEF': 12, 'MID': 18, 'FWD': 24}
    checked_points, checked_bps = 0, 0
    for draw, trace, timeline in zip(base['scores'], base['events'], base['timelines'], strict=True):
        for player_id, row in draw.items():
            m, entry, exit = timeline[player_id]
            if not m:
                assert row['points'] == 0 and row['bps'] == 0
                continue
            position = positions[player_id]
            opponent = 'A' if player_id.startswith('H') else 'H'
            conceded = sum(event['team'] == opponent and entry <= event['time'] < exit for event in trace['events'])
            assert row['goals_conceded_while_on_pitch'] == conceded
            assert row['clean_sheet'] == int(m >= 60 and not conceded)
            expected = 1 + int(m >= 60) + point_goals[position] * row['goals'] + 3 * row['assists']
            expected += point_cs[position] * row['clean_sheet'] + row['dc_points'] + row['bonus']
            expected -= row['yellow'] + 3 * row['red'] + 2 * row['own_goal'] + 2 * row['penalty_miss']
            if position in ('GKP','DEF'):
                expected -= conceded // 2
            if position == 'GKP':
                expected += row['saves'] // 3 + 5 * row['penalty_saves']
            assert row['points'] == expected
            checked_points += 1
            expected_bps = (6 if m > 60 else 3) + bps_goals[position]*(row['goals']-row['penalty_goals'])
            expected_bps += 12*row['penalty_goals'] + 9*row['assists'] + 8*row['penalty_saves'] + 2*row['saves']
            expected_bps -= 6*row['penalty_miss'] + 3*row['yellow'] + 9*row['red'] + 6*row['own_goal']
            if position in ('GKP', 'DEF'):
                expected_bps += 12*row['clean_sheet'] - 4*conceded
            assert row['bps'] == expected_bps
            checked_bps += 1

    for moment in base['moments'].values():
        mass = moment['pmf']
        assert len(mass) == 91
        assert np.isclose(sum(mass), 1, rtol=0, atol=1e-12)
        assert abs(sum(i*p for i,p in enumerate(mass)) - moment['x']) <= 1e-12
        assert abs(1-mass[0]-moment['p_play']) <= 1e-12
        assert abs(sum(mass[60:])-moment['p60']) <= 1e-12 and mass[90] == moment['p90']
        assert abs(moment['p']*moment['s'] + (1-moment['p'])*moment['q']*moment['c'] - moment['x']) <= 1e-8

    # The catalogue only shows max(0, ...), but sufficiently negative budget
    # is an explicit error rather than a successful clipped intensity.
    impossible = replace(inp, lambda_home_goals=0, players=tuple(
        replace(player, p_own_goal=.25) if player.team == 'A' else player for player in inp.players))
    error = reject(lambda: events.simulate_match(impossible, np.random.default_rng(7), timeline=base['timelines'][0]))
    assert error == 'ValueError'

    def point_rule(*params):
        result = components(*params)
        result['appearance_pts'] += int(params[-1].minutes > 0)
        return result

    def intervention(match, rng, **kwargs):
        with patch.object(joint, 'point_components', point_rule):
            return events.simulate_match(match, rng, **kwargs)

    alternate_pm = compute(inp, scorer=intervention)
    scored_players = 0
    for baseline_draw, variant_draw in zip(base['scores'], alternate_pm['scores'], strict=True):
        for pid in baseline_draw:
            a, b = baseline_draw[pid].copy(), variant_draw[pid].copy()
            assert b.pop('points') - a.pop('points') == int(a['minutes'] > 0) and a == b
            scored_players += int(a['minutes'] > 0)
    assert all(base[key] == alternate_pm[key] for key in ('moments', 'timelines', 'events', 'rng'))
    assert joint.point_components is components and scored_players > 0

    alternate_mm = compute(changed)
    affected = sum(a != b for a, b in zip(base['timelines'], alternate_mm['timelines'], strict=True))
    changed_points = sum(a != b for a, b in zip(base['scores'], alternate_mm['scores'], strict=True))
    assert affected and changed_points and base['moments'][uid] != alternate_mm['moments'][uid]
    restored = compute(inp)
    assert restored == base

    wrong_timeline = base['timelines'][0].copy()
    wrong_timeline.pop(uid)
    kernel = mm.prepare_kernel(root, inp, {})
    original_call = joint.simulate_match
    original_b_call = events.simulate_match

    class Interrupted(Exception):
        pass

    def interrupt_contexts():
        with events.conserved_events(), physical_sampler(kernel):
            assert joint.simulate_match is not original_call
            raise Interrupted()

    assert reject(interrupt_contexts, (Interrupted,)) == 'Interrupted'
    assert joint.simulate_match is original_call
    assert events.simulate_match is original_b_call

    def interrupt_batch(*args, **kwargs):
        assert events.simulate_match is not original_b_call
        raise Interrupted()

    with patch.object(pm, 'run_shared_match_batch', interrupt_batch):
        assert reject(lambda: pm.run_shared_point_batch(root, None, None, None, []), (Interrupted,)) == 'Interrupted'
    assert events.simulate_match is original_b_call

    # Two offline calls cross in a fixed exit order. This tests patch ownership,
    # not the numerical result, while the runner is stopped at its entry.
    entered, leave = [Event(), Event()], [Event(), Event()]
    installed = {}

    def interleave(_root, slot, *_args, **_kwargs):
        installed[slot] = events.simulate_match
        entered[slot].set()
        if not leave[slot].wait(10):
            raise TimeoutError('Audit did not reach the other call')
        raise Interrupted()

    try:
        with patch.object(pm, 'run_shared_match_batch', interleave), ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(pm.run_shared_point_batch, root, 0, None, None, [])
            assert entered[0].wait(10)
            b = pool.submit(pm.run_shared_point_batch, root, 1, None, None, [])
            assert entered[1].wait(10)
            leave[0].set()
            assert reject(a.result, (Interrupted,)) == 'Interrupted'
            displaced = events.simulate_match is not installed[1]
            leave[1].set()
            assert reject(b.result, (Interrupted,)) == 'Interrupted'
            leaked = events.simulate_match is not original_b_call
    finally:
        events.simulate_match = original_b_call

    anchor = mm.Scenario('synthetic-fixture', 42)
    import pandas as pd
    with patch('run_joint_gk_preview.run', return_value='intercepted') as mock:
        mm.run_shared_match_batch(root, pd.DataFrame({'fixture_uuid': ['synthetic-fixture']}), None, None, [anchor],
                                  season='2026-27', incomplete_teams=(), role_policy=object(),
                                  catalogue={}, assignment_history=object(), assignment_strength=1, ordinary_goal_weights={})
        accepted_offsets = mock.call_args.kwargs['offsets']

    import run_bps_background_experiment as bps_history
    import run_v4_performance_rating_experiment as performance
    from fpl_v1_1_model.deadline_components import weighted_totals
    from fpl_v1_1_model.negative_events import competing_card_probabilities

    times = pd.date_range('2020-01-01', periods=34, tz='UTC')
    frame = pd.DataFrame({'player_uuid': ['x', 'none'], 'cutoff': [times[-1], times[-1]]})
    columns = ('minutes_played', 'goal_assist', 'xgi', 'shots_on_target', 'chances_created',
               'successful_dribbles', 'def_actions', 'accurate_passes_percent', 'gk_actions',
               'goals_prevented', 'goals_conceded', 'dispossessed', 'rating_proxy')
    # The final ledger row is exactly at cutoff and cannot enter either rolling history.
    performances = pd.DataFrame(dict(player_uuid='x', available_at=times))
    for j,column in enumerate(columns, 1):
        performances[column] = np.arange(len(times), dtype=float) + j
    observed = performance.add_features(frame, performances)
    for j, key in enumerate(('minutes', 'goal_assist', 'xgi', 'sot', 'chances', 'dribbles', 'def_actions',
                              'pass_acc', 'gk_actions', 'goals_prevented', 'goals_conceded', 'dispossessed',
                              'rating_proxy'), 1):
        assert observed.loc[0, 'perf_last_' + key] == 32 + j
        assert abs(observed.loc[0, 'perf_r3_' + key] - (4*32 + 2*31 + 30)/7 - j) < 1e-12
        assert observed.loc[1, 'perf_last_' + key] == observed.loc[1, 'perf_r3_' + key] == 0
    assert observed['perf_hist_n'].tolist() == [3,0]
    assert np.allclose(observed['perf_rating_trend'].tolist(), [4/7, 0], rtol=0, atol=1e-12)

    rates = ('bg', 'cross', 'cbi', 'recovery', 'tackle', 'keypass', 'dribble', 'foulwon', 'sot', 'passbps', 'negative')
    historical = performances[['player_uuid', 'available_at']].copy()
    for j,key in enumerate(rates):
        historical[key+'_rate90'] = np.arange(len(times), dtype=float) + j
    result = bps_history.add_history(frame, historical, 3)
    assert result['hist_n'].tolist() == [33, 0]
    weights = [2**(-(32-i)/3) for i in range(3,33)]
    for j,key in enumerate(rates):
        expected = sum(w*(i+j) for i,w in zip(range(3,33), weights, strict=True))/sum(weights)
        assert abs(result.loc[0, 'hist_'+key] - expected) < 1e-12
        assert result.loc[1, 'hist_'+key] == 0
    assert weighted_totals(pd.DataFrame({'goals':[2,3], 'minutes':[60,90]}), 'goals', 1) == (4,120)
    p = competing_card_probabilities(45, .30, .10)
    assert abs(p.yellow - .75*(1-exp(-.2))) < 1e-15 and abs(p.red - .25*(1-exp(-.2))) < 1e-15
    p = competing_card_probabilities(0, 0, 0)
    assert (p.none,p.yellow,p.red) == (1,0,0)

    return {
        'accounting_oracle': {'player_point_draws': checked_points, 'event_bps_draws': checked_bps,
                              'mm_probability_vectors': len(base['moments']),
                              'nonzero_negative_intensity_rejected': error},
        'independent_feature_oracle': {'latest_and_recent_performance_columns': len(columns)*2+2,
                                       'bps_history_rate_columns': len(rates), 'bps_history_total_rows': 33,
                                       'bps_history_used_rows': 30, 'excludes_exact_cutoff': True,
                                       'weighted_goal_and_minutes': [4,120],
                                       'zero_discipline_case': [p.none,p.yellow,p.red]},
        'pm_point_rule': {'draws': draws, 'affected_appearances': scored_players,
                          'unchanged': ['MM moments', 'timelines', 'events', 'BPS', 'bonus', 'other player fields', 'RNG state'],
                          'baseline_sha256': fingerprint(base), 'variant_sha256': fingerprint(alternate_pm)},
        'mm_parameter': {'parameter': 'H00.start_minutes_mean', 'values_minutes': [72, 44],
                         'affected_timelines': affected, 'affected_point_results': changed_points,
                         'before_analytical_minutes': base['moments'][uid]['x'],
                         'after_analytical_minutes': alternate_mm['moments'][uid]['x'],
                         'variant_sha256': fingerprint(alternate_mm),
                         'scope': 'prepared synthetic fixture, analytical MM and downstream PM; no publication or TS'},
        'restore_reference': {'restored_sha256': fingerprint(restored), 'exact': restored == base},
        'input_negative_controls': {
            'missing_timeline_player': reject(lambda: validate_timeline(inp, wrong_timeline)),
            'wrong_draw_count': reject(lambda: mm.Scenario('synthetic-fixture', 0, draws=399)),
            'unverified_offsets_passed_through': accepted_offsets,
        },
        'interruptions': {'serial_aliases_restored': True, 'parallel_second_call_displaced': displaced,
                          'parallel_alias_leaked_after_two_exceptions': leaked,
                          'sys_path_changed_after_bind_and_failure': tuple(sys.path) != path_before},
    }


def audit_ts(args):
    from model_lab.ts import adapter
    from model_lab.ts.replay import original_decision_clock, synthetic_manager
    adapter.bind(args.manager_runtime)
    from b_preview_ts import preview_scoring
    import b_snapshot_policy as policy
    import run_live_locked_ts as worker
    from service import manager_job, preview_manager_job
    from fpl_xpts import bench_boost_policy as bb, optimize, transfer_planner as planner
    from fpl_xpts.season_replay import selling_price
    from fpl_v1_1_model.forecast_snapshot import seal_forecast

    forecast = original_forecast(args.release)
    state = synthetic_manager(forecast)
    clock = state['observed_at']
    before = fingerprint(forecast)
    vector_receipts = {
        field: fingerprint([[p['id'], p['player_uuid'], w['gw'], w['scenarios'][field]]
                            for p in forecast['players'] for w in p['weeks']])
        for field in ('minutes', 'points')
    }
    weights_seen = []
    prepare = planner._prepare_local_candidates

    def observe_shortlist(meta, origin, gws, weights, *remaining):
        weights_seen.append(tuple(weights))
        return prepare(meta, origin, gws, weights, *remaining)

    with original_decision_clock(args.manager_runtime, clock), patch.object(planner, '_prepare_local_candidates', observe_shortlist):
        baseline, variant = adapter.plan_chip_free(args.manager_runtime, forecast, state, decision_at=clock)
        with adapter.scoring(args.manager_runtime, forecast):
            repeat = worker.run(forecast, state, snapshot_at=clock)
    assert before == fingerprint(forecast)
    assert baseline == repeat
    assert baseline['plan']['weights'] != variant['plan']['weights']
    assert baseline['plan']['path'] != variant['plan']['path']
    assert weights_seen[:6] == weights_seen[6:12] == weights_seen[12:18]
    assert baseline['manager_state_sha256'] == variant['manager_state_sha256']
    finance_checks = 0
    for price_paid in (40, 72, 90):
        for now_price in (39, 42, 73, 94):
            sale = min(now_price, price_paid) + max(0, now_price-price_paid)//2
            assert selling_price(price_paid, now_price) == sale
            finance_checks += 1
    for transfers in range(6):
        for free in range(6):
            paid = max(0, transfers-free)
            assert planner.transfer_penalties(free, transfers, 1) == (4*paid, paid)
            assert planner.next_free_transfers(free, transfers) == min(5, 1+max(0, free-transfers))
            finance_checks += 1

    # A resealed experimental forecast need not have valid alignment. Shift
    # only one player's paired samples; the price, scope and marginals survive.
    rotated = deepcopy(forecast)
    week = next(w for p in rotated['players'] for w in p['weeks'] if len(set(w['scenarios']['minutes'])) > 2)
    for key in ('points', 'minutes'):
        data = week['scenarios'][key]
        week['scenarios'][key] = data[1:] + data[:1]
    broken_digest = reject(lambda: adapter.verify_forecast(rotated))
    resealed_error = reject(lambda: adapter.verify_forecast(seal_forecast(rotated)))
    wrong_unit = deepcopy(forecast)
    wrong_unit['units'] = {'minutes': 'hours', 'price_tenths': 'EUR'}
    units_error = reject(lambda: adapter.verify_forecast(seal_forecast(wrong_unit)))
    fractional = deepcopy(forecast)
    week = next(w for p in fractional['players'] for w in p['weeks'] if len(set(w['scenarios']['minutes'])) > 2)
    week['scenarios']['minutes'] = [sample / 60 for sample in week['scenarios']['minutes']]
    fractional_error = reject(lambda: adapter.verify_forecast(seal_forecast(fractional)))
    comp = read(LAB / 'ts/composition-gw13.json')
    comp['operators'] = ['ts.unsupported@42.0.0']
    comp['component_parameters']['ts.b.v3']['rho'] = -2
    del comp['composition_sha256']
    comp['composition_sha256'] = fingerprint(comp)
    manifest_error = reject(lambda: adapter.registered_context(comp, forecast))
    missing_tc_error = reject(lambda: adapter.assess_tc(args.manager_runtime, forecast, b'', None, []))
    passed_deadline_error = reject(lambda: policy.validate_snapshot(forecast, state, forecast['origin_deadline']))

    class Interrupted(Exception):
        pass

    saved_aliases = (manager_job.run, manager_job.parse_state, optimize.plan_squad,
                     planner.plan_squad, planner._fast_manager_score, bb.evaluate_bench_boost)

    def interrupt_scoring():
        with policy.manager_snapshot_context(forecast, state, clock), preview_scoring(forecast):
            raise Interrupted()

    assert reject(interrupt_scoring, (Interrupted,)) == 'Interrupted'
    assert saved_aliases == (manager_job.run, manager_job.parse_state, optimize.plan_squad,
                             planner.plan_squad, planner._fast_manager_score, bb.evaluate_bench_boost)

    return {
        'ts_discount': {'unchanged_forecast_before_and_after': before, 'unchanged_draws': vector_receipts,
                        'same_manager': baseline['manager_state_sha256'], 'shortlist_suffixes': weights_seen[:6],
                        'reference_weights': baseline['plan']['weights'], 'variant_weights': variant['plan']['weights'],
                        'reference_path_sha256': fingerprint(baseline['plan']['path']),
                        'variant_path_sha256': fingerprint(variant['plan']['path']), 'exact_restoration': baseline == repeat},
        'input_negative_controls': {
            'mutation_under_original_digest': broken_digest,
            'resigned_misalignment_rejected': resealed_error is not None,
            'mislabeled_units_rejected': units_error is not None,
            'fractional_hours_values_rejected': fractional_error is not None,
            'unknown_operator_and_invalid_config_rejected': manifest_error is not None,
            'missing_tc': missing_tc_error, 'late_snapshot': passed_deadline_error,
        },
        'serial_interruption_aliases_restored': True,
        'economic_arithmetic_cases': finance_checks,
    }


def audit_database(args):
    import psycopg
    from model_lab.ts import adapter

    dsn = os.environ['FPL_TEST_POSTGRES_URL']
    connection_info = psycopg.conninfo.conninfo_to_dict(dsn)
    if connection_info.get('host') not in {'127.0.0.1', '::1', 'localhost'} or connection_info.get('hostaddr'):
        raise ValueError('Database probes require an explicit local disposable PostgreSQL')
    adapter.bind(args.manager_runtime)
    from service import neon_private_archive as archive

    def connect():
        return psycopg.connect(dsn)

    owner, other = token_hex(32), token_hex(32)
    schema = archive.initialize(connect)
    payload = {'operator': 'ts.audit.synthetic', 'version': '1', 'conf': {'rho': 0.6}, 'scope': 'synthetic audit'}
    tracks = ('production', 'observation', 'model_lab')
    stored = {}
    with archive.transaction(owner, connect) as cur:
        for track in tracks:
            stored[track] = archive.put(cur, owner, track, 'operator_version', payload)['record_id']
        conf = archive.put(cur, owner, 'model_lab', 'input_reference', {'configuration': payload['conf']})['record_id']
        comp = archive.put(cur, owner, 'model_lab', 'composition', {'operator': stored['model_lab'], 'configuration': conf})['record_id']
        exp = archive.put(cur, owner, 'model_lab', 'experiment', {'composition': comp})['record_id']
        result = archive.put(cur, owner, 'model_lab', 'evaluation', {'experiment': exp, 'value': 12})['record_id']
    with archive.transaction(owner, connect) as cur:
        assert archive.get(cur, owner, 'model_lab', 'operator_version', stored['model_lab']) == payload
        assert archive.get(cur, owner, 'model_lab', 'input_reference', conf) == {'configuration': payload['conf']}
        assert archive.get(cur, owner, 'model_lab', 'composition', comp) == {'operator': stored['model_lab'], 'configuration': conf}
        assert archive.get(cur, owner, 'model_lab', 'experiment', exp) == {'composition': comp}
        assert archive.get(cur, owner, 'model_lab', 'evaluation', result) == {'experiment': exp, 'value': 12}
        assert all(archive.get(cur, owner, 'model_lab', kind, record) is None for kind, record in [('evaluation', exp), ('composition', result)])
        assert all(archive.get(cur, owner, other_track, 'composition', comp) is None for other_track in tracks[:2])
        cur.execute('SELECT DISTINCT track FROM fpl_archive.records ORDER BY track')
        visible_owner_tracks = [row[0] for row in cur.fetchall()]
    with archive.transaction(other, connect) as cur:
        assert archive.get(cur, owner, 'model_lab', 'composition', comp) is None
        cur.execute('SELECT count(*) FROM fpl_archive.records')
        assert cur.fetchone() == (0,)

    def concurrent_retry(_):
        with archive.transaction(owner, connect) as cur:
            return archive.put(cur, owner, 'model_lab', 'evaluation', {'experiment': exp, 'value': 13})

    with ThreadPoolExecutor(max_workers=2) as pool:
        retries = list(pool.map(concurrent_retry, range(2)))
    assert retries[0]['record_id'] == retries[1]['record_id']
    assert sorted(item['inserted'] for item in retries) == [False, True]

    def conflict():
        with archive.transaction(owner, connect) as cur:
            archive.put(cur, owner, 'model_lab', 'evaluation', {'invalid': True}, record_id=result)

    def mutation(sql):
        with archive.transaction(owner, connect) as cur:
            cur.execute(sql)

    assert reject(conflict) == 'ValueError'
    assert reject(lambda: mutation('UPDATE fpl_archive.records SET payload=payload'), (psycopg.errors.InsufficientPrivilege,))
    assert reject(lambda: mutation('DELETE FROM fpl_archive.records'), (psycopg.errors.InsufficientPrivilege,))

    checksum_fault = token_hex(32)
    with archive.transaction(owner, connect) as cur:
        cur.execute('''INSERT INTO fpl_archive.records (owner_hash,track,kind,record_id,payload,payload_sha256)
                       VALUES (%s,'model_lab','evaluation',%s,%s,%s)''', (owner, checksum_fault, b'{}', '0'*64))
    with archive.transaction(owner, connect) as cur:
        assert reject(lambda: archive.get(cur, owner, 'model_lab', 'evaluation', checksum_fault)) == 'ValueError'

    rolled_back = token_hex(32)

    def abort():
        with archive.transaction(owner, connect) as cur:
            archive.put(cur, owner, 'model_lab', 'experiment', {'rollback': True}, record_id=rolled_back)
            raise ValueError('audit rollback')

    assert reject(abort) == 'ValueError'
    with archive.transaction(owner, connect) as cur:
        assert archive.get(cur, owner, 'model_lab', 'experiment', rolled_back) is None
        assert archive.put(cur, owner, 'model_lab', 'composition', {'operator': 'absent', 'configuration': 'absent'})['inserted']

    return {'migration': schema, 'environment': 'disposable PostgreSQL 17, original migration/service API',
            'roundtrip': ['operator_version', 'input_reference (configuration)', 'composition', 'experiment', 'evaluation'],
            'owner_isolated': True, 'application_track_routes_separate': True, 'same_owner_sql_visible_tracks': visible_owner_tracks,
            'append_only_client': True, 'same_id_conflict_rejected': True, 'concurrent_duplicate_insertions': 1,
            'read_checksum_failure_detected': True, 'database_can_store_invalid_checksum_via_insert': True,
            'absent_operator_and_configuration_references_accepted': True, 'rollback': True}


def audit_archive(args):
    from model_lab.pm.archive_input import verify

    manifest = read(args.release / 'manifest.json')
    publication = read(args.companion / 'publication.json')
    repo_meta = read(args.release_metadata)
    forecast = original_forecast(args.release)
    inventory = verify(args.inputs, manifest)
    assert inventory == read(LAB / 'pm/input-archive.json')
    assert {p['id'] for p in forecast['players']}
    by_file = {row['name']: row for row in repo_meta['assets']}
    for name, digest in manifest['files'].items():
        data = (args.release / name).read_bytes()
        assert sha256(data).hexdigest() == digest
        assert by_file[name]['digest'] == 'sha256:' + digest and by_file[name]['size'] == len(data)
        if name.endswith('.gz'):
            assert sha256(gzip.decompress(data)).hexdigest() == manifest['raw_sha256'][name[:-3]]
    manifest_digest = sha256((args.release / 'manifest.json').read_bytes()).hexdigest()
    assert by_file['manifest.json']['digest'] == 'sha256:' + manifest_digest
    assert set(publication['assets']) == set(by_file) - {'publication.json'}
    assert by_file['publication.json']['digest'] == 'sha256:' + sha256((args.companion / 'publication.json').read_bytes()).hexdigest()
    assert all(row['sha256'] == by_file[name]['digest'].removeprefix('sha256:') for name,row in publication['assets'].items())
    assert publication['release_id'] == repo_meta['id']
    predeadline = datetime.fromisoformat(manifest['data_cutoff']) < datetime.fromisoformat(publication['publication_at']) < datetime.fromisoformat(manifest['official_deadline'])
    assert predeadline and manifest['forecast_sha256'] == publication['forecast_sha256'] == forecast['forecast_sha256']
    input_meta = read(args.input_metadata)
    input_assets = {a['name']: a for a in input_meta['assets']}
    assert input_assets[args.inputs.name]['digest'] == 'sha256:' + inventory['sha256']
    input_receipt = args.inputs.with_name('input-manifest.json')
    assert read(input_receipt) == inventory
    assert input_assets[input_receipt.name]['digest'] == 'sha256:' + sha256(input_receipt.read_bytes()).hexdigest()
    import csv
    from io import StringIO

    bootstrap = json.loads(read_gzip(args.release, manifest, 'official-bootstrap.json'))
    official = {row['id']: row for row in bootstrap['elements']}
    players = {row['id']:row for row in forecast['players']}
    assert all((row['team_id'],row['position'],row['price_tenths']) ==
               (official[pid]['team'],official[pid]['element_type'],official[pid]['now_cost']) for pid,row in players.items())
    with zipfile.ZipFile(args.inputs) as archive:
        prepared = csv.DictReader(StringIO(gzip.decompress(archive.read('work/current-B-inputs/pm.csv.gz')).decode()))
        pm_identities = {(int(row['fpl_element']),row['player_uuid'],int(row['team_id'])) for row in prepared}
    assert all(pid in players and (players[pid]['player_uuid'],players[pid]['team_id']) == (uid,team)
               for pid,uid,team in pm_identities)
    source_at = {key:datetime.fromisoformat(value) for key,value in forecast['component_source_asof'].items()}
    assert max(source_at.values()) == datetime.fromisoformat(forecast['data_asof'])
    tc_candidates = [name for name in [*by_file, *inventory['files']] if 'tc_sample' in name.lower() or 'tc-sample' in name.lower() or 'tc_scenario' in name.lower() or 'tc-scenario' in name.lower()]
    return {'forecast_release_id': repo_meta['id'], 'input_release_id': input_meta['id'],
            'forecast_assets': len(by_file), 'archive_members': len(inventory['files']),
            'linked_input_assets': len(inventory['forecast_inputs']), 'input_sha256': inventory['sha256'],
            'forecast_sha256': forecast['forecast_sha256'], 'cutoff': manifest['data_cutoff'],
            'publication_receipt_at': publication['publication_at'], 'deadline': manifest['official_deadline'],
            'manifest_publication_at': manifest['publication_at'], 'predeadline': predeadline,
            'verified_forecast_bootstrap_player_rows': len(players),
            'verified_pm_player_team_identity_tuples': len(pm_identities),
            'component_source_asof': forecast['component_source_asof'],
            'tc_samples_candidates': tc_candidates, 'tc_receipt_present': bool(forecast.get('tc_scenarios')),
            'forecast_gws': forecast['gws'], 'draws': forecast['scenario_contract']['draws']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('probe', choices=('match', 'ts', 'database', 'archive'))
    for option in ('frozen', 'manager-runtime', 'release', 'inputs', 'companion', 'release-metadata', 'input-metadata', 'out'):
        parser.add_argument('--' + option, type=Path, required=option == 'out')
    args = parser.parse_args()
    probes = {'match': audit_match, 'ts': audit_ts, 'database': audit_database, 'archive': audit_archive}
    evidence = probes[args.probe](args)
    args.out.write_text(json.dumps(evidence, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
