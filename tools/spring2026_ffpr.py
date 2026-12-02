"""Post-release FFPR evaluation from immutable extraction and source snapshots."""
from datetime import datetime
from pathlib import Path
import json
import sys
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.spring2026_formal_score import read,save,csv_save
from backend.research.integrity import file_sha256

def main():
    h=ROOT/'outputs/Chapter56_Experiment_Handover';out=h/'R002_FFPR_v1'
    binding=read(out/'release_binding.json');p=ROOT/binding['path']
    if file_sha256(p)!=binding['sha256'] or read(p)['status']!='READY_FOR_BRANCH':raise ValueError('R002 FFPR gate not satisfied')
    source=read(ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json');cohort=read(h/'PRE01_Final_Closure/complete_schedule_manifest_v1.json')
    raw=[json.loads(l) for l in (ROOT/'data/private_review/Spring2026_Formal_v1/test_scoring_raw.jsonl').read_text(encoding='utf-8').splitlines()]
    rows=[];zone=ZoneInfo('Asia/Karachi')
    def minute(text):hh,mm=map(int,text.split(':'));return hh*60+mm
    def intersects(a,b,c,d):return max(a,c)<min(b,d)
    for schedule in cohort['schedules']:
        pages=set(schedule['source_page_ids']);refs=[]
        for page in source['pages']:
            if page['page_id'] not in pages:continue
            for case in page['cases']:
                occurrence,=case['expected_payload']['occurrences'];a=datetime.fromisoformat(occurrence['start']).astimezone(zone);b=datetime.fromisoformat(occurrence['end']).astimezone(zone)
                refs.append((a.isoweekday(),a.hour*60+a.minute,b.hour*60+b.minute))
        for method in ('P1','B3'):
            predictions=[p for record in raw if record['method']==method and record['page'] in pages for p in record['predictions']]
            for day in range(1,6):
                for start in range(480,1021,15):
                    end=start+60;busy=[p['fields'] for p in predictions if p['fields'].get('weekday')==day and p['fields'].get('start') and p['fields'].get('end')]
                    free=not any(intersects(start,end,minute(p['start'])-15,minute(p['end'])+15) for p in busy)
                    false=free and any(d==day and intersects(start,end,a-15,b+15) for d,a,b in refs)
                    rows.append({'schedule_id':schedule['schedule_id'],'method':method,'weekday':day,'start_minute':start,'end_minute':end,'predicted_free':free,'false_free':false})
    metrics={m:{'false_free':sum(r['false_free'] for r in rows if r['method']==m),'predicted_free':sum(r['predicted_free'] for r in rows if r['method']==m)} for m in ('P1','B3')}
    for result in metrics.values():result['ffpr']=result['false_free']/result['predicted_free'] if result['predicted_free'] else None
    csv_save(out/'formal_ffpr_intervals.csv',rows)
    original=read(h/'Formal_Test_Results_v1/h2_gate.json')
    if metrics!=original['FFPR']:raise ValueError('Source-oracle evaluation differs from preserved provisional calculation')
    save(out/'formal_ffpr_results.json',{'status':'EXECUTED_AFTER_BRANCH_RELEASE','schedules':20,'unique_groups':20,'calendar_scope':'Approved controlled week, not institutional effective dates',
        'weekdays':5,'candidate_minutes':60,'grid_minutes':15,'buffer_minutes':15,'opportunities_per_method':3700,'metrics':metrics,
        'preserved_pre_release_calculation':str((h/'Formal_Test_Results_v1/ffpr_intervals.csv').relative_to(ROOT)),
        'reuse_disclosure':'The earlier provisional arithmetic is retained. This registered branch was verified before this source-oracle evaluation; no extraction rerun or selection occurred.'})
    save(out/'h2_gate_final.json',{**original,'FFPR':metrics,'FFPR_branch_release':binding,'FFPR_status':'FORMAL_POST_RELEASE',
        'status':'NOT_SUPPORTED','reason':'The required strict CVR reduction fails (both zero), despite all six safeguards being satisfied.'})
    print(json.dumps(metrics),flush=True)

if __name__=='__main__':main()
