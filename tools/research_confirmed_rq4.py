"""Source-verified partial independent RQ4 machine arm; never a full20 pass.

Frozen methods only. Cohort eligibility precedes inference and does not inspect
available study windows. Remaining schedule/member evidence is not fabricated.
"""
from pathlib import Path
from collections import Counter
from datetime import date,datetime,time,timedelta,timezone
from uuid import uuid5,NAMESPACE_URL
from zoneinfo import ZoneInfo
import sys,json,asyncio,time as timer,os
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import OUT,PRIVATE,FINALPRIVATE,PUBLIC,DEST,read,save,ref,sha


def prepare():
    from backend.models.event import EventContent,FieldObservation,EventRevision,EventIdentity,CanonicalEvent,CanonicalTimetable,stable_session_key
    from backend.models.evidence import EvidenceSpan,SourceDocument
    from backend.analysis.models import AnalysisInput
    from backend.reconstruction.models import digest
    labels=read(DEST/'Team_Confirmed_Annotations_544.json')['records']
    excluded=[r['record_id'] for r in labels if r['source_uncertainty_preserved']]
    save(PUBLIC/'Confirmed_Ambiguous_Exclusion.json',{'user_decision':'Apply EXCLUDED_AMBIGUOUS to these14regions and exclude the five affected schedules from the complete-schedule cohort.',
        'basis':'Explicit user answer in this chat, subsequent to the1December2026 team confirmation.',
        'policy':'EXCLUDED_AMBIGUOUS','excluded_record_ids':excluded,'count':14,
        'excluded_cohort_sources':sorted({r['source_class'] for r in labels if r['record_id'] in excluded}),
        'raw_labels_and_uncertainties_preserved':True,'scoring_field_waiver_added':False,'decision_time_not_invented':True})
    eligible=[r for r in labels if r['record_id'] not in excluded]
    save(DEST/'Frozen_Gold_530.json',{'schema_version':'fall2026-team-source-gold-v1','records':eligible,
        'records_count':530,'excluded_records':excluded,'excluded_count':14,'confirmation':ref(PUBLIC/'Confirmed_HS_KQ_Review.json'),
        'exclusion':ref(PUBLIC/'Confirmed_Ambiguous_Exclusion.json'),'scope':'Exact source fields under D2; date/availability are separately controlled evaluation assumptions.',
        'institutional_or_individual_completeness_claimed':False,'content_frozen':True,'full_R000_release_granted':False})
    candidates=read(OUT/'Candidate_Review_Scope_and_Release.json')['RQ4_source_only_reserve_priority']
    rejection={};byclass={name:[r for r in labels if r['source_class']==name] for name in sorted({r['source_class'] for r in labels})}
    for name,rows in byclass.items():
        reasons=[]
        if any(r['source_uncertainty_preserved'] for r in rows):reasons.append('UNRESOLVED_LECTURER')
        if len({r['annotation']['section'] for r in rows})>1:reasons.append('SECTION_MEMBERSHIP_UNRESOLVED')
        if reasons:rejection[name]=reasons
    selected=[]
    for group in candidates:
        choice=next((name for name in group['source_priority'] if name not in rejection),None)
        if choice:selected.append({'source_class':choice,'dependency_group':group['group'],'source_records':[r['record_id'] for r in byclass[choice]]})
        if len(selected)==20:break
    assert len(selected)==18 and len({s['dependency_group'] for s in selected})==18
    save(PUBLIC/'Source_Complete_Cohort_Eligibility.json',{'required_schedules':20,'eligible_group_representatives':len(selected),
        'eligible_source_pages':len(byclass)-len(rejection),'selected':selected,'source_rejections':rejection,
        'published_grid_scope':'All source-published grid records accounted; source-review bound. No individual enrolment or actual institutional exception completeness is inferred.',
        'selection':'Existing fixed group/within-group reserve priority; unresolved source fields/mixed section membership fail eligibility before availability or recommendations are computed.',
        'available_window_or_prediction_filtering':False,'formal_R002_R005_twenty_schedule_requirement_met':False,
        'missing_groups':2,'full_cohort_release':False})
    controlled=read(FINALPRIVATE/'Source_First_Review/Controlled_Calendar_Reference_Proposals.json');first=date.fromisoformat(controlled['period']['start']);last=date.fromisoformat(controlled['period']['end']);zone=ZoneInfo('Asia/Karachi')
    requests=[];gold_ref=ref(DEST/'Frozen_Gold_530.json')
    for index,schedule in enumerate(selected,1):
        name=schedule['source_class'];rows=byclass[name];metadata=rows[0]['source_evidence']['source'];document='source-'+metadata['sha256'][:24]
        authority_id='controlled-week:'+name
        dates=[(first+timedelta(days=d)).isoformat() for d in range(7)]
        spans=[EvidenceSpan(evidence_id=authority_id,source_document_id=document,route='authority',
            raw_text='Approved controlled scenario dates '+ ' '.join(dates)+' Asia/Karachi; weekday availability08:00-18:00. Single occurrence per source session in this controlled week; not institutional effective dates, personal availability or actual exception absence.')]
        events=[]
        for row in rows:
            c=row['annotation'];sid=row['record_id'];eid='source-text:'+sid
            ev=row['source_evidence'];literal=ev['literal_block']+'\n'+ '\n'.join(m['literal'] for m in ev['legend_matches'])+'\n'+name+'\n'+ev['printed_start']+' '+ev['printed_end']
            spans.append(EvidenceSpan(evidence_id=eid,source_document_id=document,route='text',raw_text=literal,
                locator=ev['selector'],transformations=('HS/KQ-team-reviewed-source-reference','source-html-sha256:'+metadata['sha256'])))
            content=EventContent(course_code=c['course_code'],course_name=c['course_name'],session_type=c['session_type'],
                section=c['section'],lecturer=c['lecturer'],location=c['venue'],day_of_week=c['day_of_week'],
                date=first+timedelta(days=c['day_of_week']-1),start_time=c['start_time'],end_time=c['end_time'],source_timezone='Asia/Karachi',cohort_id=name)
            observations=[]
            for field,value in content.model_dump(mode='json').items():
                controlled_field=field in {'date','source_timezone','cohort_id','recurrence','teaching_weeks','excluded_weeks'}
                state='PRESENT' if value is not None else 'NOT_APPLICABLE' if controlled_field else 'SOURCE_ABSENT'
                observations.append(FieldObservation(field_name=field,state=state,raw_value=str(value) if value is not None else None,
                    origin='authority' if controlled_field else 'human',evidence_ids=(authority_id,) if controlled_field else (eid,),
                    justification='Approved controlled finite-week scenario, not institutional fact.' if controlled_field else 'Source-first team-confirmed annotation; absence retains literal published source scope.'))
            revision=EventRevision(revision_id=uuid5(NAMESPACE_URL,'fall26-reference:'+sid),source_document_id=document,
                method_id='D2-team-source-reference',configuration_digest=digest([gold_ref,controlled['period']]),content=content,observations=tuple(observations))
            identity=EventIdentity(event_id=uuid5(NAMESPACE_URL,sid),status='CONFIRMED',source_family_id='comsats-lahore-fall2026-public-web',
                timetable_id=name,stable_source_session_id=sid,stable_key=stable_session_key('comsats-lahore-fall2026-public-web',name,sid),evidence_ids=(eid,))
            events.append(CanonicalEvent(candidate_id=sid,identity=identity,revision=revision,extraction_status='EXTRACTED'))
        packet=CanonicalTimetable(source=SourceDocument(source_document_id=document,content_sha256=metadata['sha256'],route='text',
            media_type='text/html',content_hash_basis='original_bytes',source_family_id='comsats-lahore-fall2026-public-web',timetable_id=name),evidence=tuple(spans),events=tuple(events))
        available=[{'start':datetime.combine(first+timedelta(days=d),time(8),zone),'end':datetime.combine(first+timedelta(days=d),time(18),zone)} for d in range(5)]
        q=AnalysisInput(event_set_id=f'F26-M{index:02d}',profile='m7-development-v1',packet=packet,
            scope={'scope_id':f'F26-M{index:02d}','timetable_id':name,'cohort_id':name,'start':first,'end':last,'timezone':'Asia/Karachi'},
            declared_kind='HUMAN_REVIEWED_APPLICATION',availability=available,long_block_minutes=180,context={'timezone_evidence_ids':[authority_id]})
        requests.append({'case_id':f'F26-M{index:02d}','dependency_group':schedule['dependency_group'],'request':q.model_dump(mode='json'),'reference_binding':gold_ref})
    save(DEST/'Frozen_RQ4_Partial_Requests.json',requests)
    # Seal BEFORE any model inference. Original core/threshold/settings stay fixed.
    from tools.research_final import OUT as FINAL
    seal=read(FINAL/'Selected_Implementation_Seal.json');assert all(sha(ROOT/r['path'])==r['sha256'] for r in seal['source'])
    model=read(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json')
    for f in model['files']:assert sha(Path(model['path'])/f['name'])==f['sha256']
    save(PUBLIC/'RQ4_Partial_Machine_Execution_Seal.json',{'status':'USER_AUTHORISED_PARTIAL_INDEPENDENT_MACHINE_ARM_NOT_FORMAL_R005_COMPLETION',
        'planned_schedules':20,'currently_available':18,'no_reduction_of_H4_acceptance_criteria':True,
        'approved_amendment':ref(OUT/'Confirmed_Amendment_Agreement.json'),'source_confirmation':ref(PUBLIC/'Confirmed_HS_KQ_Review.json'),
        'gold':gold_ref,'cohort_eligibility':ref(PUBLIC/'Source_Complete_Cohort_Eligibility.json'),'requests':ref(DEST/'Frozen_RQ4_Partial_Requests.json'),
        'frozen_core':ref(FINAL/'Selected_Implementation_Seal.json'),'historical_operating_point':ref(OUT/'Frozen_Historical_Operating_Point.json'),
        'model':ref(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json'),'runner':ref(Path(__file__)),
        'independent_outcomes_accessed_before_seal':False,'test_source_blindness_claimed':False,
        'scope':'Independent new-source model outcomes under approved source/controlled-calendar amendment; incomplete20-schedule study. Not an extraction/calendar release or a new original-R000 pass.',
        'human_evaluation':'Actual independent claim/window check and eligible usefulness ratings required on these exact new outputs. Old517 checks/ratings cannot approve different source/output hashes.'})
    print('Frozen530 eligible source labels,14 excluded;18/20 group representatives and18 source-reference requests. No model inference yet.')


async def execute():
    from backend.analysis.models import AnalysisInput
    from backend.analysis.service import analyze
    from backend.analysis.grounded import GroundedAnalyser,provider_input,validate_output
    from backend.analysis.research_ranking import ranked_options,deterministic_choice,render
    from backend.analysis.batched_ranking import BatchedRankingProvider
    from backend.reconstruction.models import digest
    from tools.spring2026_r005 import TeamReferenceAuthority
    seal=read(PUBLIC/'RQ4_Partial_Machine_Execution_Seal.json')
    for key in ('gold','requests','cohort_eligibility','source_confirmation','runner','model'):
        assert sha(ROOT/seal[key]['path'])==seal[key]['sha256'],key
    for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY'):os.environ[key]='1'
    model=read(ROOT/seal['model']['path']);provider=BatchedRankingProvider(model['path'],preference_packet=True,batch_mode=True)
    start=timer.monotonic();provider.load();cold=timer.monotonic()-start;service=GroundedAnalyser(provider);summary=[]
    for case in read(DEST/'Frozen_RQ4_Partial_Requests.json'):
        destination=DEST/'rq4_partial'/(case['case_id']+'.json')
        if destination.exists():
            summary.append(read(destination)['summary']);continue
        q=AnalysisInput.model_validate(case['request']);authority=TeamReferenceAuthority(q,case['reference_binding']);c1=analyze(q,authority)
        if not c1['completeness']['trusted_complete']:
            result={'case_id':case['case_id'],'dependency_group':case['dependency_group'],'status':'BLOCKED_SOURCE_NORMALISATION',
                'diagnostics':c1['diagnostics'],'validated':False,'model_calls':0,'external_calls':0}
            save(destination,{'summary':result,'C1':c1,'reference_binding':case['reference_binding']});summary.append(result);print(case['case_id'],result['status'],flush=True);continue
        payload=provider_input(q,c1)
        if q.scope.timetable_id in json.dumps(payload):raise ValueError('PROVIDER_IDENTITY_LEAK')
        options=ranked_options(payload);preferred=[w for w in options if w['preferred']] or options
        optimum={w['window_id'] for w in preferred if w['scheduled_minutes']==min(x['scheduled_minutes'] for x in preferred)} if preferred else set()
        d_raw=render(payload,deterministic_choice(options)) if options else json.dumps({'claims':payload['facts'],'recommendations':[],'no_window':True})
        deterministic=validate_output(d_raw,payload)
        start=timer.monotonic();response=await service.run(q,authority,allow_provider=True);elapsed=timer.monotonic()-start
        grounded=response['grounded'];valid=grounded['status']=='VALIDATED';output=grounded.get('output') if valid else None
        selected=[w['window_id'] for w in output['recommendations']] if output else []
        result={'case_id':case['case_id'],'dependency_group':case['dependency_group'],'status':grounded['status'],'validated':valid,
            'model_policy_optimal':bool(selected) and all(w in optimum for w in selected),'deterministic_policy_optimal':bool(options),
            'allowed_windows':len(options),'recommendations':len(selected),'warm_seconds':elapsed,
            'external_calls':grounded['external_calls'],'provider_calls':grounded['provider_calls']}
        save(destination,{'summary':result,'provider_payload':payload,'payload_digest':digest(payload),'response':response,
            'deterministic':deterministic,'model_trace':provider.last_trace,'reference_binding':case['reference_binding']})
        summary.append(result);print(case['case_id'],result['status'],f'{elapsed:.3f}s',flush=True)
    save(PUBLIC/'Actual_RQ4_Partial_Machine_Results.json',{'scope':'PARTIAL_NEW_SOURCE_INDEPENDENT_MACHINE_OUTCOMES;18_OF_REQUIRED20; NOT_FULL_H4_EVIDENCE',
        'cases':summary,'cold_load_seconds':cold,'cases_executed':len(summary),'required_schedules':20,
        'formal_R005_complete':False,'actual_human_usefulness_ratings':0,'actual_independent_claim_reviews':0,
        'zero_window_NA_is_not_pass':True,'execution_seal':ref(PUBLIC/'RQ4_Partial_Machine_Execution_Seal.json')})


if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    elif sys.argv[1]=='execute':asyncio.run(execute())
