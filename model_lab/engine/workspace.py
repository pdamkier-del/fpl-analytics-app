"""Run the approved one-component sensitivity tests with the existing Dispatcher."""
import argparse
import base64
import json
from collections import Counter, OrderedDict
from pathlib import Path
import subprocess
import tempfile
from threading import RLock

from model_lab.engine.archive import LAB, MANIFEST_SHA256, RuntimePaths, file_sha, read
from model_lab.engine.contracts import DRAWS, PORTS, REFERENCE_RNG, canonical, digest, keys, require
from model_lab.engine.dispatcher import Dispatcher
from model_lab.engine.operators import MATCH, OPERATORS, PLAN, WEEK, WEIGHTED_PLAN, validate_composition
from model_lab.ts.replay import synthetic_manager

REQUEST = 'fpl.model-lab.workspace-request/1.0'
RESULT = 'fpl.model-lab.workspace-run/1.0'
SIGNED = 'fpl.model-lab.workspace-signed/1.0'
PUBLIC_INDEX = 'fpl.model-lab.workspace/1.0'
CAPABILITIES = {
    'mm': {'definition':'pm.mm.start_minutes_mean','kind':'hypothetical_input','operator':MATCH,
           'field':'start_minutes_mean','min':1,'max':90,'unit':'physical_minute','nullable':True},
    'pm': {'definition':'pm.appearance_pts','kind':'hypothetical_scoring','operator':MATCH,
           'field':'appearance_bonus','values':[0,1],'unit':'fpl_point'},
    'ts': {'definition':'ts.weights_v41','kind':'approved_configuration','operator':PLAN,
           'field':'rho','values':[.6,.9],'shortlist_rho':.6,'unit':'factor'},
}
DEMO_FIXTURE = 'live-2026-27-fpl-121'
DEMO_PLAYER = '3f25f3e8-deb4-5121-abaf-e0c9f890735f'
ADAPTERS = ('engine/archive.py','engine/contracts.py','engine/dispatcher.py','engine/operators.py','engine/worker.py',
            'mm/adapter.py','mm/replay.py','pm/adapter.py','ts/adapter.py','ts/replay.py')


def reference_for(forecast):
    composition = read(LAB/'ts/composition-gw13.json')
    require(forecast['forecast_sha256'] == composition['forecast_sha256'], 'Reference composition has another origin')
    identity = {'schema':'fpl.model-lab.workspace-reference/1.0','composition':composition['composition_sha256'],
                'origin':forecast['forecast_sha256'],'cutoff':forecast['data_asof'],'season':forecast['season'],
                'gws':forecast['gws'],'mm_pm_source':composition['model_source'],
                'manager_source':composition['manager_source'],'rng':REFERENCE_RNG,'manifest_sha256':MANIFEST_SHA256,
                'rho':.6,'shortlist_rho':.6}
    return {**identity,'id':digest(identity)}


def request(reference, fixture_uuid, intervention):
    return {'schema':REQUEST,'reference':reference['id'],'origin':reference['origin'],
            'fixture_uuid':fixture_uuid,'intervention':intervention}


def compose(engine, reference, spec):
    keys(spec, ('schema','reference','origin','fixture_uuid','intervention'),'workspace request')
    require(spec['schema']==REQUEST and spec['reference']==reference['id'] and spec['origin']==reference['origin'],
            'Request does not identify this immutable reference')
    require(isinstance(spec['fixture_uuid'],str) and spec['fixture_uuid'] in engine.origin,'Unknown original fixture')
    change = spec['intervention']
    require(isinstance(change,dict),'Expected one intervention')
    kind = change.get('kind')
    if kind=='reference':
        keys(change,('kind',),'reference intervention')
        args = {}
    elif kind=='mm':
        keys(change,('kind','player_uuid','start_minutes_mean'),'MM intervention')
        args = {'override':{k:v for k,v in change.items() if k!='kind'}}
    elif kind=='pm':
        keys(change,('kind','appearance_bonus'),'PM intervention')
        args = {'appearance_bonus':change['appearance_bonus']}
    elif kind=='mm-pm':
        keys(change,('kind','player_uuid','start_minutes_mean','appearance_bonus'),'Combined MM/PM intervention')
        require(type(change['appearance_bonus']) is int and change['appearance_bonus']==1,
                'Combined experiment requires the approved appearance rule')
        args = {'override':{key:change[key] for key in ('player_uuid','start_minutes_mean')},
                'appearance_bonus':change['appearance_bonus']}
    elif kind=='ts':
        keys(change,('kind','rho'),'TS intervention')
        args = {'rho':change['rho']}
    else:
        raise ValueError('Unapproved intervention')
    manifest = engine.manifest(fixture_id=spec['fixture_uuid'],**args)
    validate_composition(manifest,engine._original)
    return manifest


