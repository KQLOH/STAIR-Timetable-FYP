"""Exact binomial group-failure bounds; descriptive unless calibration is independent."""
from math import comb, ceil, log

def upper_failure_bound(errors, groups, alpha=.05):
    if not 0 < alpha < 1 or type(errors) is not int or type(groups) is not int or not 0<=errors<=groups:
        raise ValueError('INVALID_BINOMIAL_COUNTS')
    if not groups or errors==groups:return 1.
    if errors==0:return 1-alpha**(1/groups)
    lower,upper=0.,1.
    for _ in range(70):
        p=(lower+upper)/2
        cdf=sum(comb(groups,k)*p**k*(1-p)**(groups-k) for k in range(errors+1))
        if cdf>alpha:lower=p
        else:upper=p
    return upper

def select_group_threshold(rows, thresholds, *, risk_limit=.05, alpha=.05, independent_calibration=False):
    """A group fails if any accepted row is wrong; no pooled event-risk certificate."""
    if not thresholds or not 0<risk_limit<1:raise ValueError('INVALID_RISK_POLICY')
    table=[]
    for threshold in thresholds:
        selected=[r for r in rows if r['score']>=threshold and r.get('eligible',True)]
        groups={r['group'] for r in selected}
        errors=sum(any(not r['correct'] for r in selected if r['group']==g) for g in groups)
        bound=upper_failure_bound(errors,len(groups),alpha/len(thresholds))
        table.append({'threshold':threshold,'accepted_rows':len(selected),'accepted_groups':len(groups),
                      'failed_groups':errors,'upper_bound':bound,'numerically_feasible':bool(groups) and bound<=risk_limit})
    feasible=[r for r in table if r['numerically_feasible']]
    chosen=min(feasible,key=lambda r:(-r['accepted_rows'],r['threshold'])) if feasible and independent_calibration else None
    return {'table':table,'selected':chosen,'independent_calibration':independent_calibration,
        'certification':'INDEPENDENT_GROUP_PAC_BOUND' if chosen else 'NO_CERTIFIED_OPERATING_POINT',
        'best_case_zero_error_groups_required':ceil(log(alpha/len(thresholds))/log(1-risk_limit)),
        'estimand':'Probability an accepted source group contains any incorrect accepted event; not pooled event risk/HFSL.'}
