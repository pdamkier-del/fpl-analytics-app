"""Offline PM vFinal/B wrapper around the reviewed shared match event kernel."""
from pathlib import Path
from typing import Any, Mapping, TYPE_CHECKING
from unittest.mock import patch

from model_lab.mm.adapter import Scenario, assert_runtime, run_shared_match_batch

if TYPE_CHECKING:
    from fpl_v1_1_model.joint_simulator import MatchSimInput, PlayerSimResult

MinuteTimeline = Mapping[str, tuple[int, int, int]]


def score_shared_draw(match: 'MatchSimInput', rng: Any, timeline: MinuteTimeline, *, trace=None, kernel=None) -> 'Mapping[str, PlayerSimResult]':
    """Use the exact MM timeline and the same advancing fixture RNG for one PM draw."""
    from fpl_v1_1_model import b_event_simulator
    if timeline is None or not (match.experimental_joint_goalkeepers and match.experimental_mean_preserving_minutes
                               and match.experimental_conditional_penalties):
        raise ValueError('PM vFinal/B requires the original shared MM timeline and event configuration')
    execute = b_event_simulator.simulate_match if kernel is None else kernel
    return execute(match, rng, trace=trace, timeline=timeline)


def run_shared_point_batch(root: Path, frame, predicted, observations, scenario_ids: list[Scenario], **configuration):
    """Compose PM with MM's original runner and preserve the draw ordering."""
    assert_runtime(root)
    from fpl_v1_1_model import b_event_simulator

    event_kernel = b_event_simulator.simulate_match

    def score(match, rng, *, trace=None, timeline=None):
        return score_shared_draw(match, rng, timeline, trace=trace, kernel=event_kernel)

    # The frozen offline runner already serializes attachment of its physical
    # sampler and conserved event context. This wrapper is scoped to that call.
    with patch.object(b_event_simulator, 'simulate_match', score):
        return run_shared_match_batch(root, frame, predicted, observations, scenario_ids, **configuration)
