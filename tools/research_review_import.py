"""Validate an ACTUAL exported review into a new record, preserving raw evidence."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import PRIVATE,read,save,ref,sha
from tools.research_review_workflow import validate_export


def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('DUPLICATE_JSON_KEY')
        result[key]=value
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--review',required=True,type=Path);parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    payload=json.loads(args.review.read_text(encoding='utf-8-sig'),object_pairs_hook=unique_object)
    manifest=read(PRIVATE/'Human_Review_Workflow/Researcher_Import_Manifest_PRIVATE.json')
    expected=next((r for r in manifest['roles'] if r['role']==payload.get('role')),None)
    if expected is None:raise ValueError('UNKNOWN_REVIEW_ROLE')
    for source in expected['source_bindings']:
        if sha(ROOT/source['path'])!=source['sha256']:raise ValueError('SOURCE_VERSION_CHANGED')
    result=validate_export(payload,expected)
    review_path=args.review.resolve()
    submission={'path':str(review_path.relative_to(ROOT)) if review_path.is_relative_to(ROOT) else str(review_path),'sha256':sha(review_path)}
    save(args.out,{'actual_submission':submission,'binding_id':expected['binding_id'],'role':expected['role'],
        'reviewer_supplied':payload.get('reviewer'),'review_date_supplied':payload.get('review_date'),
        'eligibility_self_report':payload.get('eligibility'),**result,
        'scope':'Human submission only; not a fullH4pass, Gold approval or institutional identity verification. Researcher must retain original export and resolve actual discrepancies before locking scores.'})
    print(json.dumps({k:result[k] for k in ('status','filled','required','eligible_self_report','automatic_approval_created')}))

if __name__=='__main__':main()
