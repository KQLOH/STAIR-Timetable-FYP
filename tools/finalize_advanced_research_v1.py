"""One consolidated advanced report/register from actual immutable run records."""
from pathlib import Path
import hashlib,html,json,sys,statistics,shutil,importlib.metadata
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.advanced_research_v1 import OUT,PRIVATE,PREVOUT,H,CLOSED,read,ref,csvsave

def export(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def metric(rs):
    t,f,n=[sum(r[k] for r in rs) for k in ('tp','fp','fn')]
    return {'tp':t,'fp':f,'fn':n,'f1':2*t/(2*t+f+n) if 2*t+f+n else None}

def table(rows,columns):
    def display(v):
        if isinstance(v,float):return f'{v:.5f}'
        if isinstance(v,list):return '['+', '.join(display(x) for x in v)+']'
        return str(v)
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+html.escape(c)+'</th>' for c in columns)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(display(r.get(c,'')))+'</td>' for c in columns)+'</tr>' for r in rows)+'</tbody></table></div>'

def main():
    pages={p['page_id']:p for p in read(CLOSED/'pre01_corpus_bundle.json')['pages'] if p['partition']=='development'}
    groups=sorted({p['dependency_group'] for p in pages.values()});indices=np.random.Generator(np.random.PCG64(20260905)).integers(0,len(groups),(10000,len(groups)))
    baseline=read(OUT/'baseline_page_results.json')+read(OUT/'baseline_literal_page_results.json')
    previous=read(PREVOUT/'development_page_counts.json');allrows=previous+baseline;metrics=[];draws={}
    for variant in ('clean','blur','jpeg','half'):
        for method in ('P1','B1','B2_original','B2_v3','B2_v4','B2_v4_no_faint','B2_v5'):
            rows=[r for r in allrows if r['variant']==variant and r['method']==method]
            assert len(rows)==20 and sum(r['tp']+r['fn'] for r in rows)==217
            counts=np.array([[sum(r[k] for r in rows if pages[r['page']]['dependency_group']==g) for k in ('tp','fp','fn')] for g in groups])
            samples=counts[indices].sum(1);f1=2*samples[:,0]/(2*samples[:,0]+samples[:,1]+samples[:,2]);draws[method,variant]=f1
            metrics.append({'method':method,'variant':variant,**metric(rows),'source_group_95_CI':np.quantile(f1,[.025,.975]).tolist()})
    differences=[]
    for variant in ('clean','blur','jpeg','half'):
        a=next(r for r in metrics if r['method']=='P1' and r['variant']==variant);b=next(r for r in metrics if r['method']=='B2_v5' and r['variant']==variant)
        differences.append({'variant':variant,'comparison':'P1 minus B2_v5','delta_F1':a['f1']-b['f1'],
            'paired_source_group_95_CI':np.quantile(draws['P1',variant]-draws['B2_v5',variant],[.025,.975]).tolist()})
    csvsave('extraction_summary.csv',metrics);csvsave('paired_extraction_differences.csv',differences)
    constraintrows=read(OUT/'constraint_page_results.json');constraints=[]
    for variant in ('completeness_only','evidence_weighted'):
        for mode in ('constrained','unconstrained'):
            rows=[r for r in constraintrows if r['variant']==variant and r['mode']==mode]
            good_p=set();good_b=set();false_free=free=0
            for r in rows:
                full=read(PRIVATE/'constraints'/f"{r['page']}_{variant}_{mode}.json")
                references=[x for x in read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')['rows'] if x['scope']['page_id']==r['page']]
                def minutes(v):a,b=map(int,v.split(':'));return 60*a+b
                refbusy=[(x['fields']['weekday']['value'],minutes(x['fields']['start']['value']),minutes(x['fields']['end']['value'])) for x in references]
                predbusy=[(x['fields'].get('weekday'),minutes(x['fields']['start']),minutes(x['fields']['end'])) for x in full['predictions'] if x['fields'].get('start') and x['fields'].get('end')]
                for day in range(1,6):
                    for a in range(480,1021,15):
                        available=not any(d==day and max(a,c-15)<min(a+60,e+15) for d,c,e in predbusy)
                        free+=available;false_free+=available and any(d==day and max(a,c-15)<min(a+60,e+15) for d,c,e in refbusy)
            constraints.append({'variant':variant,'mode':mode,**metric(rows),'hard_failures':sum(r['hard_failures'] or 0 for r in rows),
                'false_free_windows':false_free,'predicted_free_windows':free,'FFPR':false_free/free if free else None,
                'decoder_seconds_total':sum(r['seconds'] for r in rows),'note':'Temporal diagnostic on20 development pages; not formal20-complete-timetable cohort.'})
    csvsave('constraint_summary.csv',constraints)
    modelrows=read(OUT/'recommendation_results.json')['rows'];recommendations=[]
    for method in sorted({r['method'] for r in modelrows}):
        source=[r for r in modelrows if r['method']==method];counts=np.array([sum(r['policy_correct'] for r in source if r['context']==i)/2 for i in range(8)])
        sample=np.random.Generator(np.random.PCG64(20260905)).integers(0,8,(10000,8));ci=np.quantile(counts[sample].mean(1),[.025,.975]).tolist()
        consistent=sum(len({r['selected'] for r in source if r['context']==i})==1 for i in range(8))
        recommendations.append({'method':method,'validated':sum(r['validated'] for r in source),'policy_correct':sum(r['policy_correct'] for r in source),
            'preference_satisfied':sum(r['preference_satisfied'] for r in source),'attempts':len(source),'order_invariant_contexts':consistent,
            'context_bootstrap_policy_accuracy_95_CI':ci,'warm_scoring_seconds_mean':statistics.mean(r['seconds'] for r in source) if method.startswith(('local','hybrid')) else None})
    csvsave('recommendation_summary.csv',recommendations)
    reliability=read(OUT/'reliability_summary.json');oof=read(PRIVATE/'reliability_oof_rows.json');y=np.array([r['correct'] for r in oof],float);p=np.array([r['probability'] for r in oof]);folds=np.array([r['fold'] for r in oof])
    prior=np.zeros(len(oof))
    for fold in range(5):
        train=folds!=fold;prior[~train]=(y[train].sum()+.5)/(train.sum()+1)
    brier_diff=(p-y)**2-(prior-y)**2
    sizes=np.array([sum(r['source_group']==g for r in oof) for g in groups]);sums=np.array([brier_diff[[r['source_group']==g for r in oof]].sum() for g in groups])
    brier_ci=np.quantile(sums[indices].sum(1)/sizes[indices].sum(1),[.025,.975]).tolist()
    diagnostics={'OOF_intercept_only_Brier':float(((prior-y)**2).mean()),'OOF_ridge_Brier':reliability['Brier'],'delta_Brier':float(brier_diff.mean()),
        'paired_source_group_95_CI':brier_ci,'interval_limit':'Conditional on fixed cross-fitted predictions; does not include model-refit uncertainty and is not an independent generalisation guarantee.'}
    csvsave('calibration_comparison.csv',[diagnostics])
    curves=[]
    for method,scores in [('OOF_ridge',p),('native_min',np.array([r['features'][0] for r in oof]))]:
        order=sorted(range(len(oof)),key=lambda i:(-scores[i],oof[i]['id'],oof[i]['variant']))
        for fraction in (.5,.6,.7,.8,.9,.95,1):
            k=round(fraction*len(oof));chosen=np.array(order[:k]);curves.append({'method':method,'accepted':k,'coverage_of868':k/868,'risk':float((1-y[chosen]).mean()),'incorrect':int((1-y[chosen]).sum())})
    csvsave('risk_coverage_diagnostic.csv',curves)
    practical=read(OUT/'practical_results.json');calendar=read(OUT/'calendar_reliability_results.json');weighted=read(OUT/'weighted_routing_results.json')
    sourceonly=read(OUT/'source_only_robustness_results.json');robustness=[]
    for method in ('source_only_greyscale','source_only_sauvola'):
        source=[r for r in sourceonly if r['method']==method]
        robustness.append({'method':method,**metric(source),'pages':len(source),'rejected':sum(r['status']!='COMPLETE_FINITE_SEARCH' for r in source),'seconds':sum(r['seconds'] for r in source),
            'evidence':'100dpi degraded source only; no paired higher raster opened'})
    summary={'classification':'ADVANCED_EXPLORATORY_DEVELOPMENT; not replacement formal results','base_commit':read(OUT/'preservation_manifest.json')['base_commit'],
        'extraction':metrics,'paired_differences':differences,'constraints':constraints,'reliability':reliability,'calibration_comparison':diagnostics,
        'calendar':calendar['results'],'weighted_alternative_calendar':weighted,'recommendations':recommendations,'source_only':robustness,'practical':practical,
        'resamples':10000,'seed':20260905,'dependency_groups':20,'new_independent_claims':False}
    export('advanced_results.json',summary)
    register=[]
    def issue(ident,rq,severity,status,cause,correction,verification,regression,limitation,evidence,perspective='SE / AI / Academic'):
        register.append(dict(id=ident,rq=rq,severity=severity,status=status,root_cause=cause,correction=correction,
            verification=verification,regression=regression,remaining=limitation,evidence=evidence,perspective=perspective))
    issue('AR01','R001','High','Improved but not fully resolved','B2 header parsing required a particular separator; pipes repeated or OCR read a separator as a parenthesis, invalidating the full time-axis proof.',
        'Separate v4 repeated-separator parser and v5 two-literal-clock parser; original B1/B2/v3 preserved.',
        'All20 pages x4 conditions; v5 clean173TP/F1.79540 versus v3 .28506. P1 .98618 remains higher.',
        'No original baseline overwritten; v5 still weak at100dpi.','Original B1 remains line-only; lexical registry flags are provisional. No new formal baseline conformance claim.',
        'baseline_literal_page_results.json; paired_extraction_differences.csv')
    issue('AR02','R001/R006','Medium','Improved but not fully resolved','Fixed dark-pixel threshold loses measured faint separators; shared OCR tokens alone cannot repair missing cell geometry.',
        'Independent source-complete-axis threshold fallback; no P1 graph or field import.','v4 blur107TP/F1.45339; disabling faint recovery gives0TP.',
        'Clean outcome unchanged by faint-rule ablation.','Half-size baseline still poor; some source axes remain unreadable.','baseline_page_results.json')
    issue('AR03','R002','High','Improved but not fully resolved','Frozen selected reconstruction has zero extraction weight; equal-completeness alternatives tie despite different source support.',
        'Fixed exploratory .5 extraction/.5 completeness, same candidate evidence/base scores for constrained and unconstrained.',
        'Both improve205 to214TP. Matched graph/base-score digests equal; constraint outputs remain identical.',
        'Frozen formal configuration unchanged; not promoted.','Ranking benefit is not a constraint benefit. Structural rules cannot distinguish all title/venue OCR errors.','constraint_page_results.json; constraint_summary.csv')
    issue('AR04','R002/R003','High','Research limitation','Canonical observations retain all competing source readings. Existing mandatory source guards reject conflicts even when ranking selects a better event.',
        'Decomposed candidate/gate effects using previous evidence; verified new weighted selection with actual planner without relaxing ambiguity guards.',
        'Weighted candidates214TP, but accepted180, wrong3, harmful38/237; better ranking does not restore source certainty.',
        'Stable default retained; no source alternatives discarded to force acceptance.','Resolving a lexical disagreement needs unique supporting source evidence; temporal feasibility alone is insufficient.',
        'weighted_routing_results.json; previous Development_Improvement_20261130 component results')
    issue('AR05','R003','High','Investigated without demonstrated improvement','Completeness-dominated scores have little error discrimination; some wrong glyph readings have high native confidence and correlated OCR agreement.',
        'Ridge reliability with source features;5fold group cross-fit across all transforms, fixed training-only thresholds.',
        'OOF AUROC.84833, Brier.10060; clean OOF95 retains all215 intents and all3 errors.',
        'Not enabled. OOF80 omits7 more correct expected events.','Twenty development groups, exposed data and no independent validation; no calibrated safety guarantee.',
        'reliability_summary.json; calibration_comparison.csv; calendar_reliability_results.json')
    issue('AR06','R003','High','Resolved and verified','Rejection and final-state safety differ by initial calendar: omission harms empty import but may preserve an existing correct entry.',
        'Evaluate empty and source-reference existing-correct states on common237-row ledger; matched eligible-intent MC controls.',
        'OOF95 HFSL3/237 in both states; OOF80 empty10/237, existing3/237.120 actual subset plans validate MC reuse.',
        'No deletion, real calendar write or new human approval.','This is memory-planner development evidence; original persistent safety tests are separately reused and regressed.',
        'calendar_reliability_results.json; calendar_reuse_verification.json')
    issue('AR07','R005','High','Improved but not fully resolved','Letter-choice logits and preference-free prompts favoured first option; original C1 explicitly has no personal preference ranking.',
        'Optional explicit-preference deterministic rank and candidate-wise Yes/No log-odds; order-reversal control; original C1 unchanged.',
        'Pointwise16/16 task-policy correct, letter4/16; deterministic16/16. All8 contexts order-invariant for pointwise.',
        'No positive incremental-quality claim versus deterministic rank.','Eight synthetic policy contexts, one model, not human usefulness or real-world independent evaluation.',
        'recommendation_results.json; recommendation_task_registry.json')
    issue('AR08','R005','Medium','Research limitation','Constrained JSON rendering/copying facts can succeed without recommendation intelligence.',
        'Separate delivery, preference, workload-policy correctness, order stability and cost.','All16 cases validate; deterministic comparator equals model and is cheaper; two no-window controls pass.',
        'No human ratings fabricated or old CRC/H4 replaced.','Eligible independent utility/claim evaluation and genuinely new evaluation cases are still needed for those claims.',
        'recommendation_summary.csv; deterministic_cost_measurement.json')
    issue('AR09','R004/R005','High','Resolved and verified','Grounded validator checked busy/availability but not the analysis or term horizon when an allowed window ID was stale.',
        'Recheck explicit local scope and term boundaries; preserve half-open midnight endpoints.','Scope/term boundary tests pass;19 prior valid cached outputs still validate.',
        'Safety strengthened; no provider output is granted calendar authority.','Trusted scope input still required.','backend/analysis/grounded.py; final_regression_v2.log; practical_results.json')
    issue('AR10','R004','Medium','Improved but not fully resolved','Dated-week parser recovered temporal fields but ignored literal room and lecturer text inside the same source cell.',
        'Explicit details-v2 profile binds literal code/type/venue/lecturer interval grammar.','Actual HTTP200 API:6 codes,6venues,6lecturers,5types;6/6 temporal;0write permits.',
        'Original profile retained; ambiguous type stays UNRESOLVED.','No course names/recurrence/timezone inferred. Full verified event/calendar readiness is not achieved.',
        'practical_results.json; private tarc_details_api.json')
    issue('AR11','R006','Medium','Resolved and verified','Source-only branch did not forward body preprocessing policy, and trace labelled every source-only body as original greyscale.',
        'Forward optional body policy and preserve actual preprocessing provenance.','Targeted propagation/provenance test; default paired/native body path unchanged.',
        'No claimed accuracy improvement from this bug fix alone.','Actual half-size pages fail earlier at axis/geometry; body-path unit evidence is synthetic.','backend/research/stacked_grid_ocr.py; final_regression_v2.log')
    issue('AR12','R006','High','Investigated without demonstrated improvement','Low-source-only clock evidence cannot establish the complete unique printed time axis on these20 degraded pages.',
        'Source-only grayscale versus fixed Sauvola25/k.2; no paired high raster or glyph traces.','Both0TP/217,40/40 source cases blocked/rejected and retained.',
        'Not promoted; prior paired-raster F1.56386 preserved separately.','No claim that paired-source recovery works on low-resolution-only input.','source_only_robustness_results.json')
    issue('AR13','R005/Methods','Medium','Resolved and verified','Deterministic timings in first CSV were unmeasured zeros, not measured zero runtime.',
        'Keep original evidence; separately measure32 condition timings with10 repeated calls each.','Use deterministic_cost_measurement.json for real timing; model times remain warm-scoring only.',
        'No model rerun or retrospective replacement of measured model failures.','Timing is same-environment diagnostic, not controlled independent-hardware benchmark.','deterministic_cost_measurement.json')
    issue('AR14','All','Medium','Improved but not fully resolved','Only13 files were previously pushed; Git HEAD alone omits prior uncommitted stable dependencies.',
        'Preserve full stable source, create separate research branch, hash/copy recommended source and record dependencies.','370-file pre-change snapshot, branch codex/advanced-research-20261130; original documents preserved.',
        'No upload of private data; no reset of user files.','No independent clean-clone reproduction or complete public release is claimed; private source resources remain required.',
        'preservation_manifest.json; recommended_version.json; reproduction_verification.json')
    issue('AR15','All','High','Research limitation','All available evaluation outcomes are exposed and the new algorithm work uses development evidence.',
        'Keep original RQ/RO/H verdicts unchanged; use dependency-group uncertainty and conditional OOF diagnostics.',
        'No new held-out prediction calls or relabelled test data.','No original approvals, datasets, labels or thesis overwritten.',
        'A genuinely unexposed eligible cohort/prospective protocol is needed before new independent performance claims.',
        'advanced_protocol.json; advanced_results.json')
    issue('AR16','R004/R005','Medium','Blocked by an external dependency','Real institutional retrieval, actual screen-reader speech and eligible independent model usefulness assessment are not available in this phase.',
        'Retain simulated/local labels and list exact scope of missing evidence.','Local API/safety/privacy regressions125pass; not a substitute for external observations.',
        'No institutional access, approval or human rating fabricated.','Authorised operator:10 institutional fixtures/spoken observation; eligible raters for any future usefulness claim.',
        'final_regression_v2.log; Advanced_Research_Report.html')
    issue('AR17','Academic','Low','Blocked by an external dependency','Located Ng Jing Yong C4 extraction has placeholder Chapters5–6; final reference chapters were not supplied/found.',
        'Apply the user-listed benchmark principles; ask only for missing final reference path while continuing research.',
        'No invented direct thesis-quality comparison.','Completed FYP thesis/abstract/keywords untouched.','Actual final benchmark chapters needed for a substantive manuscript comparison.',
        'preservation_manifest.json; user request principles')
    issue('AR18','SE/Methods','Medium','Resolved and verified','Research runner initially joined calendar source-session hashes to human DEV IDs; test collection also omitted tests/ from import path.',
        'Join by frozen stable keys; resume existing calendar outputs; set documented PYTHONPATH before consolidated tests.',
        'Calendar MC matches120 actual subset plans;125tests and4subtests pass. Original failure logs retained.',
        'No result overwritten to hide execution errors.','Same-environment verification only.','calendar_execution.log; calendar_execution_v2.log; final_regression.log; final_regression_v2.log')
    issue('AR19','R002','High','Research limitation','Both decoders inherit clock-axis contiguity/same-day uniqueness and shared S01 pruning before search.',
        'Inspect retained domains and interpret this as an additional decoder-constraint contrast.',
        '217groups: no competing start/end/day values;31 title and6venue domains have competing present values.',
        'No artificial temporal conflicts introduced.','Naturally occurring temporal alternatives or new unique source evidence are needed for stronger attribution.',
        'candidate_domain_diagnostics.json; constraint_summary.csv')
    issue('AR20','R005','High','Resolved and verified','ResearchRankingProvider inherited the old synchronous letter-choice transport despite exposing a new direct pointwise method.',
        'Override the transport dispatch, retain raw ProviderOutput contract, avoid recursion on no-window inputs.',
        'Real local-model grounded API HTTP200/VALIDATED,1recommendation/9copied claims;128tests plus4subtests pass.',
        'Original C1, old provider and consent requirements retained.','Cold load38.8s exceeds request deadline: prewarm before enabling this optional provider.',
        'operational_local_model_results.json; recommended_version_regression.log')
    issue('AR21','R004/R005','Medium','Resolved and verified','Legacy external_calls telemetry counted local provider attempts as external transport.',
        'Declare local execution, separate provider_calls from external_calls; unknown providers stay conservatively external.',
        'Real local-model API reports provider_calls1/external_calls0; consent and privacy tests pass.',
        'No consent or completeness gate weakened.','These are application transport counters, not an independent network packet-capture audit.',
        'operational_local_model_results.json; recommended_version_regression.log')
    # Preserve the authoritative consolidated review dispositions when an
    # export is regenerated; they include later source/operational verification.
    if (OUT/'research_defect_register.json').exists():register=read(OUT/'research_defect_register.json')
    export('research_defect_register.json',register)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.4))
    for ax,conditions in zip(axes,[('clean','jpeg'),('blur','half')]):
        for method in ('P1','B2_v3','B2_v4','B2_v5'):
            values=[next(r['f1'] for r in metrics if r['method']==method and r['variant']==v) for v in conditions]
            ax.plot(conditions,values,marker='o',label=method)
        ax.set(ylim=(-.02,1.04),ylabel='Strict exact-event F1');ax.legend()
    fig.suptitle('Same shared OCR evidence:20 development sources /217 references per condition');fig.tight_layout();fig.savefig(OUT/'baseline_comparison.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.6,4.3))
    for method in ('OOF_ridge','native_min'):
        source=[r for r in curves if r['method']==method];ax.plot([r['coverage_of868'] for r in source],[r['risk'] for r in source],marker='o',label=method)
    ax.axhline((1-y).mean(),ls='--',color='grey',label='All reconstructed candidates')
    ax.set(xlabel='Proposed coverage /868 source references',ylabel='Incorrect /accepted',title='Development cross-fit diagnostic before mandatory gates');ax.legend();fig.tight_layout();fig.savefig(OUT/'risk_coverage.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.2));labels=['First','Letter model','Pointwise model','Deterministic rank','Hybrid']
    names=['D_first','local_letter_choice','local_pointwise','D_preference','hybrid_prefilter'];ax.bar(labels,[next(r['policy_correct']/16 for r in recommendations if r['method']==m) for m in names])
    ax.set(ylim=(0,1.08),ylabel='Task-policy correctness',title='Eight synthetic contexts, two orders; not human usefulness');fig.tight_layout();fig.savefig(OUT/'recommendation_comparison.png',dpi=180);plt.close(fig)
    preservation=read(OUT/'preservation_manifest.json');doccheck=[]
    for original in preservation['completed_documents']:
        path=Path(original['path']);observed=hashlib.sha256(path.read_bytes()).hexdigest()
        doccheck.append({'path':original['path'],'unchanged':observed==original['sha256']})
    if not all(x['unchanged'] for x in doccheck):raise ValueError('COMPLETED_DOCUMENT_CHANGED')
    export('document_preservation_verification.json',doccheck)
    packages={}
    for name in ('fastapi','pydantic','numpy','Pillow','pytesseract','pypdfium2','torch','transformers','pytest'):
        try:packages[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:packages[name]=None
    export('environment.json',{'python':sys.version,'packages':packages,'network_model_calls':False,'models':'Existing local Qwen2.5-0.5B only; no additional models installed','independent_environment_reproduced':False})
    snapshot=PRIVATE/'recommended_source';files=[]
    for folder in ('backend','frontend','tools','tests','config'):
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix.lower() in {'.py','.js','.mjs','.css','.html','.json','.ps1','.toml','.yaml','.yml'}:
                target=snapshot/path.relative_to(ROOT);target.parent.mkdir(exist_ok=True,parents=True)
                if not target.exists():shutil.copy2(path,target)
                files.append(ref(path))
    for path in (H/'baseline_implementations').rglob('*.py'):
        target=snapshot/path.relative_to(ROOT);target.parent.mkdir(exist_ok=True,parents=True)
        if not target.exists():shutil.copy2(path,target)
        files.append(ref(path))
    export('recommended_version.json',{'version':'ADVANCED_RESEARCH_V1_20261130','branch':preservation['branch'],'base_commit':preservation['base_commit'],
        'dirty_tree_disclosed':True,'source_snapshot':snapshot.relative_to(ROOT).as_posix(),'files':files,
        'retain':'Stable P1/config/tau defaults; stronger horizon validation; opt-in TARC details; enhanced B2_v5 for research comparison.',
        'do_not_promote':'Literal-alternative automatic acceptance, learned reliability policy, source-only Sauvola, or AI quality superiority claim.',
        'prototype_only':'Pointwise and deterministic preference ranking are explicit development providers; no new public preference UI/API was implemented.'})
    style='''<style>body{font:16px/1.65 system-ui;color:#183142;max-width:1180px;margin:38px auto;padding:20px}h1,h2{line-height:1.25}th,td{padding:8px 12px;border-bottom:1px solid #c9d4db;text-align:left}th{background:#edf3f7}table{border-collapse:collapse;width:100%}.scroll{overflow:auto}img{max-width:100%}code{background:#eef2f4;padding:2px 5px}.scope{padding:16px;background:#edf3f7}a{color:#155e85}li{margin:7px 0}</style>'''
    report='<!doctype html><html lang="en"><meta charset="utf-8"><title>STAIR Advanced Research Report</title>'+style+'<body><h1>STAIR-Timetable: Advanced Research and Validation</h1><p>30 November2026 · separate research branch · original FYP preserved</p><p class="scope"><strong>Exploratory development evidence.</strong> This phase does not replace the completed FYP, its frozen configurations, original formal results, D1–D7 decisions or HS/KQ confirmations. No protected new held-out inference or new independent performance claim was made. Eight located thesis/abstract/keyword artifacts were checked unchanged.</p>'
    report+='<h2>Research outcome and recommended version</h2><p>The research contribution is stronger empirical diagnosis and comparison, rather than a claim that every mechanism now wins. The independent template baseline becomes substantially more competitive; P1 remains ahead on this20-source development comparison. Evidence-aware scoring repairs nine alternative-selection errors, but constrained and unconstrained outputs remain identical. Cross-fitted reliability separates some degraded candidates, yet does not improve the residual clean calendar errors. Pointwise local-model ranking corrects first-option behaviour on controlled tasks, but equals a much cheaper deterministic ranking method. Stable P1/configuration/threshold defaults are retained; the horizon safety correction is retained, and TARC details/v5 baselines remain explicit opt-ins.</p>'
    report+='<h2>Methods and scientific controls</h2><p>All20 existing development source groups are reused; clean/JPEG native evidence and previous paired-raster results are reused rather than reacquired. Complete-event scoring uses the unchanged matcher, mandatory/conditional fields and the two approved DEV unknown-venue masks. Every source reference remains in the denominator when a parser rejects an image. No raw reference values enter OCR or baseline inference. The new calibration uses5fold source-group cross-fitting with all transforms of a page excluded together, fixed ridge penalty1 and training-only coverage cutoffs. This is development OOF evidence, not fresh validation. Bootstrap intervals use10000 dependency-group resamples, PCG64seed20260905, recomputing micro-F1. OOF intervals are conditional on fixed fitted predictions and do not include model-refit uncertainty.</p>'
    report+='<h2>R001: competitive source-template comparison</h2>'+table(metrics,['variant','method','tp','fp','fn','f1','source_group_95_CI'])+table(differences,['variant','delta_F1','paired_source_group_95_CI'])+'<img src="baseline_comparison.png" alt="Matched baseline results">'
    report+='<p>V4 repairs repeated-pipe separators and source-measured faint rules. V5 reads two explicit clock literals without relying on the corrupted separator glyph; three competing clock values stay unresolved. It never imports P1 graphs, P1 inferred values or reference labels. V5 cleanF1=.79540 and JPEG=.87558 make the comparison more informative than the original zero-exact baselines. Half-size remains poor. Original line-only B1 and original B2 are preserved; their weak stacked-header support and provisional lexical-registry flags limit general-superiority claims. Baseline timings are cached-OCR parsing/pixel-measurement costs; constraint timings below are decoder-only. They are not interchangeable end-to-end latency measurements.</p>'
    report+='<h2>R002: ranking versus constraint effects</h2>'+table(constraints,['variant','mode','tp','fp','fn','f1','hard_failures','FFPR','decoder_seconds_total'])
    report+='<p>Original completeness-only scoring gives205 exact events on the literal-alternative variant. Fixed evidence weighting gives214, for both constrained and unconstrained decoders. Candidate graph and base-score digests match within each pair. Thus the observed recovery is a ranking effect, not additional constraint benefit. Native source times are already structurally consistent and the remaining title/venue errors need semantic evidence, not merely schema/time feasibility. Existing synthetic T01/C01 tests verify activation separately; they are not promoted into natural-data superiority. The weighted calendar route still accepts180, retains3 incorrect accepts and gives38/237 harmful states: keeping all source alternatives causes mandatory ambiguity review even when the best hypothesis improves. These safeguards were not weakened.</p>'
    report+='<p>Both methods retain construction-time source clock-axis contiguity/same-day uniqueness and shared S01 core pruning. The217source groups have no competing start/end/day values,31 competing title domains and6 competing venue domains. This isolates additional decoder constraints, not all temporal reasoning.</p><h2>R003: discrimination and the complete safety trade-off</h2><p>Across828 reconstructed candidates from868 source references, the cross-fitted model has AUROC '+f"{reliability['OOF_AUROC_correctness']:.5f}"+', Brier '+f"{reliability['Brier']:.5f}"+' and ECE10 '+f"{reliability['ECE10']:.5f}"+'. There are40 missing reconstructed events, which the classifier cannot repair. This is a correctness predictor for the registered masked exact-match target, not permission to synchronize.</p>'+table([diagnostics],['OOF_intercept_only_Brier','OOF_ridge_Brier','delta_Brier','paired_source_group_95_CI'])+'<img src="risk_coverage.png" alt="Cross-fitted reliability diagnostic">'
    calrows=[{'condition':k,**{a:b for a,b in v.items() if a in ('harmful','common_rows','HFSL','mean_harmful','matched_eligible_intents','eligible_population')}} for k,v in calendar['results'].items()]
    report+=table(calrows,['condition','harmful','common_rows','HFSL','mean_harmful','matched_eligible_intents'])
    report+='<p>The common calendar ledger is217 source sessions plus20 background guards, not a changed denominator. Primary95% training-target policy makes the same215 clean intents and the same3 harmful states as full eligible B4. The80% policy rejects seven additional intents: empty-import harm rises to10/237, while existing-correct harm stays3/237. None of the residual three errors is removed. Full B4 and1000 MC draws share mandatory eligibility and match action volume over215 write-eligible intents; this is explicitly a development diagnostic, not a replacement for formal B4-MC. Counterfactual reuse matched120 actual subset-planner runs. Plans are ephemeral memory evaluations: no institutional/Google writes or newly claimed human calendar approvals. Original persistent owner-authorisation/idempotence protections are regressed separately. No-action preserves the controlled existing-correct state but misses215 required events in the empty state; rejection is not inherently safe.</p>'
    report+='<h2>R005: actual content-sensitive recommendation</h2>'+table(recommendations,['method','validated','policy_correct','preference_satisfied','attempts','order_invariant_contexts','context_bootstrap_policy_accuracy_95_CI','warm_scoring_seconds_mean'])+'<img src="recommendation_comparison.png" alt="Controlled recommendation comparison">'
    report+='<p>The old letter-choice method follows the first option and reaches4/16 task-policy-correct outputs. Candidate-wise Yes/No log-odds reaches16/16 across eight contexts and two reversed orders. Deterministic explicit-preference/workload ranking and the hybrid also reach16/16. Therefore no incremental recommendation quality over deterministic ranking is demonstrated. Preference containment and source-day workload are automated task definitions, not independently rated usefulness. All16 outputs validate and two true no-window controls abstain correctly; JSON/fact rendering remains deterministic. Only the available Qwen0.5B was run; no second local model was already installed. The original registered C1 is unchanged. The prototype accepts explicit experimental preference inputs; no claim of a new public preference UI/API is made. Earlier zero timing fields for deterministic methods meant unmeasured; the supplemental32 condition timings measure10 calls each. Warm model-scoring timers exclude cold loading and are not an independent-hardware service benchmark.</p>'
    report+='<h2>R006: degraded source alone versus additional source evidence</h2>'+table(robustness,['method','tp','fp','fn','f1','pages','rejected','seconds'])
    report+='<p>Both source-only conditions remain0/217. Forty cases are retained:36 stop at axis/day ambiguity and four reject unsupported grid geometry. Fixed Sauvola25/k.2 and source-only body-policy propagation do not supply missing readable clock evidence. The prior paired100/200dpi condition achievesF1=.56386 and is retained as a different information condition; it must not be described as performance on a100dpi image alone. The preprocessing prototype is not promoted. Clean/JPEG results are reused unchanged.</p>'
    report+='<h2>R004: practical source fields and end-to-end safety</h2><p>The real local extraction API returnsHTTP200/no-store for the new explicit TARC detail profile. It retains6/6 source date/start/end intervals, observes6course codes,6venues,6lecturers and5clear class types. The remaining type marker is unresolved. Course names, recurrence and source timezone are not invented, and all6 calendar eligibility outcomes remain blocked. The source contains private names/portal data; raw evidence stays private and the report contains counts only. This is local supplementary parsing, not live institutional retrieval or independently verified full-event accuracy.</p><p>The newly confirmed validator defect was an absent analysis/term-horizon recheck on stale allowlisted windows. The correction rejects out-of-scope and out-of-term windows while allowing exact half-open midnight boundaries. Nineteen prior valid cached outputs still pass the stronger validator; no neural rerun was used to hide failures.</p>'
    report+='<h2>Consolidated final verification and audit</h2><p>One consolidated regression executed125 tests and4subtests successfully, covering the changed mechanisms, original development tests, source field ownership, grounded API/feasibility, calendar context, local approval/authorisation, idempotence and synthetic intranet privacy. The initial collection error is retained; it was corrected by adding the existing tests directory to PYTHONPATH. Existing unchanged accessibility/contrast evidence is reused; no spoken screen-reader or real institutional observation is fabricated. Calendar Monte Carlo execution-join failure and deterministic timing-accounting defects are also retained in logs and corrected without changing research criteria. Software-engineering, AI-method and academic-claim findings are consolidated in the single register workbook, not three duplicated reports.</p>'
    report+=table(register,['id','rq','severity','status','root_cause','verification','remaining'])
    report+='<h2>Literature, considered alternatives and bounded stopping</h2><p>Verified primary literature informed the experiment mechanisms; no published benchmark result is copied as STAIR evidence. Heavy table transformers/new trained vision models and additional larger local LMs were not installed or benchmarked because corresponding local resources were unavailable and unnecessary architecture expansion was avoided. Isotonic/conformal safety claims were not pursued with only20 exposed development groups and sparse clean errors. One fixed ridge model, one pointwise model approach and a bounded header repair were evaluated; failed calibration deployment and source-only preprocessing are retained rather than repeatedly retuned.</p><ul>'
    for r in read(OUT/'verified_literature.json'):report+='<li><a href="'+html.escape(r['url'])+'">'+html.escape(r['title'])+'</a> — '+html.escape(r['authors']+'; '+r['venue']+'. '+r['use'])+'</li>'
    report+='</ul><h2>Research contribution, publication readiness and closure</h2><p>Empirical credibility improves through a competitive template baseline, mechanism-isolated ranking/constraint results, leakage-aware calibration diagnostics, verified calendar initial-state controls and a content-sensitive local recommendation comparison. P1 has an exploratory advantage over v5; no independent superiority is established. Constraints add no natural-data gain here. Learned abstention has no demonstrated clean-calendar benefit. The model matches but does not beat the deterministic ranker. These negative results are material research findings, not evidence to suppress.</p><p>The phase is suitable as an evidence-bounded advanced pilot, not a declaration of publication-ready superiority, production readiness or a defect-free system. Fresh eligible unexposed data with prospective freezing, eligible independent recommendation evaluation, real institutional fixtures and actual screen-reader speech remain necessary for the corresponding stronger claims. Ng Jing Yong’s located C4 extraction contains placeholder Chapters5–6, so the user-listed quality principles were applied without fabricating a direct comparison to his final chapters. Further work is justified only with those concrete new resources or a specific new mechanism; an indefinite minor-tuning loop is not recommended.</p><p>Recommended version: retain the stable P1/config/tau and mandatory calendar safeguards; retain the horizon fix, explicit TARC detail profile and v5 research baseline. Keep the learned policy, alternative-domain auto-acceptance, source-only Sauvola and AI incremental-quality claims disabled. See <a href="Research_Improvement_and_Defect_Register.xlsx">consolidated register</a>, <a href="advanced_results.json">machine-readable results</a>, <a href="Reproduction_Instructions.md">reproduction instructions</a> and <a href="recommended_version.json">complete source version binding</a>.</p></body></html>'
    if (OUT/'operational_local_model_results.json').exists():
        report=report.replace('executed125 tests','executed128 tests')
        operational=read(OUT/'operational_local_model_results.json')
        report=report.replace('</body>','<h2>Operational local-model closure</h2><pre>'+html.escape(json.dumps(operational,indent=2))+'</pre><p>The pointwise ranking task contains no free factual claims and receives precomputed workload/minimum workload. It is not autonomous planning or an independent usefulness test. Warm API latency excludes cold loading; prewarm before enabling the optional provider under the30s request deadline.</p></body>')
    if (OUT/'benchmark_review.json').exists():
        review=read(OUT/'benchmark_review.json')
        report=report.replace('Ng Jing Yong’s located C4 extraction contains placeholder Chapters5–6, so the user-listed quality principles were applied without fabricating a direct comparison to his final chapters.','The completed Ng FullText was later supplied and reviewed; the principle-level comparison below replaces the initial missing-reference limitation.')
        report=report.replace('</body>','<h2>Actual completed Chapter5–6 quality benchmark</h2><p>RSW_NgJingYong_FullText.pdf; physical section starts147/191. This is a document-level benchmark, not independent reproduction of Ng results or a cross-domain numerical ranking.</p>'+table(review['comparison'],['Ng_pages','principle','STAIR','assessment'])+'<p>'+html.escape(review['overall'])+'</p></body>')
    (OUT/'Advanced_Research_Report.html').write_text(report,encoding='utf-8')
    (OUT/'Document_Chat_Handover.md').write_text('''# Advanced research addendum only — completed thesis remains unchanged

Do not automatically rewrite the completed FullText, Abstract, Keywords or original Chapter5/6. This separate exploratory phase has meaningful new findings, but none is a new independent held-out claim.

1. RQ1/R001: stronger independent template B2_v5 cleanF1=.79540 versus retained P1=.98618; use paired_extraction_differences.csv for all four conditions and CIs. Original B1/B2 definitions/results remain historical. V5 is a distinct enhanced comparator, not a replacement registered baseline.
2. RQ2/R002: fixed source-evidence weighting recovers205 to214 exact events in both constrained/unconstrained variants. Attribute improvement to ranking. Constraint benefit remains unproven on these natural candidates; synthetic activation tests are separate. See constraint_summary.csv.
3. RQ3/R003: OOF discrimination improves on mixed degradations, but95% policy clean HFSL remains3/237 and80% policy empty-import HFSL worsens10/237. Existing-correct state behaves differently. Report source-group cross-fitting, missing40events, mandatory gates and the development-only MC scope; do not change primary formal H3.
4. RQ4/R005: pointwise local model16/16 vs letter4/16 on8synthetic contexts x2orders, but deterministic ranking16/16 as well. No human usefulness, factual independence or incremental recommendation-quality claim. C1 unchanged; report warm cost and latency caveats.
5. R004: TARC source fields improved, temporal6/6 retained,1class type unresolved,0calendar write permits. Counts are source-supported observations, not independently verified full-event accuracy or institutional integration.
6. R006: both low-source-only variants0/217; prior paired-source .56386 is a different information condition. Preserve the negative adaptive-binarization result.

Any future academic update should be author-directed and present these as an advanced exploratory addendum. Preserve completed FYP verdicts and all original evidence. Source privacy: names/portal URLs and private raw TARC data must not be published. Publication claims need fresh eligible data and applicable independent human/external evidence. The requested final Ng Chapter5/6 benchmark is not available in the located C4 file; do not invent a direct quality rating.
''',encoding='utf-8')
    (OUT/'Reproduction_Instructions.md').write_text('''# Reproduce the advanced exploratory phase

The full stable source snapshot, document hashes and dirty-tree state are in preservation_manifest.json. The recommended snapshot and source hashes are in recommended_version.json. Git HEAD alone is insufficient: the base bc12376 contains only13 recently uploaded files and earlier local dependencies were not all committed. No independent clean-clone/environment reproduction is claimed.

Use the existing authorised local data/model files and the versions in environment.json. Work in a copied checkout with separate OUT/PRIVATE paths; completed raw result writers intentionally refuse overwrites. No model/network download or real calendar writes are needed. Do not copy private data or credentials into GitHub.

Commands, from workspace root:
```
python tools/advanced_research_v1.py protocol
python tools/advanced_research_v1.py baselines
python tools/advanced_research_v1.py baseline_literal
python tools/advanced_research_v1.py reliability
python tools/advanced_research_v1.py constraints
python tools/advanced_research_v1.py calendar
python tools/advanced_research_v1.py verify_calendar_reuse
python tools/advanced_research_v1.py weighted_routing
python tools/advanced_research_v1.py robustness
python tools/advanced_research_v1.py recommendations
python tools/advanced_research_v1.py practical
python tools/finalize_advanced_research_v1.py
```
For local model execution set HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1. The fixed local model path is C:/Users/Asus/Documents/FYP/tmp/ch56_qwen25_05b. Only that0.5B model was used; cold load is recorded separately. The pointwise experiment uses16 synthetic conditions, not the exposed20 real-cohort outcomes for tuning.

For the consolidated tests, put ROOT and ROOT/tests on PYTHONPATH (PowerShell: $env:PYTHONPATH=(Get-Location).Path+';'+(Join-Path (Get-Location).Path 'tests')), then run pytest on the nine test modules listed in final_regression_v2.log/run source. Native local journal permissions may be required. The initial collection and calendar identity-join errors remain in their original logs; corrected runs resume preserved evidence.

Paper references and adaptations are in verified_literature.json; publisher full text for Sauvola returned403, so no full-text access or paper-optimal parameter claim is made. Generate the register with bundled artifact-tool via build_register.mjs after loading workspace dependencies; it writes only this advanced directory.

Primary data inputs: the original20development frame/projection, previous four-condition source captures/shared tokens, source-independent development calendar oracle/cases, and supplied tarc.pdf. All old approvals, labels, source archives, frozen grids and completed thesis documents are reused unchanged. No new held-out inference is required or permitted by these commands.
''',encoding='utf-8')
    print('Exported actual results,21-issue register, report, figures and recommended source version.')

if __name__=='__main__':main()
