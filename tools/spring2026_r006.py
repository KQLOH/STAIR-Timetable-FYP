"""Frozen supporting A1 geometry removal and A2 independent field selection.

Experimental wrappers only; the selected production system is unchanged.
Existing degradation evidence is reused with its original development scope.
"""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs'
sys.path.insert(0,str(BASE/'selected_production_snapshot'));sys.path.insert(1,str(ROOT))
from backend.models.event import CanonicalTimetable
from backend.models.evidence import EvidenceSpan
from backend.reconstruction.models import Graph,Context,digest
from backend.reconstruction.candidates import build_graph
from backend.reconstruction.decoder import decode
from backend.reconstruction.adapter import canonical_event
from backend.reconstruction.constraints import event_findings,SHARED
from backend.reconstruction.scoring import support
from backend.research.spring2026_execution import grid_entry,project_event
from backend.research.integrity import file_sha256
H=ROOT/'outputs/Chapter56_Experiment_Handover';OUT=H/'R006_Supporting_v1'

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def ref(p):return {'path':p.relative_to(ROOT).as_posix(),'sha256':file_sha256(p)}

def prepare():
    OUT.mkdir(exist_ok=True)
    save(OUT/'ablation_registry.json',{'scope':'Registered supporting component ablations; no configuration or threshold reselection.',
        'execution_adapter':ref(Path(__file__).resolve()),'selected_code_manifest':ref(BASE/'code_manifest_cached_v2.json'),
        'A1':{'name':'remove geometry','retained':'Same frozen OCR literal lines, source identity and settings.',
            'removed':'Bounding boxes, measured grid/cell and header assignment, coordinate links; no inferred day/time/course fields supplied.',
            'candidate_generation':'Existing lexical build_graph on geometry-free OCR line evidence; constrained decoder unchanged.',
            'limit':'Measures removal of layout association during reconstruction. Crop recognition remains the common fixed OCR input.'},
        'A2':{'name':'independent field selection','retained':'Identical P1 candidate graph, domains, local evidence and selected weights.',
            'selection':'For each field independently maximise wX*support/10000 + wC*I(PRESENT) - omission_cost*I(not PRESENT); smallest node_id tie.',
            'removed':'Joint relation and timetable search, coupled feasibility and coupled P01/P02 objectives.',
            'validation':'Retain invalid predictions as errors; shared S01/S02 validation is applied afterwards without repair.',
            'limit':'At the actually selected wX=wR=0, present-field completeness dominates local ranking. A null ablation effect is admissible.'},
        'reference_values_used':False,'no_scope_expansion':True})
    save(OUT/'degradation_registry.json',{'disposition':'REUSE_EXISTING_SUPPLEMENTARY_DEVELOPMENT_EVIDENCE',
        'reason':'User instructed no additional pilot/degradation experiments; preserve existing actual paired runs.',
        'evidence':[ref(H/'Section_Mapped_Robustness/robustness.json'),ref(H/'Section_Mapped_Robustness/page_counts.csv'),
                    ref(H/'Section_Mapped_Results/5_5_degradation_table.csv')],
        'formal_Spring2026_robustness_claim':False,'limitation':'Historical Spring 2024 development data and its original versions; cannot substitute for held-out Spring 2026 robustness.'})
    plan={'branches':[{'branch':'R006','output_directory':OUT.relative_to(ROOT).as_posix(),
        'artifacts':{k:(OUT/(k+'.json')).relative_to(ROOT).as_posix() for k in ('ablation_registry','degradation_registry')}}]}
    save(OUT/'release_plan.json',plan)

def execute():
    release=read(OUT/'release_binding.json');p=ROOT/release['path']
    if file_sha256(p)!=release['sha256'] or read(p)['status']!='READY_FOR_BRANCH':raise ValueError('R006 release missing')
    registry=read(OUT/'ablation_registry.json')
    if file_sha256(Path(__file__))!=registry['execution_adapter']['sha256']:raise ValueError('Ablation runner changed')
    run=ROOT/'data/private_review/Spring2026_Formal_v1/captures';plan=read(run/'capture_plan.json')
    settings,configuration=grid_entry((0,0,10000,1000,500,500,10000),read(BASE/'d5_runtime_cached_v2.json'))
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json')
    for entry in plan['pages']:
        directory=run/f'page_{entry["page"]:03d}'
        if (directory/'r006_ablation.json').exists():continue
        frame=read(directory/'sealed_frame.json');readings=read(directory/'fused_readings.json');packet=CanonicalTimetable.model_validate(frame['packet'])
        spans=[]
        texts=[str(o['raw']) for pair in readings['axis']['observations'] for o in pair['readings']]
        texts += [r['raw'] for r in readings['day_crops'].values()]
        texts += [line for r in readings['regions'] for line in r['raw'].splitlines()]
        for index,text in enumerate(texts):
            spans.append(EvidenceSpan(evidence_id=f'geometry-free-ocr-line-{index}',source_document_id=packet.source.source_document_id,
                route='ocr',raw_text=text,page=1,transformations=('A1-REMOVE-GEOMETRY-PRESERVE-OCR-LITERAL',)))
        no_geometry=packet.model_copy(update={'evidence':tuple(spans),'events':()})
        graph1=build_graph(no_geometry,settings,Context());a1=decode(graph1,settings,'constrained',include_candidate_groups=True)
        graph2=Graph.model_validate(frame['sealed_stacked_graph']);events=[];invalid=[];traces=[]
        for group in graph2.groups:
            def local_key(node):
                present=node.state=='PRESENT'
                score=settings.base_weights['extraction']*support(node,graph2,settings)/10000+settings.base_weights['completeness']*present-settings.omission_cost_units*(not present)
                return (-score,node.node_id)
            selection={field:min(domain,key=local_key) for field,domain in group.domains.items()}
            findings=event_findings(group,selection,graph2);event=canonical_event(group,selection,graph2,'unconstrained',findings)
            valid=event.revision.core_fields_present and all(f.passed is True for f in findings if f.rule_id in SHARED)
            events.append(event);invalid.append(not valid)
            traces.append({'group_id':group.group_id,'selected_node_ids':{k:n.node_id for k,n in selection.items()},'findings':[f.model_dump(mode='json') for f in findings]})
        predictions={'A1':[],'A2':[]}
        if a1['canonical_output']:
            for event in CanonicalTimetable.model_validate(a1['canonical_output']['packet']).events:
                predictions['A1'].append(project_event(event,frame['scope'],projection['gold_fields']))
        for event,bad in zip(events,invalid,strict=True):predictions['A2'].append({**project_event(event,frame['scope'],projection['gold_fields']),'invalid':bad})
        save(directory/'r006_ablation.json',{'page':entry['page'],'predictions':predictions,'A1_raw':a1,'A2_traces':traces,
            'configuration_digest':configuration.checksum(),'A2_graph_digest':digest(graph2.model_dump(mode='json')),
            'registry':ref(OUT/'ablation_registry.json'),'reference_values_supplied':False})
        print(f'R006 page {entry["page"]}: A1={len(predictions["A1"])}, A2={len(predictions["A2"])}',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['prepare','execute']);args=parser.parse_args()
    prepare() if args.stage=='prepare' else execute()
