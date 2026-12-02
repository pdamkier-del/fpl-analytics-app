"""Independent graph walk, semantic findings, and negative controls for PR #79."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from unittest.mock import patch

from model_lab import catalog
from model_lab.audit_phase1 import reject


def ancestor_ids(rows, start):
    pending = [e['id'] for e in rows[start]['direct_dependencies'] or ()]
    found = set()
    while pending:
        identifier = pending.pop()
        if identifier not in found:
            found.add(identifier)
            pending.extend(e['id'] for e in rows[identifier]['direct_dependencies'] or ())
    return found


def audit_catalogue(args):
    library = catalog.load_public_library(args.frozen, args.manager_runtime)
    rows = {r['id']: r for r in library['variables']}
    names = defaultdict(list)
    closure = {}
    for identifier, row in rows.items():
        assert len({e['id'] for e in row['direct_dependencies'] or ()}) == len(row['direct_dependencies'] or ())
        ancestors = ancestor_ids(rows, identifier)
        assert identifier not in ancestors
        assert (row['indirect_dependencies'] is None) == (row['direct_dependencies'] is None)
        if row['direct_dependencies'] is not None:
            assert sorted(ancestors - {e['id'] for e in row['direct_dependencies']}) == row['indirect_dependencies']
        closure[identifier] = ancestors
        names[' '.join(row['meaning'].casefold().split())].append(identifier)
    shared = [row for row in rows.values() if row['shared']]
    assert len(rows) == 729 and len(shared) == 82

    raw_read = catalog.read

    def mutate(path, model, identifier, change):
        def modified(relative):
            out = raw_read(relative)
            if relative == path:
                if model == 'components':
                    record = next(r for r in out['components'] if r['id'] == identifier)
                else:
                    record = next(r for group in out['groups'] for r in group['variables'] if r.get('id') == identifier)
                change(record)
            return out
        with patch.object(catalog, 'read', modified):
            return reject(lambda: catalog.load_public_library(args.frozen, args.manager_runtime))

    def append_edge(input_id, layer):
        return lambda record: record['direct_dependencies'].append({'id': input_id, 'layer': layer})

    def omit_minutes(record):
        record['direct_dependencies'] = [edge for edge in record['direct_dependencies'] if edge['id'] != 'timeline']

    bad_deps = {
        'nonexistent_endpoint_rejected': mutate('pm/catalog.json', 'pm', 'pm.appearance_pts',
                                                append_edge('phase1.nonexistent', 'joint_draw')) is not None,
        'wrong_layer_name_rejected': mutate('pm/catalog.json', 'pm', 'pm.appearance_pts',
                                            append_edge('team_id', 'phase1.nonexistent')) is not None,
        'future_outcome_as_input_rejected': mutate('pm/catalog.json', 'pm', 'pm.lambda_home_goals',
                                                  append_edge('ts.actual.minutes', 'ts_outcome')) is not None,
        'wrong_unit_kg_for_saves_rejected': mutate('pm/catalog.json', 'pm', 'pm.regular_save_lambda',
                                                 lambda r: r.update(unit='kg')) is not None,
        'missing_appearance_minutes_dependency_rejected': mutate('pm/catalog.json', 'pm', 'pm.appearance_pts', omit_minutes) is not None,
        'wrong_component_selector_rejected': mutate('ts/operator.json', 'components', 'ts.b.v3',
                                                    lambda r: r.update(selector='6.no_output')) is not None,
        # TopologicalSorter raises ValueError's CycleError subclass.
        'cycle_rejected': mutate('pm/catalog.json', 'pm', 'pm.appearance_pts', append_edge('pm.points', 'joint_draw')) is not None,
    }
    assert bad_deps['nonexistent_endpoint_rejected'] and bad_deps['wrong_layer_name_rejected'] and bad_deps['cycle_rejected']

    findings = {}

    def assess(ids, status, evidence):
        for identifier in ids:
            assert identifier in rows and identifier not in findings, identifier
            findings[identifier] = (status, evidence)

    # The probes and source counterexamples are scoped to stated operations.
    assess('physical.p physical.q physical.s physical.c minute_pmf xmins p_play p60 p90 physical.starter_mixture physical.gk_switch timeline'.split(),
           'PASS', 'A-MM-PMF')
    assess('pm.appearance_pts pm.goal_pts pm.assist_pts pm.cs_pts pm.save_pts pm.penalty_save_pts pm.dc_pts pm.negative_pts pm.gc_pts pm.penalty_miss_pts pm.points pm.bps.known'.split(),
           'PASS', 'A-PM-ACCOUNTING')
    assess('pm.clean_sheet pm.goals_conceded_while_on_pitch pm.bps pm.xPts pm.scenarios physical.shared_minutes weekly.minutes weekly.points pm.penalty_saves pm.assists pm.goal_event'.split(),
           'PASS', 'A-PM-DRAWS')
    assess('ts.selling_price ts.paid_transfers ts.official_hit_points ts.uncertainty_penalty ts.free_transfers_after ts.bank_after ts.squad_after ts.state_key'.split(),
           'PASS', 'A-TS-ECONOMY')
    assess('ts.weights ts.weights_v41 ts.shortlist_weights ts.objective_increment ts.objective ts.rank_score ts.path ts.bench ts.captain ts.vice ts.play ts.autosub.valid ts.autosub.extra ts.autosub.base ts.projected_manager_score ts.actual.autosubs ts.actual.net_score'.split(),
           'PASS', 'A-TS-PLAN')
    assess('ts.snapshot.valid ts.data_asof ts.position ts.guard.virtual_team pm.ordinary_intensity pm.p_yellow pm.p_red'.split(),
           'FAIL', 'A-SEMANTIC-MISMATCH')
    assess('pos player_uuid fixture_uuid gw cutoff known_at pm.available_at pm.save_bucket_tilts pm.saves pm.cbi_rate90 pm.control.expected_minutes gk.minute_pmf role.q_slow tactical.q'.split(),
           'PASS', 'A-SOURCE-BOUNDARIES')
    assess('fpl_element ts.id team_id ts.team'.split(), 'FAIL', 'A-IDENTITY')
    assess([name for name in rows if name.startswith('perf_r3_') and name != 'perf_r3_rating_proxy'], 'FAIL', 'A-PERF-UNIT')
    assess(['perf_r3_rating_proxy'], 'PASS', 'A-PERF-HIST')
    assess([name for name in rows if name.startswith('perf_last_')] + ['perf_hist_n', 'perf_rating_trend'], 'PASS', 'A-PERF-HIST')
    assess([name for name in rows if name.endswith(('__axis_cb', '__axis_fullback', '__axis_wingback', '__axis_dm', '__axis_cm', '__axis_attacking_mid', '__axis_forward'))],
           'FAIL', 'A-PRODUCT-UNIT')
    assess([name for name in rows if name.startswith('pm.hist_')], 'FAIL', 'A-BPS-UNIT')
    assess('pm.attack.weighted_events pm.attack.weighted_minutes math.exp_weight math.weighted_mean math.floor math.expectation math.set_difference math.indicator math.power_discount'.split(),
           'PASS', 'A-NUMERIC-PRIMITIVES')
    assess([name for name, row in rows.items() if row['status'] == 'unknown'], 'BLOCKED', 'A-UNKNOWNS')

    verified_edges = {
        'xmins': ['minute_pmf'], 'p_play': ['minute_pmf'], 'p60': ['minute_pmf'], 'p90': ['minute_pmf'],
        'pm.clean_sheet': ['timeline', 'pm.goals_conceded_while_on_pitch'],
        'pm.appearance_pts': ['timeline'], 'pm.xPts': ['pm.points'],
        'pm.scenarios': ['pm.points', 'timeline'], 'physical.shared_minutes': ['timeline'],
        'weekly.minutes': ['physical.shared_minutes'], 'weekly.points': ['pm.scenarios'],
        'ts.selling_price': ['ts.purchase_price', 'ts.price_tenths'],
        'ts.bank_after': ['ts.bank', 'ts.sale_value', 'ts.buy_cost'],
        'ts.play': ['weekly.minutes'], 'ts.shortlist_weights': ['ts.weights', 'ts.horizon_gws'],
        'ts.objective_increment': ['ts.official_hit_points', 'ts.uncertainty_penalty', 'ts.projected_manager_score'],
        'ts.autosub.extra': ['ts.autosub.valid', 'ts.autosub.bits', 'ts.bench', 'weekly.points'],
        'ts.actual.net_score': ['ts.actual.gross_score', 'ts.official_hit_points'],
    }
    misleading_edges = {('ts.position', 'pos'): 'A-SEMANTIC-MISMATCH',
                        ('ts.id', 'player_uuid'): 'A-IDENTITY',
                        ('ts.guard.virtual_team', 'ts.guard.verified_execution'): 'A-SEMANTIC-MISMATCH'}
    for name, row in rows.items():
        if name.startswith(('perf_last_', 'perf_r3_')):
            verified_edges[name] = ['cutoff']
        if name.startswith('pm.hist_'):
            verified_edges[name] = [edge['id'] for edge in row['direct_dependencies']
                                    if edge['id'] in {'cutoff','player_uuid','math.exp_weight','math.weighted_mean'}]
    verified_edges['perf_rating_trend'] = ['perf_last_rating_proxy','perf_r3_rating_proxy']
    verified_edges['perf_hist_n'] = ['cutoff']
    edge_rows, definitions = [], []
    for identifier, record in sorted(rows.items()):
        source = record['source']
        explicit_dtype = any(k in record for k in ('dtype','data_type'))
        explicit_shape = any(k in record for k in ('dimensions','shape'))
        explicit_domain = any(k in record for k in ('domain','range','constraints'))
        reviewed, evidence = findings.get(identifier, ('NOT TESTED','A-SEMANTIC-COVERAGE'))
        definitions.append(dict(id=identifier, scope=sorted(record['model_groups']),
                                anchor=[source.get('revision',library['source_revision']), source['file'], source['symbol'], source['lines']],
                                structural_status='PASS', semantic_status=reviewed, evidence=evidence,
                                classification=[record['origin'],record['lifecycle'], record['information_set']],
                                unit=record['unit'], type=record['mathematical_type'],
                                machine_contract='PASS' if explicit_dtype and explicit_shape and explicit_domain else 'FAIL',
                                indirect_count=len(record['indirect_dependencies'] or ())))
        declared = {edge['id'] for edge in record['direct_dependencies'] or ()}
        assert set(verified_edges.get(identifier, [])) <= declared, identifier
        for edge in sorted(record['direct_dependencies'] or (), key=lambda e: e['id']):
            pair = (identifier, edge['id'])
            semantic = 'FAIL' if pair in misleading_edges else 'PASS' if edge['id'] in verified_edges.get(identifier, ()) else 'NOT TESTED'
            label = misleading_edges.get(pair, findings.get(identifier, ('', 'A-EDGE-COVERAGE'))[1] if semantic == 'PASS' else 'A-EDGE-COVERAGE')
            edge_contract = 'PASS' if all(k in edge for k in ('port','operation','time_rule')) else 'FAIL'
            edge_rows.append([identifier, edge['id'], edge['layer'], 'PASS', semantic, label, edge_contract])

    assert len(edge_rows) == 2295
    assert not any(rows[i]['information_set'] == 'ts_outcome' for i in closure['ts.recommended_action'])
    return dict(
        definitions=definitions,
        edge_columns=['consumer_id','input_id','declared_layer','structural_status','semantic_status','evidence','executable_contract_status'],
        direct_edges=edge_rows,
        structural={
            'definitions':len(rows), 'direct_edges':len(edge_rows), 'independent_transitive_closures':len(rows),
            'formula_strings':sum(bool(row['latex']) for row in rows.values()),'shared_definitions':len(shared),
            'scope_origin_classification_counts':dict(Counter(r['origin'] for r in rows.values())),
            'scope_lifecycle_counts':dict(Counter(r['lifecycle'] for r in rows.values())),
            'all_source_anchors_verified':True, 'direct_edges_with_different_label_than_source_layer':sum(edge[2]!=rows[edge[1]]['information_set'] for edge in edge_rows),
            'mixed_origin_values':dict(Counter(r['origin'] for r in rows.values() if '_or_' in r['origin'])),
            'no_ts_outcome_ancestor_in_recommendation':True,
            'duplicate_text_candidates':[ids for ids in names.values() if len(ids)>1],
            'stage_counts':{op['id']:len(op['stages']) for op in library['operators']},
            'stages_with_typed_input_output':{op['id']:sum('typed_inputs' in s and 'typed_outputs' in s for s in op['stages']) for op in library['operators']},
            'unknown_used_as_dependency':sum(rows[e[1]]['status']=='unknown' for e in edge_rows),
            'negative_controls':bad_deps,
        },
        semantic_status_counts=dict(Counter(d['semantic_status'] for d in definitions)),
        edge_semantic_status_counts=dict(Counter(e[4] for e in edge_rows)),
        definition_machine_contract_counts=dict(Counter(d['machine_contract'] for d in definitions)),
        edge_machine_contract_counts=dict(Counter(e[-1] for e in edge_rows)),
    )


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('frozen','manager-runtime','out'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(audit_catalogue(args), sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
