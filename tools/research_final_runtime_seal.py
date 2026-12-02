"""Complete exact runtime/configuration bindings; no model/data inference."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,read,save,ref,sha


def main():
    from backend.research.spring2026_execution import grid_entry
    from backend.review.selection import REVIEW_FLOOR,TAU_GRID
    policy=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json'
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),read(policy))
    save(OUT/'Selected_Runtime_Configuration.json',{'settings':settings.model_dump(mode='json'),
        'configuration':config.model_dump(mode='json'),'runtime_policy_binding':ref(policy),
        'configuration_files':[ref(p) for p in sorted((ROOT/'config').glob('*.json'))],
        'review_floor':str(REVIEW_FLOOR),'threshold_grid':[str(t) for t in TAU_GRID],
        'independent_threshold':'NOT_SELECTED; .5 is the preserved historical/development operating point only.',
        'MC':{'generator':'NumPyPCG64','seed':20260907,'permutations':1000,'row_order':'ascending stable ledger_id',
              'sampling':'Sequential complete permutations of ALL common-ledger rows before taking each firstk; refusals/unrepresentability do not remove selected rows.',
              'source_implementation':ref(ROOT/'tools/spring2026_corrected_calendar.py')},
        'source_group_bootstrap':{'generator':'PCG64','seed':20260905,'replicates':10000},
        'RQ4_rating_bootstrap':{'generator':'PCG64','seed':20260909,'replicates':10000},
        'status':'FINAL_SELECTED_SETTINGS_BOUND; NOT_NEW_PRE02_PRE03_OR_R000_PASS'})
    original=read(OUT/'Selected_Implementation_Seal.json')
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in original['source'])
    save(OUT/'Final_Freeze_Manifest.json',{'final_methods_and_criteria':ref(OUT/'Final_Methodology_Seal_v2.json'),
        'runtime_config':ref(OUT/'Selected_Runtime_Configuration.json'),
        'source_and_handover':ref(OUT/'Final_Handover_Manifest.json'),
        'runtime_binding_helper':ref(Path(__file__)),
        'actual_new_verified_Gold':0,'actual_new_independent_predictions':0,
        'actual_new_supervisor_agreement_created':False,'old_selected_source_hashes_unchanged':True,
        'formal_release':'NOT_RELEASED; new source eligibility, actual Gold, applicable dataset scope/allocation and selection/release prerequisites remain required.'})

if __name__=='__main__':main()
