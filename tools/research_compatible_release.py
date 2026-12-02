"""Source-derived calendar oracle and amended branch seal BEFORE inference."""
from pathlib import Path
from datetime import date,datetime,time,timedelta
from zoneinfo import ZoneInfo
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,DEST,OUT,PRIVATE,CONFIRMED,read,save,ref,sha


def run():
    from backend.research.spring2026_oracle import STATE_FIELDS,compile_oracle
    from backend.research.spring2026_release import FileEvidence
    from backend.models.event import stable_session_key
    gold=read(CONFIRMED/'Frozen_Gold_530.json')['records'];pages=[];family='comsats-lahore-fall2026-public-web';first=date(2026,12,7);zone=ZoneInfo('Asia/Karachi')
    for name in sorted({r['source_class'] for r in gold}):
        cases=[]
        for r in gold:
            if r['source_class']!=name:continue
            c=r['annotation'];sid=r['record_id'];day=first+timedelta(days=c['day_of_week']-1)
            payload={k:None for k in STATE_FIELDS};payload.update(schema_version='m6-local-v1',stable_key=stable_session_key(family,name,sid),
                source_family_id=family,timetable_id=name,source_session_id=sid,source_timezone='Asia/Karachi',
                title=' · '.join(c.get(k) for k in ('course_code','course_name','session_type','section') if c.get(k)),cohort_id=name,
                occurrences=[{'start':datetime.combine(day,time.fromisoformat(c['start_time']),zone).isoformat(),
                    'end':datetime.combine(day,time.fromisoformat(c['end_time']),zone).isoformat(),'source_local_date':day.isoformat()}],excluded_dates=[],
                course_code=c['course_code'],course_name=c['course_name'],session_type=c['session_type'],section=c['section'],lecturer=c['lecturer'],location=c['venue'])
            cases.append({'row_id':name+':'+sid,'stable_key':payload['stable_key'],'target':'EVENT','expected_payload':payload,'reference_event_id':sid,
                'evidence_ids':['source_annotations','team_confirmation','controlled_week']})
        pages.append({'page_id':name,'initial_snapshot':[],'authority':{'edition_effective_interval':'controlled_week','timezone':'controlled_week',
            'class_exceptions':'controlled_week','independent_reference':'source_annotations'},'cases':cases})
    evidence={'source_annotations':ref(CONFIRMED/'Frozen_Gold_530.json'),
        'team_confirmation':ref(OUT/'Confirmed_Source_Release_v1/Confirmed_HS_KQ_Review.json'),
        'controlled_week':ref(PRIVATE.parent/'Source_First_Review/Controlled_Calendar_Reference_Proposals.json')}
    document={'schema_version':'spring2026-independent-source-oracle-v1','basis':'INDEPENDENT_SOURCE_REFERENCE',
        'gold_sha256':sha(CONFIRMED/'Frozen_Gold_530.json'),'evidence':evidence,'pages':pages,
        'disclosure':'Reuses generic source-case compiler schema; actual source family is Fall2026web. Independent of predictions, D2team source review, controlled week, not external source verification or institutional exception absence.'}
    save(DEST/'Source_Calendar_Cases.json',document);oracle=compile_oracle(ROOT,FileEvidence.model_validate(ref(DEST/'Source_Calendar_Cases.json')))
    assert len(oracle['rows'])==568;save(DEST/'Source_Calendar_Oracle.json',oracle)
    previous=read(PUBLIC/'Compatibility_and_Execution_Freeze.json')
    previous.update(runner=ref(ROOT/'tools/research_compatible_execution.py'),
        actual_source_oracle=ref(DEST/'Source_Calendar_Oracle.json'),
        predecessor_input_preparation_seal=ref(PUBLIC/'Compatibility_and_Execution_Freeze.json'),
        pre_inference_context_binding='P1/B3 use identical scenario-contextualised graph; A01body/domain comparisons retained. This binding correction occurred before any candidate inference.',
        release_status='AMENDED_NEW_SOURCE_TEST_ONLY_BRANCH; NOT_ORIGINAL_SPRING2026_R000_OR_PRODUCTION_AUTHORITY',
        baseline_input_disclosure='Same fullsourcePDF/raster/native-word pool; strongest B2 uses full native headers, selected P1 uses frozen OCR header/native body acquisition. No weaker comparator substituted.')
    save(PUBLIC/'Independent_Execution_Release_v2.json',previous)
    print('Sealed568-row source oracle and matched-context amended execution branch before candidate extraction predictions.')


if __name__=='__main__':run()
