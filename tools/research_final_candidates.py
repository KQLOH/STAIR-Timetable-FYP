"""Acquire every new-intake undergraduate source listed by the official index."""
from pathlib import Path
import re,json,sys
from urllib.parse import urlencode
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,read,save,sha,ref


def register():
    index=ROOT/'data/private_review/Research_Phase3_20261201/Source_Discovery/public_class_view.html'
    names=json.loads(re.search(r'const all = (\[.*?\]);',index.read_text(encoding='utf-8'),re.S).group(1))
    selected=sorted(n for n in names if re.match(r'^FA26-(?:B|PHM|ELC)',n))
    save(OUT/'Source_Acquisition_Selection.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),
        'index':ref(index),'index_names':len(names),'source_names':selected,'selected':len(selected),
        'selection_rule':'All official-index FA26 undergraduate B*/PHM/ELC class identifiers; no error, ambiguity, feasible-window or model outcome selection.',
        'source_status':'New Fall2026 candidate extension, NOT replacement of original approved Spring2026 formal dataset.',
        'exposure':'Index identifiers already seen as source metadata. Per-class source content/predictions not previously acquired by these recorded Phase2-4 source scripts. Historical undocumented access remains unknown; no global non-exposure assertion.',
        'predictions_allowed':False})


def acquire():
    import requests
    from bs4 import BeautifulSoup
    selection=read(OUT/'Source_Acquisition_Selection.json');folder=PRIVATE/'new_intake_sources';folder.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name in selection['source_names']:
        url='https://sfs.cuilahore.edu.pk/schedule/Public/Timetable?'+urlencode({'Kind':'class','Who':name})
        path=folder/(name+'.html')
        if name=='FA26-BCS-A':
            original=PRIVATE/'official_sources/class_probe.html'
            with path.open('xb') as stream:stream.write(original.read_bytes())
            rows.append({'class_id':name,'url':url,'file':ref(path),'reuse':'Previously retrieved source probe; no prediction made.'})
            continue
        try:
            response=requests.get(url,timeout=25);response.raise_for_status()
            if len(response.content)>2*1024*1024:raise ValueError('SOURCE_BYTE_CAP')
            with path.open('xb') as stream:stream.write(response.content)
            soup=BeautifulSoup(response.content,'html.parser')
            rows.append({'class_id':name,'url':url,'status':response.status_code,'file':ref(path),
                'retrieved_utc':datetime.now(timezone.utc).isoformat(),'grid_tables':len(soup.select('table.grid')),
                'published_blocks':len(soup.select('table.grid .blk'))})
            print('acquired public class source',name,flush=True)
        except requests.RequestException as error:rows.append({'class_id':name,'url':url,'error':type(error).__name__})
    calendar_url=next(r['url'] for s in read(OUT/'Official_Source_Acquisition_native.json')['sources'] if s['key']=='calendar'
                      for r in s['pdf_links'] if 'Academic-Calendar-' in r['url'])
    response=requests.get(calendar_url,timeout=25);response.raise_for_status()
    path=PRIVATE/'official_sources/Academic-Calendar-2026-2027.pdf'
    if not response.content.startswith(b'%PDF'):raise ValueError('CALENDAR_NOT_PDF')
    with path.open('xb') as stream:stream.write(response.content)
    save(OUT/'Candidate_Source_Acquisition.json',{'selection':ref(OUT/'Source_Acquisition_Selection.json'),'sources':rows,
        'calendar':{'url':calendar_url,'file':ref(path)},'formal_predictions':0,'gold_verification_created':False,
        'eligibility':'CANDIDATE_ONLY; source-first annotations and actual authorised review required.'})

if __name__=='__main__':globals()[sys.argv[1]]()
