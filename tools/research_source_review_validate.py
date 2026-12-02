"""Verify the prepared source review interface without entering human answers."""
from pathlib import Path
import sys,json,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_source_team_review import PUBLIC,DEST,REVIEW,read,save,ref,sha


def run():
    from bs4 import BeautifulSoup
    records=read(DEST/'AI_Source_Assessments_544.json');entry=read(PUBLIC/'Consolidated_Review_Entry.json')
    assert len(records['records'])==544 and len(records['pages'])==38
    assert all(not r[k] for r in records['records'] for k in ('actual_HS_decision','actual_KQ_decision','actual_HS_confirmation','actual_KQ_confirmation','actual_adjudication'))
    assert all((REVIEW/(p['source_class']+'_review.html')).exists() for p in records['pages'])
    original=read(REVIEW/'Source_First_Annotations_v2.json');lookup={r['record_id']:r for r in original['records']}
    from hashlib import sha256
    for r in records['records']:
        assert sha256(json.dumps(lookup[r['record_id']],sort_keys=True,ensure_ascii=False).encode()).hexdigest()==r['original_proposal_sha256']
    page=ROOT/entry['entry']['path'];chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    command=[str(chrome),'--headless=new','--disable-gpu','--disable-background-networking','--no-first-run',
        '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost','--user-data-dir='+str(ROOT/'tmp/source_team_review_qa'),
        '--virtual-time-budget=1500','--dump-dom',page.as_uri()]
    process=subprocess.run(command,timeout=40,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if process.returncode:
        save(DEST/'browser_failure.json',{'exit_code':process.returncode,'stderr':process.stderr.decode('utf-8',errors='replace')})
        raise RuntimeError('SOURCE_REVIEW_BROWSER_FAILED')
    soup=BeautifulSoup(process.stdout.decode('utf-8',errors='replace'),'html.parser');qa=soup.select_one('#qa')
    if qa is None or not qa.get_text():raise ValueError('REVIEW_SCRIPT_NOT_EXECUTED')
    observed=json.loads(qa.get_text());assert observed=={'records':544,'pages':38,'AI_prefilled':544,'actual_decisions':0,
        'initial_role':'','initial_date':'','batch_statement_checked':False,'automatic_approval':False}
    save(PUBLIC/'Actual_Review_Interface_Verification.json',{'scope':'Source-review tool verification, not an RQ or R004 performance experiment.',
        'observed_Chrome_state':observed,'original_proposals_preserved':True,'actual_human_answers_entered':0,
        'existing_source_evidence_links_checked':38,'entry':ref(page),'validator_code':ref(Path(__file__))})
    print(json.dumps(observed,indent=2))


if __name__=='__main__':run()
