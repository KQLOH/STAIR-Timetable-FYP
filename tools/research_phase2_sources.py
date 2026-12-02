"""Public source discovery only: no authentication, predictions or Gold creation."""
from pathlib import Path
import sys,hashlib
from urllib.parse import urljoin
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_phase2 import OUT,save

if __name__=='__main__':
    import requests
    from bs4 import BeautifulSoup
    url='https://sfs.cuilahore.edu.pk/schedule/Public/Timetable'
    try:
        response=requests.get(url,timeout=20)
        soup=BeautifulSoup(response.text,'html.parser')
        links=[urljoin(response.url,e.get('href') or e.get('src')) for e in soup.select('[href],script[src]')
               if e.get('href') or e.get('src')]
        result={'url':url,'status_code':response.status_code,'html_sha256':hashlib.sha256(response.content).hexdigest(),
                'static_links':links,'official_referral':'https://lahore.comsats.edu.pk/new/'}
    except requests.RequestException as error:
        result={'url':url,'retrieval_error':type(error).__name__}
    result.update(status='DISCOVERY_ONLY_NOT_ELIGIBLE_OR_RELEASED',inference_performed=False,
        access_history='Historical non-exposure unknown; no new test eligibility claimed.',
        next_required='Resolve source edition/file, dependency overlap, permitted use, source-first annotations and release before inference.',
        excluded_alternative='Spring2026 room-wise PDF is a potentially overlapping representation, not an independent replacement cohort.')
    filename='independent_source_discovery_native.json' if '--native-network' in sys.argv else 'independent_source_discovery.json'
    save(OUT/filename,result)
    print({k:v for k,v in result.items() if k!='static_links'})