def runtime_key(paths, reference):
    # The pinned adapters also validate their checkouts inside each worker.
    # Check before reusing a worker receipt in this local interpreter.
    for path,commit,scope in ((paths.frozen,reference['mm_pm_source'],('src','scripts','model')),
                              (paths.manager,reference['manager_source'],('src','scripts','model','service'))):
        actual = subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
        require(actual==commit,'Numerical checkout revision differs from the reference')
        changed = subprocess.check_output(['git','-C',str(path),'status','--porcelain','--',*scope],text=True)
        require(not changed,'Pinned numerical checkout has changes')
    return digest({'reference':reference,'adapters':{name:file_sha(LAB/name) for name in ADAPTERS},
                   'ports':{name:port.document() for name,port in PORTS.items()}})


def compact_plan(plan):
    detail = plan['plan']
    fields = ('gw','incoming','outgoing','bank_before','bank_after','free_transfers_before','free_transfers_after',
              'transfers','official_hit_points','projected_manager_score')
    return {'weights':detail['weights'],'horizon':detail['horizon_gws'],'objective':detail['objective'],
            'path':[{key:row[key] for key in fields} for row in detail['path']],
            'lineup':[{'id':row['id'],'role':row['role']} for row in plan['lineup']],
            'forecast':plan['forecast_sha256'],'manager':plan['manager_state_sha256']}


class WorkspaceRunner:
    """In-process reuse of authenticated typed stages, scoped to one archive and runtime."""

    def __init__(self, paths, *, cache_size=5, stage_cache=None):
        self.engine = Dispatcher(paths)
        self.archive = self.engine.archived()
        forecast = self.engine.read(self.archive,'archive_forecast')
        self.reference = reference_for(forecast)
        self.paths = paths
        self.players = {row['player_uuid']:row for row in forecast['players']}
        self.state = self.engine.manager_state(synthetic_manager(forecast),forecast['data_asof'])
        self.cache_size = cache_size
        self.stage_cache = stage_cache
        self.cache = {op:OrderedDict() for op in (MATCH,WEEK,PLAN,WEIGHTED_PLAN)}
        self.starts = Counter()
        self.lock = RLock()

    def _stage(self, operator, config, parents, runtime, timeout, reuse):
        cache = self.cache[operator]
        key = digest({'operator':operator,'config':config,'parents':[a.identity for a in parents],'runtime':runtime})
        if key in cache:
            cache.move_to_end(key)
            reuse[operator] = True
            return cache[key]
        saved = self.stage_cache.get(key) if self.stage_cache is not None else None
        reuse[operator] = saved is not None
        if saved is not None:
            port = OPERATORS[operator].outputs[0]
            output = self.engine._sign(producer=operator,name=port,parameters=config,parents=parents,
                                       value=json.loads(saved)['value'])
            require(output.body==saved,'Cached stage lineage differs')
            self.engine.read(output,port)
        else:
            self.starts[operator] += int(operator!=WEEK)
            if operator==WEEK:
                output = self.engine.weekly(*parents)
            else:
                output = self.engine.start(operator,config,*parents).result(timeout)
            if self.stage_cache is not None:
                self.stage_cache.put(key,output.body)
        cache[key] = output
        if len(cache)>self.cache_size:
            cache.popitem(last=False)
        return output

    def run(self, spec, *, timeout=360):
        # Single flight per local session. An interrupted worker cannot publish
        # a partial artifact or leave a successful cache entry for its stage.
        with self.lock:
            manifest = compose(self.engine,self.reference,spec)
            runtime = runtime_key(self.paths,self.reference)
            artifacts, proof, reuse = self.execute(manifest,runtime,timeout)
            fixture, weekly, plan = artifacts
            sample = self.engine.read(fixture,'fixture_samples')
            plan_data = compact_plan(self.engine.read(plan,'recommendation'))
            projection = self._projection(sample)
            body = {'schema':RESULT,'request':spec,'manifest':manifest,'runtime':runtime,'proof':proof,
                    'artifacts':{MATCH:fixture.identity,WEEK:weekly.identity,PLAN:plan.identity},
                    'class':'reference' if spec['intervention']['kind']=='reference' else 'hypothetical',
                    'clock':REFERENCE_RNG,'plan':plan_data,'fixture':projection}
            return {**body,'id':digest(body)},reuse

    def execute(self, manifest, runtime, timeout, *, plan_runtime=None):
        stages = validate_composition(manifest,self.engine._original)
        reuse = {}
        fixture = self._stage(MATCH,stages[0]['parameters'],(self.archive,),runtime,timeout,reuse)
        weekly = self._stage(WEEK,{},(self.archive,fixture),runtime,timeout,reuse)
        plan = self._stage(stages[2]['operator'],stages[2]['parameters'],(weekly,self.state),
                           plan_runtime or runtime,timeout,reuse)
        artifacts = fixture, weekly, plan
        return artifacts, self.engine.certify(manifest,artifacts), reuse

    def _projection(self,sample):
        fixture = {'uuid':sample['fixture_uuid'],'gw':sample['gameweek'],'ordinal':sample['ordinal'],
                   'draws':DRAWS,'timeline':sample['timeline_sha256'],'events':sample['events_sha256'],
                   'bonus_bps':sample['bonus_bps_sha256'],'affected':[], 'rows':[]}
        if sample['override'] is None and not sample['appearance_bonus']:
            return fixture
        for row in sample['players']:
            uid = row['player_uuid']
            original = self.players[uid]
            week = next(item for item in original['weeks'] if item['gw']==sample['gameweek'])
            require([v['fixture_uuid'] for v in week['fixtures']]==[sample['fixture_uuid']], 'Incompatible player week')
            minutes, points = row['minute'], row['point']
            xmins = min(90.,max(0.,row['analytic_minute']))
            p_play = min(1.,max(0.,row['p_play']))
            numeric = {'id':original['id'],'uuid':uid,'xmin':xmins,'play':p_play,'xp':sum(points)/DRAWS}
            for field,values in (('minutes',minutes),('points',points)):
                if values!=week['scenarios'][field]:
                    numeric[field] = values
            if ('minutes' in numeric or 'points' in numeric or abs(xmins-week['xmins'])>1e-8 or abs(p_play-week['p_play'])>1e-12):
                fixture['affected'].append(original['id'])
            fixture['rows'].append(numeric)
        return fixture


