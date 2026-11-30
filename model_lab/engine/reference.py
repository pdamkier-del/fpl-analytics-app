"""Regenerate and compare the original GW13–18 receipts in fresh processes."""
import argparse
import json
from pathlib import Path

from model_lab.engine.archive import LAB, RuntimePaths, read
from model_lab.engine.contracts import require
from model_lab.engine.dispatcher import Dispatcher
from model_lab.engine.operators import PM_REFERENCE, TS_REFERENCE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths', required=True, type=Path)
    parser.add_argument('--evidence', required=True, type=Path)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True,exist_ok=True)
    engine = Dispatcher(RuntimePaths.from_document(read(args.paths)))
    jobs = []
    try:
        for operator, part, timing in ((TS_REFERENCE,'ts','runtime_seconds'),(PM_REFERENCE,'pm','seconds')):
            jobs.append((part,timing,engine.start_reference(operator)))
        for part,timing,job in jobs:
            value = engine.read(job.result(1500),'reference_receipt')
            reference = read(LAB/part/'replay-evidence.json')
            require({k:v for k,v in value.items() if k != timing} == {k:v for k,v in reference.items() if k != timing},
                    f'{part.upper()} diverges from frozen reference')
            (args.evidence/f'{part}-reference.json').write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
            print(f'{part.upper()} exact reference ({value[timing]})',flush=True)
    finally:
        for _,_,job in jobs:
            job.cancel()


if __name__ == '__main__':
    main()
