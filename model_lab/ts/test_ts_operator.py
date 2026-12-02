"""Contracts for source coverage, original scenarios and private registry reuse."""
from collections import Counter
import gzip
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import token_hex

import pytest

from model_lab.catalog import load_public_library
from model_lab.mm.adapter import fingerprint
from model_lab.mm.conformance import read_gzip
from model_lab.ts import adapter
from model_lab.ts.replay import original_decision_clock, synthetic_manager

MANAGER_ROOT = os.environ.get('FPL_TS_RUNTIME')
FROZEN = os.environ.get('FPL_FROZEN_MM')
RELEASE = os.environ.get('FPL_MODEL_LAB_FORECAST_RELEASE')
pytestmark = pytest.mark.skipif(not MANAGER_ROOT, reason='requires the pinned B manager checkout')


@pytest.fixture
def forecast():
    if not RELEASE:
        pytest.skip('requires the permanent original forecast Release')
    release = Path(RELEASE)
    manifest = json.loads((release / 'manifest.json').read_bytes())
    return json.loads(read_gzip(release, manifest, 'forecast.json'))


@pytest.mark.skipif(not FROZEN, reason='requires the pinned MM/PM checkout for the joint graph')
def test_original_inventory_has_an_anchored_dag_without_future_labels():
    library = load_public_library(FROZEN, MANAGER_ROOT)
    variables = {row['id']: row for row in library['variables']}
    ts_fields = [row for row in variables.values() if 'ts' in row['model_groups']]
    assert len(ts_fields) == library['statistics']['by_model']['ts'] > 160
    assert all(v['direct_dependencies'] is not None for v in ts_fields if v['status'] == 'source_verified')
    assert variables['ts.tc.active_archive_input']['direct_dependencies'] is None
    decision = variables['ts.recommended_action']
    assert {'weekly.points', 'weekly.minutes', 'pm.scenarios', 'timeline', 'ts.shortlist_weights',
            'ts.weights_v41'} <= set(decision['indirect_dependencies'])
    assert not any(x.startswith('ts.actual.') for x in decision['indirect_dependencies'])
    assert variables['ts.actual.autosubs']['lifecycle'] == 'legacy_diagnostic'
    assert variables['ts.autosub.valid']['lifecycle'] == 'active'
    assert variables['weekly.points']['source']['file'] == 'scripts/run_joint_gk_preview.py'
    assert len(library['operators'][-1]['components']) == 11


def test_archived_config_identity_and_tc_gate(forecast):
    adapter.bind(MANAGER_ROOT)
    adapter.verify_forecast(forecast)
    from dataclasses import asdict
    from run_joint_fh_wc_stopping_replay import cfg
    from fpl_xpts.chip_planner import TCV2Config
    from fpl_xpts.optimize import POSITION_COUNTS, START_MIN, START_MAX

    composition = json.loads(Path(__file__).with_name('composition-gw13.json').read_bytes())
    adapter.registered_context(composition, forecast)
    assert json.loads(json.dumps(asdict(cfg()))) == composition['configuration']
    assert len(TCV2Config().reliability_curve) == 18
    assert POSITION_COUNTS == {'GKP': 2, 'DEF': 5, 'MID': 5, 'FWD': 3}
    assert START_MIN == {'GKP': 1, 'DEF': 3, 'MID': 2, 'FWD': 1}
    assert START_MAX == {'GKP': 1, 'DEF': 5, 'MID': 5, 'FWD': 3}
    with pytest.raises(ValueError, match='original full-half'):
        adapter.assess_tc(MANAGER_ROOT, forecast, b'', None, [])
    week = next(w for p in forecast['players'] for w in p['weeks'] if len(set(w['scenarios']['points'])) > 1)
    week['scenarios']['points'] = list(reversed(week['scenarios']['points']))
    with pytest.raises(ValueError):
        adapter.verify_forecast(forecast)


def test_original_deadline_clock_is_scoped(forecast):
    adapter.bind(MANAGER_ROOT)
    import pandas as pd
    import run_live_locked_ts

    with original_decision_clock(MANAGER_ROOT, forecast['data_asof']):
        assert run_live_locked_ts.pd.Timestamp.now(tz='UTC') == pd.Timestamp(forecast['data_asof'])
        assert run_live_locked_ts.pd.DataFrame is pd.DataFrame
    assert run_live_locked_ts.pd is pd


