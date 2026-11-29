"""Validate the joint library and test PM on the existing frozen test fixture."""
from dataclasses import replace
from pathlib import Path
import os
import runpy

import pytest

from model_lab.catalog import load_public_library
from model_lab.mm.adapter import assert_runtime
from model_lab.pm.adapter import score_shared_draw
from model_lab.pm.archive_input import verify

FROZEN = os.environ.get('FPL_FROZEN_MM')
MANAGER = os.environ.get('FPL_TS_RUNTIME')
pytestmark = pytest.mark.skipif(not FROZEN, reason='requires pristine pinned MM checkout')


@pytest.mark.skipif(not MANAGER, reason='requires the pinned TS checkout for the joint graph')
def test_shared_graph_owns_each_definition_once():
    library = load_public_library(FROZEN, MANAGER)
    variables = {row['id']: row for row in library['variables']}
    assert len(variables) == library['statistics']['variables']
    assert library['statistics']['by_model']['pm'] > 274
    assert library['statistics']['by_model']['mm'] == 268
    assert len({v['id'] for v in variables.values() if v['shared']}) == 82
    assert {'mm', 'pm'} <= variables['perf_last_rating_proxy']['model_groups'].keys()
    assert variables['role.q_slow']['id'] != variables['tactical.q']['id']
    assert variables['pm.control.expected_minutes']['id'] != variables['xmins']['id']
    assert 'timeline' in variables['pm.scenarios']['indirect_dependencies'] or any(
        d['id'] == 'timeline' for d in variables['pm.scenarios']['direct_dependencies'])
    assert {'pm', 'ts'} <= variables['weekly.points']['model_groups'].keys()
    assert any(p['source'] for p in library['parameters'] if p['model'] == 'pm')
    assert variables['pm.unknown.dismissal_transition']['direct_dependencies'] is None


def test_pm_uses_exact_joint_minute_timeline_and_rng():
    root = assert_runtime(FROZEN)
    from fpl_v1_1_model import b_event_simulator
    from fpl_v1_1_model.experimental_physical_timeline import PhysicalKernel
    import numpy as np

    test_match = runpy.run_path(str(Path(root) / 'tests/test_physical_timeline.py'))['fixture']()
    players = tuple(replace(p, goal_weight=1., assist_weight=1.) for p in test_match.players)
    match = replace(test_match, players=players, experimental_conditional_penalties=True)
    mm = PhysicalKernel(match)
    a, b = np.random.default_rng(311), np.random.default_rng(311)
    for _ in range(30):
        timeline = mm.sample(a)
        assert timeline == mm.sample(b)
        raw, adapted = {}, {}
        assert b_event_simulator.simulate_match(match, a, trace=raw, timeline=timeline) == score_shared_draw(
            match, b, timeline, trace=adapted)
        assert raw == adapted
    with pytest.raises(ValueError, match='requires the original'):
        score_shared_draw(match, b, None)


def test_archive_guard_rejects_modified_zip(tmp_path):
    path = tmp_path / 'invalid.zip'
    path.write_bytes(b'not the original')
    with pytest.raises(ValueError, match='checksum differs'):
        verify(path, {})
