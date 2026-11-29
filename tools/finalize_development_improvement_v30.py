"""Export actual development improvements; never replace frozen formal evidence."""
import csv,html,json,sys,shutil
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.development_improvement_v30 import OUT,PRIVATE,OLD,H,CLOSED,DEV,read,save,ref,evaluate

def csvfile(name,rows):
    with (OUT/name).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})

def wilson(k,n):
    z=1.959963984540054;p=k/n;d=1+z*z/n
    center=(p+z*z/(2*n))/d;delta=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [float(center-delta),float(center+delta)]

def main():
    metrics=read(OUT/'development_metrics.json');rows=read(OUT/'development_page_counts.json')
    model=read(OUT/'model_exploratory_results.json');policy=read(OUT/'evidence_policy_results.json')
    calendar=read(OUT/'evidence_policy_calendar_results.json');tarc=read(OUT/'tarc_api_results.json')
    components=read(OUT/'evidence_policy_components_results.json')
    pages={p['page_id']:p for p in read(CLOSED/'pre01_corpus_bundle.json')['pages'] if p['partition']=='development'}
    groups=sorted({p['dependency_group'] for p in pages.values()})
    indices=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),(10000,len(groups)))
    boots={};statistics=[]
    for row in metrics:
        source=[r for r in rows if (r['method'],r['variant'])==(row['method'],row['variant'])]
        assert len(source)==20 and sum(r['tp']+r['fn'] for r in source)==217
        counts=np.array([[sum(r[k] for r in source if pages[r['page']]['dependency_group']==g) for k in ('tp','fp','fn')] for g in groups])
        draw=counts[indices].sum(axis=1);value=2*draw[:,0]/(2*draw[:,0]+draw[:,1]+draw[:,2])
        boots[row['method'],row['variant']]=value
        statistics.append({**row,'f1_95_percentile_group_bootstrap_CI':np.quantile(value,[.025,.975]).tolist()})
    comparisons=[]
    for variant in ('clean','blur','jpeg','half'):
        for baseline in ('B1','B2_original','B2_v3'):
            a=next(r for r in metrics if r['method']=='P1' and r['variant']==variant)
            b=next(r for r in metrics if r['method']==baseline and r['variant']==variant)
            comparisons.append({'variant':variant,'comparison':'P1 minus '+baseline,'delta_F1':a['f1']-b['f1'],
                'paired_group_95_CI':np.quantile(boots['P1',variant]-boots[baseline,variant],[.025,.975]).tolist()})
    previous=read(H/'Post_Exposure_Correction_20261129/R006/robustness_results.json')
    for variant in ('blur','half'):
        old=next(r for r in previous['metrics'] if r['method']=='P1' and r['variant']==variant)
        assert old['tp']==0 and old['f1']==0
        now=next(r for r in metrics if r['method']=='P1' and r['variant']==variant)
        comparisons.append({'variant':variant,'comparison':'New acquisition minus preserved stable P1 acquisition',
            'delta_F1':now['f1'],'paired_group_95_CI':np.quantile(boots['P1',variant],[.025,.975]).tolist()})
    policy_intervals=[];policy_draws={}
    for label in ('same_fresh_evidence','independent_alternatives_and_gate','candidate_alternatives_only','evidence_gate_only'):
        source=[read(p) for p in (PRIVATE/'evidence_policy_calendar').glob('*_'+label+'.json')]
        assert len(source)==20
        counts=np.array([[sum(sum(r['harmful'] for r in item['rows']) for item in source if pages[item['page']]['dependency_group']==g),
            sum(len(item['rows']) for item in source if pages[item['page']]['dependency_group']==g)] for g in groups])
        draw=counts[indices].sum(axis=1);values=draw[:,0]/draw[:,1];policy_draws[label]=values
        policy_intervals.append({'method':label,'harmful':int(counts[:,0].sum()),'common_rows':int(counts[:,1].sum()),
            'HFSL_95_CI':np.quantile(values,[.025,.975]).tolist()})
    for item in policy_intervals:
        item['delta_HFSL_vs_retained_95_CI']=np.quantile(policy_draws[item['method']]-policy_draws['same_fresh_evidence'],[.025,.975]).tolist()
    from collections import Counter
    choices=dict(Counter(r['trace']['chosen_option'] for r in model['cases'] if r['validated']))
    result={'classification':'POST_EXPOSURE_EXPLORATORY_DEVELOPMENT; NO NEW INDEPENDENT PERFORMANCE CLAIM',
        'pages':20,'references_per_condition':217,'dependency_groups':len(groups),'seed':20260905,'resamples':10000,
        'method':'Paired source-dependency-group percentile bootstrap, recomputed micro-F1; not independent event resampling.',
        'metrics':statistics,'comparisons':comparisons,'development_calendar_intervals':policy_intervals,'model_validated_rate':model['validated']/model['attempts'],
        'model_choice_distribution':choices,'model_incremental_recommendation_quality_established':False,
        'model_descriptive_Wilson_95_CI':wilson(model['validated'],model['attempts']),
        'model_interval_limit':'Conditional descriptive case uncertainty; changed output protocol, exposed cohort and hardware runtime prevent a fresh confirmatory superiority claim. OCR branches ran concurrently; latency is not a matched isolated-hardware comparison.'}
    save(OUT/'statistical_results.json',result);csvfile('exact_event_metrics.csv',statistics);csvfile('paired_comparisons.csv',comparisons);csvfile('page_counts.csv',rows)
    csvfile('calendar_component_intervals.csv',policy_intervals)
    # Supporting diagnostics reuse predictions; this is not a new inference run
    # or a change to the strict primary event matching criterion.
    projection=read(DEV/'reference_projection.json');field_counts={}
    for path in sorted((PRIVATE/'scored/clean').glob('*.json')):
        case=read(path);references=[r for r in projection['rows'] if r['scope']['page_id']==case['page']]
        for method,predictions in case['predictions'].items():
            scored=evaluate(predictions,references)
            for field,counts in scored['field_metrics'].items():
                target=field_counts.setdefault((method,field),{k:0 for k in ('tp','fp','fn','correct_absence','source_absence_cases')})
                for key in target:target[key]+=counts[key]
    diagnostics=[]
    for (method,field),counts in sorted(field_counts.items()):
        t,f,n=(counts[k] for k in ('tp','fp','fn'))
        diagnostics.append({'method':method,'field':field,**counts,'supporting_F1':2*t/(2*t+f+n) if 2*t+f+n else None,
            'paired_source_absence_accuracy':counts['correct_absence']/counts['source_absence_cases'] if counts['source_absence_cases'] else None})
    save(OUT/'clean_field_diagnostics.json',{'scope':'Supporting matched-field diagnostics; unchanged primary exact-event criterion','metrics':diagnostics})
    csvfile('clean_field_diagnostics.csv',diagnostics)
    modelrows=[{'case':r['masked_id'],'validated':r['validated'],'seconds':r['seconds'],'error':r['error']} for r in model['cases']]
    csvfile('model_delivery.csv',modelrows)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4.6))
    for method in ('P1','B1','B2_original','B2_v3'):
        source=[next(r for r in metrics if r['method']==method and r['variant']==v) for v in ('clean','blur','jpeg','half')]
        ax.plot(['clean','blur1.5','JPEG40','half paired rasters'],[r['f1'] for r in source],marker='o',label=method)
    ax.set(ylabel='Strict exact-event F1',ylim=(-.03,1.05),title='Development only: 20 pages / 217 source references');ax.legend();fig.tight_layout();fig.savefig(OUT/'extraction_robustness.png',dpi=180);plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(8,4))
    labels=['Retained','New optional branch'];data=policy['results']
    axs[0].bar(labels,[data[k]['f1'] for k in data],color=['#355e78','#ad7943']);axs[0].set(ylabel='Exact-event F1',ylim=(0,1),title='Candidate branch regression')
    axs[1].bar(labels,[data[k]['accepted']/217 for k in data],color=['#355e78','#ad7943']);axs[1].set(ylabel='Accepted /217',ylim=(0,1),title='Coverage regression')
    fig.tight_layout();fig.savefig(OUT/'candidate_policy_regression.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4));ax.bar(['Original free JSON','Constrained choice + renderer'],[0,model['validated']],color=['#ad7943','#355e78']);ax.set(ylabel='Validated outputs /20',ylim=(0,20.9),title='Exposed cohort: distinct local inference protocols');fig.tight_layout();fig.savefig(OUT/'local_delivery.png',dpi=180);plt.close(fig)
    stable=read(OUT/'stable_version_manifest.json');changed=[];stablemap={r['path']:r for r in stable['files']}
    production=['backend/layout/ruled_capture.py','backend/research/stacked_grid_ocr.py','backend/research/spring2026_execution.py','backend/main.py',
        'backend/analysis/local_choice.py','backend/baselines/stacked_rule_v3.py','backend/layout/dated_week.py','backend/research/evidence_alternatives.py',
        'tools/spring2026_shared_atlas.py','tools/development_improvement_v30.py','tools/development_evidence_policy_v30.py',
        'tools/finalize_development_improvement_v30.py','tests/test_development_improvement_v30.py',
        'outputs/Chapter56_Experiment_Handover/Development_Improvement_20261130/update_checklist.mjs']
    for file in production:
        current=ref(ROOT/file);changed.append({**current,'stable_sha256':stablemap.get(file,{}).get('sha256'),'new_file':file not in stablemap})
    save(OUT/'final_execution_version.json',{'base_git_commit':stable['base_git_commit'],'dirty_tree':True,'stable_snapshot':stable['snapshot'],
        'files':changed,'initial_registration':ref(OUT/'improvement_manifest.json'),
        'execution_wrapper_changes':'After registration: retain rejected grids as false negatives; wait for capture checkpoints; calendar-only reuse checks normalise JSON tuples/lists. Production algorithm unchanged after registration.',
        'promotion':'Stable defaults retained. Robust acquisition, B2_v3, dated-week and local-choice are opt-in; regressing alternative-domain/gate branch is not promoted.',
        'original_formal_evidence':'Post_Exposure_Correction_20261129 and earlier original versions are not overwritten.'})
    failures=[]
    for variant in ('blur','half'):
        for directory in sorted((PRIVATE/variant).glob('page_*')):
            if not (directory/'fused_readings.json').exists():
                log=(directory/'execution.log').read_text(encoding='utf-8')
                failures.append({'variant':variant,'page':directory.name,'kind':'ALGORITHM_UNSUPPORTED_SOURCE_GRID' if 'STACKED_UNSUPPORTED_GRID' in log else 'EXECUTION_FAILURE',
                    'log':ref(directory/'execution.log')})
    save(OUT/'failure_analysis.json',{'source_acquisition_failures':failures,'candidate_policy':policy,'calendar_policy':calendar,'component_comparisons':components,
        'model_failures':[r for r in modelrows if not r['validated']],
        'TARC_limit':'Six temporal hypotheses from first weekly source grid. Unknown lecturer/venue/timezone remain unresolved; no full-semester/automatic portal integration/calendar-write claim.',
        'unchanged_limitations':['No new unexposed independent extraction test','No confirmed new human model usefulness scores','No real institutional retrieval fixtures','No actual screen-reader speech observation',
            'Retained B1/B2 source configs still declare provisional lexical-registry/formal-execution flags; frozen source/result reuse is not new proof of full baseline conformance'],
        'not_a_hidden_success':'The alternative-domain branch worsens accuracy/coverage and is retained only as an opt-in negative result.'})
    def table(items,columns):
        return '<table><tr>'+''.join('<th>'+html.escape(k)+'</th>' for k in columns)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(row[k]))+'</td>' for k in columns)+'</tr>' for row in items)+'</table>'
    report='''<!doctype html><meta charset="utf-8"><title>STAIR development improvement evidence</title><style>body{font:16px/1.55 system-ui;max-width:1100px;margin:35px auto;padding:20px;color:#183142}td,th{border:1px solid #ccd5db;padding:7px 12px;text-align:left}table{border-collapse:collapse}img{max-width:100%}pre{white-space:pre-wrap}</style>
<h1>Development improvement evidence — 30 November 2026</h1>
<p>Stable code, frozen experiments and reproducibility records were preserved before edits. This is a separate exploratory epoch using twenty development pages, not a replacement formal evaluation. All prior H1–H4 verdicts remain unchanged.</p>
<h2>R001 and R006: fair source-only baselines and degraded images</h2><p>All comparators receive the same acquired source OCR tokens. Original B1/B2 are retained, and B2_v3 is explicitly a stronger additional rule baseline. P1-inferred fields and reference answers do not enter B2_v3. Half-size uses the existing 100/200dpi raster pair; it is not a 100dpi-only claim. Clean/JPEG acquisition is reused. Unsupported source grids remain failures and retain every reference in the denominator.</p>'''
    report+=table(statistics,['variant','method','tp','fp','fn','f1','f1_95_percentile_group_bootstrap_CI'])+'<img src="extraction_robustness.png" alt="Development robustness"><p>The retained cached PRE02 development result217/217 is separate from the matched fresh clean OCR result214/217 used by the November29 robustness study and reused here. Three previously documented acquisition differences remain; neither clean condition is silently substituted for the other. Clean/JPEG acquisition is reused unchanged, not rerun to obtain a favourable result.</p><p>B1 remains line-oriented without header inheritance under its retained definition. Its zero exact-event score does not demonstrate broad superiority. Retained baseline config provisional lexical-registry/formal-execution flags are not silently promoted to proof of full formal baseline conformance.</p>'
    report+='<h2>R002/R003: unsuccessful candidate and evidence gate variant</h2><p>Thirty-nine literal independent OCR alternatives retain original values and unknown confidence. Hard schema/temporal rules and calendar eligibility are unchanged. The branch lowers F1 and coverage, with no reduction in incorrect accepted rows, and is not promoted. Controlled in-memory calendar replay uses the same independent source oracle and full eligibility/planner; this is not a new persistent/live calendar experiment.</p><pre>'+html.escape(json.dumps({'candidate':policy['results'],'calendar':calendar['results']},indent=2))+'</pre><img src="candidate_policy_regression.png" alt="Candidate regression">'
    report+='<h2>R004: TARC explicit source-dated grid</h2><p>The actual FastAPI request returned HTTP '+str(tarc['http_status'])+' with Cache-Control: no-store, recovering '+str(tarc['events'])+' source-derived date/time intervals, compared with the retained zero-of-six temporal result. These are partial unverified hypotheses. The profile is explicit, covers the first source-dated weekly grid only, and grants no calendar write authority. Private portal identifiers are excluded from this handover. The supplied semester dates/timezone remain scenario assumptions and are not silently inserted as source facts.</p>'
    report+='<h2>R002/R003 component attribution</h2><p>The additional candidate-only and gate-only conditions reuse identical source evidence, parameters and oracle. Candidate-only reproduces the38/237 harmful states and35 additional blocked intents; the extra gate alone remains3/237 with215 accepted. Existing ambiguity safeguards, rather than the additional gate, cause the abstentions after competing candidate readings are introduced. This negative decomposition prevents attributing the combined regression to the wrong component.</p><pre>'+html.escape(json.dumps(components,indent=2))+'</pre>'
    report+='<h2>R005: local inference delivery</h2><p>'+str(model['validated'])+'/20 outputs passed the unchanged schema/temporal/fact-against-payload validator, versus the retained original 0/20 condition. One forward pass chooses an allowed window label; deterministic code copies facts and renders JSON. This is a changed exploratory protocol, not free JSON generation, independent claim correctness, preference superiority or human usefulness. The actual remaining timeout is retained. All model calls were local; cold loading and warm calls are recorded separately. New outputs have zero independent human usefulness ratings.</p><pre>'+html.escape(json.dumps({'descriptive_Wilson_95_CI':result['model_descriptive_Wilson_95_CI'],'failed_cases':[r for r in modelrows if not r['validated']]},indent=2))+'</pre><img src="local_delivery.png" alt="Local delivery">'
    report+='<p>All19 successful model choices selected option A, the first supplied allowed window. Delivery improvement therefore does not establish incremental recommendation quality or superiority over choosing the first valid window. No preference/usefulness advantage is inferred.</p><h2>Validation and limitations</h2><p>Eight targeted tests passed: seven in targeted_tests.log and one new temporal-alternative test in targeted_time_alternative_test.log. Original successful integration/accessibility/adapter tests are reused, not rerun. The added alternative with an end before start cannot bypass temporal constraints. Old default routing, approved calendar safeguards, real-calendar prohibitions and all registered evaluation criteria are retained. The unchanged confirmed review and approval records are reused. Concurrent OCR jobs mean the model latencies are not an isolated-hardware speed comparison.</p><p>Remaining external evidence: eligible independent R005 claim/window checking and two eligible usefulness raters; ten authorised real institutional retrieval fixtures; actual screen-reader speech observation. These do not block reporting the negative or exploratory results above.</p><p>See statistical_results.json, paired_comparisons.csv, page_counts.csv, final_execution_version.json, failure_analysis.json and reproduction instructions for exact bindings and limitations.</p>'
    (OUT/'Development_Results.html').write_text(report,encoding='utf-8')
    writing='''# Document Chat addendum: development improvement epoch, 30 November 2026

Use the existing November29 writing instructions for original formal/corrective results. Do not replace those results or change H1–H4 verdicts using this epoch. No Chapter1–6 documents were edited.

- Section5.3 / RQ1: add the separately labelled B2_v3 development comparison from exact_event_metrics.csv and paired_comparisons.csv. Preserve original B1/B2 definitions. Discuss the original stacked-header weakness; the stronger rule comparator is not the original baseline and no fresh held-out superiority is claimed.
- Section5.3 / RQ2: report the failed literal-alternative candidate variant: exact F1/coverage regressions and unchanged wrong accepts. Synthetic temporal and cohort-constraint checks demonstrate rule activation, not real-data effectiveness. Keep H2 non-support.
- Section5.4 / RQ3: retain original primary and KEEP_CORRECT calendar results. The new development replay in evidence_policy_calendar_results.json is an unsuccessful optional evidence gate, not a replacement formal R003 result. Account for missing expected events as harm; do not report rejection as inherently safe.
- Section5.4 / R004: report actual opt-in TARC API temporal recovery6/6, partial fields, first weekly grid only, no-write status and no-store response. Do not claim real institutional retrieval, complete-semester extraction or spoken accessibility.
- Section5.5 / RQ4: report model delivery19/20 versus original0/20 as different exploratory protocols. New output is constrained model window choice plus deterministic JSON/facts; preserve timeout and unavailable independent factuality/usefulness outcomes. No new H4 support follows.
- All19 successful choices selected first option A. Explicitly state that incremental recommendation quality over the first allowed window is not established. Do not present deterministic JSON/fact copying as successful unrestricted model generation.
- Section5.5 / R006: use extraction_robustness.png and statistical_results.json. Describe exact paired-raster acquisition, failed grids, fixed transforms, source-group bootstrap seed20260905/10000 resamples and all20 pages per condition. This is development robustness after exposure, not independent generalisation.
- Chapter6: explain practical gains and candidate-gate regression; retain limitations of weak original baselines, exposed data, local controlled calendar, pending eligible ratings and unavailable institutional/speech evidence. Frozen original claims remain unchanged; new independent claims require genuinely unexposed eligible data.

Use Development_Results.html for actual values and failure_analysis.json for failures. Private TARC OCR/portal identifiers must not appear in thesis figures or public evidence. No missing metric or human score should be inferred.
'''
    (OUT/'Document_Chat_Addendum.md').write_text(writing,encoding='utf-8')
    reproduction='''# Reproduction (separate development epoch)

Original code: data/private_review/Stable_20261130_before_improvements; hashes in stable_version_manifest.json. Improved production/execution hashes: final_execution_version.json. Git HEAD alone is not the experiment version because the working tree contains prior uncommitted work.

The completed output directories are immutable; scripts deliberately fail rather than overwrite. For a fresh run copy the repository and configure distinct OUT/PRIVATE paths in the two development scripts, preserving originals. Use the existing local Python/Tesseract/Windows OCR dependencies and authorised private source captures; do not download/replace data or models.

1. python -m pytest -q tests/test_development_improvement_v30.py tests/test_calendar_context_correction.py
2. python tools/development_improvement_v30.py freeze
3. python -u tools/development_improvement_v30.py capture
4. python -u tools/development_improvement_v30.py score
5. python -u tools/development_evidence_policy_v30.py
6. python -u tools/development_evidence_policy_v30.py --calendar
6b. python -u tools/development_evidence_policy_v30.py --components (only the two new component conditions; original conditions reused)
7. HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1; python -u tools/development_improvement_v30.py model (existing authorised local Qwen0.5B weights; no network; cold load separate).
8. POST PDF bytes to /api/extract?pipeline=evidence&layout_profile=source-dated-week-grid-v1 with content-type application/pdf and x-filename tarc.pdf. Publish only counts/time/hash; do not publish portal URL identifiers from source OCR.
9. python tools/finalize_development_improvement_v30.py

All original formal PRE stages and held-out results are reused and preserved, not rerun. Native local model and persistent journals may require the existing local execution permission. The model20 comparison uses exposed inputs and must stay exploratory. The added provider may be injected into the existing GroundedAnalyser via app.state.m7_grounded_service; no provider is enabled by default.
'''
    (OUT/'Reproduction_Instructions.md').write_text(reproduction,encoding='utf-8')
    for name in ('Final_Technical_Report.html','RQ_RO_Evidence_Gap_Matrix.md','Human_Action_Checklist.md'):
        dest=H/name;backup=OUT/('Before_Improvement_'+name)
        if not backup.exists():shutil.copy2(dest,backup)
        old=dest.read_text(encoding='utf-8')
        if name.endswith('.html'):
            addition='<h2>30 November development improvement addendum</h2><p>Original results above remain unchanged. See <a href="Development_Improvement_20261130/Development_Results.html">actual new exploratory results</a> and <a href="Development_Improvement_20261130/Document_Chat_Addendum.md">section-mapped writing addendum</a>. Stable code/results were preserved; regressing candidate/evidence gate was not promoted.</p>'
        elif name.startswith('RQ_'):
            addition='\n\nDevelopment improvement30 November: see Development_Improvement_20261130/Development_Results.html and statistical_results.json. Stronger independent-rule B2_v3, opt-in robust OCR, TARC temporal recovery6/6 and local constrained-choice delivery19/20 are exploratory. Candidate/gate variant regresses and is not promoted. No existing RQ/RO/H verdict changes; no new untouched test claim.\n'
        else:
            addition='\n\n30 November addendum: new optional TARC profile recovers6 source date/time hypotheses; this does not complete the10 live institutional fixtures. New model-choice outputs are a distinct exposed exploratory condition with no eligible human ratings; earlier pending claim/utility reviews do not confirm the new outputs. Gold/HS/KQ reviews and D1–D7 require no repetition. See Development_Improvement_20261130/Document_Chat_Addendum.md.\n'
        dest.write_text(old+addition,encoding='utf-8')
    status=read(H/'Post_Exposure_Correction_20261129/state_control_stage_status.json')
    updates={'R001':('STABLE + EXPLORATORY','Original baselines retained; stronger B2_v3 development comparison completed.'),
        'R002':('STABLE; NEW VARIANT REGRESSES','39 literal alternatives; lower F1/coverage; original default retained.'),
        'R003':('STABLE + DEVELOPMENT REPLAY','Full eligibility/planner replay completed; optional gate not promoted.'),
        'R004':('TARC TEMPORAL RECOVERY','Opt-in source-date profile6/6; partial fields/no-write; original external gaps remain.'),
        'R005':('EXPLORATORY DELIVERY19/20','Constrained local choice plus JSON renderer;1 timeout; human metrics unavailable.'),
        'R006':('DEVELOPMENT ROBUSTNESS COMPLETE','All20 pages, four conditions, four methods; group bootstrap and failures retained.')}
    for row in status:
        if row['id'] in updates:row['status'],row['work']=updates[row['id']];row['release']='Exploratory exposed-development addendum; original formal evidence unchanged.'
    save(OUT/'development_stage_status.json',status)
    print(json.dumps({'metrics':metrics,'calendar':calendar['results'],'model_validated':model['validated'],'tarc_events':tarc['events'],'failures':len(failures)},indent=2))

if __name__=='__main__':main()
