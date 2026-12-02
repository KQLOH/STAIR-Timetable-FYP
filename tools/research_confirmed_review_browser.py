"""Check new review roles load with no prefilled human judgement."""
from pathlib import Path
import sys,subprocess,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_confirmed_source_release import PUBLIC,DEST,read,save,ref


def main():
    from bs4 import BeautifulSoup
    folder=DEST/'Human_Review_18';manifest=read(DEST/'RQ4_Partial_Review_Import_Manifest.json');records=[]
    for name in ('F26_Claim_Checker','F26_R1_Primary','F26_R1_Supplement'):
        role=next(r for r in manifest['roles'] if r['role']==name);path=folder/(name+'.html')
        command=['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--disable-background-networking',
            '--no-first-run','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost','--user-data-dir='+str(ROOT/'tmp/confirmed_rq4_review_check'),
            '--virtual-time-budget=1500','--dump-dom',path.as_uri()]
        result=subprocess.run(command,timeout=35,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise RuntimeError('PARTIAL_RQ4_REVIEW_BROWSER_FAILED')
        s=BeautifulSoup(result.stdout.decode('utf-8',errors='replace'),'html.parser');observed=json.loads(s.select_one('#qa').get_text())
        assert observed['items']==len(role['items']) and observed['actual_answers_in_memory']==0 and not observed['automatic_approval']
        assert observed['initial_decision_value']==observed['initial_reviewer_value']==observed['initial_review_date']==''
        records.append({'role':name,'observed':observed,'entry':ref(path)})
    save(PUBLIC/'Actual_New_RQ4_Review_Interface_Checks.json',{'records':records,'actual_human_answers_entered':0,
        'scope':'Review-tool verification, not an R004 app-accessibility or human-research result.'})
    print(json.dumps(records,indent=2))


if __name__=='__main__':main()
