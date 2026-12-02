"""Prospective two-tier header presentation compatibility; no Gold or predictors.

Preserve period indices, raw clocks, every original cell/span and immutable raw
bytes. Apply equal-height source header tiers and suppress only the internal
decorative rule. The frozen parser still measures/validates its own9-band grid.
"""
from pathlib import Path
from hashlib import sha256
import json,sys,re,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINAL,read,save,ref,sha
PUBLIC=OUT/'Compatibility_Execution_v2';DEST=PRIVATE/'Compatibility_Execution_v2'
STYLE='''<style id="stair-two-tier-header-compatibility">
/* Presentation only; original row/cell nodes, text and spans are retained. */
table.grid thead tr:first-child th { border-bottom-width:0 !important; }
table.grid thead tr:nth-child(2) th { border-top-width:0 !important; }
table.grid thead .pnum, table.grid thead .ptime { height:32px !important; }
</style>'''


def adapt(raw):
    from bs4 import BeautifulSoup
    text=raw.decode('utf-8');soup=BeautifulSoup(text,'html.parser');tables=soup.select('table.grid')
    if len(tables)!=1:raise ValueError('ONE_SOURCE_GRID_REQUIRED')
    rows=tables[0].select('thead > tr')
    if len(rows)!=2:raise ValueError('EXPLICIT_TWO_TIER_HEADER_REQUIRED')
    periods=[x.get_text(strip=True) for x in rows[0].select('.pnum')]
    clocks=[[x.get_text(strip=True) for x in c.select('div')] for c in rows[1].select('.ptime')]
    if periods!=[str(i) for i in range(1,25)]:raise ValueError('EXPLICIT24PERIOD_LABELS_REQUIRED')
    if len(clocks)!=24 or any(len(pair)!=2 or any(not re.fullmatch(r'\d{1,2}:\d{2}',v) for v in pair) for pair in clocks):raise ValueError('LITERAL_CLOCK_PAIRS_REQUIRED')
    if text.count('</head>')!=1:raise ValueError('SOURCE_HEAD_NOT_UNIQUE')
    at=text.index('</head>');derived=(text[:at]+STYLE+text[at:]).encode('utf-8')
    after=BeautifulSoup(derived,'html.parser');after.select_one('#stair-two-tier-header-compatibility').decompose()
    assert str(soup)==str(after)
    ledger={'version':'two-tier-header-presentation-v1','source_sha256':sha256(raw).hexdigest(),
        'derived_sha256':sha256(derived).hexdigest(),'character_offset':at,'inserted_style':STYLE,
        'printed_periods':periods,'literal_clock_pairs':clocks,'clock_values_resolved':False,
        'original_text_or_cell_spans_changed':False,'source_information_removed':False}
    assert restore(derived,ledger)==raw
    return derived,ledger


def restore(derived,ledger):
    if sha256(derived).hexdigest()!=ledger['derived_sha256']:raise ValueError('DERIVATIVE_HASH_CHANGED')
    text=derived.decode('utf-8');at=ledger['character_offset'];patch=ledger['inserted_style']
    if text[at:at+len(patch)]!=patch:raise ValueError('COMPATIBILITY_PATCH_CHANGED')
    raw=(text[:at]+text[at+len(patch):]).encode('utf-8')
    if sha256(raw).hexdigest()!=ledger['source_sha256']:raise ValueError('RESTORED_HASH_CHANGED')
    return raw


def measure_header_grid(image,page):
    """Actual vertical-rule pixels, not evenly spaced invented coordinates.

    Same direct-header evidence principle as the frozen fallback; retain the
    raw page-wide measurement which can lock onto inset decorative block bars.
    """
    import numpy as np
    grid=page.grid;ys=grid.get('ys',[])
    if grid.get('status')!='MEASURED' or len(ys)!=9:raise ValueError('NINE_VISIBLE_LOGICAL_BANDS_REQUIRED')
    pixels=np.asarray(image.convert('L'));ink=(pixels[ys[0]+4:ys[1]-4]<150).mean(axis=0)
    dark=np.flatnonzero(ink>=.82);runs=np.split(dark,np.flatnonzero(np.diff(dark)>1)+1)
    xs=[round(float(np.mean(run))) for run in runs if 1<=len(run)<=6]
    if len(xs)!=26 or max(np.diff(xs[1:]))-min(np.diff(xs[1:]))>8:raise ValueError('HEADER_PIXEL_COLUMNS_NOT_SUPPORTED')
    measured={**grid,'xs':xs,'compatibility_measurement':{'version':'visible-header-rule-projection-v1',
        'pixel_threshold':150,'minimum_coverage':.82,'rule_width_range':[1,6],'raw_xs':grid['xs'],
        'coordinates_interpolated':False,'reference_or_clock_values_used':False}}
    return page.model_copy(update={'grid':measured})


