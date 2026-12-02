"""Read-only targeted validity diagnostics; no OCR, fitting or experiment reruns.

One cached development page is decoded solely to reproduce the newly identified
calendar path discrepancy. No held-out predictions are regenerated or changed.
"""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
sys.path.insert(0,str(BASE/'selected_production_snapshot'));sys.path.insert(1,str(ROOT))
from backend.research.spring2026_execution import grid_entry,decode_page,calendar_page,payload_digest
from backend.calendar.eligibility import assess
from backend.reconstruction.models import digest

H=ROOT/'outputs/Chapter56_Experiment_Handover'
OUT=H/'Formal_Completion_20261129/Targeted_Validity_Audit'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(name,x):
    with (OUT/name).open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)

def main():
    OUT.mkdir(exist_ok=True)
    run=ROOT/'data/private_review/Spring2026_Formal_v1/captures'
    b1_status=Counter();b1_presence=Counter();b2_issues=Counter();b2_records=0
    groups=0;components=Counter();domain_multiplicity=Counter();condition_counts=Counter();findings=Counter()
    p1_b3_fields_equal=0;shared_missing=Counter();native_body_words=0;source_context=Counter();penalty_rows=Counter()
    a1_group_counts=Counter();a1_unresolved=0;extraction_status=Counter();c01_unknown_events=0
    for entry in read(run/'capture_plan.json')['pages']:
        page=f'page_{entry["page"]:03d}';directory=run/page
        x=read(directory/'comparators.json');frame=read(directory/'sealed_frame.json');fused=read(directory/'fused_readings.json')
        words=Counter(t['text'] for t in read(directory/'shared_baseline_tokens.json')['tokens'])
        observed=Counter(w['text'] for r in fused['regions'] for w in r['ocr_words'])
        shared_missing.update(observed-words);native_body_words+=sum(observed.values())
        for row in x['baseline_raw']['B1']['records']:
            b1_status[row['status']]+=1
            for name,field in row['fields'].items():b1_presence[name+':'+field['state']]+=1
        b2_records+=len(x['baseline_raw']['B2']['records'])
        for issue in x['baseline_raw']['B2']['issues']:
            b2_issues[issue if isinstance(issue,str) else issue['code']]+=1
        graph=x['paired_decoder_raw']['P1']['canonical_output']['graph']
        for g in graph['groups']:
            groups+=1
            for field,domain in g['domains'].items():
                present={json.dumps(n['value'],sort_keys=True) for n in domain if n['state']=='PRESENT'}
                domain_multiplicity[f'{field}:present_values={len(present)}']+=1
            condition_counts['groups_with_present_cohort_node']+=any(n['state']=='PRESENT' for n in g['domains']['cohort_id'])
            condition_counts['groups_with_present_date_node']+=any(n['state']=='PRESENT' for n in g['domains']['date'])
            condition_counts['groups_with_teaching_week_node']+=any(n['state']=='PRESENT' for n in g['domains']['teaching_weeks'])
        p1_b3_fields_equal+=x['predictions']['P1']==x['predictions']['B3']
        for c in x['paired_decoder_raw']['P1']['canonical_output']['components']:components[str(len(c['group_ids']))]+=1
        for method in ('P1','B3'):
            for f in x['paired_decoder_raw'][method]['canonical_output']['findings']:
                findings[f'{method}:{f["rule_id"]}:{f["passed"]}']+=1
        decoded=read(directory/'decoded.json')
        for route in decoded['routing']:
            if route.get('feature_indices'):penalty_rows[str(route['feature_indices']['penalty'])]+=1
        for event in decoded['events']:
            extraction_status[event['validation']['status']]+=1
            unknown={t['code'] for t in event['validation']['traces'] if t['severity']=='HARD' and t['passed'] is None}
            c01_unknown_events+='C01' in unknown
            c=event['revision']['content'];source_context['controlled_date_present']+=bool(c['date']);source_context['timezone_present']+=bool(c['source_timezone']);source_context['cohort_present']+=bool(c['cohort_id'])
        a1=read(directory/'r006_ablation.json')['A1_raw']['canonical_output']
        a1_group_counts[str(len(a1['graph']['groups']))]+=1;a1_unresolved+=len(a1['unresolved_candidates'])
    save('stored_output_diagnostics.json',{'scope':'Stored test outputs only; no new held-out inference',
        'R001':{'B1_status':dict(b1_status),'B1_field_states':dict(b1_presence),'B2_issue_pages':dict(b2_issues),'B2_records':b2_records,
            'fused_body_tokens_checked':native_body_words,'body_tokens_not_represented_in_shared_atlas_multiset':dict(shared_missing),
            'shared_evidence_limit':'Token multiset containment is necessary evidence equality, not proof of identical processing/geometry interpretation.'},
        'R002':{'raw_groups_including_5_excluded':groups,'component_sizes':dict(components),'present_scope_nodes':dict(condition_counts),
            'domain_value_multiplicities':dict(domain_multiplicity),'raw_rule_findings':dict(findings),'pages_with_identical_P1_B3_fields':p1_b3_fields_equal,
            'routing_penalties':dict(penalty_rows)},
        'R003':{'raw_validation_status':dict(extraction_status),'raw_events_with_unknown_C01_trace':c01_unknown_events,'post_decode_context':dict(source_context)},
        'R006':{'A1_graph_group_counts_by_page':dict(a1_group_counts),'A1_unresolved_candidates':a1_unresolved}})
    # Single already-exposed development page: same revised events and source
    # evidence, compare mapper-only qualification with real adapter qualification.
    policy=read(BASE/'d5_runtime_cached_v2.json');settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    frame=read(BASE/'page_008.json');decoded=decode_page(frame,settings,config,projection['gold_fields'])
    memory,operations=calendar_page(decoded,(),.5)
    actual=[assess(decoded['bundle'],e,test_authorized=True) for e in decoded['events']]
    source_oracle=read(ROOT/'data/private_review/Spring2026_development_reference/primary_review_v1/controlled_finalization/controlled_calendar_oracle.json')
    targets=[r for r in source_oracle['rows'] if r['page_id']=='page_008']
    target_state={key:value for r in targets for key,value in r['expected_entries'].items()}
    observed={key:payload_digest(e.payload) for key,e in memory.items()}
    save('development_calendar_path_reproducer.json',{'scope':'One cached development page only; no persistence, approvals, external calls or experimental selection',
        'page':'page_008','selected_configuration_digest':config.checksum(),'events':len(actual),
        'PRE02_memory_operations':operations,'PRE02_memory_entries':len(memory),'full_adapter_eligible':sum(e.sandbox_write_permitted for e in actual),
        'full_adapter_refusal_reasons':dict(Counter(code for e in actual for code in e.reason_codes)),
        'memory_payloads_equal_source_oracle':observed==target_state,
        'unknown_hard_trace_rules':dict(Counter(t.code for e in decoded['events'] for t in e.validation.traces if t.severity=='HARD' and t.passed is None)),
        'changed_production_code':False,'repeated_PRE02_grid':False})
    # Verify only binding edges relevant to this investigation; do not hash the
    # previously checked multi-GB ledger or reopen source/human reviews.
    bindings=[]
    for name in ('R001_release.json','R002_DECODER_release.json'):
        r=read(H/'R000_Execution_v2'/name);bindings.append({'branch':r['branch'],'configuration_digest':r['configuration_digest'],'pre02_digest':r['pre02_digest'],'pre03_digest':r['pre03_digest'],'recorded_at':r['recorded_at']})
    for path in ('R002_FFPR_v1/branch_release.json','R003_Formal_Controlled_v1/R003_POLICY_v2/branch_release.json','R003_Formal_Controlled_v1/R003_CALENDAR_v2/branch_release.json','R005_Formal_Local_v1/branch_release.json','R006_Supporting_v1/branch_release.json'):
        r=read(H/path);bindings.append({'branch':r['branch'],'configuration_digest':r['configuration_digest'],'pre02_digest':r['pre02_digest'],'pre03_digest':r['pre03_digest'],'recorded_at':r['recorded_at']})
    code_manifest=read(H/'R000_Execution_v2/code_manifest.json');checks=[]
    for item in [*code_manifest['evaluation_adapter_files'],*code_manifest['verifier_files']]:
        p=ROOT/item['path'];checks.append({'path':item['path'],'matches_release_binding':hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']})
    selected=read(BASE/'code_manifest_cached_v2.json');critical={'backend/research/spring2026_execution.py','backend/research/spring2026_controlled_occurrence.py','backend/calendar/eligibility.py','backend/reconstruction/constraints.py','backend/reconstruction/decoder.py'}
    for item in selected['files']:
        if item['path'] in critical:
            p=BASE/'selected_production_snapshot'/item['path'];checks.append({'path':'selected_snapshot/'+item['path'],'matches_release_binding':hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']})
    save('binding_edges.json',{'branches':bindings,'targeted_runtime_hash_checks':checks,
        'one_configuration_across_branches':len({r['configuration_digest'] for r in bindings})==1,
        'one_PRE02_and_PRE03_chain':len({(r['pre02_digest'],r['pre03_digest']) for r in bindings})==1,
        'PRE03_tau':read(ROOT/'data/private_review/Spring2026_PRE03_v1/pre03_selection.json')['selected_tau'],
        'not_repeated':['full Gold review','full corpus audit','multi-GB PRE02 checksum','full regression suite','held-out inference']})
    model_cases=[]
    for p in sorted((ROOT/'data/private_review/Spring2026_Formal_v1/r005').glob('M*_result.json')):
        x=read(p);text=x['raw_provider_text'] or ''
        try:json.loads(text);syntax=True;error=None
        except json.JSONDecodeError as exc:syntax=False;error={'position':exc.pos,'kind':exc.msg,'fenced':text.lstrip().startswith('```')}
        model_cases.append({'masked_id':x['masked_id'],'status':x['status'],'recorded_error':x['error_type'],'elapsed_seconds':x['elapsed_seconds'],
            'generated_tokens':x['generated_tokens'],'tokens_per_wall_second':x['generated_tokens']/x['elapsed_seconds'] if x['elapsed_seconds'] else None,
            'JSON_syntax_valid_on_stored_raw_text':syntax,'syntax_error':error,'delivered_recommendations':len(x['P1A_delivered']['recommendations'])})
    save('R005_stored_response_diagnostics.json',{'cases':model_cases,'raw_response_text_included':False,
        'diagnosis':'Timeout accounting precedes JSON parsing; syntax errors among timed-out truncated outputs must not be counted as additional independent completed JSON failures.'})
    print(json.dumps({'dev_reproducer':{'memory_entries':len(memory),'full_adapter_eligible':sum(e.sandbox_write_permitted for e in actual),'oracle_equal':observed==target_state},'test_pages_read':65,'new_test_inference':0,'R001_body_missing':sum(shared_missing.values()),'all_targeted_bindings_match':all(x['matches_release_binding'] for x in checks)}),flush=True)

if __name__=='__main__':main()
