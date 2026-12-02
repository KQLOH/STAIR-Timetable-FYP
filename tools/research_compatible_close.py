"""Add the completed CVR metric capture to the immutable evidence chain."""
from pathlib import Path
from dataclasses import asdict
from importlib.metadata import version,PackageNotFoundError
import sys,csv,platform
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,H,read,save,ref


def run():
    from backend.services.ocr_runtime import detect_runtime
    packages={}
    for name in ('numpy','scipy','Pillow','pdfplumber','pypdfium2','pytesseract','pydantic','torch','transformers','fastapi'):
        try:packages[name]=version(name)
        except PackageNotFoundError:packages[name]=None
    save(PUBLIC/'Post_Run_Environment.json',{'record_type':'ACTUAL_POST_RUN_ENVIRONMENT_NOT_APPROVAL',
        'python':sys.version,'platform':platform.platform(),'packages':packages,'ocr_runtime':asdict(detect_runtime()),
        'chrome_product_version_observed_with_GetItem':'157.0.8103.81','dependencies_installed_or_changed':False})
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict.csv').open(encoding='utf-8',newline='') as stream:rows=list(csv.DictReader(stream))
    for row in rows:
        if row['RQ']=='RQ2':
            row['latest_condition_result']+='; exact-output-verified metric capture measuresP1/B3both0hard-violation events/530,CVR0to0:strict reduction fails.'
            row['validation_status']+=' MatchedCVRrecord completed; every candidateID/value agrees with stored outputs.'
    with (PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict_v2.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    text=(PUBLIC/'Actual_Compatibility_Execution_Report.html').read_text(encoding='utf-8')
    note='''<section><h2>Completed matched constraint metric capture</h2><p>All76page/method metric replays reproduce the original candidate IDs and values exactly. P1andB3each have0hard-violation events/530(CVR0), so the required strict CVR reduction fails. This is necessary metric completion from existing captures, not a new performance sample or OCR rerun. Full20-scheduleFFPRstillrequires source applicability. See <a href="Actual_Matched_Constraint_Metrics.json">actual matched constraint records</a>.</p></section>'''
    text=text.replace('<h2>Research targets and remaining evidence</h2>',note+'<h2>Research targets and remaining evidence</h2>')
    text=text.replace('href="RQ_RO_Hypothesis_Evidence_Verdict.csv"','href="RQ_RO_Hypothesis_Evidence_Verdict_v2.csv"')
    with (PUBLIC/'Final_Compatibility_Execution_Report.html').open('x',encoding='utf-8') as stream:stream.write(text)
    save(PUBLIC/'Final_Reproducibility_Manifest_v2.json',{'prior_full_manifest':ref(PUBLIC/'Final_Reproducibility_Manifest.json'),
        'constraint_metric_capture':ref(PUBLIC/'Actual_Matched_Constraint_Metrics.json'),'metric_capture_code':ref(ROOT/'tools/research_compatible_constraint_metrics.py'),
        'close_code':ref(Path(__file__)),'environment':ref(PUBLIC/'Post_Run_Environment.json'),
        'final_report':ref(PUBLIC/'Final_Compatibility_Execution_Report.html'),'matrix':ref(PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict_v2.csv'),
        'new_OCR_or_model_runs_for_metric_capture':False,'new_fresh_sample_claim':False,'criteria_or_methods_changed':False})
    save(H/'Latest_Compatibility_Evidence.json',{'report':ref(PUBLIC/'Final_Compatibility_Execution_Report.html'),
        'matrix':ref(PUBLIC/'RQ_RO_Hypothesis_Evidence_Verdict_v2.csv'),'reproducibility':ref(PUBLIC/'Final_Reproducibility_Manifest_v2.json'),
        'old_reports_preserved':True})
    print('Final report/matrix include exact matchedCVR0/530versus0/530; previous artifacts preserved.')


if __name__=='__main__':run()
