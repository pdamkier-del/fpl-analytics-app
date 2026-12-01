"""Run a bounded offline Experiment Lab manifest with the reviewed operators."""

import argparse
from fcntl import flock, LOCK_EX, LOCK_NB
from importlib.metadata import version
from pathlib import Path
import platform
from resource import RUSAGE_CHILDREN, getrusage
from shutil import copytree
import signal
from subprocess import CalledProcessError, TimeoutExpired
from time import perf_counter

from model_lab.engine import builder, historical_role
from model_lab.engine.archive import RuntimePaths, read
from model_lab.engine.contracts import digest, require
from model_lab.engine.dispatcher import WorkerError
from model_lab.engine.historical import GWS, Origin, verify_runtime
from model_lab.engine.workspace import WorkspaceRunner
from model_lab.experiments import manifest
from model_lab.experiments.log import Log, put
from model_lab.site.historical_scores import score, trusted_replay


class Historical:
    def __init__(self,args,proposal):
        self.root=args.out/'role-replays'
        self.runtime,self.capsules,self.references=args.runtime,args.capsules,args.references
        self.repo=args.repo
        self.caches=args.role_cache
        self.weeks=proposal['weeks']
        require(self.weeks and all(type(gw) is int and gw in GWS for gw in self.weeks),'Unknown October origin')
        self.origins=[Origin.recover(self.runtime,self.capsules,gw) for gw in self.weeks]
        self.anchor=manifest.history_anchor(args.history)
        self.identity=verify_runtime(self.runtime)
        self.baseline=None

    def plan(self,proposal):
        return manifest.plan(proposal,history=self.anchor,origin_objects=self.origins,historical_runtime=self.identity)

    def run(self, arm, timeout):
        spec=arm['request']
        config=spec['configuration']
        value=config['strength']
        if value==.5 or not config['joint_role_assignment']:
            if self.baseline is None:
                self.baseline=score(self.runtime,self.capsules,self.references,self.repo,self.weeks)
            side='values' if config['joint_role_assignment'] else 'working'
            return {'request':spec,'scores':self.baseline,'side':side}, {'archive_origins':self.weeks,'worker_origins':[]}
        origins=historical_role.resolve(self.runtime,self.capsules,spec)
        target=self.root/arm['request_id']
        missing,reused=[],[]
        for origin in origins:
            name=f'gw{origin.gw}'
            baseline,_=trusted_replay(self.runtime,origin,self.references/name)
            for cache in [target,*self.caches]:
                path=cache/name
                if not path.is_dir():
                    continue
                # Avoid loading an unrelated cache for every strength.
                receipt=read(path/'receipt.json')
                if receipt['configuration']!=config:
                    continue
                historical_role.load_candidate(self.runtime,origin,path,baseline)
                if cache!=target:
                    copytree(path,target/name)
                reused.append(origin.gw)
                break
            else:
                missing.append(origin.gw)
        if missing:
            historical_role.replay(self.runtime,self.capsules,self.references,target,spec,weeks=missing,timeout=timeout)
        scores=score(self.runtime,self.capsules,self.references,self.repo,self.weeks,role_replays=target,role_request=spec)
        return {'request':spec,'scores':scores,'side':'working'}, {'archive_origins':reused,'worker_origins':missing}


class Transfers:
    def __init__(self,args):
        self.runner=WorkspaceRunner(RuntimePaths.from_document(read(args.paths)),cache_size=manifest.LIMIT,
                                    stage_cache=getattr(args,'stage_cache',None))

    def plan(self,proposal):
        return manifest.plan(proposal,runner=self.runner)

    def run(self,arm,timeout):
        return builder.run(self.runner,arm['request'],timeout=timeout)


def environment():
    return {'python':platform.python_version(),'system':platform.system(),'machine':platform.machine(),
            'libraries':{name:version(name) for name in ('numpy','pandas','scipy')}}


