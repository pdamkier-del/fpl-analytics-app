"""Offline entry points for the live B manager's original transfer and chip code."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import subprocess
import sys
from threading import RLock

REVISION = '5984798ac567340f9693c489c24b08f7f0e7d26a'
MODULES = ('service', 'b_preview_ts', 'b_snapshot_policy',
           'b_chain_contract', 'run_live_locked_ts', 'fpl_xpts', 'fpl_v1_1_model')
_LOCK = RLock()


def check_checkout(root):
    root = Path(root).resolve()

    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()

    if git('rev-parse', 'HEAD') != REVISION or git('status', '--porcelain', '--untracked-files=all',
                                                 '--', 'src', 'scripts', 'service', 'model'):
        raise ValueError('A clean checkout of the pinned B manager is required')
    return root


def assert_runtime(root):
    root = check_checkout(root)
    for name, module in tuple(sys.modules.items()):
        if module is not None and any(name == prefix or name.startswith(prefix + '.') for prefix in MODULES):
            origins = [module.__file__] if getattr(module, '__file__', None) else list(getattr(module, '__path__', ()))
            if not origins or not Path(origins[0]).resolve().is_relative_to(root):
                raise ValueError('B manager module loaded from a different checkout: ' + name)
    return root


def bind(root):
    root = assert_runtime(root)
    for path in (root, root / 'src', root / 'scripts'):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))


def verify_forecast(forecast):
    from b_chain_contract import validate_forecast
    from fpl_v1_1_model.forecast_snapshot import forecast_digest

    validate_forecast(forecast)
    if (forecast_digest(forecast) != forecast.get('forecast_sha256')
            or forecast['scenario_contract']['draws'] != 400
            or len({p['id'] for p in forecast['players']}) != len(forecast['players'])
            or len({p['player_uuid'] for p in forecast['players']}) != len(forecast['players'])):
        raise ValueError('B forecast identity or player/scenario mapping mismatch')


def score_shared(root, forecast, squad_ids, gw):
    bind(root)
    verify_forecast(forecast)
    from b_preview_ts import ScenarioScorer
    from fpl_xpts.season_replay import valid_squad
    from run_live_locked_ts import project

    ids = tuple(sorted(squad_ids))
    metadata, _ = project(forecast)
    if len(ids) != 15 or not valid_squad(metadata, ids):
        raise ValueError('A legal 15-player forecast squad is required')
    return ScenarioScorer(forecast).decision(gw, ids)


@contextmanager
def scoring(root, forecast):
    """The original B scoring context patches process-local aliases."""
    bind(root)
    verify_forecast(forecast)
    from b_preview_ts import preview_scoring

    with _LOCK, preview_scoring(forecast) as scorer:
        yield scorer


def recommend(root, forecast, manager, *, decision_at=None):
    bind(root)
    verify_forecast(forecast)
    from service.preview_manager_job import calculate

    with _LOCK:
        return calculate(forecast, manager, snapshot_at=decision_at)


def assess_tc(root, forecast, compressed_samples, receipt, eligible_current_ids):
    """TC uses separately verified original full-half samples."""
    from hashlib import sha256
    from io import BytesIO

    bind(root)
    verify_forecast(forecast)
    checksums = forecast.get('checksums')
    if (not isinstance(receipt, dict) or not checksums or receipt != forecast.get('tc_scenarios')
            or receipt.get('ordinary_six_gw_checksums') != checksums
            or receipt.get('cutoff') != forecast['data_asof']
            or receipt.get('samples_sha256') != sha256(compressed_samples).hexdigest()
            or receipt.get('future_schedule_source') != 'OFFICIAL_FPL_SNAPSHOT_AT_ORIGIN_CUTOFF'):
        raise ValueError('Missing or incompatible original full-half TC receipt')

    import pandas as pd
    from fpl_xpts.tc_chip_bridge import tc_v2_opportunity

    gw = min(forecast['gws'])
    samples = pd.read_csv(BytesIO(compressed_samples), compression='gzip')
    if set(samples.gw.unique()) != set(range(gw, (19 if gw <= 19 else 38) + 1)):
        raise ValueError('Incomplete original full-half TC sample coverage')
    return tc_v2_opportunity(samples, gw, eligible_current_ids=eligible_current_ids)


def settled_points(root, lineup, outcome, chip, hits):
    bind(root)
    from fpl_xpts.season_replay import actual_team_points

    return actual_team_points(lineup, outcome, chip, hits)


def apply_squad(root, state, selected, metadata):
    """Delegate the same state change used by TS/WC; FT belongs to the policy."""
    bind(root)
    from fpl_xpts.season_replay import valid_squad
    from fpl_xpts.transfer_planner import _apply_selected_squad

    selected = set(selected)
    if not valid_squad(metadata, state.squad) or not valid_squad(metadata, selected):
        raise ValueError('A legal starting and selected squad is required')
    return _apply_selected_squad(state, selected, metadata)


def registered_context(comp, forecast):
    from model_lab.mm.adapter import fingerprint

    if (comp.get('schema') != 'fpl.model-lab.composition/2.0'
            or comp.get('track') != 'model_lab' or comp.get('manager_source') != REVISION
            or comp['forecast_sha256'] != forecast['forecast_sha256']
            or datetime.fromisoformat(comp['information_cutoff']) != datetime.fromisoformat(forecast['data_asof'])
            or comp['scenario_configuration'] != forecast['scenario_contract']
            or comp['composition_sha256'] != fingerprint({k: v for k, v in comp.items() if k != 'composition_sha256'})):
        raise ValueError('Incompatible registered TS composition')


def plan_chip_free(root, forecast, manager, *, decision_at):
    """Return both complete chip-free policies using the same original scorer."""
    bind(root)
    from b_snapshot_policy import validate_snapshot
    from run_live_locked_ts import run
    from service.preview_manager_job import research_plan

    with scoring(root, forecast):
        validate_snapshot(forecast, manager, decision_at)
        baseline = run(forecast, manager, snapshot_at=decision_at)
        alternative = research_plan(forecast, manager, decision_at, baseline)
        return baseline, alternative


def store_private_composition(root, owner, composition, forecast, manager_state, *,
                              decision_at, evaluation=None, connection=None):
    """Store authorized references and evaluation in the existing owner-isolated registry."""
    bind(root)
    verify_forecast(forecast)
    registered_context(composition, forecast)
    from service import neon_private_archive as archive
    from b_snapshot_policy import validate_snapshot
    from run_live_locked_ts import parse_state, project
    from model_lab.mm.adapter import fingerprint

    if not manager_state or manager_state.get('validation_only'):
        raise ValueError('An authorized manager state is required for private research storage')
    validate_snapshot(forecast, manager_state, decision_at)
    meta, _ = project(forecast)
    parse_state(manager_state, meta, min(forecast['gws']), decision_at)
    fields = ('season', 'gw', 'observed_at', 'source', 'bank_tenths', 'free_transfers', 'chips_used')
    verified_state = {field: manager_state[field] for field in fields}
    verified_state['squad'] = [{key: row[key] for key in ('id', 'purchase_price_tenths')}
                               for row in manager_state['squad']]
    connect = connection or archive.connect
    with archive.transaction(owner, connect) as cur:
        state = archive.put(cur, owner, 'model_lab', 'manager_state', verified_state)
        identity = {k: v for k, v in composition.items() if k != 'composition_sha256'}
        inputs = dict(identity['external_inputs'])
        inputs['manager'] = {'type': 'owner-isolated ReplayState reference', 'record_id': state['record_id']}
        inputs['decision_at'] = {'type': 'UTC snapshot decision timestamp', 'value': decision_at}
        identity['external_inputs'] = inputs
        identity['composition_sha256'] = fingerprint(identity)
        record = archive.put(cur, owner, 'model_lab', 'composition', identity)
        if evaluation is not None:
            archive.put(cur, owner, 'model_lab', 'evaluation', {
                'composition_ref': record['record_id'], 'result': evaluation,
            })
    return record
