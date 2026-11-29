"""Validate source-anchored operator metadata and export the public library."""
import argparse
import ast
from collections import Counter
from functools import lru_cache
from graphlib import TopologicalSorter
import json
from pathlib import Path

from model_lab.mm.adapter import assert_runtime, fingerprint

LAB = Path(__file__).resolve().parent


@lru_cache
def source_ast(root, path):
    source = (root / path).resolve()
    if not source.is_relative_to(root):
        raise ValueError('Source path outside the original checkout: ' + path)
    return ast.parse(source.read_text())


def check_anchor(root, source):
    nodes = source_ast(root, source['file']).body
    for part in source['symbol'].split('.'):
        match = next((n for n in nodes if getattr(n, 'name', None) == part or any(
            isinstance(target, ast.Name) and target.id == part for target in getattr(n, 'targets', [])
        )), None)
        if match is None:
            raise ValueError('Source anchor missing: ' + str(source))
        nodes = getattr(match, 'body', [])
    if source['lines'] != [match.lineno, match.end_lineno]:
        raise ValueError('Source line anchor drift: ' + str(source))


def keyed(items, label):
    result = {item['id']: item for item in items}
    if len(result) != len(items) or any(not key for key in result):
        raise ValueError('Duplicate or empty ' + label + ' identity')
    return result


