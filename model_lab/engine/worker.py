"""Fresh-process entry point for the pinned numerical code. JSON in and out."""
from contextlib import redirect_stdout
from dataclasses import asdict, replace
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from model_lab.engine.archive import LAB, Original, RuntimePaths, read
from model_lab.engine.contracts import (BASE_SEED, DRAWS, REFERENCE_RNG, canonical, digest, keys, require,
                                        validate_event_times, validate_intervals, validate_manager)
from model_lab.engine.operators import MATCH, PLAN, PM_REFERENCE, TS_REFERENCE, WEIGHTED_PLAN, configuration


def original_match(original, config):
    paths = original.paths
    original.verify_prepared()
    from model_lab.mm.adapter import Scenario, assert_runtime
    from model_lab.mm.replay import recover_prepared
    from model_lab.pm.adapter import run_shared_point_batch

    assert_runtime(paths.frozen)
    import b_chain_contract
    from fpl_v1_1_model import b_event_simulator
    from fpl_v1_1_model.experimental_physical_timeline import PhysicalKernel

    *_, frame, pred, _adapter_frame, _adapter_pred, obs, shared = recover_prepared(
        paths.frozen,paths.origin,paths.companion,paths.release)
    fixture_id = config['fixture_uuid']
    frame_ids = sorted(frame.fixture_uuid.unique())
    require(frame_ids == list(original.fixtures), 'Prepared fixture ordinals differ from release')
    selection = frame[frame.fixture_uuid == fixture_id]
    require(set(selection.player_uuid) == original.rosters[fixture_id], 'Prepared fixture players differ')
    scenario = Scenario.for_fixture_order(fixture_id, frame_ids)
    override = config['mm_override']
    prepare_match = b_chain_contract.prepare_match

    def prepared(match, catalogue):
        revised = prepare_match(match,catalogue)
        if override:
            uid = override['player_uuid']
            require(any(p.player_id == uid and not p.is_keeper for p in revised.players), 'Unknown MM player in prepared fixture')
            return replace(revised, players=tuple(replace(p,start_minutes_mean=override['start_minutes_mean'])
                                                   if p.player_id == uid else p for p in revised.players))
        return revised

    timelines, events, bonus_bps = sha256(), sha256(), sha256()
    draw_count = 0
    original_sample = PhysicalKernel.sample
    simulate = b_event_simulator.simulate_match

    def sample(kernel, rng):
        timeline = original_sample(kernel,rng)
        validate_intervals(timeline,kernel.input)
        timelines.update(canonical(timeline))
        return timeline

    def observe(match, rng, *, trace=None, timeline=None):
        nonlocal draw_count
        require(timeline is not None, 'PM requires a typed MM timeline')
        receipt = trace if trace is not None else {}
        result = simulate(match,rng,trace=receipt,timeline=timeline)
        validate_event_times(receipt['events'],match)
        events.update(canonical([asdict(event) for event in receipt['events']]))
        bonus_bps.update(canonical([(p.player_id,result[p.player_id].bps,result[p.player_id].bonus) for p in match.players]))
        draw_count += 1
        return result

    # The frozen interleaving stays inside this process. The hooks neither draw
    # random numbers nor split the MM/PM stream into separate simulations.
    with (patch.object(b_chain_contract,'prepare_match',prepared),
          patch.object(PhysicalKernel,'sample',sample),
          patch.object(b_event_simulator,'simulate_match',observe)):
        scores, moments, _, _ = run_shared_point_batch(paths.frozen,selection,pred,obs,[scenario],**shared)
    require(draw_count == DRAWS and scenario.seed == BASE_SEED+config['ordinal'], 'Incomplete coupled draw sequence')
    rows = []
    for row in sorted(scores.itertuples(), key=lambda item: item.player_uuid):
        uid = row.player_uuid
        mins = row.scenarios['minutes']
        points = [p + config['appearance_bonus']*int(m > 0) for m,p in zip(mins,row.scenarios['points'],strict=True)]
        mm = moments[fixture_id,uid]
        rows.append({'player_uuid':uid,'club_id':original.players[uid][1],'minute':mins,'point':points,
                     'analytic_minute':float(mm['x']),'p_play':float(mm['p_play'])})
    out = {'fixture_uuid':fixture_id,'ordinal':scenario.ordinal,'gameweek':original.weeks[fixture_id],
           'season':original.season,'cutoff':original.cutoff,'original_forecast_sha256':original.sha,
           'rng_profile':REFERENCE_RNG,'override':override,'appearance_bonus':config['appearance_bonus'],
           'timeline_sha256':timelines.hexdigest(),'events_sha256':events.hexdigest(),
           'bonus_bps_sha256':bonus_bps.hexdigest(),'players':rows}
    original.validate_fixture_sample(out)
    return out


