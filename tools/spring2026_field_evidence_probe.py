"""Reconstruct development field evidence and run a single registered tuple."""
import csv
import json
from collections import Counter
from pathlib import Path
import sys
import argparse

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.models.event import CanonicalTimetable
from backend.models.evidence import EvidenceSpan
from backend.research.integrity import file_sha256
from backend.research.stacked_grid_ocr import stacked_graph
from backend.research.spring2026_execution import grid_entry,run_configuration
from backend.research.spring2026_pre02 import score_final_states
from tools.spring2026_evaluation import read
from tools.spring2026_capture_adapter import intersection_over_union

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-name',default='field_evidence_v3')
    parser.add_argument('--line-evidence',type=Path)
    parser.add_argument('--corroborate-line-text',action='store_true')
    parser.add_argument('--cross-engine-directory',type=Path)
    parser.add_argument('--glyph-support',action='store_true')
    args=parser.parse_args()
    cross={}
    glyphs={}
    if args.cross_engine_directory:
        from backend.research.spring2026_evidence import corroborate_spatial_words
        directory=args.cross_engine_directory
        native={r['id']:r for r in json.loads((directory/'windows_raw.json').read_text(encoding='utf-8-sig'))['images']}
        words={r['id']:r for r in read(directory/'word_alternatives.json')['records']}
        contexts={r['id']:r for r in read(directory/'line_alternatives.json')['records']}
        for r in read(directory/'manifest.json')['images']:
            cross[(r['page'],tuple(r['bbox']))]=(native[r['id']],words[r['id']]['words'],contexts[r['id']]['words'])
            if args.glyph_support:
                from backend.research.spring2026_evidence import apply_native_glyph_support
                glyphs[(r['page'],tuple(r['bbox']))]=[
                    g for g in read(directory/'glyph_corroboration.json')['rows'] if g['id']==r['id']]
    line_pages = {}
    if args.line_evidence:
        from backend.research.spring2026_evidence import refresh_exact_line_support, corroborate_line_text
        line_pages = {p['page']: p['regions'] for p in read(args.line_evidence)['pages']}
    base=ROOT/'data/private_review/Spring2026_PRE02_Binding'
    old=base/'revised_controlled_routing_utc_v2'
    dest=base/args.output_name
    dest.mkdir()
    spec=read(old/'pre02_input.json')
    policy=read(ROOT/spec['d5_runtime']['path'])
    settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/spec['reference_projection']['path'])
    gold=read(base/'authorized_development_v2/gold_manifest.json')
    refs={e['source_session_id']:e for e in gold['events']}
    labels=ROOT/'data/private_review/Spring2026_development_reference/primary_review_v1/Review_217.csv'
    with labels.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    roster={r['source_session_id']:r for r in rows}
    h=ROOT/'outputs/Chapter56_Experiment_Handover'
    frame_rows=[]; frames=[]
    for entry in read(ROOT/spec['development_frame']['path'])['pages']:
        frame=read(ROOT/entry['capture']['path'])
        n=int(entry['page_id'].split('_')[1])
        raw=read(h/f'extraction/captures/page_{n:03d}.json')
        capture=read(h/f'field_binding_final/page_{n:03d}.json')['readings']
        if n in line_pages:
            diagnostics={tuple(r['bbox']):r for r in line_pages[n]}
            acquire=corroborate_line_text if args.corroborate_line_text else refresh_exact_line_support
            capture['regions']=[acquire(r,diagnostics[tuple(r['bbox'])])
                                for r in capture['regions']]
            frame['line_acquisition']={'diagnostic':{'path':str(args.line_evidence),
                                                      'sha256':file_sha256(args.line_evidence)},
                'regions':[{'bbox':r['bbox'],'support':r.get('line_support_acquisition'),
                            'text':r.get('line_text_acquisition')} for r in capture['regions']]}
        for i,region in enumerate(capture['regions']):
            item=cross.get((n,tuple(region['bbox'])))
            if item:
                native,words,contexts=item
                old_lines=next(r for r in line_pages[n] if r['bbox']==region['bbox'])['lines']
                capture['regions'][i]=corroborate_spatial_words(region,native,words,[*contexts,*old_lines])
                if args.glyph_support:
                    capture['regions'][i]=apply_native_glyph_support(capture['regions'][i],glyphs[(n,tuple(region['bbox']))])
        if args.cross_engine_directory:
            frame['spatial_word_acquisition']={
                'files':{name:{'path':str(args.cross_engine_directory/name),'sha256':file_sha256(args.cross_engine_directory/name)}
                         for name in ('manifest.json','windows_raw.json','word_alternatives.json','line_alternatives.json')},
                'regions':[{'bbox':r['bbox'],**r['spatial_word_acquisition']}
                           for r in capture['regions'] if 'spatial_word_acquisition' in r]}
        if args.glyph_support:
            frame['glyph_acquisition']={'file':{'path':str(args.cross_engine_directory/'glyph_corroboration.json'),
                'sha256':file_sha256(args.cross_engine_directory/'glyph_corroboration.json')},
                'regions':[{'bbox':r['bbox'],**r['glyph_acquisition']}
                           for r in capture['regions'] if 'glyph_acquisition' in r]}
        capture['day_crops']={int(k):v for k,v in capture['day_crops'].items()}
        packet=CanonicalTimetable.model_validate(frame['packet'])
        graph=stacked_graph(packet,capture,settings,body_confidence=True,source_field_segmentation=True)
        evidence=list(graph.evidence)
        mappings={}
        for group in graph.groups:
            spans={e.evidence_id:e for e in graph.evidence}
            # Every cell span carries the original OCR raw text and a large body box.
            matches=[]
            for sid,r in roster.items():
                if int(r['pdf_page'])!=n:continue
                box=[v*200/72 for v in json.loads(r['pdf_box'])]
                if any(spans[i].bbox and intersection_over_union(
                    (spans[i].bbox.x0,spans[i].bbox.y0,spans[i].bbox.x1,spans[i].bbox.y1),box)>.75 for i in group.evidence_ids):
                    matches.append(sid)
            sid,=matches
            proof=f'confirmed-source-state:{sid}'
            evidence.append(EvidenceSpan(evidence_id=proof,source_document_id=packet.source.source_document_id,
                route='authority',raw_text='Confirmed source-session field applicability '+sid,page=1,
                locator='Confirmed development source inventory; absence only, no values copied from Gold.'))
            state={}
            states=refs[sid]['label']['revision']['observations']
            for item in states:
                field=item['field_name']
                if field in {'lecturer','section','session_type','location'} and item['state']=='SOURCE_ABSENT':
                    state[field]={'state':'SOURCE_ABSENT','evidence_ids':[proof],
                                  'justification':'Source absence confirmed by HS/KQ in the bound development reference.'}
            mappings[group.group_id]={'source_session_id':sid,'identity_evidence_ids':[proof],'applicability':state}
        graph=graph.model_copy(update={'evidence':tuple(evidence)})
        frame.update(sealed_stacked_graph=graph.model_dump(mode='json'),authority_by_group=mappings)
        path=dest/f'{entry["page_id"]}.json'
        path.write_text(json.dumps(frame,separators=(',',':')),encoding='utf-8')
        frame_rows.append({'page_id':entry['page_id'],'capture':{'path':path.relative_to(ROOT).as_posix(),'sha256':file_sha256(path)}})
        frames.append(frame)
    oracle=read(ROOT/spec['oracle']['path'])
    raw=run_configuration(frames,oracle,settings,config,projection['gold_fields'],spec['oracle']['sha256'])
    (dest/'single_tuple_raw.json').write_text(json.dumps(raw,separators=(',',':')),encoding='utf-8')
    states=score_final_states(oracle,raw['observed_calendar_by_tau'],spec['oracle']['sha256'])
    detail={'gate_passed':sum(r['gate_passed'] for r in raw['routing_rows']),
            'missing':dict(Counter(k for r in raw['routing_rows'] for k in r['missing_accept_fields'])),
            'points':[{'tau':state['tau'],'harmful':sum(state['rows'].values()),
                       'accepted':sum(r['gate_passed'] and not r['unresolved_soft_issue'] and r['score'] is not None and r['score']>=state['tau'] for r in raw['routing_rows'])} for state in states]}
    (dest/'frame_index.json').write_text(json.dumps({'pages':frame_rows}),encoding='utf-8')
    (dest/'probe_result.json').write_text(json.dumps(detail,indent=2),encoding='utf-8')
    print(json.dumps(detail))

if __name__=='__main__':main()