def run_batch(log, run_one, *, retry=False):
    """Persist each transition even when the reference fails or a worker is stopped."""
    arms=log.manifest['attempts']
    timeout=log.manifest['proposal']['budget_seconds']
    scope=environment()
    for arm in arms:
        current=log.latest.get(arm['ordinal'])
        if current and current['status']=='running':
            log.append(arm,'cancelled',reason='interrupted_process_recovered',elapsed_seconds=None)
        if current is None or retry and log.latest[arm['ordinal']]['status'] not in ('complete','planned'):
            log.append(arm,'planned')
    stop=None
    for arm in arms:
        current=log.latest[arm['ordinal']]
        if current['status']=='complete':
            log.result(current)  # Reject corrupt records before continuing.
            continue
        if current['status']!='planned':
            if arm['ordinal']==0:
                stop='reference_unavailable'
            continue
        if stop:
            log.append(arm,'not_run',reason=stop,elapsed_seconds=None)
            continue
        start=perf_counter()
        try:
            manifest.admit(arm)
        except (ValueError,TypeError,KeyError):
            event=log.append(arm,'rejected',reason='invalid_config',elapsed_seconds=round(perf_counter()-start,3))
        else:
            log.append(arm,'running',environment=scope)
            stop_after=False
            try:
                result,reused=run_one(arm,timeout)
                require(result['request']==arm['request'],'Execution returned another request')
                artifact=log.save_result(result)
                facts={'artifact':artifact,'reuse':reused}
                status='complete'
            except KeyboardInterrupt:
                status,facts='cancelled',{'reason':'interrupted_by_user'}
                stop_after=True
            except TimeoutExpired:
                status,facts='timeout',{'reason':'worker_time_budget'}
            except (WorkerError,CalledProcessError,ValueError,OSError) as exc:
                status,facts='failed',{'reason':type(exc).__name__}
            event=log.append(arm,status,elapsed_seconds=round(perf_counter()-start,3),**facts)
            if stop_after:
                stop='cancelled_batch'
        print(arm['ordinal'],arm['label'],event['status'],event.get('elapsed_seconds'),event.get('reuse') or event.get('reason') or '',flush=True)
        if arm['ordinal']==0 and event['status']!='complete':
            stop='reference_unavailable'


def execute(args,proposal):
    if proposal['kind']=='mm':
        require(all((args.runtime,args.capsules,args.references,args.history)),'Historical run needs verified October paths')
        engine=Historical(args,proposal)
    else:
        require(args.paths is not None,'TS needs the existing Workspace runtime paths')
        engine=Transfers(args)
    doc=engine.plan(proposal)
    args.out.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (args.out/'.lock').open('a') as lock:
        flock(lock,LOCK_EX|LOCK_NB)
        log=Log(args.out,doc)
        print('Manifest',log.identity,flush=True)
        if args.prepare_only:
            for arm in doc['attempts']:
                if arm['ordinal'] not in log.latest:
                    log.append(arm,'planned')
            return
        cold=not any(event['status']=='complete' for event in log.events)
        run_batch(log,engine.run,retry=args.retry)
        if cold and isinstance(engine,Transfers) and all(e['status']=='complete' for e in log.latest.values()):
            ref=doc['attempts'][0]
            original=log.result(log.latest[0])
            started=perf_counter()
            result,reused=engine.run(ref,proposal['budget_seconds'])
            require(result==original and all(reused.values()),'The warm dispatcher changed the reference result')
            put(args.out/'cache-measurement.json',{'reference_run':original['id'],'cold_seconds':log.latest[0]['elapsed_seconds'],
                'warm_seconds':round(perf_counter()-started,3),'reused':reused,'numerical_starts':dict(engine.runner.starts),
                'peak_worker_rss_kib':getrusage(RUSAGE_CHILDREN).ru_maxrss,'environment':environment()})
        print('Attempt totals',len(log.latest),len(log.events),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--proposal',type=Path)
    source.add_argument('--preset',choices=('mm','ts','invalid'))
    parser.add_argument('--out',required=True,type=Path)
    for name in ('runtime','capsules','references','history','paths'):
        parser.add_argument('--'+name,type=Path)
    parser.add_argument('--repo',type=Path,default=Path.cwd())
    parser.add_argument('--role-cache',type=Path,action='append',default=[])
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--retry',action='store_true')
    args=parser.parse_args()
    for name in ('runtime','capsules','references','history','paths','out','repo'):
        path=getattr(args,name)
        if path is not None:
            setattr(args,name,path.resolve())
    args.role_cache=[path.resolve() for path in args.role_cache]
    proposal=read(args.proposal) if args.proposal else manifest.example('mm' if args.preset=='mm' else 'ts')
    if args.preset=='invalid':
        proposal['hypothesis']='En stigende tidsvægt afvises før numerisk eksekvering.'
        proposal['candidates']=[manifest.weight_arm(1.05)]
    def stop(signum,frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    execute(args,proposal)


if __name__=='__main__':
    main()
