"""Freeze applicable branch inputs and verify R000 before test inference."""
from datetime import date,datetime,time,timedelta,timezone
from importlib.metadata import distributions
import json
import argparse
from pathlib import Path
import sys
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.research.integrity import file_sha256
from backend.research.models import ResearchBundle
from backend.research.spring2026_release import FileEvidence,Release,verify_pre01,verify_release
from backend.research.spring2026_oracle import compile_oracle,STATE_FIELDS
from backend.models.event import stable_session_key
from backend.reconstruction.models import digest
from backend.research.frozen_development_ledger import FrozenDevelopmentLedger
from backend.review.selection import FrozenConfiguration
from backend.review.operating_point import ValidationInput

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run-name',default='R000_Execution_v1')
    args=parser.parse_args()
    handover=ROOT/'outputs/Chapter56_Experiment_Handover';out=handover/args.run_name;out.mkdir(exist_ok=True)
    private=ROOT/'data/private_review/Spring2026_Formal_v1';private.mkdir(exist_ok=True)
    closed=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2'
    base=ROOT/'data/private_review/Spring2026_PRE02_Binding';v8=base/'field_evidence_v8_glyphs';accepted=v8/'formal_pre02_cached_v2'
    amend=base/'spring2026_branch_extension_amendment.json';trusted=file_sha256(amend)
    corpus=ResearchBundle.model_validate(read(closed/'pre01_corpus_bundle.json'))
    dev=ResearchBundle.model_validate(read(base/'authorized_development_v2/pre01_gold_bundle.json'))
    _,gate=verify_pre01(corpus,ROOT,amend,trusted,stage='corpus')
    if gate.status!='READY':raise ValueError(gate.reason_codes)
    config=FrozenConfiguration.model_validate(read(accepted/'selected_configuration.json'))
    binding=read(handover/'PRE02_Execution/formal_development_result_v8.json')
    ledger=FrozenDevelopmentLedger(accepted/'development_input.json',accepted/'pre02_selection.json',
        trusted_ledger_sha256=binding['formal_input_sha256'],trusted_selection_sha256=binding['selection_sha256'],selected_configuration=config)
    validation=ValidationInput.model_validate(read(ROOT/'data/private_review/Spring2026_PRE03_v1/validation_input.json'))
    pre03=read(ROOT/'data/private_review/Spring2026_PRE03_v1/pre03_selection.json')
    if pre03['selected_tau'] is None:raise ValueError('PRE-03 infeasible; test inference stays sealed')
    # Construct reference calendar states before accessing any test prediction.
    if not (private/'test_source_oracle.json').exists():
        evidence={'labels':ref(closed/'gold_manifest.json'),
            'source':ref(base/'original_comsats.pdf'),
            'controlled_authorisation':ref(handover/'PRE01_Final_Closure/confirmed_branch_decisions.json')}
        gold=read(closed/'test_gold_manifest.json');pages=[]
        for page in sorted((p for p in corpus.pages if p.partition=='test'),key=lambda p:p.page_id):
            cases=[]
            for event in gold['events']:
                if event['page_id']!=page.page_id:continue
                c=event['label']['revision']['content'];sid=event['source_session_id']
                key=stable_session_key('comsats-lahore-spring2026',page.timetable_id,sid)
                local=date(2026,5,4)+timedelta(days=c['day_of_week']-1)
                occurrence={k:datetime.combine(local,time.fromisoformat(c[field]),ZoneInfo('Asia/Karachi')).isoformat()
                    for k,field in (('start','start_time'),('end','end_time'))}
                occurrence['source_local_date']=local.isoformat()
                payload={k:None for k in STATE_FIELDS}
                payload.update(schema_version='m6-local-v1',stable_key=key,source_family_id='comsats-lahore-spring2026',
                    timetable_id=page.timetable_id,source_session_id=sid,source_timezone='Asia/Karachi',
                    title=' · '.join(c.get(k) for k in ('course_code','course_name','session_type','section') if c.get(k)),
                    cohort_id=page.timetable_id,occurrences=[occurrence],excluded_dates=[])
                for k in ('course_code','course_name','session_type','section','lecturer','location','location_detail',
                          'source_class_status','recurrence','teaching_weeks','excluded_weeks'):payload[k]=c.get(k)
                cases.append({'row_id':'calendar:'+event['reference_event_id'],'stable_key':key,'target':'EVENT',
                    'expected_payload':payload,'reference_event_id':event['reference_event_id'],'evidence_ids':['source','labels','controlled_authorisation']})
            pages.append({'page_id':page.page_id,'initial_snapshot':[],
                'authority':{'edition_effective_interval':'controlled_authorisation','timezone':'controlled_authorisation',
                    'class_exceptions':'controlled_authorisation','independent_reference':'labels'},'cases':cases})
        cases={'schema_version':'spring2026-independent-source-oracle-v1','basis':'INDEPENDENT_SOURCE_REFERENCE',
            'gold_sha256':gold['parent_corpus_gold_sha256'],'evidence':evidence,'pages':pages,
            'disclosure':'Oracle independent of predictions, source-derived under actual D2 team verification. Controlled one-week evaluation, not institutional effective dates or independent external verification.'}
        save(private/'test_source_cases.json',cases)
        oracle=compile_oracle(ROOT,FileEvidence.model_validate(ref(private/'test_source_cases.json')))
        save(private/'test_source_oracle.json',oracle)
    registries={
        'shared_ocr':{'protocol':'selected-v8-native-ocr-atlas-v1','adapter':ref(ROOT/'tools/spring2026_shared_atlas.py'),
            'same_raster_OCR_for':['B1','B2','P1','B3'],'present_Gold_values_provided':False,
            'source_absence':'Confirmed absence/identity is applied symmetrically; present reference values never enter decoding.',
            'OCR':'PSM11 full raster + selected PSM6 header/day/body atlas + frozen native line/word/glyph corroboration; atlas replay must match original readings exactly.',
            'tokens':'Native OCR token boxes; no inferred course/day/time fields become OCR tokens.'},
        'baseline_registry':{'baseline_plan':ref(handover/'baselines/plan.json'),
            'files':[ref(handover/'baseline_implementations'/name) for name in ('baseline_b1_v1.py','baseline_b2_axis_v2.py','chapter56_rules.py')],
            'registration':'Freeze existing Chapter 3 constructions and complete lexical registry byte-for-byte; no test tuning.',
            'normalization':'Source-observed literals and existing deterministic parsing only; unknown/missing remain unmatched. Source-absent fields have null references; invented fields count as FP.',
            'legacy_metadata':'Internal development and formal_execution_allowed flags confer no authority. This R000 gate controls release.',
            'B1_line_gap':0.35,'B1_horizontal_gap':2.0,'B2_row_gap':0.45,'B2_merged_span':'measured closed rule spans only'},
        'negative_control_disposition':{'status':'UNAVAILABLE','approval':ref(handover/'PRE01_Final_Closure/confirmed_branch_decisions.json'),
            'genuine_negative_controls':0,'report_separately':True,'fabricated_replacements':False},
        'matched_ablation_registry':{'P1':'constrained','B3':'unconstrained','disabled_in_B3':['T01','R01','C01','P01','P02'],
            'shared':['OCR','candidate graph','domains','base scores','caps','search order','ties','S01','S02'],
            'downstream_gates':['T02','D01'],'registry':'Existing selected production decoder, no algorithm change.'},
        'dependency_manifest':{'python':sys.version,'packages':sorted((d.metadata.get('Name') or '',d.version) for d in distributions())},
        'code_manifest':{'selected_production_root':(v8/'selected_production_snapshot').relative_to(ROOT).as_posix(),
            'selected_code_manifest':ref(v8/'code_manifest_cached_v2.json'),
            'actual_loaded_backend_root':str((v8/'selected_production_snapshot/backend').resolve()),
            'evaluation_adapter_files':[ref(ROOT/p) for p in ('tools/spring2026_validation_capture.py','tools/spring2026_validation_decode.py',
                'tools/spring2026_validation_select.py','tools/spring2026_shared_atlas.py','tools/spring2026_release_execution.py')],
            'verifier_files':[ref(ROOT/p) for p in ('backend/research/spring2026_release.py','backend/research/frozen_development_ledger.py','backend/review/registration.py')],
            'production_algorithm_changed':False,'dirty_tree':True,'base_commit':'91c164830b7e1fc0989762224547d574c3fb1fbf'},
    }
    for name,obj in registries.items():
        p=out/(name+'.json')
        if not p.exists():save(p,obj)
    artifacts={name:ref(out/(name+'.json')) for name in registries}
    artifacts.update(strict_evaluator=ref(base/'strict_matcher.py'),
        complete_schedule_cohort=ref(handover/'PRE01_Final_Closure/complete_schedule_manifest_v1.json'))
    config_files=read(v8/'pre02_input_cached_v2.json')['configuration_files']
    for key,item in config_files.items():
        if item['path'].startswith('backend/'):
            config_files[key]={**item,'path':(v8/'selected_production_snapshot'/item['path']).relative_to(ROOT).as_posix()}
    results=[]
    for branch in ('R001','R002_DECODER'):
        release=Release(schema_version='spring2026-amendment-v1',approved_amendment_sha256=trusted,
            corpus_pre01_digest=digest(gate.model_dump(mode='json')),pre02_digest=ledger.record['integrity_digest'],
            pre03_digest=pre03['integrity_digest'],configuration_digest=config.checksum(),recorded_at=datetime.now(timezone.utc),
            operator='Codex-technical-execution-under-recorded-owner-approval',branch=branch,artifacts=artifacts,configuration_files=config_files)
        result=verify_release(release,amendment_path=amend,trusted_digest=trusted,evidence_root=ROOT,corpus_bundle=corpus,
            development_bundle=dev,development=ledger,pre02=ledger.record,validation=validation,pre03=pre03)
        save(out/(branch+'_release.json'),release.model_dump(mode='json'));results.append(result)
        print(json.dumps(result),flush=True)
    save(out/'r000_readiness.json',{'status':'READY_FOR_DECLARED_BRANCHES','branches':results,
        'source_test_pages':[p.page_number for p in corpus.pages if p.partition=='test'],
        'protected_test_predictions_accessed_before_release':0,'validation_tau':pre03['selected_tau'],
        'remaining_branch_gates':'Other branches require their branch-specific release records; no implicit blanket release.',
        'test_reference_sha256':file_sha256(closed/'test_gold_manifest.json'),'oracle':ref(private/'test_source_oracle.json')})

if __name__=='__main__':main()
