"""Bounded final research continuation: immutable development protocol/results."""
from pathlib import Path
import sys,json,shutil,subprocess
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import read,save,sha,ref
P2=ROOT/'outputs/Chapter56_Experiment_Handover/Research_Phase2_20261201'
P3=P2.parent/'Research_Phase3_20261201'
P3PRIVATE=ROOT/'data/private_review/Research_Phase3_20261201'
OUT=P3.parent/'Research_Phase4_20261201'
PRIVATE=P3PRIVATE.parent/'Research_Phase4_20261201'


def prepare():
    for parent in (P2,P3):
        assert all(sha(ROOT/r['path'])==r['sha256'] for r in read(parent/'final_source_manifest.json')['source'])
    save(OUT/'stable_preservation.json',{'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'phase2':ref(P2/'final_source_manifest.json'),'phase3':ref(P3/'final_source_manifest.json'),
        'source_snapshots':'Existing Phase2/Phase3 snapshots retained; no prior method/default changes.'})
    cases=[
        ('P01','I want to study first thing in the morning.','EARLY'),
        ('P02','Put study as late in my day as possible.','LATE'),
        ('P03','Choose the day with the fewest classes, then start early.','LIGHTEST_EARLY'),
        ('P04','Prefer the lightest class day, and study late on that day.','LIGHTEST_LATE'),
        ('P05','Fit a study session between my classes.','BETWEEN'),
        ('P06','I am already on campus; use a gap between lectures.','BETWEEN'),
        ('P07','Avoid mornings; I would rather study in the afternoon.','LATE'),
        ('P08','No evening study; I prefer to start early.','EARLY'),
        ('P09','My priority is the lowest workload day; use its latest slot.','LIGHTEST_LATE'),
        ('P10','Study before lunch even if I have more classes that day.','EARLY'),
        ('P11','Keep my busiest days free of extra work; use the day with the least class time and begin early.','LIGHTEST_EARLY'),
        ('P12','I would like to use idle time after one class and before the next one.','BETWEEN'),
        ('P13','Choose a session close to my exam deadline.','UNKNOWN'),
        ('P14','Choose a library near my friend for study.','UNKNOWN'),
        ('P15','I need the earliest and latest study time at once.','UNKNOWN'),
        ('P16','I have not decided what I prefer; ask me first.','UNKNOWN'),
    ]
    save(PRIVATE/'preference_cases.json',{'kind':'CONSTRUCTED_DEVELOPMENT_LANGUAGE_CASES_NOT_HUMAN_GOLD',
         'cases':[{'id':a,'text':b,'expected_intent':c} for a,b,c in cases],
         'scope':'16 utterances/6 intent classes; two order presentations each, not32 independent users.'})
    save(OUT/'prospective_protocol.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'scope':'EXPOSED_DEVELOPMENT_AND_CONSTRUCTED_MECHANISM_EVIDENCE; no independent outcomes or human ratings',
        'RQ1_RQ2':'Retain Phase2; no redevelopment/repeated experiments. Independent evaluation requires genuine new verified sources.',
        'RQ3':'Reuse complete existing2x2 recovery×selectivity, matched evidence/guards/oracle/state. Estimate conditional and combined contrasts; zero floor is not selective superiority.',
        'RQ3_prospective_amendment':'Propose separate combined-safety/recovery/selectivity claims; source-selected representative natural uncertainty frame, not error-selected cases. Original H3 unchanged; new confirmatory claim requires actual method agreement and independent source-first Gold.',
        'RQ4_method':'Local neural entailment proposes one of6 bounded intents from explicit language. Exact symbolic optimisation handles day load/time/gap objectives. Intent needs actual user confirmation; original hard validator and calendar approval remain mandatory.',
        'comparators':['broad lexical interpreter plus same exact optimiser','local model interpreter plus same exact optimiser','structured intent reference plus same optimiser (upper bound)','Phase3 raw-model20-case results reused, not rerun'],
        'metrics':['intent accuracy','unsupported-request clarification','window agreement with all optimal reference windows','reversal stability','validation','warm latency','external calls','actual human evidence count'],
        'cases':ref(PRIVATE/'preference_cases.json'),'orders':['forward','reverse'],
        'limits':{'model_passes':32,'warm_deadline_seconds':30,'retries':0,'post_result_tuning':False},
        'stop':'One frozen16-case/two-order run. Preserve model/lexical errors. Availability-only requests use exact optimiser without pretending model reasoning added value. No further prompt search.',
        'criteria':'Original H1-H4 retained; no retrospective support. A positive intent experiment cannot establish human usefulness, personalised benefit or formal H4.',
        'claim_review':'Deduplicate only identical semantic claim+source binding+case context; retain every condition occurrence and provenance. Actual checker fields remain blank.',
        'human_requirements':'D2 team Gold reuse in authorised scope; no external Gold requirement reinstated. Separate eligible usefulness raters and actual independent claim checking remain required.',
        'statistics':{'seed':20260905,'paired_bootstrap':10000,'unit':'16 designed utterances, keeping order repetitions together; descriptive only'},
        'formal_release':'No new formal independent release without new eligible source-first verified data and actual applicable agreement. No protected predictions accessed.'})


def freeze():
    selected=[ROOT/'backend/analysis/hybrid_preference.py',ROOT/'backend/research/safety_attribution.py',
              ROOT/'backend/analysis/batched_ranking.py',ROOT/'backend/analysis/research_ranking.py',ROOT/'backend/analysis/grounded.py',
              *sorted((ROOT/'tools').glob('research_phase4*.py')),*sorted((ROOT/'tests').glob('test_research_phase4*.py'))]
    save(OUT/'execution_freeze.json',{'protocol':ref(OUT/'prospective_protocol.json'),'source':[ref(p) for p in selected],
        'inputs':[ref(PRIVATE/'preference_cases.json'),ref(P3/'recovery_results_v2.json'),ref(P2/'crosscheck_results.json'),
                  ref(ROOT/'outputs/Advanced_Research_Development_20261130/model_binding.json'),
                  *[ref(p) for p in sorted((P3PRIVATE/'cohort').glob('M*.json'))]],
        'classification':'DEVELOPMENT_NOT_INDEPENDENT_RELEASE'})
    for path in selected:
        target=PRIVATE/'source_snapshot'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)


def check():
    manifest=read(OUT/'execution_freeze.json')
    for r in [manifest['protocol'],*manifest['source'],*manifest['inputs']]:
        if sha(ROOT/r['path'])!=r['sha256']:raise ValueError('PHASE4_FROZEN_BINDING_CHANGED:'+r['path'])

if __name__=='__main__':globals()[sys.argv[1]]()
