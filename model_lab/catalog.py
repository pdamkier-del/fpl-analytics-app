"""Validate and export the source-anchored MM/PM/TS mathematical library."""
import argparse
import ast
from collections import Counter
from functools import lru_cache
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path

from model_lab.mm.adapter import check_checkout, fingerprint
from model_lab.ts import adapter as ts_adapter
from model_lab.catalog_contracts import TS_SELECTORS, describe, validate_lineage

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


def read(relative):
    return json.loads((LAB / relative).read_bytes())


def factors(value, parts, model, source=None):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from factors(child, (*parts, key), model, source)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from factors(child, (*parts, str(index)), model, source)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        estimated = source is not None or parts[:2] == ('baseline', 'coefficients') or (
            parts[:2] == ('baseline', 'conditional_duration') and ('half_life' in parts[-1] or 'start_logit' in parts[-1]))
        yield dict(id='.'.join(parts), value=value, model=model, kind='estimated_frozen' if estimated else 'fixed', source=source)


def check_subset(expected, actual):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(key in actual and check_subset(value, actual[key]) for key, value in expected.items())
    return actual == expected


def parameter_library(root, mm, pm, variables):
    out = [*factors(mm['designs'], (), 'mm'), *factors(mm['physical'], ('physical',), 'mm')]
    params = pm['parameters']
    out.extend(factors({k: v for k, v in params.items() if k != 'frozen_models'}, (), 'pm'))
    for key, frozen in params['frozen_models'].items():
        source = (root / frozen['source']).resolve()
        if not source.is_relative_to(root):
            raise ValueError('Parameter path outside the frozen checkout')
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != frozen['sha256'] or set(frozen['consumers']) - variables.keys():
            raise ValueError('Invalid PM parameter-file identity: ' + key)
        data = json.loads(raw)
        for level in frozen['json_path']:
            data = data[level]
        if not check_subset(frozen['value'], data):
            raise ValueError('Catalogued PM parameter values drifted: ' + key)
        out.extend(factors(frozen['value'], (key,), 'pm', frozen['source']))
    return out


def check_composition(composition, forecast_hash):
    recorded = composition['composition_sha256']
    identity = {k: v for k, v in composition.items() if k != 'composition_sha256'}
    if recorded != fingerprint(identity) or composition['forecast_sha256'] != forecast_hash:
        raise ValueError('Composition identity mismatch')


