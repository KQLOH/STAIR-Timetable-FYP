"""Reproduce authorised development stages in a fresh, non-overwriting namespace."""
import argparse,importlib,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import research_phase2 as phase

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-name',required=True)
    parser.add_argument('--stages',default='extraction,extraction_matched,axis,risk,recommendations,ablations,crosscheck,deferred_full')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',args.run_name):parser.error('Use a simple unique run name.')
    phase.OUT=phase.OUT.parent/args.run_name;phase.PRIVATE=phase.PRIVATE.parent/args.run_name
    if phase.OUT.exists() or phase.PRIVATE.exists():parser.error('Output exists; choose a fresh run name.')
    stages=args.stages.split(',')
    allowed={'extraction','extraction_matched','axis','risk','recommendations','ablations','crosscheck','deferred_full'}
    if set(stages)-allowed:parser.error('Unknown stage.')
    if any(s in stages for s in ('ablations','crosscheck','deferred_full')):
        required={'recommendations'} if 'ablations' in stages else set()
        if any(s in stages for s in ('crosscheck','deferred_full')):required.add('extraction')
        if not required<=set(stages):parser.error('Include extraction for source diagnostics and recommendations for model ablations.')
    phase.preserve();phase.protocol();phase.freeze()
    for stage in stages:
        if stage in ('extraction','extraction_matched','axis','risk','recommendations'):getattr(phase,stage)()
        else:
            module=importlib.import_module('tools.research_phase2_'+stage)
            module.OUT=phase.OUT;module.PRIVATE=phase.PRIVATE
            module.register();module.run()
    print('Fresh results:',phase.OUT)

if __name__=='__main__':main()
