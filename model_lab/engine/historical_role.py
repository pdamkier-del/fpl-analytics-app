"""Run the versioned October joint-role strength research operator."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from model_lab.engine.archive import file_sha, read
from model_lab.engine.contracts import DRAWS, canonical, digest, keys, require
from model_lab.engine.historical import GWS, Origin, check_result, checked, run_arm, shared_sources, verify_runtime
from model_lab.engine.historical_worker import ROLE_ARM, role_configuration

REQUEST = 'fpl.model-lab.role-strength-request/1.0'
RESULT = 'fpl.model-lab.role-strength-replay/1.0'


def request(strength, origins):
    return {'schema':REQUEST,'configuration':role_configuration(strength),
            'origins':[{'gw':o.gw,'id':o.metadata['id']} for o in origins]}


def resolve(runtime, capsules, spec):
    keys(spec,('schema','configuration','origins'),'role-strength request')
    cfg = spec['configuration']
    keys(cfg,('operator','joint_role_assignment','strength'),'role-strength configuration')
    require(spec['schema']==REQUEST and cfg==role_configuration(cfg['strength']) and cfg['joint_role_assignment'] is True,
            'Unknown historical research operator')
    origins=spec['origins']
    require(isinstance(origins,list) and 1<=len(origins)<=len(GWS),'Expected one to three verified October origins')
    result=[]
    for node in origins:
        keys(node,('gw','id'),'role-strength origin')
        require(type(node['gw']) is int and node['gw'] in GWS,'Unknown October origin')
        origin=Origin.recover(runtime,capsules,node['gw'])
        require(node['id']==origin.metadata['id'],'Role-strength request has different historical inputs')
        result.append(origin)
    require([o.gw for o in result]==sorted(set(o.gw for o in result)),'Role-strength origins must be unique and ordered')
    return result


def verify_backbone(origin, baseline, runtime, shared):
    require(baseline['origin']==origin.metadata and baseline['keeper_sources']==shared and
            {k:v for k,v in baseline['runtime'].items() if k!='adapter_sha256'}==
            {k:v for k,v in runtime.items() if k!='adapter_sha256'},'Candidate inputs or numerical source differ from the reference')


def replay(runtime, capsules, references, destination, spec, *, weeks=None, timeout=420):
    origins=resolve(runtime,capsules,spec)
    if weeks is not None:
        require(weeks and set(weeks)<={origin.gw for origin in origins},'Replay subset is outside the request')
        origins=[origin for origin in origins if origin.gw in weeks]
    identity=verify_runtime(runtime)
    cfg=spec['configuration']
    destination.mkdir(parents=True,exist_ok=True)
    from model_lab.site.historical_scores import trusted_replay
    for origin in origins:
        gw=origin.gw
        baseline, _=trusted_replay(runtime,origin,references/f'gw{gw}')
        shared=shared_sources(runtime,origin)
        verify_backbone(origin,baseline,identity,shared)
        target=destination/f'gw{gw}'
        require(not target.exists(),'Use a new historical candidate output directory')
        with TemporaryDirectory(dir=destination,prefix=f'role-gw{gw}-') as temp:
            stage=Path(temp)/'verified'
            elapsed=run_arm(runtime,origin,stage,ROLE_ARM,strength=cfg['strength'],timeout=timeout)
            forecast=check_result(origin,stage,'reference' if cfg['strength']==.5 else ROLE_ARM)
            if cfg['strength']==.5:
                for name, key in [('audit.json','audit_sha256'),('scenarios.json.gz','scenario_sha256')]:
                    checked(stage/name,baseline['arms']['reference'][key])
            require(shared_sources(runtime,origin)==shared and Origin.recover(runtime,capsules,gw).metadata==origin.metadata,
                    'A role-strength run changed its input bytes')
            doc={'schema':RESULT,'request':spec,'origin':origin.metadata,'runtime':identity,'keeper_sources':shared,
                 'reference_replay':baseline['id'],'draws':DRAWS,'rng':baseline['rng'],
                 'configuration':cfg,'configuration_sha256':digest(cfg),'forecast_sha256':digest(forecast),
                 'audit_sha256':file_sha(stage/'audit.json'),'scenario_sha256':file_sha(stage/'scenarios.json.gz')}
            (stage/'forecast.json').write_bytes(canonical(forecast)+b'\n')
            (stage/'receipt.json').write_bytes(canonical({**doc,'id':digest(doc)})+b'\n')
            (stage/'timings.json').write_bytes(canonical({'candidate_seconds':elapsed})+b'\n')
            stage.rename(target)
            print('Verified historical role replay',gw,cfg['strength'],doc['forecast_sha256'],elapsed,flush=True)


def load_candidate(runtime,origin,folder,baseline):
    receipt=read(folder/'receipt.json')
    require(receipt['schema']==RESULT and receipt['id']==digest({k:v for k,v in receipt.items() if k!='id'}) and
            receipt['reference_replay']==baseline['id'] and receipt['draws']==DRAWS and receipt['rng']==baseline['rng'],
            'Historical candidate receipt does not bind the reference')
    verify_backbone(origin,baseline,receipt['runtime'],receipt['keeper_sources'])
    require(receipt['runtime']==verify_runtime(runtime),'Unexpected role-strength runtime')
    spec=receipt['request']
    cfg=role_configuration(receipt['configuration']['strength'])
    require(spec['schema']==REQUEST and receipt['configuration']==spec['configuration']==cfg and
            receipt['configuration_sha256']==digest(cfg) and {'gw':origin.gw,'id':origin.metadata['id']} in spec['origins'],
            'Unexpected historical candidate configuration or origin')
    checked(folder/'audit.json',receipt['audit_sha256'])
    checked(folder/'scenarios.json.gz',receipt['scenario_sha256'])
    forecast=check_result(origin,folder,'reference' if cfg['strength']==.5 else ROLE_ARM)
    require(receipt['forecast_sha256']==digest(forecast),'Historical candidate forecast differs from receipt')
    return receipt,forecast


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('runtime','capsules','references','out'):
        parser.add_argument('--'+name,required=True,type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--request',type=Path)
    mode.add_argument('--strength',type=float)
    parser.add_argument('--gw',type=int,choices=GWS,action='append')
    args=parser.parse_args()
    runtime,capsules=args.runtime.resolve(),args.capsules.resolve()
    spec=(read(args.request) if args.request else
          request(args.strength,[Origin.recover(runtime,capsules,g) for g in sorted(args.gw or GWS)]))
    replay(runtime,capsules,args.references.resolve(),args.out.resolve(),spec)


if __name__=='__main__':
    main()
