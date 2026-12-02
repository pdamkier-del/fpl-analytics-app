"""Optional frozen-worktree tests, with no fetches or hidden state."""
from pathlib import Path
import os
import runpy

import pytest

from model_lab.catalog import load_public_library
from model_lab.mm.adapter import Scenario, assert_runtime, prepare_kernel

FROZEN = os.environ.get('FPL_FROZEN_MM')
MANAGER = os.environ.get('FPL_TS_RUNTIME')
pytestmark = pytest.mark.skipif(not FROZEN, reason='requires pristine pinned MM checkout')


@pytest.mark.skipif(not MANAGER, reason='requires the pinned TS checkout for the joint graph')
def test_catalogue_graph_closure_and_unknowns():
    catalogue = load_public_library(FROZEN, MANAGER)
    variables = {row['id']: row for row in catalogue['variables'] if 'mm' in row['model_groups']}
    assert len(variables) == 268
    assert 'pr9.p' in variables['minute_pmf']['indirect_dependencies']
    assert 'physical.starter_mixture' not in variables['minute_pmf']['indirect_dependencies']
    assert variables['unknown.provider_tackles_alias']['direct_dependencies'] is None
    assert variables['tactical.q']['mathematical_type'] != variables['physical.q']['mathematical_type']
    assert all(variables[f'{stage}.{key}']['unit'] for stage in ('pr8', 'pr9', 'joint', 'physical') for key in 'pqsc')


def test_physical_adapter_exact_moments_and_shared_pm_draws():
    root = assert_runtime(FROZEN)
    fixture = runpy.run_path(str(Path(root) / 'tests/test_physical_timeline.py'))['fixture']()
    from fpl_v1_1_model.experimental_physical_timeline import PhysicalKernel, physical_sampler
    from fpl_v1_1_model import joint_simulator
    from pm_preview_distributions import simulate_with_distributions

    scenario = Scenario.for_fixture_order('fixture-z', ['fixture-z', 'fixture-a'])
    assert scenario.ordinal == 1
    original = PhysicalKernel(fixture)
    adapted = prepare_kernel(root, fixture, {})
    assert original.moments == adapted.moments
    assert original.teams.keys() == adapted.teams.keys()
    for team in original.teams:
        assert original.teams[team]['weights'] == adapted.teams[team]['weights']

    def simulate(kernel):
        samples = []
        sample = kernel.sample

        def capture(rng):
            timeline = sample(rng)
            samples.append(timeline)
            return timeline

        kernel.sample = capture
        old_simulator = joint_simulator.simulate_match
        with physical_sampler(kernel):
            outputs = simulate_with_distributions(fixture, n=scenario.draws, seed=scenario.seed, include_samples=True)
        assert joint_simulator.simulate_match is old_simulator
        assert len(samples) == scenario.draws
        for uid, players in outputs.items():
            assert [draw[uid][0] for draw in samples] == players['scenarios']['minutes']
        return outputs, samples

    assert simulate(original) == simulate(adapted)


def test_reject_incompatible_rng():
    with pytest.raises(ValueError, match='Incompatible'):
        Scenario('fixture-a', 0, draws=70)
    with pytest.raises(ValueError, match='unique fixture order'):
        Scenario.for_fixture_order('fixture-a', ['fixture-a', 'fixture-a'])