def load_public_library(root):
    root = assert_runtime(root)
    mm = LAB / 'mm'
    read = lambda name: json.loads((mm / name).read_text())
    catalogue = read('catalog.json')
    operator = read('operator.json')
    evidence = read('evidence.json')
    replay = read('replay-evidence.json')
    composition = read('composition-gw13.json')
    if len({catalogue['source_revision'], operator['source_revision'], evidence['source_revision'], replay['source_revision']}) != 1:
        raise ValueError('Mixed source revisions')
    if replay['forecast_sha256'] != evidence['forecast_sha256'] or replay['fixtures'] > evidence['comparisons']['fixtures']:
        raise ValueError('Replay is not bound to the original evidence')
    composition_hash = composition['composition_sha256']
    if (composition_hash != evidence['composition_sha256'] or composition_hash != fingerprint({
            k: v for k, v in composition.items() if k != 'composition_sha256'})):
        raise ValueError('Composition checksum mismatch')
    groups = keyed(catalogue['groups'], 'group')
    variables = keyed([dict(v, group=g['id']) for g in groups.values() for v in g['variables']], 'variable')
    stage_map = keyed(operator['stages'], 'stage')
    layers = catalogue['time_layers']
    # Closure through all represented links is separate from the direct inputs.
    graph = {}
    edges = 0
    for name, v in variables.items():
        check_anchor(root, v['source'])
        if v['status'] not in ('source_verified', 'unknown') or v['information_set'] not in layers:
            raise ValueError('Unrecognized provenance: ' + name)
        if any(not v.get(field) for field in ('meaning', 'mathematical_type', 'entity', 'origin', 'time')):
            raise ValueError('Incomplete variable classification: ' + name)
        dependencies = v['direct_dependencies']
        if dependencies is None:
            if v['status'] != 'unknown':
                raise ValueError('Unresolved dependencies recorded as verified: ' + name)
            dependencies = []
        elif v['status'] == 'source_verified' and not v['unit']:
            raise ValueError('Unresolved verified unit: ' + name)
        graph[name] = {edge['id'] for edge in dependencies}
        edges += len(dependencies)
        if graph[name] - variables.keys() or len(graph[name]) != len(dependencies):
            raise ValueError('Dangling or duplicate dependency: ' + name)
        for edge in dependencies:
            if edge['layer'] not in layers:
                raise ValueError('Undefined time layer: ' + name)
            if variables[edge['id']]['status'] == 'unknown':
                raise ValueError('Unknown input promoted into active graph: ' + name)

    closure = {}
    for name in TopologicalSorter(graph).static_order():
        direct = graph[name]
        closure[name] = direct.union(*(closure[dep] for dep in direct))
    for name, v in variables.items():
        v['indirect_dependencies'] = None if v['direct_dependencies'] is None else sorted(closure[name] - graph[name])
    for stage in stage_map.values():
        if (set(stage['groups']) - groups.keys() or set(stage['outputs']) - variables.keys()
                or set(stage['requires']) - stage_map.keys()):
            raise ValueError('Unresolved operator stage: ' + stage['id'])
        check_anchor(root, dict(file=stage['source'], symbol=stage['symbol'], lines=stage['lines']))
    tuple(TopologicalSorter({k: v['requires'] for k, v in stage_map.items()}).static_order())
    for question in catalogue['research_backlog']:
        if set(question['references']) - variables.keys():
            raise ValueError('Unresolved research reference: ' + question['id'])

    functions = {}
    for v in variables.values():
        source = v['source']
        function_id = source['file'] + '#' + source['symbol']
        function = functions.setdefault(function_id, dict(id=function_id, source=source, entries=[]))
        function['entries'].append(v['id'])

    def parameters(value, parts):
        if isinstance(value, dict):
            for key, child in value.items():
                yield from parameters(child, (*parts, key))
        elif isinstance(value, (int, float)):
            estimated = parts[:2] == ('baseline', 'coefficients') or parts[:2] == ('baseline', 'conditional_duration') and (
                'half_life' in parts[-1] or 'start_logit' in parts[-1])
            yield dict(id='.'.join(parts), value=value, kind='estimated_frozen' if estimated else 'fixed')

    constraints = [
        ('information_cutoff', 'Historiske kilde- og labeltider skal være strengt før cutoff.', ['cutoff', 'known_at']),
        ('exclusive_starters', 'Én målmand og ti markspillere i hver startopstilling.', ['gk.start_weights', 'physical.starter_mixture']),
        ('marginal_availability', 'Start og cameo deler det marginale deltagelsesloft.', ['availability_cap', 'joint.p', 'joint.q']),
        ('physical_budget', '900 markspillerminutter plus 90 målmandsminutter i regulær normal-tidslinje.', ['timeline']),
        ('substitutions', 'Højst fem indskiftninger og tre vinduer ud over pausen i den modellerede normalproces.', ['physical.conditional_ensemble']),
        ('shared_draws', 'Fælles draw-identitet inden for kamp. Hold- og spillerafhængigheder bevares.', ['physical.rng', 'physical.shared_minutes']),
    ]
    statistical_components = [
        ('performance_offset', 'Regulariseret logistisk performance-offset', 'upstream.pre_xi_p'),
        ('dated_return', 'Betinget empirisk skadesretur med censorering', 'medical_return_cap'),
        ('start_calibration', 'Skaleret logistisk PR9-startkalibrering', 'pr9.p'),
        ('keeper_pool', 'Eksklusiv målmandsblanding med reservepulje', 'gk.minute_pmf'),
        ('formation_support', 'Fælles opstillingsblanding', 'lineup_components'),
        ('normal_physical', 'Betinget regulær tidslinje og fælles draw-indeks', 'timeline'),
    ]
    return dict(schema='fpl.model-lab.library/1.0', source_revision=catalogue['source_revision'],
                groups=[dict(id=g['id'], name=g['name']) for g in groups.values()],
                variables=list(variables.values()), functions=list(functions.values()),
                parameters=[*parameters(catalogue['designs'], ()), *parameters(catalogue['physical'], ('physical',))],
                constraints=[dict(id=i, definition=d, entries=e) for i, d, e in constraints],
                statistical_components=[dict(id=i, definition=d, entry=e) for i, d, e in statistical_components],
                statistics=dict(variables=len(variables), direct_edges=edges, status=Counter(v['status'] for v in variables.values()),
                                latex=sum(v['latex'] is not None for v in variables.values()), stages=len(stage_map)),
                time_layers=layers, operators=[operator], compositions=[composition], evidence=evidence, replay=replay,
                research_log=catalogue['research_backlog'], gaps=catalogue['open'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    library = load_public_library(args.frozen)
    args.out.write_text(json.dumps(library, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')
    print(json.dumps(library['statistics']))


if __name__ == '__main__':
    main()
