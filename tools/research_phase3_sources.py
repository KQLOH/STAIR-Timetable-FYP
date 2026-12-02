"""Public source metadata only; never predictions, login or automatic Gold."""
from pathlib import Path
import sys, hashlib
from urllib.parse import urljoin, urlsplit
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase3 import OUT,PRIVATE,save


def main():
    import requests
    from bs4 import BeautifulSoup
    url='https://sfs.cuilahore.edu.pk/schedule/Public/Timetable?Kind=class'
    result={'url':url,'inference_performed':False,'gold_created':False,
            'eligibility':'NOT_RELEASED; historical non-exposure unknown; same institution may share dependencies',
            'permission':'Existing user permission covered the supplied COMSATS PDF; no new source-owner permission invented.'}
    try:
        response=requests.get(url,timeout=20);response.raise_for_status()
        folder=PRIVATE/'Source_Discovery';folder.mkdir(parents=True,exist_ok=True)
        with (folder/'public_class_view.html').open('xb') as stream:stream.write(response.content)
        soup=BeautifulSoup(response.content,'html.parser')
        forms=[{'action':urljoin(response.url,f.get('action','')),'method':f.get('method','get'),
                'fields':[{'name':s.get('name'),'type':s.get('type',s.name),
                           'options':len(s.select('option'))} for s in f.select('input,select')]}
               for f in soup.select('form')]
        pdfs=[urljoin(response.url,a['href']) for a in soup.select('a[href]')
              if urlsplit(a['href']).path.lower().endswith('.pdf')]
        result.update(status_code=response.status_code,sha256=hashlib.sha256(response.content).hexdigest(),
                      forms=forms,public_pdf_links=pdfs,select_count=len(soup.select('select')),
                      direct_source_pdf_available=bool(pdfs),
                      next_action='Source owner/HS/KQ must establish a genuinely new edition and dependency-disjoint cohort, then source-first annotations. A public selector alone does not establish a frozen source or eligible Gold.')
    except requests.RequestException as error:
        result['retrieval_error']=type(error).__name__
    save(OUT/('source_metadata_native.json' if '--native-network' in sys.argv else 'source_metadata.json'),result)
    print({k:v for k,v in result.items() if k not in ('forms','public_pdf_links')})

if __name__=='__main__':main()
