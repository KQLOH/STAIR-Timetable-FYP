"""Approved D6 local-model branch on the presampled D2-verified cohort.

Preparation and execution are separate. All real reviews remain external to
this runner; it never creates independent rater scores or human confirmations.
"""
import argparse
from copy import deepcopy
from datetime import date,datetime,time,timedelta,timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid5,NAMESPACE_URL
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.models.event import CanonicalTimetable,CanonicalEvent,EventRevision,EventIdentity
from backend.models.evidence import SourceDocument,EvidenceSpan
from backend.analysis.models import AnalysisInput,binding
from backend.analysis.service import analyze,SETTINGS
from backend.analysis.grounded import PROMPT,PROMPT_DIGEST,provider_input,validate_output
from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256

H=ROOT/'outputs/Chapter56_Experiment_Handover';OUT=H/'R005_Formal_Local_v1'
PRIVATE=ROOT/'data/private_review/Spring2026_Formal_v1/r005'
MODEL=Path('C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b')
WEIGHTS='fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe'

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}

class TeamReferenceAuthority:
    """Exact frozen D2 reference binding; no external-verifier identity minted."""
    def __init__(self,request,source):self.expected=binding(request);self.source=source
    def assess(self,request):return (binding(request)==self.expected,'D2_AUTHORIZED_TEAM_REFERENCE_BOUND')
    def proof(self,request):
        if not self.assess(request)[0]:return None
        return {'authority_kind':'D2_AUTHORIZED_HS_KQ_TEAM','source_record':self.source,
                'independent_external_verification_claimed':False,'synthetic':False}

