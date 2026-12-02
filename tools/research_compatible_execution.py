"""Frozen-method paired new-source execution; source labels never build values.

Input compatibility and source-only evaluator geometry are frozen before test
inference. Original raw arm, strong B2, source exclusions and failures retained.
Calendar operations are ephemeral TEST_ONLY; no user calendar authority exists.
"""
from pathlib import Path
from datetime import date,datetime,time,timedelta,timezone
from zoneinfo import ZoneInfo
from collections import Counter
from uuid import uuid5,NAMESPACE_URL
import sys,json,subprocess,re,importlib,types
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_compatibility_v2 import PUBLIC,DEST,OUT,PRIVATE,FINAL,read,save,ref,sha,adapt,measure_header_grid
from tools.research_confirmed_source_release import DEST as CONFIRMED
H=OUT.parent.parent
CONDITIONS=('original_raw','compatible_raw','compatible_title_expanded')
MAP={'course_identity':'subject','weekday':'day','start':'start_time','end':'end_time','location':'venue',
     'session_type':'class_type','lecturer':'lecturer','section':'section','recurrence':'recurrence','teaching_weeks':'teaching_weeks','excluded_weeks':'excluded_weeks'}


def source_rectangles(pdf,source_html):
    """Evaluator-only published block rectangles, no OCR/event-field answers.

    Chrome emits source-cell background rectangles in DOM paint order. Reject
    if the source block count is not reproduced; never guess exclusion areas.
    """
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(source_html.read_bytes(),'html.parser');blocks=soup.select('table.grid .blk')
    rects=[]
    for r in pdf.rects:
        color=r.get('non_stroking_color')
        if not isinstance(color,(tuple,list)) or len(color)!=3:continue
        if (r['x1']-r['x0']>=12 and r['bottom']-r['top']>=5 and min(color)>.5 and max(color)-min(color)>.04):
            rects.append([r['x0'],r['top'],r['x1'],r['bottom']])
    # Legend group badges are below the timetable; only its firstNblock fills.
    if len(rects)<len(blocks):raise ValueError('SOURCE_BLOCK_RECTS_INCOMPLETE')
    rects=rects[:len(blocks)]
    return rects


def prepare():
    from tools.research_source_standardiser import standardise
    from tools.research_source_materialiser import materialise
    checks=read(PUBLIC/'Actual_Development_Compatibility_Checks_v2.json')['records']
    assert len(checks)==4 and all(r['status']=='COMPLETED' and r['day_labels']==7 for r in checks)
    seal=read(FINAL/'Selected_Implementation_Seal.json');assert all(sha(ROOT/r['path'])==r['sha256'] for r in seal['source'])
    # Validate evaluator-only painted-region enumeration on both excluded devs.
    import pdfplumber
    for r in checks:
        with pdfplumber.open(ROOT/r['pdf']['path']) as doc:
            rects=source_rectangles(doc.pages[0],PRIVATE/'standardiser_development'/(r['source_class']+'.html'))
            assert len(rects)==15
    save(PUBLIC/'Compatibility_and_Execution_Freeze.json',{'status':'PROSPECTIVE_NEW_SOURCE_EXTRACTION_ARM_SEALED_BEFORE_INFERENCE',
        'user_authority':'Explicit current user instruction for prospective input compatibility and eligible frozen-method independent experiments; AM-20261201-EXEC-01/D1-D7 retained.',
        'compatibility':ref(ROOT/'tools/research_compatibility_v2.py'),'runner':ref(Path(__file__)),
        'source_title_expansion':ref(ROOT/'tools/research_source_standardiser.py'),'lossless_reflow':ref(ROOT/'tools/research_source_materialiser.py'),
        'development_checks':ref(PUBLIC/'Actual_Development_Compatibility_Checks_v2.json'),'tests':ref(PUBLIC/'Targeted_Compatibility_Test_Log.txt'),
        'frozen_core':ref(FINAL/'Selected_Implementation_Seal.json'),'Gold':ref(CONFIRMED/'Frozen_Gold_530.json'),
        'all_source_confirmations':ref(CONFIRMED/'Team_Confirmed_Annotations_544.json'),
        'approved_amendment':ref(OUT/'Confirmed_Amendment_Agreement.json'),'operating_point':ref(OUT/'Frozen_Historical_Operating_Point.json'),
        'conditions':list(CONDITIONS),'methods':['B1','B2_v5','P1','B3','A01_independent','A01_interval_only','A01_joint'],
        'baseline_registry':[ref(H/'baseline_implementations'/n) for n in ('baseline_b1_v1.py','baseline_b2_axis_v2.py','chapter56_rules.py')],
        'source_geometry':'Headerxs measured from actual dark vertical rule pixels; raw detector retained; no interpolated coordinates or event values.',
        'exclusion_rule':'Only approved14source regions. Evaluator-only source rectangles. Void only when all subject/body evidence-token centres belong to excluded source regions; merged/mixed evidence is NOT silently voided.',
        'oracle':'Team source references plus approved controlled week; built before each condition prediction. All530required events and38no-action remainders retained; wrong writes and omissions counted.',
        'primary_criteria_unchanged':True,'new_original_Spring2026_R000_or_application_authority_claimed':False,
        'source_blindness_claimed':False,'source_content_role_overlap_disclosed':True,'new_test_extraction_outcomes_accessed':False,
        'new_model_outcomes':'18source-basedRQ4cases already run, no extraction outcomes/tuning used; these remain separately disclosed.'})
    classes=read(OUT/'Candidate_Review_Scope_and_Release.json')['review_only_source_classes'];folder=DEST/'candidate_inputs';folder.mkdir()
    rows=[]
    for name in classes:
        original=PRIVATE.parent/'new_intake_sources'/(name+'.html');raw=original.read_bytes()
        for condition in CONDITIONS:
            if condition=='original_raw':
                rows.append({'source_class':name,'condition':condition,'source':ref(original),'pdf':ref(PRIVATE.parent/'browser_print_renditions'/(name+'.pdf'))});continue
            content=raw
            if condition=='compatible_title_expanded':
                content,ledger=standardise(content);content,flow=materialise(content,ledger)
                save(folder/(name+'_title.ledger.json'),{'literal':ledger,'flow':flow})
            content,ledger=adapt(content);path=folder/(name+'_'+condition+'.html');path.write_bytes(content)
            save(path.with_suffix('.ledger.json'),ledger);rows.append({'source_class':name,'condition':condition,'source':ref(original),'html':ref(path)})
    save(PUBLIC/'Candidate_Input_Preparation.json',{'records':rows,'predictions_generated':0})
    print('Compatibility/evaluator/core/Gold sealed;114paired input conditions prepared without predictions.')


