"""Actual descriptive statistics and evidence handover; no new inference."""
from pathlib import Path
from collections import Counter
from html import escape
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_combined_fields import OUT,DEST,OLD_PUBLIC,PRIVATE,FINAL,read,save,ref,sha


def f1(a):
    import numpy as np
    a=np.asarray(a);d=2*a[...,0]+a[...,1]+a[...,2]
    return np.divide(2*a[...,0],d,out=np.full(d.shape,np.nan),where=d>0)


def run():
    import numpy as np
    execution=read(OUT/'Actual_Exposed_Results.json');rows=execution['records']
    assert len(rows)==38
    groups={name:g['dependency_group'] for g in read(OLD_PUBLIC.parent/'Prospective_Source_Separation.json')['test_candidate_groups'] for name in g['source_classes']}
    names=sorted(set(groups.values()));gi={g:i for i,g in enumerate(names)};assert len(names)==24
    draws=np.random.Generator(np.random.PCG64(20260905)).integers(0,24,(10000,24))
    methods=('previous_P1','P1','B3','source_literal_shared','A01_independent','A01_interval_only','A01_joint')
    arrays={m:np.zeros((24,3),int) for m in methods};cal={};raw=[];ledger=[];hard=0
    oldcal=read(OLD_PUBLIC/'Actual_Statistical_Results.json')['calendar']
    for r in rows:
        data=read(ROOT/r['file']['path']);raw.append(data);s=r['summary'];i=gi[groups[r['source_class']]]
        for method in methods:
            x=s[method] if method in s else s['controls'][method]
            arrays[method][i]+=[x[k] for k in ('tp','fp','fn')]
        for item in s['calendar']:
            key=(item['state'],item['policy']);cal.setdefault(key,np.zeros((24,2),int));cal[key][i]+=[item['harmful'],item['oracle_rows']]
        hard+=s['hard_violation_events']
        good={p for p,t in data['result']['metrics']['exact_pairs']};seen=set()
        for e,routing in zip(data['result']['events'],data['result']['routing'],strict=True):
            assert e['candidate_id']==routing['ledger_id']
            sid=e['identity']['stable_source_session_id']
            if sid:seen.add(sid)
            ledger.append({**routing,'source_class':data['source_class'],'source_session_id':sid,'correct':e['candidate_id'] in good})
        # Missing source events stay in the same complete ledger as emitted rows.
        old=read(ROOT/data['original_record']['path'])
        for reference in old['references']:
            if reference['id'] not in seen:
                ledger.append({'ledger_id':'unrepresented:'+reference['id'],'source_class':data['source_class'],
                    'source_session_id':reference['id'],'gate_passed':False,'unresolved_soft_issue':True,'score':None,'correct':False,'hard_violation':False})
    extraction=[]
    for method,arr in arrays.items():
        total=arr.sum(0)
        extraction.append({'method':method,**{k:int(v) for k,v in zip(('tp','fp','fn'),total)},
            'F1':float(f1(total)),'conditional_group_CI95':np.quantile(f1(arr[draws].sum(1)),[.025,.975]).tolist()})
    comparisons=[]
    for a,b in (('P1','previous_P1'),('P1','B3'),('P1','source_literal_shared'),('A01_joint','A01_independent'),('A01_joint','A01_interval_only')):
        delta=f1(arrays[a][draws].sum(1))-f1(arrays[b][draws].sum(1))
        comparisons.append({'contrast':a+' minus '+b,'F1_difference':float(f1(arrays[a].sum(0))-f1(arrays[b].sum(0))),
            'paired_group_CI95':np.quantile(delta,[.025,.975]).tolist()})
    calendar=[]
    for (state,policy),arr in cal.items():
        totals=arr.sum(0);boot=arr[draws].sum(1)
        calendar.append({'state':state,'policy':policy,'harmful':int(totals[0]),'oracle_rows':int(totals[1]),
            'HFSL':float(totals[0]/totals[1]),'conditional_group_CI95':np.quantile(boot[:,0]/boot[:,1],[.025,.975]).tolist(),
            'previous_HFSL':next(c['HFSL'] for c in oldcal if c['condition']=='compatible_raw' and c['state']==state and c['policy']==policy)})
    accepted=[r for r in ledger if r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=.5]
    n,k=len(ledger),len(accepted);wrong=sum(not r['correct'] for r in accepted)
    bad=np.array([not r['correct'] for r in ledger]);rng=np.random.Generator(np.random.PCG64(20260907))
    wins=sum(int(bad[rng.permutation(n)[:k]].sum())>wrong for _ in range(1000))
    risk={'common_ledger_rows':n,'source_reference_rows':530,'accepted':k,'incorrect_accepted':wrong,'coverage':k/n,
        'source_reference_coverage':k/530,'risk':wrong/k if k else None,'accepted_hard_violations':sum(r['hard_violation'] for r in accepted),
        'random_equal_volume_expected_risk':float(bad.mean()),'MC_strict_wins':wins,'MC_draws':1000,'MC_seed':20260907,
        'accepted_score_distribution':dict(Counter(str(r['score']) for r in accepted)),
        'incremental_HFSL_reduction_observed':any(next(c['HFSL'] for c in calendar if c['state']==s and c['policy']=='selective')<
            next(c['HFSL'] for c in calendar if c['state']==s and c['policy']=='forced_intent') for s in ('empty','existing_correct'))}
    # Development discrepancies remain visible; do not change proposals/Gold.
    dev=read(DEST/'Development_Inputs_And_Source_Oracle.json');discrepancies=[]
    for p in dev['pages']:
        r=read(DEST/(p['name']+'_development_v2.json'));combined=r['variants']['combined'];good={a for a,b in combined['metrics']['exact_pairs']}
        events={e['candidate_id']:e['revision']['content'] for e in combined['events']};refs={t['record_id']:t for t in p['labels']}
        for a,b in combined['metrics']['supporting_field_pairs']:
            if a in good:continue
            fields={f:{'predicted':events[a].get(f),'existing_proposal':refs[b].get('venue' if f=='location' else f)} for f in
                ('course_code','course_name','lecturer','section','location') if events[a].get(f)!=refs[b].get('venue' if f=='location' else f)}
            discrepancies.append({'source_class':p['name'],'record_id':b,'differences':fields,
                'disposition':'Retain old proposal and source evidence; no human Gold amendment or favourable rescoring.'})
    save(DEST/'Development_Reference_Discrepancies.json',{'records':discrepancies})
    summary={'scope':'POST_EXPOSURE_EXPLORATORY_ONLY; historical test sources are now exposed',
        'pages':38,'provisional_dependency_groups':24,'Gold_records':530,'extraction':extraction,'paired_comparisons':comparisons,
        'calendar':calendar,'risk':risk,'hard_violation_events':hard,'development_proposal_discrepancies':len(discrepancies),
        'bootstrap':{'replicates':10000,'seed':20260905,'unit':'whole paired provisional dependency group',
            'limitation':'Conditional descriptive intervals; not independent validation, two development pages form one dependency group.'},
        'baseline_boundary':'P1 and shared literal control receive identical HTML legend/native cell field ledger; old B1/B2 results remain historical, not evidence-matched new contrasts.',
        'new_independent_experiments':0,'RQ4_inference_repeated':False,
        'RQ4_reused':ref(OLD_PUBLIC.parent/'Confirmed_Source_Release_v1/RQ4_Partial_Statistical_Results_v2.json')}
    save(OUT/'Actual_Statistical_Results.json',summary)
    matrix=[
        {'RQ':'RQ1','RO':'RO1','hypothesis':'H1','desired_target':'Supported','achieved_for_new_version':False,
         'result':'Large field-acquisition gain versus prior version; same-evidence literal control must remain visible.',
         'verdict':'PROMISING_EXPLORATORY; NEW_INDEPENDENT_SUPPORT_NOT_ESTABLISHED; earlier narrow compatible-input numerical H1 support retained',
         'remaining':'Prospective complete-source/legend input definition and competitive baseline freeze, genuinely untouched source groups and source-first verified Gold; no new tests on these exposed38pages.'},
        {'RQ':'RQ2','RO':'RO2','hypothesis':'H2','desired_target':'Supported','achieved_for_new_version':False,
         'result':'Original P1/B3 tie retained; source-axis matched contrasts reported separately.',
         'verdict':'ORIGINAL_FULL_H2_NOT_SUPPORTED',
         'remaining':'Strict CVR reduction absent; complete20-scheduleFFPR missing. A meaningful revised intervention needs prospective protocol binding and natural source-supported alternatives, not weakened controls.'},
        {'RQ':'RQ3','RO':'RO3','hypothesis':'H3','desired_target':'Supported','achieved_for_new_version':False,
         'result':'Field-acquisition/calendar improvement is distinct from incremental selective abstention.',
         'verdict':'NOT_SUPPORTED_IF_STRICT_MATCHED_HFSL_GAIN_ABSENT; no criterion waiver',
         'remaining':'Naturally occurring residual uncertainty and informative risk features must demonstrate incremental selection under unchanged safeguards on untouched groups. Zero-error controls cannot show strict superiority.'},
        {'RQ':'RQ4','RO':'RO4','hypothesis':'H4','desired_target':'At least Partially Supported','achieved_for_new_version':False,
         'result':'Retained18/18validated machine deliveries; model optimal9/18 versus deterministic18/18; actual independent claim/usefulness absent.',
         'verdict':'TECHNICAL_PARTIAL_CAPABILITY; FORMAL_TARGET_NOT_ESTABLISHED',
         'remaining':'Two source-eligible complete groups through actual mixed-section applicability evidence; actual eligible checker/ratings in existing source/output-bound interfaces.'}]
    save(OUT/'RQ_RO_Hypothesis_Evidence_Verdict.json',{'criteria_unchanged':True,'rows':matrix,'actual_statistics':ref(OUT/'Actual_Statistical_Results.json')})
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.2));ms=('previous_P1','P1','source_literal_shared','A01_independent','A01_joint')
    axes[0].bar(range(len(ms)),[next(x['F1']*100 for x in extraction if x['method']==m) for m in ms],color=['#999999','#245a81','#555555','#aaaaaa','#777777'])
    axes[0].set_xticks(range(len(ms)),['Previous','Combined','Shared literal','Axis independent','Axis joint'],rotation=20,ha='right')
    axes[0].set_ylabel('Exact-event micro-F1 (%)');axes[0].set_title('Same exposed38pages /530references');axes[0].set_ylim(0,105)
    for i,state in enumerate(('empty','existing_correct')):
        c=next(c for c in calendar if c['state']==state and c['policy']=='selective')
        axes[1].bar(i-.17,c['previous_HFSL']*100,width=.34,color='#999999',label='Previous' if i==0 else None)
        axes[1].bar(i+.17,c['HFSL']*100,width=.34,color='#245a81',label='Combined' if i==0 else None)
    axes[1].set_xticks([0,1],['Empty calendar','Existing correct']);axes[1].set_ylabel('Harmful final-state loss (%)');axes[1].set_title('Source-first oracle; omissions retained');axes[1].legend()
    fig.suptitle('Post-exposure exploratory comparison — not independent confirmation',fontsize=11);fig.tight_layout();fig.savefig(OUT/'Actual_Comparison.png',dpi=180);plt.close(fig)
    table=lambda rows,keys:'<table><thead><tr>'+''.join('<th>'+escape(k)+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(r[k]))+'</td>' for k in keys)+'</tr>' for r in rows)+'</tbody></table>'
    content='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Combined source-field recovery: actual results</title>
    <style>body{font:16px/1.55 system-ui;max-width:1150px;margin:32px auto;padding:0 20px;color:#182735}table{border-collapse:collapse;width:100%;margin:18px 0}th,td{padding:9px;border:1px solid #ccc;text-align:left}th{background:#edf2f5}img{max-width:100%}code{overflow-wrap:anywhere}</style>
    <h1>Combined source-field recovery: actual execution</h1>
    <p><strong>Post-exposure exploratory evidence. No new independent evaluation or thesis modification.</strong> Stable code, frozen530Gold,544team confirmations,14exclusions and all previous results are preserved.</p>
    <h2>What changed</h2><p>An opt-in source adapter separates code, lecturer, section and venue in native cells and links the original companion HTML legend for full names and uniquely supported truncated staff. The HTML is an explicit extra input, not OCR output or Gold. Composite captures bind both inputs with truthful provenance. Phase2 axis and Phase3 safeguards/recovery remain. A matched direct source-literal control receives identical fields; historical B1/B2 are not weakened or silently relabelled.</p>
    <p>Development used only FA26-BCS-A/B, one source group. Exact matching rose6/30 to26/30 against unchanged machine reference proposals. Four lecturer discrepancies remain recorded separately; no favourable Gold correction was applied. Fourteen targeted tests passed. The original name-layout graph remains byte-equivalent when the adapter is inapplicable.</p>
    <h2>Actual extraction and source-axis comparisons</h2>'''+table(extraction,('method','tp','fp','fn','F1','conditional_group_CI95'))+table(comparisons,('contrast','F1_difference','paired_group_CI95'))+'''
    <h2>Calendar safety and selection</h2>'''+table(calendar,('state','policy','harmful','oracle_rows','HFSL','conditional_group_CI95'))+'<pre>'+escape(json.dumps(risk,indent=2))+'</pre>'+'''
    <p>Selective and forced-intent controls retain identical mandatory gates; a source recovery gain is not an abstention gain. Omitted and unbound source events remain in the common ledger and calendar oracle. All writes use ephemeral TEST_ONLY memory, never real calendars.</p>
    <img src="Actual_Comparison.png" alt="Actual extraction F1 and calendar HFSL comparison">
    <h2>RQ/RO/hypothesis assessment</h2>'''+table(matrix,('RQ','hypothesis','desired_target','verdict','remaining'))+'''
    <h2>Evidence boundaries and remaining work</h2><p>All38evaluation pages had previous predictions. These results cannot validate improvements independently. Percentile intervals use10000paired whole provisional-group draws, seed20260905, conditional on24groups and the single source family; source role overlap/unknown history remains disclosed. Repeated states and page renditions add no independent groups.</p>
    <p>RQ4existing18case inference was reused without rerunning. The frozen model passed delivery but selected optimal windows9/18 versus18/18 for the deterministic comparator; actual independent factuality/usefulness remains unsubmitted. No human approval/rating was inferred. The two missing eligible groups need authoritative Deff applicability; do not erase sections or reorder the reserve by outcomes.</p>
    <p>R004controlled privacy/accessibility/TARCresults remain unchanged. Actual10institutional retrieval fixtures and spoken screen-reader observations still require an authorised operator.</p>
    <h2>Reproduction</h2><p>Commands actually used: <code>python -X utf8 -B tools/research_combined_fields.py development</code>; <code>python -X utf8 -B tools/research_combined_exposed.py</code>; <code>python -X utf8 -B tools/research_combined_report.py</code>. Source/native/raster captures are private and required. Outputs refuse differing overwrites. Reproduction into a fresh directory requires redirecting OUT/DEST in a script copy and recording its new driver hash; it is a reproduction, not a new independent sample. Never run original protected candidate release commands to reproduce this exploratory branch.</p>
    <p>Source-span whitespace execution correction and initial failures are preserved. Old completed pages use the unchanged exact-substring branch; only failed wrapped spans need the new whitespace fallback. No fuzzy spelling repair, Gold injection, threshold change or safety bypass occurred.</p>
    <p><a href="Actual_Statistical_Results.json">Actual statistical results</a> · <a href="RQ_RO_Hypothesis_Evidence_Verdict.json">Verdict matrix</a> · <a href="Stable_Preservation.json">Stable preservation</a> · <a href="Targeted_Tests_v2.txt">Targeted tests</a></p></html>'''
    with (OUT/'Results_and_Target_Assessment.html').open('x',encoding='utf-8') as stream:stream.write(content)
    # This release verification is justified by new changes, not a repeated audit.
    stable=read(OUT/'Stable_Preservation.json');changed=[r['path'] for r in stable['files'] if sha(ROOT/r['path'])!=r['sha256']]
    seal=read(FINAL/'Selected_Implementation_Seal.json');core_changed=[r['path'] for r in seal['source'] if sha(ROOT/r['path'])!=r['sha256']]
    assert not changed and not core_changed
    save(OUT/'Completion_Manifest.json',{'previous456_source_files_changed':changed,'selected_frozen_core_changed':core_changed,
        'actual_results':ref(OUT/'Actual_Statistical_Results.json'),'report':ref(OUT/'Results_and_Target_Assessment.html'),
        'matrix':ref(OUT/'RQ_RO_Hypothesis_Evidence_Verdict.json'),'execution':ref(OUT/'Actual_Exposed_Results.json'),
        'files_added':[ref(ROOT/p) for p in ('backend/research/source_field_acquisition.py','tests/test_source_field_acquisition.py',
            'tools/research_combined_fields.py','tools/research_combined_exposed.py','tools/research_combined_report.py')],
        'criteria_or_Gold_changed':False,'new_independent_evaluations':0,'thesis_modified':False})
    print(json.dumps(summary,indent=2))


if __name__=='__main__':run()
