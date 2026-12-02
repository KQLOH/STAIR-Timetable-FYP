"""Original schedule-level rating statistic; never impute a missing response."""
from pathlib import Path
import csv,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,read,save,ref


def rating_statistics(scores):
    """scores[case][condition][rater] contains actual integer1..5 scores."""
    import numpy as np
    if len(scores)!=20 or any(set(case.get(c,{}))!={'R1','R2'} for case in scores.values() for c in ('AI','C1')):
        return {'status':'NOT_ASSESSABLE_MISSING_RATINGS','absolute_AI_median':None,'paired_median':None,'CI95':None}
    absolute=[];paired=[];raw=[];contingency=np.zeros((5,5),dtype=int)
    for key in sorted(scores):
        case=scores[key]
        for c in ('AI','C1'):
            a,b=(case[c][r] for r in ('R1','R2'))
            if any(type(v) is not int or not 1<=v<=5 for v in (a,b)):raise ValueError('INVALID_ACTUAL_RATING')
            contingency[a-1,b-1]+=1
        delta=[case['AI'][r]-case['C1'][r] for r in ('R1','R2')]
        raw.extend({'case_id':key,'rater':r,'difference':d} for r,d in zip(('R1','R2'),delta))
        absolute.append(np.mean(list(case['AI'].values())));paired.append(np.mean(delta))
    paired=np.asarray(paired);rng=np.random.default_rng(20260909);draws=rng.integers(0,20,(10000,20))
    n=contingency.sum();weights=np.abs(np.arange(5)[:,None]-np.arange(5)[None,:])/4
    observed=(contingency*weights).sum()/n
    expected=np.outer(contingency.sum(1),contingency.sum(0))/n
    denominator=(expected*weights).sum()/n
    return {'status':'COMPLETE_ACTUAL_NUMERIC_RATINGS_ONLY_NOT_FULL_H4','schedules':20,'raw_ratings':80,
        'absolute_AI_median':float(np.median(absolute)),'paired_median':float(np.median(paired)),
        'CI95':np.quantile(np.median(paired[draws],axis=1),[.025,.975]).tolist(),'seed':20260909,
        'numeric_usefulness_gate':bool(np.median(absolute)>=4 and np.median(paired)>=1),
        'raw_rater_differences':raw,'schedule_differences':paired.tolist(),
        'AI_gt_C1':int((paired>0).sum()),'AI_eq_C1':int((paired==0).sum()),'AI_lt_C1':int((paired<0).sum()),
        'weighted_kappa':None if not denominator else float(1-observed/denominator),
        'raw_agreement':float(np.trace(contingency)/n),'contingency':contingency.tolist()}


def main():
    folder=ROOT/'data/private_review/Research_Phase3_20261201'
    rows=list(csv.DictReader((folder/'Human_Review/Ratings_Blank.csv').open(encoding='utf-8')))
    # This invocation audits the existing unfilled materials only. Future actual
    # imports need real eligibility/identity/claim-lock checks, not this audit.
    filled=[r for r in rows if r['usefulness_1_to_5'].strip()]
    save(OUT/'Actual_Human_Evidence_Status.json',{'ratings_file':ref(folder/'Human_Review/Ratings_Blank.csv'),
        'rating_rows':len(rows),'actual_filled_scores':len(filled),'actual_raters_confirmed':0,
        'statistics':rating_statistics({}),'actual_claim_reviews':0,'no_imputation':True,
        'claim_unit_binding':ref(OUT.parent/'Research_Phase4_20261201/claim_consolidation.json'),
        'reuse_boundary':'Existing20-schedule/output hashes only. New source/output records cannot inherit old review or ratings.'})

if __name__=='__main__':main()
