"""Final source/dependency custody and convenient handover index; no inference."""
from pathlib import Path
import sys,shutil,json,platform,subprocess,importlib.metadata
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,PRIVATE,read,save,ref,sha,files

if __name__=='__main__':
    stable=read(OUT/'stable_preservation.json')
    changed=[r['path'] for r in stable['source_files'] if sha(ROOT/r['path'])!=r['sha256']
             and r['path']!='tools\\research_phase2.py']
    if changed:raise ValueError('Pre-existing source changed during phase2: '+repr(changed))
    current=files()+list(ROOT.glob('requirements*.txt'))+list(ROOT.glob('Start STAIR*.cmd'))
    tracked=subprocess.check_output(['git','ls-files','config'],cwd=ROOT,text=True).splitlines()
    current+= [ROOT/p for p in tracked if (ROOT/p).is_file()]
    records=[]
    for p in sorted(set(current)):
        target=PRIVATE/'recommended_source'/p.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target);records.append(ref(p))
    sources=[]
    for p in [Path('C:/Users/Asus/Downloads/RSW_NgJingYong_FullText.pdf'),Path('C:/Users/Asus/Documents/FYP/submission fyp/RSW3S1_YongHanSiang_STAIR-Timetable Schema-and Temporal-Consistency-Aware Timetable for Safe Calendar Synchronisation.pdf')]:
        sources.append({'path':str(p),'sha256':sha(p),'use':'Read-only research-method benchmark; no thesis edits'})
    save(OUT/'final_source_manifest.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'source':records,'snapshot':str(PRIVATE/'recommended_source'),
        'pre_existing_source_unchanged':True,'new_algorithms_default_enabled':False,
        'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
        'dependencies':{name:importlib.metadata.version(name) for name in ('numpy','torch','transformers','fastapi','pydantic','pdfplumber','matplotlib')},
        'documents':sources,'test_log':ref(OUT/'targeted_test_log_release.txt'),
        'independent_evaluation':'NOT_EXECUTED: no new eligible source/Gold/release; no supervisor approval invented',
        'current_source_custody':'Current runnable source is fully copied. Earlier execution bindings/failures remain versioned; do not substitute current code into old manifests.'})
    index='''# Phase2 completed evidence handover

All RQ1–RQ4 and RO1–RO4 remain. Original formal verdicts are unchanged. New evidence is exploratory development / synthetic mechanism evidence, not an independent test.

- Final_Technical_Report.html and Research_Results.png: actual aggregate results and figure.
- Revised_Research_Specification.md: original/proposed methods, mathematical definitions, acceptance criteria and formal-release requirements.
- Research_Standard_Comparison.md: specific original STAIR / Ng Chapters1–4 comparisons and remaining evidential gaps.
- Statistical_Results.json, Metrics.csv, Paired_Comparisons.csv: actual counts and paired20-group95% intervals.
- Calendar_Comparison.csv: actual new memory-planner outcomes and cached unchanged controls; existing-state interval includes zero.
- Model_Comparison.csv and model_ablation_results.json: actual model/deterministic and packet/batch factorial comparisons, FOUR semantic profiles.
- RQ_RO_Hypothesis_Evidence_Verdict.csv: original verdicts, new mechanism findings and unavailable independent verdicts.
- operational_api_results.json: actual FastAPI/local-model validation, cold-readiness/consent blocks and zero external calls.
- Failure_Analysis.md: negative findings, technical failures, confounding and limits.
- Reproduction_Instructions.md, final_source_manifest.json and stable_preservation.json: commands, exact current source, environment and historical preservation.
- Remaining_External_Dependencies.md and independent_source_discovery_native.json: only genuinely missing source/Gold, formal methodological agreement and human observations.

Restricted per-page source evidence, raw predictions and calendar/model records: data/private_review/Research_Phase2_20261201/. Do not publish these files or old source PDFs without the applicable permission.

No Chapter1–6 document, old Gold, registered result, baseline, account data or calendar was modified. The actual56-test release log is targeted_test_log_release.txt. The original application continues using its prior defaults.
'''
    with (OUT/'Handover_Index.md').open('x',encoding='utf-8') as stream:stream.write(index)
    report=OUT/'Final_Technical_Report.html'
    shutil.copy2(report,OUT/'Final_Technical_Report_initial.html')
    extra='<h2>Operational verification</h2><pre>'+__import__('html').escape(json.dumps(read(OUT/'operational_api_results.json'),indent=2))+'</pre><p>Latest targeted release checks:56 passed. No new independent test inference was performed. See Handover_Index.md for all deliverables.</p>'
    report.write_text(report.read_text(encoding='utf-8').replace('targeted_test_log_final.txt','targeted_test_log_release.txt')+extra,encoding='utf-8')
    save(OUT/'final_artifact_manifest.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'files':[ref(p) for p in OUT.iterdir() if p.is_file() and p.name!='final_artifact_manifest.json'],
        'private_source':str(PRIVATE),'original_source_unchanged':True,'new_independent_inference':False})
    print('Finalised:',OUT)
