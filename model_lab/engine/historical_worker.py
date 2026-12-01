"""Run the pinned October backtest in a disposable process."""

import argparse
import gzip
from pathlib import Path
from unittest.mock import patch

from model_lab.engine.contracts import DRAWS, canonical, real, require

ARMS = ('reference', 'no-joint-roles')
ROLE_OPERATOR = 'b.mm-pm.historical-role-strength@1.0.0'
ROLE_ARM = 'role-strength'


def role_configuration(strength):
    # The kernel accepts finite strength >=0. Keep the research window within
    # the reviewed policy scale, with zero explicitly retaining the joint step.
    require(real(strength,0,1),'Historical joint-role strength must be in [0,1]')
    return {'operator':ROLE_OPERATOR,'joint_role_assignment':True,'strength':float(strength)}


def run(inputs, source, out, arm, strength=None):
    # The historical source has its own forecast contract and fixture offsets.
    # The November Workspace runtime requires inputs that did not exist then.
    import backtest_current_season_b as backtest

    require((arm==ROLE_ARM)==(strength is not None),'Only the role-strength operator takes this parameter')
    strength = role_configuration(strength)['strength'] if arm==ROLE_ARM else None
    original_run = backtest.run
    samples = None

    def capture(*args, **config):
        nonlocal samples
        require(samples is None and config['assignment_history'] is not None and config['assignment_strength']==.5,
                'The archived backtest did not bind the reviewed role policy')
        require(config['draws']==DRAWS and config['physical_minutes'] and config['conditional_penalties'],
                'Unexpected historical kernel configuration')
        if arm=='no-joint-roles':
            # This is the matched control already called by run_joint_gk_preview.current.
            config.update(assignment_history=None, assignment_strength=None)
        elif arm==ROLE_ARM:
            config['assignment_strength'] = strength
        scored, moments, audit, baseline = original_run(*args, **config)
        samples = [{'fixture_uuid':r.fixture_uuid, 'player_uuid':r.player_uuid, 'scenarios':r.scenarios}
                   for r in scored.itertuples()]
        return scored, moments, audit, baseline

    # Use the pinned scalar exporter. Its later --export-scenarios flag did
    # not exist at this numerical revision, so capture the same run vectors.
    with patch.object(backtest,'run',capture):
        receipt = backtest.replay(inputs,source,out,draws=DRAWS)
    require(samples is not None,'The backtest did not generate scenarios')
    document = {'cutoff':receipt['cutoff'],'gw':receipt['gw'],'draws':DRAWS,'records':samples}
    (out/'scenarios.json.gz').write_bytes(gzip.compress(canonical(document)+b'\n',mtime=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--arm',choices=(*ARMS,ROLE_ARM),required=True)
    parser.add_argument('--strength',type=float)
    args = parser.parse_args()
    run(args.inputs,args.source,args.out,args.arm,args.strength)


if __name__=='__main__':
    main()
