"""Generic source-preserving HTML reflow; no event interpretation or OCR tuning.

The original fixed-height flex cells clip literal legend expansions. This
shared representation layer lets all original cell text and the expansion
participate in normal table layout. It retains original spans and raw clocks.
"""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_source_standardiser import digest,restore
from tools.research_prospective_execute import OUT,PRIVATE,read,save,ref

STYLE='''<style id="stair-source-reflow">
/* Shared representation only: no source words, spans or clocks are replaced. */
table.grid tbody .slot { vertical-align:top; }
table.grid tbody .blk { position:static !important; inset:auto !important;
    height:auto !important; overflow:visible !important; display:block !important; }
table.grid tbody .blk > * { display:block !important; position:static !important;
    white-space:normal !important; overflow:visible !important;
    max-width:100% !important; overflow-wrap:anywhere; }
table.grid tbody .blk .stair-source-title { font-size:7.5pt; }
</style>'''


def materialise(derived,ledger):
    raw=restore(derived,ledger)  # Fail closed on either source/derivative tampering.
    text=derived.decode('utf-8');at=text.find('</head>')
    if at<0 or text.count('</head>')!=1:raise ValueError('SOURCE_HEAD_NOT_UNIQUE')
    result=(text[:at]+STYLE+text[at:]).encode('utf-8')
    meta={'version':'shared-normal-flow-materialisation-v1','input_sha256':digest(derived),'output_sha256':digest(result),
          'raw_sha256':digest(raw),'style_insertion_offset':at,'inserted_text':STYLE,
          'source_axis_interpreted':False,'source_spans_changed':False,'calendar_values_emitted':False}
    assert dematerialise(result,meta)==derived
    return result,meta


def dematerialise(result,meta):
    if digest(result)!=meta['output_sha256']:raise ValueError('MATERIALISATION_HASH_MISMATCH')
    text=result.decode('utf-8');at=meta['style_insertion_offset'];value=meta['inserted_text']
    if text[at:at+len(value)]!=value:raise ValueError('REFLOW_PATCH_MISMATCH')
    source=(text[:at]+text[at+len(value):]).encode('utf-8')
    if digest(source)!=meta['input_sha256']:raise ValueError('RESTORED_DERIVATIVE_HASH_MISMATCH')
    return source


def run():
    development=PRIVATE/'standardiser_development';derived=PRIVATE/'standardiser_derived';output=PRIVATE/'standardiser_materialised';output.mkdir(exist_ok=True)
    assert {p.stem for p in development.glob('*.html')}=={'FA26-BCS-A','FA26-BCS-B'}
    results=[]
    for name in ('FA26-BCS-A','FA26-BCS-B'):
        source=derived/(name+'.html');ledger=read(derived/(name+'.ledger.json'))
        result,meta=materialise(source.read_bytes(),ledger);path=output/(name+'.html');path.write_bytes(result)
        assert restore(dematerialise(result,meta),ledger)==(development/(name+'.html')).read_bytes()
        save(output/(name+'.reflow.json'),meta)
        results.append({'source':ref(source),'materialised':ref(path),'patch':ref(output/(name+'.reflow.json')),'exact_original_byte_recovery':True})
    save(OUT/'Standardiser_Materialisation_Results.json',{'code':ref(Path(__file__)),'records':results,
         'reason':'Initial fixed-height source CSS clipped literal expansions; generic normal-flow reflow is a representation correction, no decoder or source-answer changes.',
         'initial_failure_preserved':ref(OUT/'Standardiser_Actual_Browser_Results.json'),'scope':'Only designated development copies; no candidate predictions or candidate Gold used.'})
    print('Materialised two development sources; exact original-byte recovery confirmed.')


if __name__=='__main__':run()
