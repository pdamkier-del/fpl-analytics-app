"""Allowlisted numerical calls and their binding configurations."""
from dataclasses import dataclass
from types import MappingProxyType

from model_lab.engine.contracts import PORTS, REFERENCE_RNG, fixture_coordinates, integer, keys, real, require
from model_lab.engine.math_contracts import Operator as GraphOperator, validate_graph
from model_lab.engine.weight_expression import compile_weights

MATCH = 'b.mm-pm.fixture@1.0.0'
WEEK = 'b.pm.weekly@1.0.0'
PLAN = 'b.ts.plan@1.0.0'
WEIGHTED_PLAN = 'b.ts.weight-function@1.0.0'
PM_REFERENCE = 'b.mm-pm.archive-replay@1.0.0'
TS_REFERENCE = 'b.ts.archive-replay@1.0.0'
COMPOSITION = 'fpl.model-lab.composition/phase1c-1.0'
BUILDER_COMPOSITION = 'fpl.model-lab.composition/builder-ts-1.0'


@dataclass(frozen=True)
class Operator:
    runtime: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    internal: tuple[str, ...] = ()


OPERATORS = MappingProxyType({
    MATCH: Operator('mm_pm', ('archive_forecast',), ('fixture_samples',), ('mm_timeline','pm_events')),
    WEEK: Operator('dispatcher', ('archive_forecast','fixture_samples'), ('weekly_samples',)),
    PLAN: Operator('manager', ('weekly_samples','manager_state'), ('recommendation',)),
    WEIGHTED_PLAN: Operator('manager', ('weekly_samples','manager_state'), ('recommendation',)),
    PM_REFERENCE: Operator('mm_pm', ('archive_forecast',), ('reference_receipt',)),
    TS_REFERENCE: Operator('manager', ('archive_forecast',), ('reference_receipt',)),
})


def configuration(operator, config, original):
    require(isinstance(operator,str) and operator in OPERATORS, 'Unknown operator or version')
    if operator == MATCH:
        keys(config, ('fixture_uuid','ordinal','mm_override','appearance_bonus'), 'MM/PM configuration')
        fx = config['fixture_uuid']
        fixture_coordinates(original.fixtures, fx, config['ordinal'])
        require(integer(config['appearance_bonus'],0,1), 'Only the reference or one test appearance point is allowed')
        override = config['mm_override']
        if override is not None:
            keys(override, ('player_uuid','start_minutes_mean'), 'MM parameter')
            uid = override['player_uuid']
            require(isinstance(uid,str) and uid in original.rosters[fx] and original.players[uid][2] != 1
                    and real(override['start_minutes_mean'],1,90), 'Outfield start duration must be 1 to 90 physical minutes')
    elif operator == PLAN:
        keys(config, ('rho','shortlist_rho'), 'TS configuration')
        require(type(config['rho']) is float and config['rho'] in (.6,.9) and
                type(config['shortlist_rho']) is float and config['shortlist_rho'] == .6,
                'Unapproved TS objective or shortlist discount')
    elif operator == WEIGHTED_PLAN:
        keys(config, ('function','shortlist_rho'), 'TS weight-function configuration')
        require(type(config['shortlist_rho']) is float and config['shortlist_rho'] == .6,
                'TS shortlist must use the frozen v3 weights')
        compile_weights(config['function'])
    else:
        keys(config, (), 'fixed operator configuration')
    return config


def composition(original, *, fixture_id, override=None, appearance_bonus=0, rho=.6, function=None):
    schema = COMPOSITION if function is None else BUILDER_COMPOSITION
    plan = ({'operator':PLAN,'parameters':{'rho':rho,'shortlist_rho':.6}} if function is None else
            {'operator':WEIGHTED_PLAN,'parameters':{'function':function,'shortlist_rho':.6}})
    return {'schema':schema,'origin_forecast_sha256':original.sha,'rng_profile':REFERENCE_RNG,
            'stages':[
                {'operator':MATCH,'parameters':{'fixture_uuid':fixture_id,'ordinal':original.fixtures.get(fixture_id),
                                               'mm_override':override,'appearance_bonus':appearance_bonus}},
                {'operator':WEEK,'parameters':{}},
                plan,
            ]}


def validate_composition(manifest, original):
    keys(manifest, ('schema','origin_forecast_sha256','rng_profile','stages'), 'composition')
    schema = manifest['schema']
    require(schema in (COMPOSITION,BUILDER_COMPOSITION) and manifest['origin_forecast_sha256'] == original.sha
            and manifest['rng_profile'] == REFERENCE_RNG, 'Incompatible composition origin or RNG profile')
    stages = manifest['stages']
    require(isinstance(stages,list) and len(stages) == 3, 'Expected three compatible stages')
    plan = WEIGHTED_PLAN if schema == BUILDER_COMPOSITION else PLAN
    for stage, expected in zip(stages,(MATCH,WEEK,plan),strict=True):
        keys(stage,('operator','parameters'), 'stage')
        require(stage['operator'] == expected, 'Incompatible operator edge, stage, or version')
        configuration(expected,stage['parameters'],original)
    if schema == BUILDER_COMPOSITION:
        match = stages[0]['parameters']
        require(match['mm_override'] is None and match['appearance_bonus']==0,
                'TS weight composition requires the reference MM and PM')
        require(validate_graph(*builder_graph(plan), PORTS)==('fixture','weekly','plan'),
                'Incompatible TS dependencies')
    return stages


def builder_graph(plan):
    bindings = {'fixture':(MATCH,('archive',)), 'weekly':(WEEK,('archive','fixture')),
                'plan':(plan,('weekly','manager'))}
    register = {op:GraphOperator(tuple((name,name) for name in OPERATORS[op].inputs),
                                 OPERATORS[op].outputs[0],'forecast')
                for op, _ in bindings.values()}
    nodes = {stage:{'operator':op,'inputs':dict(zip(OPERATORS[op].inputs,sources,strict=True))}
             for stage,(op,sources) in bindings.items()}
    return nodes, {'archive':('archive_forecast','forecast'),'manager':('manager_state','forecast')}, register