def plan(original, config, payload):
    keys(payload, ('forecast','state','decision_at'), 'TS input')
    forecast, state, clock = payload['forecast'], payload['state'], payload['decision_at']
    original.validate_weekly(forecast)
    validate_manager(state,forecast,clock)
    from model_lab.ts.adapter import bind, scoring
    from model_lab.ts.replay import original_decision_clock
    bind(original.paths.manager)
    from run_live_locked_ts import run
    from service.preview_manager_job import research_plan
    from service.private_ts_validation import lineup

    with original_decision_clock(original.paths.manager,clock), scoring(original.paths.manager, forecast):
        if 'function' in config:
            recommendation = weighted_plan(config,forecast,state,clock)
        else:
            control = run(forecast,state,snapshot_at=clock)
            recommendation = control if config['rho'] == .6 else research_plan(forecast,state,clock,control)
    nominated = set(lineup(recommendation['lineup'], {row['id']:row for row in forecast['players']}))
    first = recommendation['plan']['path'][0]
    require(nominated == (({p['id'] for p in state['squad']}-set(first['outgoing'])) | set(first['incoming'])),
            'Nomination does not belong to the first recommendation')
    return recommendation


def weighted_plan(config, forecast, raw, clock):
    from b_snapshot_policy import validate_snapshot
    from fpl_xpts import optimize, transfer_planner
    from run_joint_fh_wc_stopping_replay import cfg
    from run_live_locked_ts import parse_state, project
    from model_lab.engine.ts_weight_adapter import plan_weighted
    from model_lab.engine.weight_expression import compile_weights

    validate_snapshot(forecast,raw,clock)
    meta, origin = project(forecast)
    gw = forecast['gws'][0]
    state = parse_state(raw,meta,gw,clock)
    compiled = compile_weights(config['function'])
    trace = []
    planned = plan_weighted(transfer_planner,state,meta,origin,gw,cfg(),compiled['weights'],forecast['gws'],
                            prepared_trace=trace)
    after = transfer_planner.clone_state(state)
    transfers = transfer_planner.execute_first_action(after,planned,meta)
    lineup = optimize.plan_squad(origin,list(after.squad),gw)
    return {'schema':WEIGHTED_PLAN,'status':'complete','chips_enabled':False,'shortlist_rho':.6,
            'function_id':compiled['sha256'],'shortlist':trace,'forecast_sha256':forecast['forecast_sha256'],
            'manager_state_sha256':digest(raw),'gw':gw,'plan':asdict(planned),'transfers':transfers,
            'lineup':json.loads(lineup.rows.to_json(orient='records'))}


def pm_reference(original, config, payload):
    original.verify_prepared()
    from model_lab.pm.replay import run
    paths = original.paths
    return run(paths.frozen,paths.origin,paths.companion,paths.release)


def ts_reference(original, config, payload):
    original.verify_prepared()
    from model_lab.ts.replay import compare, synthetic_manager
    forecast = original.forecast
    receipt = compare(original.paths.manager,forecast,synthetic_manager(forecast))
    receipt['input_archive_sha256'] = read(LAB/'pm/input-archive.json')['sha256']
    receipt['release_revision'] = read(original.paths.release/'manifest.json')['revision_id']
    return receipt


CALLS = {MATCH:lambda archive, config, payload: original_match(archive,config), PLAN:plan, WEIGHTED_PLAN:plan,
         PM_REFERENCE:pm_reference, TS_REFERENCE:ts_reference}


def main():
    request = json.load(sys.stdin)
    keys(request, ('operator','config','payload','paths'), 'worker request')
    with redirect_stdout(sys.stderr):
        original = Original(RuntimePaths.from_document(request['paths']))
        call = CALLS.get(request['operator'])
        require(call is not None, 'Unknown worker operation')
        config = configuration(request['operator'],request['config'],original)
        result = call(original,config,request['payload'])
    sys.stdout.buffer.write(canonical(result))


if __name__ == '__main__':
    main()