def render():
    rows=read(PUBLIC/'Candidate_Input_Preparation.json')['records'];result=[]
    for i,row in enumerate(rows):
        if row['condition']=='original_raw':result.append(row);continue
        source=ROOT/row['html']['path'];target=source.with_suffix('.pdf')
        if not target.exists():
            command=['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--disable-background-networking','--disable-extensions',
                '--no-first-run','--no-pdf-header-footer','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
                '--user-data-dir='+str(ROOT/'tmp/stair_header_candidate_renders'),'--print-to-pdf='+str(target),source.as_uri()]
            p=subprocess.run(command,timeout=40,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            if p.returncode or not target.exists():raise RuntimeError('CANDIDATE_INPUT_RENDER_FAILED:'+source.stem)
        result.append({**row,'pdf':ref(target)})
        if i%9==0:print('source-only render',i+1,'/',len(rows),flush=True)
    save(PUBLIC/'Candidate_Input_Renders.json',{'records':result,'candidate_predictions':0})


def packet_for(raw,name):
    from backend.models.event import CanonicalTimetable
    from backend.models.evidence import SourceDocument,EvidenceSpan
    return CanonicalTimetable(source=SourceDocument(source_document_id=raw.source_id,content_sha256=raw.checksum,
        route='ocr',media_type='image/png',content_hash_basis='original_bytes',source_family_id='comsats-lahore-fall2026-public-web',timetable_id=name),
        evidence=tuple(EvidenceSpan(evidence_id=r.evidence_id,source_document_id=raw.source_id,route='ocr',
            raw_text=r.text,page=1,bbox={**r.bbox.model_dump(),'coordinate_space':'PIXELS'},confidence=r.confidence)
            for r in raw.pages[0].regions))


def evaluate():
    import pdfplumber,pypdfium2 as pdfium
    from backend.research.shared_grid_ocr import acquire
    from backend.research.stacked_grid_ocr import read_groups,stacked_graph
    from backend.research.native_source import native_tokens,native_readings,bind_native_routes
    from backend.reconstruction.decoder import decode
    from backend.reconstruction.models import digest
    from backend.models.event import CanonicalTimetable
    from backend.models.evidence import EvidenceSpan
    from backend.research.spring2026_execution import grid_entry,project_event,decode_page,calendar_page,payload_digest,graph_for_frame
    from backend.research.deferred_reconstruction import construct
    from backend.baselines.template_v4 import TemplateBaseline
    from tools.development_evidence_policy_v30 import box_for
    from tools.spring2026_corrected_execution import matcher
    from tools.research_source_team_review import inspect_source
    freeze=read(PUBLIC/'Independent_Execution_Release_v4.json')
    for key in ('compatibility','runner','source_title_expansion','lossless_reflow','Gold','all_source_confirmations','operating_point'):
        if sha(ROOT/freeze[key]['path'])!=freeze[key]['sha256']:raise ValueError('EXECUTION_SEAL_CHANGED:'+key)
    for f in read(FINAL/'Selected_Implementation_Seal.json')['source']:
        if sha(ROOT/f['path'])!=f['sha256']:raise ValueError('FROZEN_CORE_CHANGED')
    policy=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/field_evidence_v8_glyphs/d5_runtime_cached_v2.json');settings,config=grid_entry((0,0,10000,1000,500,500,10000),policy)
    projection=read(ROOT/'data/private_review/Spring2026_PRE02_Binding/authorized_development_v2/reference_projection.json');m=matcher()
    all_labels=read(CONFIRMED/'Team_Confirmed_Annotations_544.json')['records'];gold=read(CONFIRMED/'Frozen_Gold_530.json')['records'];excluded={r['record_id'] for r in all_labels if r['source_uncertainty_preserved']}
    package=types.ModuleType('baselines');package.__path__=[str(H/'baseline_implementations')];sys.modules['baselines']=package
    b1=importlib.import_module('baselines.baseline_b1_v1');b2=TemplateBaseline(H/'baseline_implementations',literal_header_pairs=True)
    inputs=read(PUBLIC/'Candidate_Input_Renders.json')['records'];directory=DEST/'execution_v2';directory.mkdir(exist_ok=True)
    results=[]
    for item in inputs:
        name=item['source_class'];condition=item['condition'];path=directory/(name+'_'+condition+'.json')
        if path.exists():results.append({'file':ref(path),'summary':read(path)['summary']});continue
        previous=DEST/'execution'/path.name;cached=read(previous) if previous.exists() else None
        if cached and 'content_hash_basis' not in (cached['acquisition_error'] or ''):
            results.append({'file':ref(previous),'summary':cached['summary'],'completed_record_reused':True});continue
        source=ROOT/item['source']['path'];published=list(inspect_source(source)['observed'].items())
        labels=[r for r in all_labels if r['source_class']==name];lookup={r['source_evidence']['selector']:r for r in labels}
        refs=[]
        for r in gold:
            if r['source_class']!=name:continue
            c=r['annotation'];values={'course_identity':c['course_code'] or c['course_name'],'weekday':c['day_of_week'],'start':c['start_time'],'end':c['end_time'],
                'location':c['venue'],'session_type':c['session_type'],'lecturer':c['lecturer'],'section':c['section'],'recurrence':None,'teaching_weeks':None,'excluded_weeks':None}
            refs.append({'id':r['record_id'],'scope':{'page_id':name,'timetable_id':name},
                'fields':{k:{'state':'PRESENT' if v is not None else 'SOURCE_ABSENT','value':v} for k,v in values.items()}})
        pdf_path=ROOT/item['pdf']['path'];doc=pdfium.PdfDocument(pdf_path)
        if len(doc)!=1:
            # Do not crop away later pages, shrink a test-dependent font, invent
            # algorithm outputs or remove these source records from the corpus.
            # This shared materialisation condition is unavailable on this
            # document; other paired conditions still execute on all records.
            reason='SHARED_MATERIALISATION_OUTSIDE_SINGLE_PAGE_CONTRACT:'+str(len(doc))
            record={'source_class':name,'condition':condition,'inputs':item,'references':refs,'predictions':{},'metrics':{},
                'routing':[],'P1_events':[],'P1_bundle':None,'acquisition_error':reason,'unavailable_condition':True,
                'summary':{'source_class':name,'condition':condition,'references':len(refs),'acquisition_error':reason,
                    'methods':{},'algorithm_execution':'NOT_EXECUTED_COMMON_INPUT_CONTRACT_FAILED'}}
            save(path,record);results.append({'file':ref(path),'summary':record['summary']})
            print(name,condition,reason,'references retained',len(refs),flush=True);doc.close();continue
        page=doc[0];bm=page.render(scale=200/72);image=bm.to_pil().convert('RGB');bm.close();bm=page.render(scale=400/72);body=bm.to_pil().convert('RGB');bm.close()
        raster=directory/(name+'_'+condition+'.png');image.save(raster)
        raw,sidecar,_=acquire(raster);measured=sidecar.pages[0]
        shared={'source_id':raw.source_id,'page_id':name,'split':'test','width':image.width,'height':image.height,'image_path':str(raster),'tokens':[],'raw_text':''}
        with pdfplumber.open(pdf_path) as nativepdf:
            physical=nativepdf.pages[0];tokens=native_tokens(physical,shared);sx,sy=image.width/physical.width,image.height/physical.height
            rects=source_rectangles(physical,source)
        if len(rects)!=len(published):raise ValueError('SOURCE_REGION_BIJECTION_FAILED')
        areas=[{'record_id':lookup[selector]['record_id'],'selector':selector,'bbox':[a*sx,b*sy,c*sx,d*sy],
            'excluded':lookup[selector]['record_id'] in excluded} for (selector,_),(a,b,c,d) in zip(published,rects,strict=True)]
        # Evaluator/source identity geometry is never passed as text/field values.
        def owners(words):
            hits=[]
            for w in words:
                x,y=(w['bbox'][0]+w['bbox'][2])/2,(w['bbox'][1]+w['bbox'][3])/2
                hits.append({a['record_id'] for a in areas if a['bbox'][0]-1<=x<=a['bbox'][2]+1 and a['bbox'][1]-1<=y<=a['bbox'][3]+1})
            return set.union(*hits) if hits else set()
        def void(words):
            return bool(words) and all(any(a['excluded'] and a['bbox'][0]-1<=(w['bbox'][0]+w['bbox'][2])/2<=a['bbox'][2]+1
                and a['bbox'][1]-1<=(w['bbox'][1]+w['bbox'][3])/2<=a['bbox'][3]+1 for a in areas) for w in words)
        tokenmap={w['token_id']:w for w in tokens['tokens']};predictions={};raw_baselines={};voided={};timings={}
        for method,engine in (('B1',b1),('B2_v5',b2)):
            actual=cached['baseline_raw'][method] if cached else engine.predict(tokens);raw_baselines[method]=actual;pred=[];omitted=[]
            for row in actual['records']:
                words=[tokenmap[i] for i in row['fields']['subject']['token_ids'] if i in tokenmap]
                if void(words):omitted.append(row['prediction_id']);continue
                pred.append({'id':row['prediction_id'],'scope':{'page_id':name,'timetable_id':name},'invalid':row['status']!='EVENT',
                    'fields':{k:row['fields'][v]['value'] for k,v in MAP.items() if row['fields'][v]['state']=='PRESENT'}})
            predictions[method]=pred;voided[method]=omitted
        readings=None;decoded=None;graph=None;acquisition_error=None
        try:
            if condition!='original_raw':measured=measure_header_grid(image,measured)
            readings=read_groups(image,measured,body_image=body,robust=True)
            if readings['status']!='COMPLETED':raise ValueError(readings['status'])
            readings=native_readings(readings,tokens)
            packet=packet_for(raw,name);graph=bind_native_routes(stacked_graph(packet,readings,settings,body_confidence=False,source_field_segmentation=True))
            scope={'page_id':name,'timetable_id':name};extra=[];authority={};group_words={}
            for group in graph.groups:
                box=box_for(group,graph);words=[w for w in tokens['tokens'] if box[0]<=(w['bbox'][0]+w['bbox'][2])/2<=box[2] and box[1]<=(w['bbox'][1]+w['bbox'][3])/2<=box[3]]
                group_words[group.group_id]=words;matches=owners(words)
                if len(matches)!=1:continue
                sid=next(iter(matches));source_row=next(r for r in labels if r['record_id']==sid);eid='team-source-authority:'+sid
                extra.append(EvidenceSpan(evidence_id=eid,source_document_id=packet.source.source_document_id,route='authority',
                    raw_text='D2team-confirmed source region identity '+sid+'; absent fields '+','.join(k for k,v in source_row['annotation']['field_states'].items() if v=='SOURCE_ABSENT'),locator=source_row['source_evidence']['selector']))
                absent={('location' if k=='venue' else k):{'state':v,'evidence_ids':[eid],'justification':'D2team-confirmed source absence; no source-present value supplied.'}
                    for k,v in source_row['annotation']['field_states'].items() if v=='SOURCE_ABSENT'}
                authority[group.group_id]={'source_session_id':sid,'identity_evidence_ids':[eid],'applicability':absent}
            graph=graph.model_copy(update={'evidence':(*graph.evidence,*extra)})
            frame={'packet':packet.model_dump(mode='json'),'sealed_stacked_graph':graph.model_dump(mode='json'),'authority_by_group':authority,'scope':scope,
                'controlled_occurrence':{'week':['2026-12-07','2026-12-13'],'timezone':'Asia/Karachi'}}
            decoded=decode_page(frame,settings,config,projection['gold_fields'])
            for method,mode in (('P1','constrained'),('B3','unconstrained')):
                if method=='P1':pred=decoded['predictions'];events=decoded['events']
                else:
                    d=decode(graph_for_frame(frame,settings),settings,mode);events=CanonicalTimetable.model_validate(d['canonical_output']['packet']).events if d.get('canonical_output') else ()
                    pred=[project_event(e,scope,projection['gold_fields']) for e in events]
                # Candidate groups are source-bound evidence IDs, not Gold answers.
                keep=[];omitted=[]
                for p,e in zip(pred,events,strict=True):
                    sourcebox=next((s.bbox for s in graph.evidence if s.evidence_id in next(o for o in e.revision.observations if o.field_name=='course_name').evidence_ids and s.bbox),None)
                    words=[w for w in tokens['tokens'] if sourcebox and sourcebox.x0<=(w['bbox'][0]+w['bbox'][2])/2<=sourcebox.x1 and sourcebox.y0<=(w['bbox'][1]+w['bbox'][3])/2<=sourcebox.y1]
                    if void(words):omitted.append(p['id'])
                    else:keep.append(p)
                predictions[method]=keep;voided[method]=omitted
            for method in ('A01_independent','A01_interval_only','A01_joint'):predictions[method]=[];voided[method]=[]
            ranges=[tuple(r['raw'] for r in slot['readings']) for slot in readings['axis']['observations']]
            for group in graph.groups:
                if void(group_words[group.group_id]):
                    for method in ('A01_independent','A01_interval_only','A01_joint'):voided[method].append(group.group_id)
                    continue
                box=box_for(group,graph);region=next(r for r in readings['regions'] if max(abs(a-b) for a,b in zip(box,r['bbox']))<1)
                options=construct(group,region,ranges,same_day_axis_confirmed=readings['axis']['status']=='RESOLVED_UNIQUE')['candidates']
                for method,values in options.items():
                    fields={k:(values.get('course_code') or values.get('course_name') if f=='course_identity' else values.get(f)) for k,f in projection['gold_fields'].items()}
                    predictions['A01_'+method].append({'id':group.group_id,'scope':scope,'fields':{k:v for k,v in fields.items() if v is not None},'invalid':not fields.get('start') or not fields.get('end') or fields['start']>=fields['end']})
        except Exception as error:
            acquisition_error=type(error).__name__+':'+str(error)
            for method in ('P1','B3','A01_independent','A01_interval_only','A01_joint'):predictions.setdefault(method,[]);voided.setdefault(method,[])
        metrics={method:m.evaluate(pred,refs,projection['mandatory'],projection['conditional']) for method,pred in predictions.items()}
        record={'source_class':name,'condition':condition,'inputs':item,'source_regions':areas,'references':refs,'predictions':predictions,
            'baseline_raw':raw_baselines,'voided_predictions':voided,'acquisition_error':acquisition_error,
            'routing':decoded['routing'] if decoded else [],'P1_events':[e.model_dump(mode='json') for e in decoded['events']] if decoded else [],
            'P1_bundle':decoded['bundle'].model_dump(mode='json') if decoded and decoded['bundle'] else None,'metrics':metrics,
            'readings':readings,'summary':{'source_class':name,'condition':condition,'references':len(refs),
                'acquisition_error':acquisition_error,'methods':{k:v['exact_event'] for k,v in metrics.items()}}}
        save(path,record);results.append({'file':ref(path),'summary':record['summary']})
        print(name,condition,'refs',len(refs),'P1',metrics['P1']['exact_event'],'error',acquisition_error,flush=True)
        image.close();body.close();page.close();doc.close()
    save(PUBLIC/'Actual_Independent_Extraction_Results.json',{'results':results,'references_per_condition':530,'source_pages':38,
        'criteria_unchanged':True,'frozen_compatibility':ref(PUBLIC/'Compatibility_and_Execution_Freeze.json'),
        'scope':'Prospectively sealed new-source raw/compatibility arm, not an originalSpring2026registered release. Source/role/exposure limitations retained.'})


if __name__=='__main__':{'prepare':prepare,'render':render,'evaluate':evaluate}[sys.argv[1]]()
