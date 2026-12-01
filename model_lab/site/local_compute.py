"""Run one typed request with the existing isolated Model Lab operators."""

import argparse
import signal
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from types import SimpleNamespace

from model_lab.engine import builder
from model_lab.engine.archive import RuntimePaths, read
from model_lab.engine.contracts import canonical, keys, require
from model_lab.engine.stage_cache import StageCache
from model_lab.engine.workspace import WorkspaceRunner, signed_result
from model_lab.experiments import report, run
from model_lab.experiments.log import Log, put

WORKER_SECONDS = 120
JOB_SECONDS = 900
METHODS = frozenset({'workspace', 'ts-function', 'experiment'})


def execute(config, job, folder, key, *, retry=False):
    stage_cache = StageCache(folder.parent.parent/'stages',key.read_bytes(),canonical(run.environment()))
    request = job['request']
    method = job['method']
    require(method in METHODS, 'Unknown browser request type')
    if method == 'experiment':
        historical = config.get('historical')
        args = SimpleNamespace(paths=Path(config['paths']), out=folder/'experiment',
                               prepare_only=False, retry=retry, role_cache=[], stage_cache=stage_cache)
        if request.get('kind') == 'mm':
            keys(historical, ('runtime','capsules','references','history','repo'), 'historical paths')
            vars(args).update({name:Path(path) for name,path in historical.items()})
        run.execute(args, request)
        log = Log(args.out, read(args.out/'manifest.json'))
        result = report.document(log, getattr(args,'history',None))
        reused = None
    else:
        runner = WorkspaceRunner(RuntimePaths.from_document(read(Path(config['paths']))),stage_cache=stage_cache)
        if method == 'workspace':
            result, reused = runner.run(request, timeout=WORKER_SECONDS)
        else:
            result, reused = builder.run(runner, request, timeout=WORKER_SECONDS)
    return {'envelope':signed_result(result, key), 'reuse':reused,
            'peak_worker_rss_kib':getrusage(RUSAGE_CHILDREN).ru_maxrss}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('config','job','out','key','receipt'):
        parser.add_argument('--'+name, required=True, type=Path)
    parser.add_argument('--retry', action='store_true')
    args = parser.parse_args()
    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGALRM, stop)
    signal.alarm(JOB_SECONDS)
    result = execute(read(args.config), read(args.job), args.out, args.key, retry=args.retry)
    put(args.receipt,result)


if __name__ == '__main__':
    main()
