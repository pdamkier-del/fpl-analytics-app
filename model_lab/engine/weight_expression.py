"""Finite expression compiler for the six-gameweek TS weight contract."""
import math
import re

from model_lab.engine.contracts import digest, keys, require
from model_lab.engine.math_contracts import infer_unit, unit

SCHEMA = 'fpl.model-lab.weight-function/1.0'
FROZEN_V3 = (1., .6, .36, .216, .1296, .07776)
RESERVED = {'k', 'exp', 'log', 'ln'}
MAX_NODES = 64
MAX_DEPTH = 12
MAX_PARAMS = 16


def number(value):
    if type(value) not in (int, float):
        raise ValueError('Expected finite real number')
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError('Number outside floating-point range') from exc
    if not math.isfinite(value):
        raise ValueError('Expected finite real number')
    return 0. if value == 0 else value


def power(rho):
    return {'schema': SCHEMA, 'expression': {'op': 'pow', 'args': [
        {'op': 'symbol', 'name': 'rho'}, {'op': 'symbol', 'name': 'k'}]},
        'parameters': {'rho': rho}, 'units': {'rho': {}}}


def blend():
    def s(name):
        return {'op': 'symbol', 'name': name}

    def op(name, *args):
        return {'op': name, 'args': list(args)}

    zero, one = ({'op': 'const', 'value': n} for n in (0, 1))
    first = op('exp', op('div', op('sub', zero, s('k')), s('tau1')))
    second = op('exp', op('div', op('sub', zero, s('k')), s('tau2')))
    return {'schema': SCHEMA, 'parameters': {'a': .4, 'tau1': 2, 'tau2': 12},
            'units': {'a': {}, 'tau1': {}, 'tau2': {}},
            'expression': op('add', op('mul', s('a'), first), op('mul', op('sub', one, s('a')), second))}


def compile_weights(spec):
    """Return canonical manifest, digest and six weights; no code execution.

    k is a dimensionless integer index. Validation covers the six discrete
    points the planner consumes.
    """
    keys(spec, ('schema', 'expression', 'parameters', 'units'), 'weight function')
    require(spec['schema'] == SCHEMA, 'Unknown weight function/version')
    tree, parameters, units = spec['expression'], spec['parameters'], spec['units']
    if type(parameters) is not dict or len(parameters) > MAX_PARAMS:
        raise ValueError('Invalid parameter dictionary')
    params = {}
    for key, value in parameters.items():
        if type(key) is not str or key in RESERVED or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', key):
            raise ValueError('Invalid parameter name')
        params[key] = number(value)
    keys(units, params, 'parameter units')
    normalized_units = {key: dict(unit(units[key])) for key in params}
    used = set()
    count = 0

    def parse(node, depth):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH or type(node) is not dict:
            raise ValueError('Expression exceeds limits or is malformed')
        op = node.get('op')
        if type(op) is not str:
            raise ValueError('Invalid operation')
        if op == 'const' and set(node) == {'op', 'value'}:
            value = number(node['value'])
            return {'op': op, 'value': int(value) if value.is_integer() and abs(value) <= 2**53 else value}
        if op == 'symbol' and set(node) == {'op', 'name'}:
            name = node['name']
            if type(name) is not str or (name != 'k' and name not in params):
                raise ValueError('Unknown symbol')
            if name != 'k':
                used.add(name)
            return {'op': op, 'name': name}
        arity = {'add': 2, 'sub': 2, 'mul': 2, 'div': 2, 'pow': 2, 'exp': 1, 'log': 1}.get(op)
        if arity is None or set(node) != {'op', 'args'} or type(node['args']) is not list or len(node['args']) != arity:
            raise ValueError('Unsupported operation or arity')
        return {'op': op, 'args': [parse(arg, depth + 1) for arg in node['args']]}

    canonical_tree = parse(tree, 0)
    if used != set(params):
        raise ValueError('Unused parameter')

    require(infer_unit(canonical_tree, {'k': {}, **normalized_units}) == (),
            'TS weights must be dimensionless')

    def evaluate(node, k):
        op = node['op']
        if op == 'const':
            return node['value']
        if op == 'symbol':
            return float(k) if node['name'] == 'k' else params[node['name']]
        a = [evaluate(child, k) for child in node['args']]
        try:
            if op == 'add':
                result = a[0] + a[1]
            elif op == 'sub':
                result = a[0] - a[1]
            elif op == 'mul':
                result = a[0] * a[1]
            elif op == 'div':
                result = a[0] / a[1]
            elif op == 'pow':
                result = math.pow(*a)
            elif op == 'exp':
                result = math.exp(a[0])
            else:
                result = math.log(a[0])
            return number(result)
        except (OverflowError, ZeroDivisionError, ValueError) as exc:
            raise ValueError(f'Invalid numerical domain for {op}') from exc

    weights = tuple(evaluate(canonical_tree, k) for k in range(6))
    if weights[0] != 1 or any(not 0 <= w <= 1 for w in weights) or any(a < b for a, b in zip(weights, weights[1:])):
        raise ValueError('Expected six nonincreasing weights in [0,1], starting at 1')
    manifest = {'schema': SCHEMA, 'expression': canonical_tree, 'parameters': params, 'units': normalized_units}
    if manifest == power(.6):
        # The locked v3 uses decimal literals, not platform-dependent powers.
        weights = FROZEN_V3
    return {'manifest': manifest, 'sha256': digest(manifest), 'weights': weights}