def load_public_library(root, manager_root):
    root = check_checkout(root)
    manager_root = ts_adapter.check_checkout(manager_root)
    mm, pm = read('mm/catalog.json'), read('pm/catalog.json')
    ts, ts_operator = read('ts/catalog.json'), read('ts/operator.json')
    shared = read('shared.json')
    mm_operator, pm_operator = read('mm/operator.json'), read('pm/operator.json')
    evidence = read('mm/evidence.json')
    replay = read('mm/replay-evidence.json')
    pm_replay = read('pm/replay-evidence.json')
    archive = read('pm/input-archive.json')
    composition = read('mm/composition-gw13.json')
    joint_composition = read('composition-gw13.json')
    ts_composition = read('ts/composition-gw13.json')
    ts_replay = read('ts/replay-evidence.json')
    if len({item['source_revision'] for item in (mm, pm, shared, mm_operator, pm_operator, evidence, replay, pm_replay)}) != 1:
        raise ValueError('Mixed source revisions')
    if any(r['forecast_sha256'] != evidence['forecast_sha256'] or r['fixtures'] > evidence['comparisons']['fixtures']
           for r in (replay, pm_replay)) or archive['original_tag'] != evidence['forecast_reference']:
        raise ValueError('Replay is not bound to the original forecast')
    check_composition(composition, evidence['forecast_sha256'])
    check_composition(joint_composition, evidence['forecast_sha256'])
    check_composition(ts_composition, evidence['forecast_sha256'])
    if composition['composition_sha256'] != evidence['composition_sha256'] or joint_composition['input_archive_sha256'] != archive['sha256']:
        raise ValueError('Composition is disconnected from its archived context')

    if (ts['numerical_reference'] != mm['source_revision']
            or ts_operator['numerical_reference'] != mm['source_revision']
            or {ts['source_revision'], ts_operator['source_revision'], ts_composition['manager_source'],
                ts_replay['manager_revision']} != {ts_adapter.REVISION}
            or ts_replay['input_archive_sha256'] != archive['sha256']
            or ts_composition['upstream_composition_sha256'] != joint_composition['composition_sha256']
            or ts_composition['forecast_sha256'] != ts_replay['forecast_sha256']
            or ts_composition['external_inputs']['manager']['sha256'] != ts_replay['manager_state_sha256']
            or ts_replay['scenario_configuration'] != joint_composition['scenario_configuration']):
        raise ValueError('TS provenance, replay or shared scenario identity mismatch')
    for path, identity in ts_composition['manager_source_sha256'].items():
        source = (manager_root / path).resolve()
        if not source.is_relative_to(manager_root) or hashlib.sha256(source.read_bytes()).hexdigest() != identity:
            raise ValueError('TS source identity mismatch: ' + path)

    roots = {mm['source_revision']: root, ts_adapter.REVISION: manager_root}

    def validate_source(source):
        revision = source.get('revision', mm['source_revision'])
        if revision not in roots:
            raise ValueError('Unexpected numerical source revision: ' + revision)
        check_anchor(roots[revision], source)

    all_groups = [(model, group) for model, catalog in (('mm', mm), ('pm', pm), ('ts', ts), ('shared', shared))
                  for group in catalog['groups']]
    groups = keyed([dict(id=g['id'], name=g.get('name', g['id']), model=model) for model, g in all_groups], 'group')
    common = keyed(shared['variables'], 'shared definition')
    original = keyed([v for _, group in all_groups for v in group['variables'] if 'id' in v], 'model definition')
    if set(common) & set(original):
        raise ValueError('Shared definition owned twice')
    variables = {key: dict(value, model_groups={}) for key, value in (original | common).items()}
    aliases = shared['aliases']
    if (set(aliases) & variables.keys() or any(target not in common or alias not in common[target].get('aliases', ())
                                                for alias,target in aliases.items())):
        raise ValueError('Invalid canonical identity alias')
    for model, group in all_groups:
        ids = set()
        for row in group['variables']:
            if 'ref' in row:
                identifier = row['ref']
                if identifier not in common or set(row) != {'ref'}:
                    raise ValueError('Invalid shared reference: ' + identifier)
            else:
                identifier = row['id']
            if identifier in ids or model in variables[identifier]['model_groups']:
                raise ValueError('Duplicate definition in scope: ' + identifier)
            ids.add(identifier)
            variables[identifier]['model_groups'][model] = group['id']
    inventory = ts['inventory_mapping']
    if (len(inventory) != 160 or len(set(inventory.values())) != 160
            or any(identifier not in variables or 'ts' not in variables[identifier]['model_groups']
                   for identifier in inventory.values())):
        raise ValueError('TS starting inventory has incomplete catalogue coverage')

    layers = mm['time_layers'] | pm['time_layers'] | ts['time_layers']
    graph = {}
    direct_edges = 0
    for name, v in variables.items():
        validate_source(v['source'])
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
        direct_edges += len(dependencies)
        if graph[name] - variables.keys() or len(graph[name]) != len(dependencies):
            raise ValueError('Dangling or duplicate dependency: ' + name)
        for edge in dependencies:
            if edge['layer'] not in layers:
                raise ValueError('Undefined time layer: ' + name)
            if variables[edge['id']]['status'] == 'unknown':
                raise ValueError('Unknown input promoted into active graph: ' + name)
        validate_lineage(v,graph[name],{edge['layer'] for edge in dependencies})

    closure = {}
    for name in TopologicalSorter(graph).static_order():
        direct = graph[name]
        closure[name] = direct.union(*(closure[dep] for dep in direct))
        validate_lineage(variables[name],direct,{variables[dep]['information_set'] for dep in closure[name]})
    for name, v in variables.items():
        v['indirect_dependencies'] = None if v['direct_dependencies'] is None else sorted(closure[name] - graph[name])
        v['group'] = next(iter(v['model_groups'].values()))
        v['shared'] = name in common
        v.setdefault('lifecycle', 'active' if v['status'] == 'source_verified' else 'unsupported')
        v['mathematical_contract'] = describe(v)

    operators = [mm_operator, pm_operator, ts_operator]
    for operator in operators:
        stage_map = keyed(operator['stages'], 'operator stage')
        for stage in stage_map.values():
            if (set(stage['groups']) - groups.keys() or set(stage['outputs']) - variables.keys()
                    or set(stage['requires']) - stage_map.keys()):
                raise ValueError('Unresolved operator stage: ' + stage['id'])
            validate_source(dict(file=stage['source'], symbol=stage['symbol'], lines=stage['lines'],
                                 revision=stage.get('revision', operator['source_revision'])))
            if operator is ts_operator and (not stage['typed_inputs'] or
                    [(r['id'], r['type'], r['unit']) for r in stage['typed_outputs']] !=
                    [(i, variables[i]['mathematical_type'], variables[i]['unit']) for i in stage['outputs']]):
                raise ValueError('Incompatible TS typed stage: ' + stage['id'])
        tuple(TopologicalSorter({k: v['requires'] for k, v in stage_map.items()}).static_order())

    components = keyed(ts_operator['components'], 'TS operator')
    if set(components) != TS_SELECTORS.keys():
        raise ValueError('Unknown or missing fixed TS selector')
    for component in components.values():
        module, entry = component['entrypoint'].split(':')
        if (module != 'model_lab.ts.adapter' or not callable(getattr(ts_adapter, entry, None))
                or component['stage'] not in stage_map
                or (component['version'],entry,component['selector']) != TS_SELECTORS[component['id']]):
            raise ValueError('Unavailable TS operator: ' + component['id'])
    for step in ts_composition['flow']:
        if step['entry'] not in variables:
            raise ValueError('Composition edge missing: ' + step['entry'])

    research = [*mm['research_backlog'], *pm['research_backlog'], *ts['research_backlog']]
    for question in research:
        if set(question['references']) - variables.keys():
            raise ValueError('Unresolved research reference: ' + question['id'])

    functions = {}
    for v in variables.values():
        source = v['source']
        function_id = source.get('revision', mm['source_revision']) + ':' + source['file'] + '#' + source['symbol']
        functions.setdefault(function_id, dict(id=function_id, source=source, entries=[]))['entries'].append(v['id'])
    constraints = [
        ('information_cutoff', 'Kilde- og labeltider følger det dokumenterede cutoff i hver upstream kontrakt.', ['cutoff', 'known_at', 'pm.available_at']),
        ('exclusive_starters', 'Én målmand og ti markspillere i hver startopstilling.', ['gk.start_weights', 'physical.starter_mixture']),
        ('marginal_availability', 'Start og cameo deler det marginale deltagelsesloft.', ['availability_cap', 'joint.p', 'joint.q']),
        ('physical_budget', '900 markspillerminutter og 90 målmandsminutter pr. normaliseret tidslinje.', ['timeline']),
        ('substitutions', 'Højst fem indskiftninger og tre vinduer ud over pausen.', ['physical.conditional_ensemble']),
        ('shared_draws', 'Fælles fixture-, spiller- og draw-identitet inde i MM/PM-kørslen.', ['physical.rng', 'physical.shared_minutes', 'pm.scenarios']),
        ('goal_budget', 'Inklusivt målbudget deles mellem ordinære mål, straffemål og selvmål.', ['pm.ordinary_intensity', 'pm.goal_event']),
        ('score', 'Pointkomponenterne summerer med bonus. Diagnostisk strafmiss tælles én gang via negative point.', ['pm.points', 'pm.penalty_miss_pts']),
        ('ts_discounts', 'TS v3 og v4.1 bruger samme shortlist. Hit og buffer er udiskonterede i begge arme.',
         ['ts.weights', 'ts.weights_v41', 'ts.shortlist_weights', 'ts.objective_increment']),
        ('ts_manager_state', 'Permanente salg og køb opdaterer købspris og bank. Kun den første handling anbefales udført.',
         ['ts.selling_price', 'ts.bank_after', 'ts.squad_after', 'ts.first_action']),
    ]
    statistical_components = [
        ('performance_offset', 'Regulariseret logistisk performance-offset', 'upstream.pre_xi_p'),
        ('dated_return', 'Betinget empirisk skadesretur med censorering', 'medical_return_cap'),
        ('start_calibration', 'Skaleret logistisk PR9-startkalibrering', 'pr9.p'),
        ('keeper_pool', 'Eksklusiv målmandsblanding med reservepulje', 'gk.minute_pmf'),
        ('formation_support', 'Fælles opstillingsblanding', 'lineup_components'),
        ('normal_physical', 'Betinget regulær tidslinje og fælles draw-indeks', 'timeline'),
        ('inclusive_intensity', 'Regulariseret holdintensitet', 'pm.lambda_home_goals'),
        ('penalty', 'Aktive takere og betinget konvertering', 'pm.conditional_penalty_conversion'),
        ('defcon', 'NB2 med kalibreret tærskel', 'pm.dc.p_cal'),
        ('bps', 'Fælles sæson-BPS og rangering', 'pm.bonus'),
    ]
    statistics = dict(variables=len(variables), direct_edges=direct_edges, shared=len(common),
                      shared_functions=sum(v['mathematical_type'] == 'function' for v in common.values()),
                      status=Counter(v['status'] for v in variables.values()), latex=sum(v['latex'] is not None for v in variables.values()),
                      stages=sum(len(operator['stages']) for operator in operators),
                      by_model=Counter(model for v in variables.values() for model in v['model_groups']))
    ts_parameters = list(factors(ts_composition['configuration'], ('ts',), 'ts'))
    ts_parameters.extend(factors(ts_composition['component_parameters'], (), 'ts'))
    return dict(schema='fpl.model-lab.library/2.0', source_revision=mm['source_revision'], manager_revision=ts_adapter.REVISION,
                groups=list(groups.values()), variables=list(variables.values()), aliases=aliases, functions=list(functions.values()),
                parameters=parameter_library(root, mm, pm, variables) + ts_parameters,
                constraints=[dict(id=i, definition=d, entries=e) for i, d, e in constraints],
                statistical_components=[dict(id=i, definition=d, entry=e) for i, d, e in statistical_components],
                statistics=statistics, time_layers=layers, operators=operators,
                compositions=[composition, joint_composition, ts_composition], evidence=evidence, replay=replay,
                pm_replay=pm_replay, ts_replay=ts_replay, input_archive=archive, research_log=research,
                gaps=[*mm['open'], *pm['limitations'], *ts['limitations']])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--manager-runtime', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    library = load_public_library(args.frozen, args.manager_runtime)
    args.out.write_text(json.dumps(library, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')
    print(json.dumps(library['statistics']))


if __name__ == '__main__':
    main()