def register():
    PUBLIC.mkdir();DEST.mkdir()
    save(PUBLIC/'Prospective_Compatibility_Specification.json',{'status':'PROSPECTIVELY_DEFINED_BEFORE_CANDIDATE_EXTRACTION_OUTCOMES',
        'authority':'Explicit current user instruction to resolve input compatibility prospectively using only two designated development sources; existing AM/D1-D7 reused.',
        'scope':'Presentation-only amendment to shared source input; frozen core unchanged. Not a field extractor, OCR retry, event generator or evaluation-rule change.',
        'grammar':'One table.grid, two explicit header rows,24literal period labels1..24 and24literal stacked clock pairs. Fail closed otherwise.',
        'operation':'Retain original DOM/text/spans; make both header tiers32px high and suppress their shared internal border. Immutable originals and reversible style ledger retained.',
        'development_sources':['FA26-BCS-A','FA26-BCS-B'],'candidate_Gold_or_prediction_use_for_adapter_development':False,
        'comparisons':['original_raw','compatible_raw','compatible_title_expanded'],
        'baseline_equivalence':'Identical raster/native words and source artifact available to B1/B2/P1/B3 within each input condition. Strong B2 and raw comparisons retained.',
        'temporal_alternatives':'Never convert literal clocks to event times in compatibility layer; frozen source-axis logic remains responsible.',
        'criteria':'Unchanged exact fields, ambiguity exclusions, H1-H4 thresholds and all safety gates. Parser rejection is a retained outcome, not permission to alter core.',
        'freeze':'Freeze code after development checks, before applying to candidate sources or accessing their extraction outcomes.'})


def development():
    output=DEST/'development';output.mkdir();rows=[]
    for name in ('FA26-BCS-A','FA26-BCS-B'):
        for condition,folder in (('compatible_raw','standardiser_development'),('compatible_title_expanded','standardiser_materialised')):
            source=PRIVATE/folder/(name+'.html');derived,ledger=adapt(source.read_bytes())
            target=output/(name+'_'+condition+'.html');target.write_bytes(derived);save(target.with_suffix('.ledger.json'),ledger)
            rows.append({'source_class':name,'condition':condition,'source':ref(source),'derived':ref(target),'ledger':ref(target.with_suffix('.ledger.json'))})
    save(PUBLIC/'Development_Compatibility_Artifacts.json',{'records':rows,'candidate_sources_accessed':0,'code':ref(Path(__file__))})


def render():
    rows=read(PUBLIC/'Development_Compatibility_Artifacts.json')['records'];out=[]
    for row in rows:
        source=ROOT/row['derived']['path'];target=source.with_suffix('.pdf')
        if target.exists():raise FileExistsError(target)
        command=['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--disable-background-networking',
            '--disable-extensions','--no-first-run','--no-pdf-header-footer','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
            '--user-data-dir='+str(ROOT/'tmp/stair_header_compatibility_v2'),'--print-to-pdf='+str(target),source.as_uri()]
        result=subprocess.run(command,timeout=40,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or not target.exists():raise RuntimeError('COMPATIBILITY_RENDER_FAILED:'+source.stem)
        out.append({**row,'pdf':ref(target)})
    save(PUBLIC/'Development_Compatibility_Renders.json',{'records':out,'candidate_predictions':0})


def check(header_measurement=False):
    import pypdfium2 as pdfium
    from backend.research.shared_grid_ocr import acquire
    from backend.research.stacked_grid_ocr import read_groups
    result=[]
    for item in read(PUBLIC/'Development_Compatibility_Renders.json')['records']:
        path=ROOT/item['pdf']['path'];doc=pdfium.PdfDocument(path)
        if len(doc)!=1:raise ValueError('DEVELOPMENT_RENDITION_NOT_SINGLE_PAGE')
        page=doc[0];bm=page.render(scale=200/72);image=bm.to_pil().convert('RGB');bm.close()
        bm=page.render(scale=400/72);body=bm.to_pil().convert('RGB');bm.close()
        raster=path.with_suffix('.png');image.save(raster)
        suffix='.measured-header' if header_measurement else ''
        if header_measurement:
            from backend.models.extraction import DocumentEvidence
            from backend.layout.ruled_models import RuledEvidence
            prior=read(path.with_suffix('.capture.json'));raw=DocumentEvidence.model_validate(prior['document']);sidecar=RuledEvidence.model_validate(prior['sidecar'])
        else:
            raw,sidecar,_=acquire(raster)
            save(path.with_suffix('.capture.json'),{'document':raw.model_dump(mode='json'),'sidecar':sidecar.model_dump(mode='json')})
        measured=measure_header_grid(image,sidecar.pages[0]) if header_measurement else sidecar.pages[0]
        row={**item,'raster':ref(raster),'grid':measured.grid}
        try:
            readings=read_groups(image,measured,body_image=body,robust=True)
            save(path.with_suffix(suffix+'.readings.json'),readings)
            row.update(status=readings['status'],regions=len(readings['regions']),axis_status=readings['axis']['status'],day_labels=len(readings['day_crops']))
        except Exception as error:row.update(status='FROZEN_ACQUISITION_REJECTED',error=str(error))
        result.append(row);print(item['source_class'],item['condition'],row['status'],row.get('regions'),row.get('error',''),flush=True)
        image.close();body.close();page.close();doc.close()
    target='Actual_Development_Compatibility_Checks_v2.json' if header_measurement else 'Actual_Development_Compatibility_Checks.json'
    save(PUBLIC/target,{'records':result,'core_changed':False,'Gold_used':False,'candidate_predictions':0})


if __name__=='__main__':
    if sys.argv[1]=='check-header':check(header_measurement=True)
    else:{'register':register,'development':development,'render':render,'check':check}[sys.argv[1]]()