def signed_result(result, key):
    raw = canonical(result)
    public = subprocess.check_output(['openssl','pkey','-in',str(key),'-pubout','-outform','DER'])
    # Ed25519 signs exact bytes. Independent public-key trust belongs to the
    # importing browser. A public key carried by a result is never trusted.
    require(len(public)==44 and public.startswith(bytes.fromhex('302a300506032b6570032100')),'An Ed25519 key is required')
    with tempfile.NamedTemporaryFile() as source:
        source.write(raw)
        source.flush()
        signature = subprocess.check_output(['openssl','pkeyutl','-sign','-rawin','-inkey',str(key),'-in',source.name])
    from hashlib import sha256
    return {'schema':SIGNED,'key_sha256':sha256(public).hexdigest(),'payload':base64.b64encode(raw).decode(),
            'signature':base64.b64encode(signature).decode()}


def examples(runner, output):
    reference = runner.reference
    controls = [{'kind':'reference'},{'kind':'ts','rho':.9},
                {'kind':'mm','player_uuid':DEMO_PLAYER,'start_minutes_mean':44},{'kind':'pm','appearance_bonus':1}]
    output.mkdir(parents=True,exist_ok=True)
    index = {'schema':PUBLIC_INDEX,'reference':reference,'capabilities':CAPABILITIES,'examples':[]}
    recorded = set()
    for change in controls+[{'kind':'reference'}]:
        spec = request(reference,DEMO_FIXTURE,change)
        result, reuse = runner.run(spec)
        filename = change['kind']+'.json'
        path = output/filename
        if path.exists():
            require(path.read_bytes()==canonical(result)+b'\n','Run differs from the archived result')
        else:
            path.write_bytes(canonical(result)+b'\n')
        if filename not in recorded:
            index['examples'].append({'file':'workspace/'+filename,'request':spec,'run':result['id'],'reused':reuse})
            recorded.add(filename)
        print(change['kind'],result['id'],'reuse',reuse,flush=True)
    index['numerical_starts'] = dict(runner.starts)
    (output/'index.json').write_bytes(canonical(index)+b'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths',type=Path,required=True)
    modes = parser.add_subparsers(dest='operation',required=True)
    one = modes.add_parser('run')
    one.add_argument('--request',type=Path,required=True)
    one.add_argument('--signing-key',type=Path,required=True)
    both = modes.add_parser('examples')
    for mode in (one,both):
        mode.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    runner = WorkspaceRunner(RuntimePaths.from_document(read(args.paths)))
    if args.operation=='examples':
        examples(runner,args.out)
    else:
        result, _ = runner.run(read(args.request))
        args.out.write_bytes(canonical(signed_result(result,args.signing_key))+b'\n')
        print(result['id'],flush=True)


if __name__=='__main__':
    main()