def test_legacy_settlement_with_verified_real_player_outcomes():
    adapter.bind(MANAGER_ROOT)
    import pandas as pd
    from fpl_xpts.season_replay import actual_team_points
    from run_horizon_policy_comparison import actual_gw, gw_meta

    archive = Path(MANAGER_ROOT) / 'analysis/results/legacy-season-technical-replay-v1'
    manifest = json.loads((archive / 'runtime_input_manifest.json').read_bytes())
    entry = next(row for row in manifest if row['runtime_path'].endswith('merged_gw.csv'))
    parts = [(archive / part['path']).read_bytes() for part in entry['parts']]
    assert [sha256(part).hexdigest() for part in parts] == [part['sha256'] for part in entry['parts']]
    raw = gzip.decompress(b''.join(parts))
    assert sha256(raw).hexdigest() == entry['sha256']
    history = pd.read_csv(BytesIO(raw), low_memory=False)
    gw = 13
    metadata, truth = gw_meta(history, {}, gw), actual_gw(history, gw)

    selected, counts = [], Counter()
    for position, limit, starters in (('GKP', 2, 1), ('DEF', 5, 3), ('MID', 5, 4), ('FWD', 3, 3)):
        for player in metadata[metadata.position.eq(position)].sort_values('id').itertuples():
            if not limit:
                break
            if counts[player.team] >= 3:
                continue
            role = 'XI' if starters else ('GK bench' if position == 'GKP' else 'Bench')
            selected.append(dict(id=player.id, position=position, role=role))
            counts[player.team] += 1
            limit -= 1
            starters = max(0, starters-1)
        assert not limit
    starters = [row for row in selected if row['role'] == 'XI']
    starters[1]['role'], starters[2]['role'] = 'C', 'VC'
    for order, row in enumerate((row for row in selected if row['role'] == 'Bench'), 1):
        row['role'] = f'Bench {order}'
    lineup = pd.DataFrame(selected)
    for chip in (None, 'bench_boost', 'triple_captain'):
        gross, subs = actual_team_points(lineup, truth, chip, 0)
        assert adapter.settled_points(MANAGER_ROOT, lineup, truth, chip, 4) == (gross - 4, subs)


def test_private_composition_uses_existing_routed_registry(forecast):
    connection_url = os.environ.get('FPL_TEST_POSTGRES_URL')
    if not connection_url:
        pytest.skip('requires a disposable PostgreSQL')
    import psycopg

    adapter.bind(MANAGER_ROOT)
    from service import neon_private_archive as archive
    comp = json.loads(Path(__file__).with_name('composition-gw13.json').read_bytes())
    synthetic_state = synthetic_manager(forecast)
    assert comp['external_inputs']['manager']['sha256'] == fingerprint(synthetic_state)
    asof = synthetic_state['observed_at']
    owner, other = token_hex(32), token_hex(32)

    def db():
        return psycopg.connect(connection_url)

    assert archive.initialize(db)
    with pytest.raises(ValueError, match='authorized manager'):
        adapter.store_private_composition(MANAGER_ROOT, owner, comp, forecast, synthetic_state,
                                          decision_at=asof, connection=db)
    test_state = dict(synthetic_state, validation_only=False, source='test of authorized input on disposable DB')
    receipt = adapter.store_private_composition(MANAGER_ROOT, owner, comp, forecast, test_state,
                                                decision_at=asof, evaluation={'test': True}, connection=db)
    duplicate = adapter.store_private_composition(MANAGER_ROOT, owner, comp, forecast, test_state,
                                                  decision_at=asof, evaluation={'test': True}, connection=db)
    assert receipt['inserted'] and not duplicate['inserted']
    assert receipt['record_id'] == duplicate['record_id']
    with archive.transaction(owner, db) as cur:
        private = archive.get(cur, owner, 'model_lab', 'composition', receipt['record_id'])
        state_ref = private['external_inputs']['manager']['record_id']
        assert 'squad' not in private
        assert archive.get(cur, owner, 'model_lab', 'manager_state', state_ref) == {
            key: value for key, value in test_state.items() if key != 'validation_only'
        }
        assert archive.get(cur, owner, 'production', 'composition', receipt['record_id']) is None
    with archive.transaction(other, db) as cur:
        assert archive.get(cur, owner, 'model_lab', 'composition', receipt['record_id']) is None
        assert archive.get(cur, owner, 'model_lab', 'manager_state', state_ref) is None