def prepare():
    OUT.mkdir(exist_ok=True);PRIVATE.mkdir(exist_ok=True)
    cohort=read(H/'PRE01_Final_Closure/complete_schedule_manifest_v1.json')
    assert len(cohort['schedules'])==20 and all(s['eligible'] and s['source_complete'] for s in cohort['schedules'])
    gold_path=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/test_gold_manifest.json'
    gold=read(gold_path)['events']
    resolved=[json.loads(l) for l in (ROOT/'data/private_review/Spring2026_corpus_closure_v1/source_labels_resolved.jsonl').read_text(encoding='utf-8').splitlines()]
    zone=ZoneInfo('Asia/Karachi');requests=[]
    for index,schedule in enumerate(cohort['schedules'],1):
        chosen=[e for e in gold if e['page_id'] in schedule['source_page_ids']]
        assert {e['source_session_id'] for e in chosen}==set(schedule['source_sessions'])
        document=chosen[0]['source_document_id'];authority='controlled-manual-reference:'+schedule['schedule_id']
        spans=[EvidenceSpan(evidence_id=authority,source_document_id=document,route='authority',
            raw_text='Approved controlled single-occurrence dates '+ ' '.join((date(2026,5,4)+timedelta(days=d)).isoformat() for d in range(7))+
            ' Asia/Karachi; explicit availability weekdays 08:00-18:00. Not institutional effective dates or actual personal availability.')]
        events=[]
        for e in chosen:
            row=next(r for r in resolved if r['source_session_id']==e['source_session_id']);spans.append(EvidenceSpan.model_validate(row['source_evidence']))
            revision=deepcopy(e['label']['revision']);c=revision['content'];local=date(2026,5,4)+timedelta(days=c['day_of_week']-1)
            c.update(date=local.isoformat(),source_timezone='Asia/Karachi',cohort_id=schedule['cohort'])
            for obs in revision['observations']:
                if obs['field_name'] in {'date','source_timezone','cohort_id'}:
                    obs.update(state='PRESENT',origin='authority',evidence_ids=[authority],justification='Approved controlled evaluation assumption, not an institutional fact.')
            revision=EventRevision.model_validate(revision)
            identity=EventIdentity(event_id=uuid5(NAMESPACE_URL,e['source_session_id']),status='CONFIRMED',
                source_family_id='comsats-lahore-spring2026',timetable_id=schedule['cohort'],
                stable_source_session_id=e['source_session_id'],
                stable_key=__import__('backend.models.event',fromlist=['stable_session_key']).stable_session_key('comsats-lahore-spring2026',schedule['cohort'],e['source_session_id']),
                evidence_ids=(row['source_evidence']['evidence_id'],))
            events.append(CanonicalEvent(candidate_id=e['reference_event_id'],identity=identity,revision=revision,extraction_status='EXTRACTED'))
        packet=CanonicalTimetable(source=SourceDocument(source_document_id=document,content_sha256='33c45b459875c617686a83be6849bdf6d830fb5da9c269b7e1c9ea66d10d252c',
            route='native_pdf',content_hash_basis='original_bytes',media_type='application/pdf',source_family_id='comsats-lahore-spring2026',timetable_id=schedule['cohort']),evidence=tuple(spans),events=tuple(events))
        availability=[{'start':datetime.combine(date(2026,5,4)+timedelta(days=d),time(8),zone),
                       'end':datetime.combine(date(2026,5,4)+timedelta(days=d),time(18),zone)} for d in range(5)]
        request=AnalysisInput(event_set_id=f'R005-M{index:02d}',profile='m7-development-v1',packet=packet,
            scope={'scope_id':f'R005-M{index:02d}','timetable_id':schedule['cohort'],'cohort_id':schedule['cohort'],
                'start':'2026-05-04','end':'2026-05-10','timezone':'Asia/Karachi'},
            declared_kind='HUMAN_REVIEWED_APPLICATION',availability=availability,long_block_minutes=180,
            context={'timezone_evidence_ids':[authority]})
        authority_object=TeamReferenceAuthority(request,ref(gold_path));c1=analyze(request,authority_object)
        if not c1['completeness']['trusted_complete']:raise ValueError({'schedule':schedule['schedule_id'],'diagnostics':c1['diagnostics']})
        payload=provider_input(request,c1)
        if any(value in json.dumps(payload) for value in (schedule['cohort'],'COMSATS','cui-sp26')):raise ValueError('Provider payload contains institutional identifiers')
        requests.append({'masked_id':f'M{index:02d}','source_schedule':schedule['schedule_id'],'request':request.model_dump(mode='json'),
            'source_reference_status':'MANUALLY_VERIFIED_REFERENCE_UNDER_D2','reference_binding':ref(gold_path),
            'C1_raw_arithmetic':c1,'provider_payload':payload})
    save(PRIVATE/'frozen_requests.json',requests)
    model_files={p.name:file_sha256(p) for p in MODEL.iterdir() if p.is_file()}
    if model_files.get('model.safetensors')!=WEIGHTS:raise ValueError('Approved local model weights changed')
    save(OUT/'provider_settings.json',{'model':'Qwen/Qwen2.5-0.5B-Instruct','revision':'7ae557604adf67be50417f59c2c2f167def9a775',
        'weights_sha256':WEIGHTS,'model_file_sha256':model_files,'prompt_id':'p1a_grounded_recommendation_v1','prompt':PROMPT,
        'prompt_digest':PROMPT_DIGEST,'do_sample':False,'max_new_tokens':700,'deadline_seconds':30,'retries':0,
        'temperature':0,'local_files_only':True,'dtype':'float32','device':'cpu','cpu_threads':2,'seed':20260905,
        'C1':'Existing deterministic arithmetic, facts-only delivery; same exact manually verified source packet.',
        'availability':'Controlled weekdays 08:00-18:00, not actual student preference; original 60min/15min-grid/15min-buffer policy.',
        'window_policy':SETTINGS,'freeze_requests':ref(PRIVATE/'frozen_requests.json'),'cohort':ref(H/'PRE01_Final_Closure/complete_schedule_manifest_v1.json'),
        'execution_adapter':ref(Path(__file__).resolve()),'core_files':{p:file_sha256(ROOT/p) for p in ('backend/analysis/service.py','backend/analysis/grounded.py','config/m7-development-v1.json')}})
    save(OUT/'provider_privacy.json',{'approval':ref(H/'PRE01_Final_Closure/confirmed_branch_decisions.json'),
        'mode':'OFFLINE_LOCAL_ONLY','external_API_calls':0,'input':'Pseudonymised numerical/temporal facts and window IDs only; no course labels, names, credentials, institution or source IDs.',
        'training':'No training/gradient operations, static verified weights, model.eval and inference_mode.',
        'network':'HF_HUB_OFFLINE=1; TRANSFORMERS_OFFLINE=1; local_files_only=True; no endpoint or API key.',
        'retention':'Research evidence retained in private_review; redacted summary and separately masked outputs only in handover.',
        'scope':'Approved D6 local substitution; no assertion about external provider policies or institutional permissions.'})
    save(OUT/'independent_review_procedure.json',{'objective_checker':'An eligible non-originating checker reviews all 20 actual claim/window records; AI preliminary assessments explicitly marked.',
        'usefulness_raters':'Two eligible experienced raters, independent original 1-5 scores on separately randomised masked 40-item bundles.',
        'ineligible_independent_raters':['HS','KQ','Codex preparer'],'reason':'HS/KQ verified Gold; do not represent their team approvals as blind independent usefulness ratings.',
        'orders':{'rater1':'PCG64 seed 20260905','rater2':'PCG64 seed 20260906'},'returned_ratings':0,
        'score_lock':'No final FC/usefulness adjudication or H4 support until applicable actual independent assessments are returned.',
        'pending_action':'Review new generated outputs only. No repeat Gold review or signature requested.'})
    print('Prepared 20 source-complete controlled reference requests; no generation yet',flush=True)

