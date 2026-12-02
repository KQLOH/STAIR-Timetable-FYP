"""Bounded continuation of phase2; immutable outputs and no new held-out inference."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,shutil,sys,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import read,save,sha,ref,BASE,DEV,OLD
P2=ROOT/'outputs/Chapter56_Experiment_Handover/Research_Phase2_20261201'
P2PRIVATE=ROOT/'data/private_review/Research_Phase2_20261201'
OUT=P2.parent/'Research_Phase3_20261201'
PRIVATE=P2PRIVATE.parent/'Research_Phase3_20261201'

def preserve():
    previous=read(P2/'final_source_manifest.json')
    changed=[r['path'] for r in previous['source'] if sha(ROOT/r['path'])!=r['sha256']]
    if changed:raise ValueError('Phase2 source changed: '+repr(changed))
    save(OUT/'stable_preservation.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'phase2_manifest':ref(P2/'final_source_manifest.json'),'stable_snapshot':previous['snapshot'],
        'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'preserved':True,'defaults_changed':False})

def protocol():
    save(OUT/'phase3_protocol.json',{'version':'STAIR-phase3-v1','scope':'EXPOSED_DEVELOPMENT_AND_POST_EXPOSURE_INTEGRATION',
        'recorded_utc':datetime.now(timezone.utc).isoformat(),'RQ1_RQ2':'Phase2 methods/results preserved; no redevelopment or rerun.',
        'RQ3':{'intervention':'Fresh source-native reacquisition for source-disagreement groups, not event patching. Require literal pdfplumber/PDFium agreement and unambiguous native fields; archive original OCR groups.',
            'revalidation':'New graph, canonical revision, rule findings, source qualification and existing calendar eligibility; no old ACCEPT/approval transferred.',
            'input':'All20 existing development pages,217 labels and237-row source oracle. Values generated before matching; no Gold values enter recovery.',
            'controls':['original B4 (reuse)','phase2 withhold (reuse)','recovery-only forced intent','recovery plus original selective policy'],
            'states':['empty first import','existing correct'],'limits':'Two source-ambiguous venues remain unresolved. Parser agreement is correlated corroboration, not independent visual verification. No autonomous production write or human approval is created.'},
        'RQ4':{'execution':'Frozen improved phase2 model on the existing20 source-verified schedule packets; C1, strong deterministic recommendations and model recommendations. Post-exposure, not a new test.',
            'model':'Same local Qwen weights; prewarm;30-second warm deadline; zero retries; unchanged grounded validator.',
            'optimality':'Score against all lexicographically preference-first/minimum-load optimal options, not one arbitrary tie. Deterministic comparator is an objective ceiling.',
            'usefulness':'Prepare identity-masked outputs; no AI rating or invented participant. Need120 actual ratings for3conditions×20schedules×2eligible raters if adopted.',
            'stop':'One bounded20-case integration run. Do not optimise prompts on these outcomes. If model cannot exceed deterministic policy, report that scientific limit.'},
        'criteria':'Original H1-H4 and phase2 proposal retained. No retrospective verdict upgrade or safety relaxation.',
        'statistics':{'paired_group_resamples':10000,'seed':20260905,'unit':'20 development source groups for recovery;20 schedules for model; no pooled repeated states'},
        'formal_release':'Only after new source eligibility, actual source-first Gold, applicable method agreement and release freeze. Reuse D1-D7 in actual scope; do not fabricate any extension.',
        'documents':'All thesis documents unchanged.'})

def freeze():
    selected=[p for pattern in ('research_phase3*.py',) for p in (ROOT/'tools').glob(pattern)]
    selected += list((ROOT/'backend/research').glob('source_recovery*.py'))
    selected += list((ROOT/'backend/research').glob('source_coordinates.py'))
    selected += [ROOT/'backend/analysis/batched_ranking.py',ROOT/'backend/research/spring2026_execution.py',ROOT/'backend/research/native_source.py']
    filename='execution_freeze_v2.json' if (OUT/'execution_freeze.json').exists() else 'execution_freeze.json'
    save(OUT/filename,{'recorded_utc':datetime.now(timezone.utc).isoformat(),'protocol':ref(OUT/'phase3_protocol.json'),
        'code':[ref(p) for p in selected],'frames':[ref(p) for p in sorted(BASE.glob('page_*.json'))],
        'reference':ref(DEV/'reference_projection.json'),'requests':ref(ROOT/'data/private_review/Spring2026_Formal_v1/r005/frozen_requests.json'),
        'source_pdf':ref(ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf'),
        'status':'DEVELOPMENT_FREEZE_NOT_INDEPENDENT_RELEASE'})
def check():
    filename='execution_freeze_v2.json' if (OUT/'execution_freeze_v2.json').exists() else 'execution_freeze.json'
    manifest=read(OUT/filename)
    for item in [manifest['protocol'],*manifest['code'],*manifest['frames'],manifest['reference'],manifest['requests'],manifest['source_pdf']]:
        if sha(ROOT/item['path'])!=item['sha256']:raise ValueError('Frozen phase3 input changed: '+item['path'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['preserve','protocol','freeze'])
    globals()[parser.parse_args().stage]()
