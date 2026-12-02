"""Retrieve official public source material; no credentials or predictions."""
from pathlib import Path
import sys,re,hashlib
from urllib.parse import urljoin
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,read,save,ref


def main():
    import requests
    from bs4 import BeautifulSoup
    assert (OUT/'Selected_Implementation_Seal.json').exists()
    folder=PRIVATE/'official_sources';folder.mkdir(parents=True,exist_ok=True)
    urls={'home_legacy':'https://lahore.comsats.edu.pk/default.aspx',
          'calendar':'https://lahore.comsats.edu.pk/new/academic-calendar',
          'class_probe':'https://sfs.cuilahore.edu.pk/schedule/Public/Timetable?Kind=class&Who=FA26-BCS-A'}
    rows=[]
    for key,url in urls.items():
        try:
            response=requests.get(url,timeout=25);response.raise_for_status()
            if len(response.content)>15*1024*1024:raise ValueError('SOURCE_BYTE_CAP')
            path=folder/(key+'.html')
            with path.open('xb') as stream:stream.write(response.content)
            soup=BeautifulSoup(response.content,'html.parser')
            links=[{'url':urljoin(response.url,a['href']),'label':a.get_text(' ',strip=True)[:180]} for a in soup.select('a[href]')]
            save(folder/(key+'_links.json'),links)
            row={'key':key,'url':url,'final_url':response.url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),
                 'status':response.status_code,'file':ref(path),'title':soup.title.get_text(' ',strip=True) if soup.title else None,
                 'pdf_links':[x for x in links if '.pdf' in x['url'].lower()],
                 'export_links':[x for x in links if re.search('pdf|export|print|download',x['label']+' '+x['url'],re.I)]}
            rows.append(row)
        except requests.RequestException as error:rows.append({'key':key,'url':url,'error':type(error).__name__})
    save(OUT/('Official_Source_Acquisition_native.json' if '--native-network' in sys.argv else 'Official_Source_Acquisition.json'),
         {'sources':rows,'predictions_performed':False,'historical_non_exposure':'Not assumed; new retrieved source content requires source-history/dependency eligibility.',
          'gold_status':'Source-first proposals only until actual authorised verification; no human approval created.'})
    print([{'key':r['key'],'status':r.get('status'), 'error':r.get('error'),'pdf_links':r.get('pdf_links'),
            'export_links':r.get('export_links')} for r in rows])

if __name__=='__main__':main()
