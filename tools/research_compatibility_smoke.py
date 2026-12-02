"""Development-only packet/native graph/decoder wrapper smoke; no Gold scoring."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatible_execution import PUBLIC,DEST,read,save,ref,packet_for


def run():
    import pdfplumber
    from backend.models.extraction import DocumentEvidence
    from backend.research.native_source import native_tokens,native_readings,bind_native_routes
    from backend.research.stacked_grid_ocr import stacked_graph
    from backend.research.spring2026_execution import grid_entry
    from backend.reconstruction.decoder import decode
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json');settings,_=grid_entry((0,0,10000,1000,500,500,10000),policy)
    checks=read(PUBLIC/'Actual_Development_Compatibility_Checks_v2.json')['records'];results=[]
    for row in checks:
        pdf=ROOT/row['pdf']['path'];capture=read(pdf.with_suffix('.capture.json'));raw=DocumentEvidence.model_validate(capture['document'])
        readings=read(pdf.with_suffix('.measured-header.readings.json'));packet=packet_for(raw,row['source_class'])
        shared={'source_id':raw.source_id,'page_id':row['source_class'],'width':capture['sidecar']['pages'][0]['width'],
            'height':capture['sidecar']['pages'][0]['height'],'tokens':[],'raw_text':''}
        with pdfplumber.open(pdf) as document:tokens=native_tokens(document.pages[0],shared)
        graph=bind_native_routes(stacked_graph(packet,native_readings(readings,tokens),settings,body_confidence=False,source_field_segmentation=True))
        output=decode(graph,settings,'constrained');assert output.get('canonical_output')
        result={'source_class':row['source_class'],'condition':row['condition'],'groups':len(graph.groups),
            'status':output['canonical_output']['status'],'events':len(output['canonical_output']['packet']['events']),'Gold_used':False}
        results.append(result);print(result,flush=True)
    save(PUBLIC/'Development_End_to_End_Wrapper_Smoke.json',{'results':results,'runner':ref(ROOT/'tools/research_compatible_execution.py'),
        'source_condition':'Only two designated development sources; no held-out target values used for correction.'})


if __name__=='__main__':run()
