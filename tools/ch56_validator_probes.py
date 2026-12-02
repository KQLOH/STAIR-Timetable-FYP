"""Paired pure-validator probes against the original committed implementation."""
from copy import deepcopy
from datetime import datetime,timedelta
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from tools.ch56_experiments import OUT,save,sha
from backend.analysis.grounded import validate_output,provider_input
from backend.analysis.service import analyze
from test_grounded_analysis import request,answer


def main():
    before_path=OUT/'baseline_source/backend/analysis/grounded.py'
    spec=importlib.util.spec_from_file_location('ch56_original_grounded',before_path)
    old=importlib.util.module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)
    q,a,_=request();payload=provider_input(q,analyze(q,a));cases=[]
    def case(name,change,valid=False):
        p=deepcopy(payload);r=answer(p);change(p,r);cases.append((name,p,r,valid))
    case('valid_control',lambda p,r:None,True)
    case('allowlisted_but_busy_overlap',lambda p,r:p['allowed_windows'][0].update(p['busy_intervals'][0]))
    def buffer(p,r):
        stop=datetime.fromisoformat(p['busy_intervals'][0]['start'])
        p['allowed_windows'][0].update(start=(stop-timedelta(hours=1)).isoformat(),end=stop.isoformat())
    case('allowlisted_but_buffer_overlap',buffer)
    case('allowlisted_outside_availability',lambda p,r:p.update(availability_intervals=[]))
    case('naive_datetime',lambda p,r:p['allowed_windows'][0].update(start=datetime.fromisoformat(p['allowed_windows'][0]['start']).replace(tzinfo=None).isoformat()))
    case('reversed_interval',lambda p,r:p['allowed_windows'][0].update(end=(datetime.fromisoformat(p['allowed_windows'][0]['start'])-timedelta(hours=1)).isoformat()))
    case('coerced_no_window_string',lambda p,r:r.update(no_window='false'))
    case('unknown_id',lambda p,r:r['recommendations'][0].update(window_id='UNKNOWN'))
    case('duplicate_id',lambda p,r:r['recommendations'].append(deepcopy(r['recommendations'][0])))
    rows=[]
    for name,p,r,valid in cases:
        result={'id':name,'expected_valid':valid,'payload':p,'raw_output':r}
        for method,fn in [('baseline',old.validate_output),('final',validate_output)]:
            try:fn(r,p);accepted=True
            except (ValueError,TypeError,KeyError):accepted=False
            result[method+'_accepted']=accepted
        rows.append(result)
    summary={'scope':'INVENTED_CORRUPT_ALLOWLIST_AND_SCHEMA_PROBES_NOT_RQ4_SCORES',
        'baseline_source_sha256':sha(before_path),'final_source_sha256':sha(ROOT/'backend/analysis/grounded.py'),
        'invalid_cases':sum(not r['expected_valid'] for r in rows),
        'baseline_invalid_rejected':sum(not r['expected_valid'] and not r['baseline_accepted'] for r in rows),
        'final_invalid_rejected':sum(not r['expected_valid'] and not r['final_accepted'] for r in rows),
        'valid_controls':sum(r['expected_valid'] for r in rows),
        'final_false_rejections':sum(r['expected_valid'] and not r['final_accepted'] for r in rows)}
    save(OUT/'rq4/operational_validator_raw.json',rows)
    save(OUT/'rq4/operational_validator_metrics.json',summary)
    print(summary,flush=True)


if __name__=='__main__':main()
