"""Intake actual judgements for the new source/output-bound partial RQ4 arm."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import DEST,read,save,ref,sha
from tools.research_review_workflow import validate_export


def main():
    p=argparse.ArgumentParser();p.add_argument('--review',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    raw=json.loads(args.review.read_text(encoding='utf-8-sig'));manifest=read(DEST/'RQ4_Partial_Review_Import_Manifest.json')
    role=next((r for r in manifest['roles'] if r['role']==raw.get('role')),None)
    if role is None:raise ValueError('UNKNOWN_NEW_SOURCE_REVIEW_ROLE')
    for source in role['source_bindings']:
        if sha(ROOT/source['path'])!=source['sha256']:raise ValueError('SOURCE_OR_OUTPUT_BINDING_CHANGED')
    result=validate_export(raw,role)
    save(args.out,{'actual_submission_path':str(args.review.resolve()),'actual_submission_sha256':sha(args.review),
        'role':role['role'],'reviewer_supplied':raw.get('reviewer'),'actual_review_date_supplied':raw.get('review_date'),
        'source_bound_manifest':ref(DEST/'RQ4_Partial_Review_Import_Manifest.json'),**result,
        'scope':'Partial18case actual judgement; cannot complete the original20-schedule H4 or fill missing source/ratings automatically.'})
    print(json.dumps({k:result[k] for k in ('status','filled','required','eligible_self_report')}))


if __name__=='__main__':main()
