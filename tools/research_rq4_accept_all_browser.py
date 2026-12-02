"""UI regression only; synthetic exports never become research submissions."""
from pathlib import Path
import sys,json,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_rq4_assisted_review import FOLDER,OUT,save,ref


def run():
    from bs4 import BeautifulSoup
    temp=ROOT/'tmp/rq4_accept_all_checks';temp.mkdir(parents=True,exist_ok=True);results=[]
    injection=r'''<script>
(async()=>{let exports=[],alerts=0,prompts=0;window.alert=()=>{alerts++};window.confirm=()=>{prompts++;return false};
URL.createObjectURL=(blob)=>{exports.push(blob);return 'blob:synthetic-test'};HTMLAnchorElement.prototype.click=function(){};
const initial=Object.keys(answers).length;document.getElementById('acceptAllExport').click();
const missingBlocked=alerts===1&&exports.length===0&&Object.keys(answers).length===0&&prompts===0;
document.getElementById('name').value='SYNTHETIC_UI_TEST_ONLY';document.getElementById('date').value='2000-01-01';
document.getElementById('acceptAllExport').click();const cancelBlocked=exports.length===0&&Object.keys(answers).length===0;
const first=DATA.items.find(x=>x.kind==='factuality');answers[first.item_id]={item_id:first.item_id,value:'UNVERIFIABLE',checked:true,note:'Synthetic correction retained.',AI_proposal_shown:true};
window.confirm=()=>{prompts++;return true};document.getElementById('acceptAllExport').click();
if(exports.length!==1)throw Error('Expected one export');const exported=JSON.parse(await exports[0].text());exported.test_fixture=true;
const all=exported.answers.length===DATA.items.length&&exported.answers.every(x=>x.checked===true&&x.AI_proposal_shown===true&&x.value!==null&&x.value!=='');
const correction=exported.answers.find(x=>x.item_id===first.item_id);const preserved=correction.value==='UNVERIFIABLE'&&correction.note==='Synthetic correction retained.';
const meta=exported.accept_all_confirmation;const provenance=exported.AI_assistance_disclosed===true&&exported.independent_blinded===false&&meta.confirmed===true&&meta.reviewed_items===DATA.items.length&&meta.reviewer===exported.reviewer&&meta.review_date===exported.review_date;
let result={test_fixture:true,initial_answers:initial,missing_identity_blocked:missingBlocked,cancel_blocked:cancelBlocked,exports:exports.length,complete_answers:all,correction_preserved:preserved,provenance_and_confirmation:provenance,role:exported.role,items:exported.answers.length};
let p=document.createElement('pre');p.id='accept-all-test';p.textContent=JSON.stringify(result);document.body.append(p)})().catch(e=>{let p=document.createElement('pre');p.id='accept-all-error';p.textContent=e.stack;document.body.append(p)});
</script>'''
    for role in ('HS','KQ'):
        page=FOLDER/(role+'_Review.html');fixture=temp/(role+'_synthetic.html')
        fixture.write_text(page.read_text(encoding='utf-8')+injection,encoding='utf-8')
        cmd=['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--disable-background-networking',
            '--disable-extensions','--no-first-run','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
            '--user-data-dir='+str(temp/'profile'),'--virtual-time-budget=2000','--dump-dom',fixture.as_uri()]
        p=subprocess.run(cmd,capture_output=True,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
        if p.returncode:raise ValueError('BROWSER_EXECUTION_FAILED')
        dom=BeautifulSoup(p.stdout.decode('utf-8',errors='replace'),'html.parser')
        if dom.select_one('#accept-all-error'):raise ValueError(dom.select_one('#accept-all-error').get_text())
        observed=json.loads(dom.select_one('#accept-all-test').get_text())
        assert observed['initial_answers']==0 and observed['items']==1761 and observed['exports']==1
        assert all(observed[k] for k in ('missing_identity_blocked','cancel_blocked','complete_answers','correction_preserved','provenance_and_confirmation'))
        results.append({'page':ref(page),'observed':observed})
    save(OUT/'Accept_All_UI_Change/Actual_Browser_Checks.json',{'results':results,'actual_human_submissions_created':0,
        'research_experiments_rerun':False,'code':ref(Path(__file__))})
    print(json.dumps({'pages_verified':2,'items_per_page':1761,'all_checks_passed':True,'actual_human_submissions':0}))


if __name__=='__main__':run()
