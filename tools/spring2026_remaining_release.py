"""Verify a subsequent registered branch against the unchanged selected point."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.research.integrity import file_sha256
from backend.research.models import ResearchBundle
from backend.research.spring2026_release import Release,verify_release
from backend.research.frozen_development_ledger import FrozenDevelopmentLedger
from backend.review.selection import FrozenConfiguration
from backend.review.operating_point import ValidationInput

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path,required=True);args=parser.parse_args()
    plan=read(args.plan);h=ROOT/'outputs/Chapter56_Experiment_Handover';base=ROOT/'data/private_review/Spring2026_PRE02_Binding'
    accepted=base/'field_evidence_v8_glyphs/formal_pre02_cached_v2';closed=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2'
    amend=base/'spring2026_branch_extension_amendment.json';config=FrozenConfiguration.model_validate(read(accepted/'selected_configuration.json'))
    binding=read(h/'PRE02_Execution/formal_development_result_v8.json')
    ledger=FrozenDevelopmentLedger(accepted/'development_input.json',accepted/'pre02_selection.json',trusted_ledger_sha256=binding['formal_input_sha256'],trusted_selection_sha256=binding['selection_sha256'],selected_configuration=config)
    corpus=ResearchBundle.model_validate(read(closed/'pre01_corpus_bundle.json'));dev=ResearchBundle.model_validate(read(base/'authorized_development_v2/pre01_gold_bundle.json'))
    validation=ValidationInput.model_validate(read(ROOT/'data/private_review/Spring2026_PRE03_v1/validation_input.json'));pre03=read(ROOT/'data/private_review/Spring2026_PRE03_v1/pre03_selection.json')
    template=read(h/'R000_Execution_v2/R001_release.json')
    for stage in plan['branches']:
        output=ROOT/stage['output_directory'];output.mkdir(exist_ok=True)
        artifacts={**template['artifacts'],**{key:ref(ROOT/path) for key,path in stage['artifacts'].items()}}
        release=Release.model_validate({**template,'branch':stage['branch'],'recorded_at':datetime.now(timezone.utc),
            'artifacts':artifacts})
        result=verify_release(release,amendment_path=amend,trusted_digest=file_sha256(amend),evidence_root=ROOT,
            corpus_bundle=corpus,development_bundle=dev,development=ledger,pre02=ledger.record,validation=validation,pre03=pre03)
        save(output/'branch_release.json',release.model_dump(mode='json'));save(output/'branch_readiness.json',result)
        save(output/'release_binding.json',ref(output/'branch_readiness.json'))
        print(json.dumps(result),flush=True)

if __name__=='__main__':main()