def execute():
    import time as clock
    release=read(OUT/'release_binding.json');path=ROOT/release['path']
    if file_sha256(path)!=release['sha256'] or read(path)['status']!='READY_FOR_BRANCH':raise ValueError('R005 release not verified')
    settings=read(OUT/'provider_settings.json')
    if file_sha256(PRIVATE/'frozen_requests.json')!=settings['freeze_requests']['sha256'] or file_sha256(MODEL/'model.safetensors')!=WEIGHTS:raise ValueError('Frozen inputs changed')
    for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY'):os.environ[key]='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,StoppingCriteria,StoppingCriteriaList
    torch.set_num_threads(2);torch.manual_seed(20260905)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,local_files_only=True)
    model=AutoModelForCausalLM.from_pretrained(MODEL,local_files_only=True,dtype=torch.float32).eval()
    class Deadline(StoppingCriteria):
        def __init__(self,start):self.start=start
        def __call__(self,*_args,**_kwargs):return clock.perf_counter()-self.start>=30
    for item in read(PRIVATE/'frozen_requests.json'):
        dest=PRIVATE/(item['masked_id']+'_result.json')
        if dest.exists():continue
        payload=item['provider_payload'];c1=deepcopy(item['C1_raw_arithmetic']);c1['recommendations']=[]
        c1['completeness']['effective_kind']='D2_AUTHORIZED_TEAM_VERIFIED_COMPLETE';c1['completeness']['proof']['independent_external_verification_claimed']=False
        delivered=deepcopy(c1);raw_text=None;raw=None;checked=None;error=None;tokens=0;elapsed=0
        if not payload['allowed_windows']:
            status='DETERMINISTIC_NO_WINDOW';checked={'claims':[],'recommendations':[],'no_window':True}
        else:
            messages=[{'role':'system','content':PROMPT},{'role':'user','content':json.dumps(payload,ensure_ascii=True)}]
            prompt=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
            encoded=tokenizer(prompt,return_tensors='pt');start=clock.perf_counter()
            with torch.inference_mode():generated=model.generate(**encoded,do_sample=False,max_new_tokens=700,
                stopping_criteria=StoppingCriteriaList([Deadline(start)]),pad_token_id=tokenizer.eos_token_id)
            elapsed=clock.perf_counter()-start;tokens=generated.shape[1]-encoded['input_ids'].shape[1]
            raw_text=tokenizer.decode(generated[0,encoded['input_ids'].shape[1]:],skip_special_tokens=True)
            try:
                if elapsed>=30:raise TimeoutError('TOTAL_DEADLINE_EXCEEDED')
                raw=json.loads(raw_text);checked=validate_output(raw,payload);status='VALIDATED'
            except (ValueError,TypeError,TimeoutError) as exc:
                status='FACTS_ONLY_FALLBACK';error=type(exc).__name__
        if checked:delivered['recommendations']=checked['recommendations']
        save(dest,{'masked_id':item['masked_id'],'status':status,'raw_provider_text':raw_text,'raw_provider_JSON':raw,
            'checked_output':checked,'C1_delivered':c1,'P1A_delivered':delivered,'error_type':error,
            'elapsed_seconds':elapsed,'generated_tokens':tokens,'actual_external_calls':0,
            'provider_input_digest':digest(payload),'provider_input':payload,'objective_review':'AI_PRELIMINARY_NOT_INDEPENDENT_HUMAN_LOCKED',
            'privacy_settings':ref(OUT/'provider_privacy.json'),'provider_settings':ref(OUT/'provider_settings.json')})
        print(f'{item["masked_id"]}: {status}, {elapsed:.2f}s, {tokens} tokens',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['prepare','execute']);args=parser.parse_args()
    prepare() if args.stage=='prepare' else execute()
