"""Read-only MM B contract at the reviewed fixture/sampling boundary."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

CATALOG = Path(__file__).with_name('catalog.json')
OPERATOR = Path(__file__).with_name('operator.json')
CONFIG = json.loads(OPERATOR.read_text())
REVISION = CONFIG['source_revision']
IDENTITY = CONFIG['id'] + '@' + CONFIG['version']
SHA = re.compile(r'[0-9a-f]{64}')
VERSION = 'B-MM-PM-TS-v1'
SCENARIOS = 'shared-PM-match-draws-v1'


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Scenario:
    """Original match offset, preserved even when replaying a subset of fixtures."""
    fixture_id: str
    ordinal: int
    draws: int = 400
    base_seed: int = 93000000
    version: str = SCENARIOS

    def __post_init__(self):
        if (not isinstance(self.fixture_id, str) or not self.fixture_id or type(self.ordinal) is not int
                or self.ordinal < 0 or self.draws != 400 or self.base_seed != 93000000 or self.version != SCENARIOS):
            raise ValueError('Incompatible B shared scenario identity')

    @classmethod
    def for_fixture_order(cls, fixture_id, published_fixture_ids):
        ids = sorted(published_fixture_ids)
        if len(ids) != len(set(ids)) or fixture_id not in ids:
            raise ValueError('Original unique fixture order is required')
        return cls(fixture_id, ids.index(fixture_id))

    @property
    def seed(self):
        return self.base_seed + self.ordinal


def check_checkout(root):
    root = Path(root).resolve()
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()
    if git('rev-parse', 'HEAD') != REVISION or git('status', '--porcelain', '--untracked-files=all', '--', 'src', 'scripts', 'model'):
        raise ValueError('A pristine checkout of the frozen numerical revision is required')
    return root


def assert_runtime(root):
    # Numerical dependencies are loaded from an explicitly selected clean git checkout.
    root = check_checkout(root)
    for module in ('fpl_v1_1_model', 'run_joint_gk_preview', 'b_chain_contract', 'gk_joint_bridge'):
        loaded = sys.modules.get(module)
        if loaded is not None:
            file = getattr(loaded, '__file__', None)
            locations = [file] if file else list(getattr(loaded, '__path__', ()))
            if not locations or any(not Path(location).resolve().is_relative_to(root) for location in locations):
                raise ValueError('Runtime module is already loaded from another checkout: ' + module)
    for directory in ('scripts', 'src'):
        location = str(root / directory)
        if location not in sys.path:
            sys.path.insert(0, location)
    return root


def composition(forecast, archive_revision):
    """Identify the operator and exact original public model input/configuration."""
    if (forecast.get('model') != VERSION or forecast.get('scenario_contract', {}).get('version') != SCENARIOS
            or forecast['scenario_contract'].get('draws') != 400):
        raise ValueError('Incompatible MM/PM scenario contract')
    if not SHA.fullmatch(forecast.get('forecast_sha256', '')) or not SHA.fullmatch(archive_revision):
        raise ValueError('Missing forecast/archive identity')
    cutoff = datetime.fromisoformat(forecast['data_asof'].replace('Z', '+00:00'))
    if cutoff.tzinfo is None:
        raise ValueError('A timezone-aware information cutoff is required')
    source_hashes = forecast['code_sha256']
    input_hashes = forecast['input_sha256']
    if not all(hashes and all(isinstance(value, str) and SHA.fullmatch(value) for value in hashes.values())
               for hashes in (source_hashes, input_hashes)):
        raise ValueError('Incomplete original checksum identity')
    cat = json.loads(CATALOG.read_text())
    values = dict(designs=cat['designs'], physical=cat['physical'])
    document = dict(schema=CONFIG['composition']['schema'], operators=[IDENTITY], track='model_lab',
                    model_source=REVISION, source_hashes=source_hashes, input_hashes=input_hashes,
                    configuration_sha256=fingerprint(values), information_cutoff=cutoff.isoformat(),
                    scenario_configuration=forecast['scenario_contract'], forecast_sha256=forecast['forecast_sha256'],
                    archive_revision=archive_revision,
                    rng=dict(algorithm='numpy.default_rng', fixture_base_seed=93000000,
                             fixture_order='sorted_fixture_uuid', draw_order='sequential_rng_per_fixture',
                             draws=400, sobol_seed=20261024, sobol_states=128))
    document['composition_sha256'] = fingerprint(document)
    return document


def prepare_kernel(root, prepared_fixture, joint_role_distributions):
    """Wrap the exact normal-timeline operator on the original prepared input.

    The caller supplies the same fully prepared MatchSimInput as the frozen
    simulator and its original joint role distribution (an empty mapping means
    its reviewed fallback). No resampling or marginal reconstruction occurs.
    """
    assert_runtime(root)
    from fpl_v1_1_model.experimental_physical_timeline import PhysicalKernel
    from fpl_v1_1_model.fixture_input import PreparedFixture
    proposed = prepared_fixture.model_input if isinstance(prepared_fixture, PreparedFixture) else prepared_fixture
    return PhysicalKernel(proposed, joint_role_distributions)


def prepare_origin(root, history, target, provenance, keeper_bootstrap, pm_fixture_data):
    """Wrap PR9 and its original bridges on the upstream as-issued inputs."""
    assert_runtime(root)
    from gk_solo_role import mark_horizon_absences
    from mm_candidate_forecast import infer_B
    from mm_locked_bridge import attach_mm

    minutes, fit = infer_B(history, target, provenance)
    minutes = mark_horizon_absences(minutes, keeper_bootstrap)
    return attach_mm(pm_fixture_data, minutes), minutes, fit


def run_shared_match_batch(root, frame, predicted, observations, scenario_ids, *, season,
                           incomplete_teams, role_policy, catalogue, assignment_history,
                           assignment_strength, ordinary_goal_weights):
    """Delegate the original combined MM/PM runner on explicitly prepared inputs.

    Inputs must be recovered externally. The runner retains match simulation's
    RNG consumption order, goalkeeper preparation, role assignment and events.
    """
    assert_runtime(root)
    from run_joint_gk_preview import run
    fixture_ids = set(frame['fixture_uuid'])
    scenarios = {scenario.fixture_id: scenario for scenario in scenario_ids}
    if (set(scenarios) != fixture_ids or len(scenarios) != len(scenario_ids)
            or len({scenario.ordinal for scenario in scenarios.values()}) != len(scenarios)):
        raise ValueError('One unique original shared scenario identity per fixture is required')
    if role_policy is None or assignment_history is None or ordinary_goal_weights is None:
        raise ValueError('Original B goalkeeper, role and goal-event inputs are required')
    return run(frame, predicted, observations, season=season, distributions=True, chain=True,
               catalogue=catalogue, role_policy=role_policy, assignment_history=assignment_history,
               assignment_strength=assignment_strength, ordinary_goal_weights=ordinary_goal_weights,
               conditional_penalties=True, physical_minutes=True, event_conservation=True,
               incomplete_teams=incomplete_teams, offsets={k: v.ordinal for k, v in scenarios.items()})
