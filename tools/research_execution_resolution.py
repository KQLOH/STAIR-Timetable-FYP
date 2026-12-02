"""Bounded source acquisition and release resolution; frozen algorithms unchanged."""
from pathlib import Path
from datetime import datetime,timezone
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT as FINAL,PRIVATE as FINALPRIVATE,read,save,sha,ref
OUT=FINAL/'Execution_Resolution';PRIVATE=FINALPRIVATE/'Execution_Resolution'


def register():
    sources=[
        ('lahore_sp25_final','https://lahore.comsats.edu.pk/student/20250425-1630-classes.pdf'),
        ('lahore_fa25','https://lahore.comsats.edu.pk/student/20251005-1600-classes.pdf'),
        ('lahore_sp25_early','https://lahore.comsats.edu.pk/student/20250214-1630-classes.pdf'),
        ('vehari_sp25','https://www.vehari.comsats.edu.pk/FA24/Timetable%20%28Undergrade%29%20Class%20Wise-3rd%20March%202025.pdf')]
    save(OUT/'Bounded_Source_Search.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),'final_method_seal':ref(FINAL/'Final_Freeze_Manifest.json'),
        'limit':'One4-query official-domain search and at most4PDF download probes. No prediction, prompt tuning or repeated old search. Stop after these candidates.',
        'sources':[{'id':k,'url':u} for k,u in sources],
        'provenance':'Lahore file prefixes from officially indexed Spring2025rooms/Fall2025faculty editions; classes siblings are explicitly URL probes, not falsely reported discovered links. Vehari exact officially indexed classwise PDF URL.',
        'search_queries':['site:lahore.comsats.edu.pk/student/ "classes.pdf" "2025"','site:lahore.comsats.edu.pk "Fall 2025" "Timetable" filetype:pdf','site:lahore.comsats.edu.pk "Spring 2025" "classes"','site:vehari.comsats.edu.pk "Timetable" "Class Wise" filetype:pdf'],
        'exposure_rule':'Public source retrieval/reference inspection is not system inference. New URL/hash does not establish undocumented prior non-exposure.',
        'edition_rule':'Same-cohort revisions/terms linked; never split timetable editions into supposedly independent groups. Prefer latest dated same-term edition by source metadata, not prediction quality.',
        'format40':'Assess existing40web sources statically before any new HS/KQ review request; do not treat574proposals as eligible Gold by default.'})


def acquire():
    import requests,pdfplumber
    rows=[];folder=PRIVATE/'official_pdf_sources';folder.mkdir(parents=True,exist_ok=True)
    for source in read(OUT/'Bounded_Source_Search.json')['sources']:
        try:
            response=requests.get(source['url'],timeout=25);content=response.content
            record={**source,'status_code':response.status_code,'final_url':response.url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),
                'bytes':len(content),'sha256':__import__('hashlib').sha256(content).hexdigest(),'pdf':content.startswith(b'%PDF')}
            if response.ok and record['pdf'] and len(content)<=16*1024*1024:
                target=folder/(source['id']+'.pdf')
                with target.open('xb') as stream:stream.write(content)
                with pdfplumber.open(target) as document:
                    record.update(file=ref(target),pages=len(document.pages),first_page_native_text_characters=len(document.pages[0].extract_text() or ''))
            rows.append(record)
        except requests.RequestException as error:rows.append({**source,'retrieval_error':type(error).__name__})
        print('bounded official source probe',source['id'],rows[-1].get('status_code',rows[-1].get('retrieval_error')),rows[-1].get('pages'),flush=True)
    save(OUT/'Bounded_Source_Acquisition.json',{'attempts':rows,'downloaded_PDFs':sum('file' in r for r in rows),'system_predictions':0,
        'eligibility':'NOT_ASSUMED; format, historic access, grouping and source-first Gold still required.'})

if __name__=='__main__':globals()[sys.argv[1]]()
