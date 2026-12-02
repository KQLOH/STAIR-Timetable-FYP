"""Actual offline browser checks; synthetic actions are never human evidence."""
from pathlib import Path
import sys,subprocess,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_rq4_assisted_review import FOLDER,OUT,read,save,ref


def run():
    from bs4 import BeautifulSoup
    results=[];temp=ROOT/'tmp/combined_rq4_review';temp.mkdir(parents=True,exist_ok=True)
    for role in ('HS','KQ'):
        page=FOLDER/(role+'_Review.html')
        command=['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu',
            '--disable-background-networking','--disable-extensions','--no-first-run',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost','--user-data-dir='+str(temp/'profile'),
            '--virtual-time-budget=1500','--dump-dom',page.as_uri()]
        p=subprocess.run(command,capture_output=True,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
        if p.returncode:raise ValueError('REVIEW_BROWSER_START_FAILED')
        dom=BeautifulSoup(p.stdout.decode('utf-8',errors='replace'),'html.parser');qa=json.loads(dom.select_one('#qa').get_text())
        assert qa['items']==1761 and qa['contexts']==38 and qa['actual_answers']==0
        assert qa['actual_name']==qa['actual_date']=='' and qa['AI_proposals_shown'] and not qa['independent_blinded'] and not qa['automatic_approval']
        assert len(dom.select('#links a'))==5 and all(s.get('value','')=='' for s in dom.select('input#name,input#date'))
        results.append({'role':role,'page':ref(page),'observed':qa,'source_and_three_output_links':len(dom.select('#links a'))})
    # An isolated copy exercises click -> export, with no actual export file and
    # no supplied human identity/date. Original reviewer pages stay untouched.
    injection=r'''<script>const originalCreate=URL.createObjectURL;URL.createObjectURL=(blob)=>{blob.text().then(text=>{let d=JSON.parse(text);d.test_fixture=true;let p=document.createElement('pre');p.id='synthetic-export';p.textContent=JSON.stringify({test_fixture:true,answers:d.answers.length,checked:d.answers.filter(x=>x.checked).length,role:d.role,reviewer:d.reviewer,review_date:d.review_date,independent_blinded:d.independent_blinded,AI_assistance_disclosed:d.AI_assistance_disclosed});document.body.append(p)});return 'blob:synthetic-ui-test'};HTMLAnchorElement.prototype.click=function(){};document.querySelector('#items section button').click();document.getElementById('export').click();</script>'''
    fixture=temp/'synthetic_click_export.html';fixture.write_text((FOLDER/'HS_Review.html').read_text(encoding='utf-8')+injection,encoding='utf-8')
    command[-1]=fixture.as_uri()
    p=subprocess.run(command,capture_output=True,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
    dom=BeautifulSoup(p.stdout.decode('utf-8',errors='replace'),'html.parser');observed=json.loads(dom.select_one('#synthetic-export').get_text())
    assert observed['test_fixture'] and observed['answers']==observed['checked']==1 and observed['reviewer']==observed['review_date']==''
    save(OUT/'Actual_RQ4_Assisted_Interface_Checks.json',{'blank_actual_review_pages':results,
        'synthetic_click_export_check':observed,'actual_human_answers_created':0,'export_file_imported_as_human_evidence':False,
        'network_blocked':True,'code':ref(Path(__file__))})
    print(json.dumps({'review_pages':len(results),'items_per_page':1761,'actual_answers':0,'synthetic_click_export_verified':True}))


if __name__=='__main__':run()
