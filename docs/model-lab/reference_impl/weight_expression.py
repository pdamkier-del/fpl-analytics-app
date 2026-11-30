"""Bounded, dimensionless TS weight-expression prototype; not a runtime operator."""
import hashlib
import json
import math
import re

SCHEMA = 'model-lab.ts-weight-expression/0.1'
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
    return value


def compile_weights(tree, parameters):
    """Return canonical manifest, digest and six weights; no code execution.

    All symbols are dimensionless, including k (integer GW offset). Parameters
    are scalars; a future general builder needs a separate unit/type system.
    Only finite, nonincreasing weights in [0,1] with w(0)=1 are admitted.
    This validates six discrete values, not the continuous function's domain.
    """
    if type(parameters) is not dict or len(parameters) > MAX_PARAMS:
        raise ValueError('Invalid parameter dictionary')
    params = {}
    for key, value in parameters.items():
        if type(key) is not str or key == 'k' or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', key):
            raise ValueError('Invalid parameter name')
        params[key] = number(value)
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
            return {'op': op, 'value': number(node['value'])}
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

    def evaluate(node, k):
        op = node['op']
        if op == 'const':
            return node['value']
        if op == 'symbol':
            return float(k) if node['name'] == 'k' else params[node['name']]
        a = [evaluate(child, k) for child in node['args']]
        try:
            if op == 'add': result = a[0] + a[1]
            elif op == 'sub': result = a[0] - a[1]
            elif op == 'mul': result = a[0] * a[1]
            elif op == 'div': result = a[0] / a[1]
            elif op == 'pow': result = math.pow(*a)
            elif op == 'exp': result = math.exp(a[0])
            else: result = math.log(a[0])
            return number(result)
        except (OverflowError, ZeroDivisionError, ValueError) as exc:
            raise ValueError(f'Invalid numerical domain for {op}') from exc

    weights = tuple(evaluate(canonical_tree, k) for k in range(6))
    if weights[0] != 1 or any(not 0 <= w <= 1 for w in weights) or any(a < b for a, b in zip(weights, weights[1:])):
        raise ValueError('Expected six nonincreasing weights in [0,1], starting at 1')
    manifest = {'schema': SCHEMA, 'expression': canonical_tree, 'parameters': params, 'domain': 'dimensionless integer k=0..5'}
    raw = json.dumps(manifest, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    return {'manifest': manifest, 'sha256': hashlib.sha256(raw).hexdigest(), 'weights': weights}
