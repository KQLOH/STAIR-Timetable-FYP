"""Check default-empty offline forms in Chrome; never enter human judgements."""
from pathlib import Path
import sys,subprocess,json,zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import OUT,PRIVATE,read,save,ref


def main():
    from bs4 import BeautifulSoup
    browser=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    rows=[];bundles=read(OUT/'Portable_Review_Bundles.json')['bundles']
    for role in ('Claim_Checker','R1_Primary','R1_Supplement'):
        record=next(b for b in bundles if b['role']==role);page=ROOT/record['start']['path']
        args=[str(browser),'--headless=new','--disable-gpu','--disable-background-networking','--no-first-run',
              '--user-data-dir='+str(ROOT/'tmp/research_review_browser_check'),'--virtual-time-budget=1500','--dump-dom',page.as_uri()]
        result=subprocess.run(args,capture_output=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise RuntimeError('OFFLINE_FORM_BROWSER_FAILED')
        soup=BeautifulSoup(result.stdout.decode('utf-8',errors='replace'),'html.parser');qa=soup.select_one('#qa')
        if qa is None or not qa.get_text():raise ValueError('OFFLINE_FORM_SCRIPT_FAILED')
        state=json.loads(qa.get_text());assert state['items']==record['items']
        assert state['initial_decision_value']==state['initial_reviewer_value']==state['initial_review_date']==''
        assert state['actual_answers_in_memory']==0 and state['automatic_approval'] is False
        rows.append({'role':role,'observed_browser_state':state,'source':ref(page)})
    for record in bundles:
        with zipfile.ZipFile(ROOT/record['archive']['path']) as bundle:
            assert bundle.testzip() is None
            assert not any('Researcher_Import' in n or 'condition_key' in n for n in bundle.namelist())
    save(OUT/'Offline_Review_Browser_Verification.json',{'scope':'ActualChrome execution of new review tools, not an R004app accessibility certification or human assessment.',
        'checks':rows,'archives_integrity_checked':len(bundles),'machine_answers_entered':0,'human_approvals_created':0,
        'no_rater_answer_key_in_archives':True,'calendar_operations':0,'model_calls':0})
    print('Actual offline form execution:3roles loaded; no answers/name/date prefilled;5ZIPs passed integrity/key-exclusion checks.')

if __name__=='__main__':main()
