"""Use the Workspace dispatcher to run a reviewed TS horizon function."""

import argparse
from pathlib import Path
from time import perf_counter

from model_lab.engine.archive import LAB, RuntimePaths, file_sha, read
from model_lab.engine.contracts import PORTS, canonical, digest, keys, require
from model_lab.engine.operators import MATCH, PLAN, WEEK, WEIGHTED_PLAN, builder_graph, validate_composition
from model_lab.engine.weight_expression import blend, compile_weights, power
from model_lab.engine.workspace import (DEMO_FIXTURE, WorkspaceRunner, compact_plan, request as workspace_request,
                                        runtime_key, signed_result)

REQUEST = 'fpl.model-lab.builder-ts-request/1.0'
RESULT = 'fpl.model-lab.builder-ts-run/1.0'
INDEX = 'fpl.model-lab.builder/1.0'


def request(reference, function):
    return {'schema':REQUEST,'reference':reference['id'],'origin':reference['origin'],
            'fixture_uuid':DEMO_FIXTURE,'function':function}


def builder_runtime(common):
    names = ('math_contracts.py','weight_expression.py','ts_weight_adapter.py','builder.py')
    return digest({'workspace':common,'sources':{name:file_sha(LAB/'engine'/name) for name in names}})


def run(runner, spec, *, timeout=360):
    keys(spec,('schema','reference','origin','fixture_uuid','function'),'TS Builder request')
    require(spec['schema']==REQUEST and spec['reference']==runner.reference['id'] and
            spec['origin']==runner.reference['origin'] and spec['fixture_uuid']==DEMO_FIXTURE,
            'Builder request has a different archive or fixture')
    compiled = compile_weights(spec['function'])
    manifest = runner.engine.manifest(fixture_id=spec['fixture_uuid'],function=compiled['manifest'])
    validate_composition(manifest,runner.engine._original)
    with runner.lock:
        runtime = runtime_key(runner.paths,runner.reference)
        variant_runtime = builder_runtime(runtime)
        artifacts, proof, reuse = runner.execute(manifest,runtime,timeout,plan_runtime=variant_runtime)
    recommendation = runner.engine.read(artifacts[-1],'recommendation')
    doc = {'schema':RESULT,'request':spec,'manifest':manifest,'runtime':variant_runtime,'workspace_runtime':runtime,
           'proof':proof,'artifacts':dict(zip((MATCH,WEEK,WEIGHTED_PLAN),(a.identity for a in artifacts),strict=True)),
           'function_id':compiled['sha256'],'plan':compact_plan(recommendation),'shortlist':recommendation['shortlist'],
           'transfers':recommendation['transfers'],
           'uncertainty_penalties':[a['uncertainty_penalty'] for a in recommendation['plan']['path']]}
    return {**doc,'id':digest(doc)}, reuse


def examples(runner, output):
    output.mkdir(parents=True,exist_ok=True)
    written = {}
    timings = {}
    for label, fn in (('reference',power(.6)),('v41',power(.9)),('blend',blend()),('repeat',blend())):
        started = perf_counter()
        result, reuse = run(runner,request(runner.reference,fn))
        timings[label] = {'seconds':round(perf_counter()-started,3),'reused':reuse}
        if label == 'repeat':
            require(result==written['blend'] and all(reuse.values()),'Repeat did not reproduce the cached result')
            break
        if label != 'reference':
            baseline = written['reference']
            require(all(result['artifacts'][op]==baseline['artifacts'][op] for op in (MATCH,WEEK)) and
                    result['shortlist']==baseline['shortlist'] and reuse[MATCH] and reuse[WEEK] and
                    result['proof']['manager_state_sha256']==baseline['proof']['manager_state_sha256'],
                    'Changing a TS function changed an upstream stage or shortlist')
        written[label] = result
        (output/f'{label}.json').write_bytes(canonical(result)+b'\n')
        print(label,result['id'],timings[label],flush=True)
    for label,rho in (('reference',.6),('v41',.9)):
        intervention = {'kind':'reference'} if rho==.6 else {'kind':'ts','rho':rho}
        original,_ = runner.run(workspace_request(runner.reference,DEMO_FIXTURE,intervention))
        weighted = written[label]
        require(weighted['plan']==original['plan'] and weighted['proof']['forecast_sha256']==original['proof']['forecast_sha256'],
                'Weighted operator differs from the frozen TS plan')
    nodes, external, _ = builder_graph(WEIGHTED_PLAN)
    index = {'schema':INDEX,'reference':runner.reference,'runtime':written['reference']['runtime'],
             'workspace_runtime':written['reference']['workspace_runtime'],
             'examples':{name:{'path':f'builder/{name}.json','id':doc['id']} for name,doc in written.items()},
             'graph':{'stages':nodes,'external':external,
                      'ports':{name:PORTS[name].document() for name in
                               ('archive_forecast','manager_state','fixture_samples','weekly_samples','recommendation')}},
             'parity':{'operator':PLAN,'rho':[.6,.9],'scope':'same full plan, objective, lineage and lineup IDs/roles'},
             'timings':timings,'numerical_starts':dict(runner.starts)}
    (output/'index.json').write_bytes(canonical(index)+b'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths',type=Path,required=True)
    modes = parser.add_subparsers(dest='operation',required=True)
    one = modes.add_parser('run')
    one.add_argument('--request',type=Path,required=True)
    one.add_argument('--signing-key',type=Path,required=True)
    batch = modes.add_parser('examples')
    for mode in (one,batch):
        mode.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    runner = WorkspaceRunner(RuntimePaths.from_document(read(args.paths)))
    if args.operation=='examples':
        examples(runner,args.out)
    else:
        result,_ = run(runner,read(args.request))
        args.out.write_bytes(canonical(signed_result(result,args.signing_key))+b'\n')
        print(result['id'],flush=True)


if __name__=='__main__':
    main()
