"""Pure research prototype: scalar unit inference and typed same-origin DAG checks.
Not a production port registry, expression evaluator, or authorization mechanism.
"""
from dataclasses import dataclass
from graphlib import TopologicalSorter, CycleError
import math
import re

# Distinct semantic bases deliberately prevent implicit conversions between
# physical minutes, official minutes, GW offsets, money and counts.
BASES = frozenset({'physical_minute', 'official_minute', 'gw', 'fpl_point',
                   'gbp_tenths_million', 'goal', 'assist', 'match'})
ONE = ()
MAX_NODES = 64
MAX_DEPTH = 12


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unit(powers=None):
    powers = {} if powers is None else powers
    require(type(powers) is dict, 'Unit must be an exponent dictionary')
    for key, power in powers.items():
        require(key in BASES and type(power) is int and -16 <= power <= 16,
                'Unknown unit base or exponent')
    return tuple(sorted((k, v) for k, v in powers.items() if v))


def multiply(a, b, sign=1):
    result = dict(a)
    for key, power in b:
        result[key] = result.get(key, 0) + sign * power
    return unit(result)


def infer_unit(tree, symbols):
    """Infer scalar AST units; numerical domain/finite values need separate checks.

    Constants are dimensionless. Symbols have explicit reviewed unit maps.
    Integer literal powers only; no implicit scalar/vector broadcasting.
    """
    require(type(symbols) is dict and len(symbols) <= 32, 'Invalid symbols')
    declared = {name: unit(value) for name, value in symbols.items()}
    require(all(type(k) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', k)
                for k in declared), 'Invalid symbol name')
    count = 0

    def walk(node, depth):
        nonlocal count
        count += 1
        require(count <= MAX_NODES and depth <= MAX_DEPTH and type(node) is dict,
                'Expression exceeds limits or is malformed')
        op = node.get('op')
        require(type(op) is str, 'Invalid operation')
        if op == 'const':
            value = node.get('value')
            require(set(node) == {'op', 'value'} and type(value) in (int, float)
                    and abs(value) <= 1e100 and math.isfinite(value), 'Invalid constant')
            return ONE
        if op == 'symbol':
            name = node.get('name')
            require(set(node) == {'op', 'name'} and type(name) is str and name in declared,
                    'Unknown symbol')
            return declared[name]
        arity = {'add': 2, 'sub': 2, 'mul': 2, 'div': 2, 'pow': 2, 'exp': 1, 'log': 1}.get(op)
        args = node.get('args')
        require(arity is not None and set(node) == {'op', 'args'} and type(args) is list
                and len(args) == arity, 'Unsupported operation or arity')
        dimensions = [walk(a, depth + 1) for a in args]
        if op in ('add', 'sub'):
            require(dimensions[0] == dimensions[1], 'Addition/subtraction requires matching units')
            return dimensions[0]
        if op in ('exp', 'log'):
            require(dimensions[0] == ONE, 'Exponential/logarithm needs dimensionless argument')
            return ONE
        if op == 'mul':
            return multiply(*dimensions)
        if op == 'div':
            return multiply(*dimensions, sign=-1)
        require(dimensions[1] == ONE, 'Exponent must be dimensionless')
        if dimensions[0] == ONE:
            return ONE  # numeric real-domain check belongs to evaluator
        exponent = args[1].get('value')
        require(args[1]['op'] == 'const' and type(exponent) is int and -8 <= exponent <= 8,
                'Dimensioned power needs a bounded integer literal')
        return unit({key: power * exponent for key, power in dimensions[0]})

    return walk(tree, 0)


@dataclass(frozen=True)
class Port:
    # Exact semantic contract, not just physical dimension equality.
    kind: str
    unit: str
    dtype: str
    axes: tuple
    identity: tuple
    clock: str
    scenario: str


@dataclass(frozen=True)
class Operator:
    inputs: tuple  # tuple of (input name, port ID)
    output: str    # single output for this prototype
    phase: str     # forecast or evaluation


def validate_graph(nodes, external, operators, ports):
    """Validate a bounded single-origin DAG against trusted registries.

    external maps source ID -> (port ID, phase); nodes map stage ID ->
    {'operator': registered ID, 'inputs': {input name: source/stage ID}}.
    No lagged edges, implicit conversions, or arbitrary new executable operators.
    Returns deterministic topological stage order, not a numerical execution plan.
    """
    require(type(nodes) is dict and 1 <= len(nodes) <= 128 and type(external) is dict
            and len(external) <= 128, 'Graph exceeds limits or is malformed')
    require(not (nodes.keys() & external.keys()), 'Duplicate source/stage identity')
    require(all(type(k) is str and 0 < len(k) <= 128 for k in (*nodes, *external)), 'Invalid ID')
    outputs = {}
    phases = {}
    for key, (port_id, phase) in external.items():
        require(port_id in ports and phase in ('forecast', 'evaluation'), 'Unknown external contract')
        outputs[key], phases[key] = port_id, phase
    specs = {}
    for key, node in nodes.items():
        require(type(node) is dict and set(node) == {'operator', 'inputs'}, 'Invalid stage fields')
        op_id = node['operator']
        require(type(op_id) is str and op_id in operators, 'Unknown operator/version')
        spec = operators[op_id]
        require(spec.output in ports and spec.phase in ('forecast', 'evaluation'), 'Invalid operator contract')
        outputs[key], phases[key], specs[key] = spec.output, spec.phase, spec
    dependencies = {}
    for key, node in nodes.items():
        bindings = node['inputs']
        expected = dict(specs[key].inputs)
        require(len(expected) == len(specs[key].inputs) and type(bindings) is dict
                and bindings.keys() == expected.keys(), 'Missing or unexpected input port')
        dependencies[key] = set()
        for name, source in bindings.items():
            require(type(source) is str and source in outputs, 'Unknown dependency')
            require(expected[name] in ports and ports[outputs[source]] == ports[expected[name]],
                    'Incompatible semantic port (unit/axes/identity/clock/scenario/type)')
            require(not (phases[key] == 'forecast' and phases[source] == 'evaluation'),
                    'Evaluation label in forecast lineage')
            if source in nodes:
                dependencies[key].add(source)
    try:
        return tuple(TopologicalSorter({k: tuple(sorted(dependencies[k]))
                                       for k in sorted(dependencies)}).static_order())
    except CycleError as exc:
        raise ValueError('Instantaneous dependency cycle') from exc
