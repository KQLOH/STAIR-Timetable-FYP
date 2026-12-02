"""Offline development-only visibility check, not protected prediction access."""
from pathlib import Path
import sys,json,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,save,read,ref


def run(*,materialised=False):
    from bs4 import BeautifulSoup
    chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    probe=PRIVATE/'standardiser_browser_probes';probe.mkdir(exist_ok=True)
    code='''<script>
addEventListener('load',()=>{setTimeout(()=>{
const within=(r,b)=>r.left>=b.left-1&&r.right<=b.right+1&&r.top>=b.top-1&&r.bottom<=b.bottom+1;
const rows=[...document.querySelectorAll('.blk')].map((block,i)=>{
const b=block.getBoundingClientRect();
const fields=[...block.querySelectorAll('.code,.mid2,.room,.stair-source-title')].map(e=>{
const range=document.createRange();range.selectNodeContents(e);
const rects=[...range.getClientRects()];
return {field:e.className,text:e.textContent.trim(),visible_in_block:rects.every(r=>within(r,b))};});
return {block_index:i,fields};});
const p=document.createElement('pre');p.id='stair-layout-qa';p.textContent=JSON.stringify(rows);document.body.append(p);
},50);});</script>'''
    records=[]
    for source_class in ('FA26-BCS-A','FA26-BCS-B'):
        for condition,folder in (('raw','standardiser_development'),('materialised' if materialised else 'standardised','standardiser_materialised' if materialised else 'standardiser_derived')):
            cached=probe/(source_class+'_'+condition+'.json')
            if condition=='raw' and materialised:
                previous=read(OUT/'Standardiser_Actual_Browser_Results.json')
                records.append(next(r for r in previous['records'] if r['source_class']==source_class and r['condition']=='raw'))
                continue
            source=PRIVATE/folder/(source_class+'.html');text=source.read_text(encoding='utf-8')
            # Block external dependencies in this offline visibility diagnostic.
            csp='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:;">'
            text=text.replace('<head>','<head>'+csp,1).replace('</body>',code+'</body>')
            target=probe/(source_class+'_'+condition+'.html');target.write_text(text,encoding='utf-8')
            command=[str(chrome),'--headless=new','--disable-gpu','--no-first-run','--disable-background-networking',
                     '--window-size=1123,794','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
                     '--user-data-dir='+str(ROOT/'tmp/research_standardiser_browser_profile'),'--virtual-time-budget=1500','--dump-dom',target.as_uri()]
            process=subprocess.run(command,timeout=35,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            if process.returncode:
                save(probe/'browser_process_failure.json',{'exit_code':process.returncode,
                    'stderr':process.stderr.decode('utf-8',errors='replace'),'stdout':process.stdout.decode('utf-8',errors='replace')})
                raise RuntimeError('BROWSER_VISIBILITY_CHECK_FAILED; inspect private browser_process_failure.json')
            soup=BeautifulSoup(process.stdout.decode('utf-8',errors='replace'),'html.parser');qa=soup.select_one('#stair-layout-qa')
            if qa is None:raise ValueError('OFFLINE_LAYOUT_SCRIPT_NOT_EXECUTED')
            rows=json.loads(qa.get_text());save(probe/(source_class+'_'+condition+'.json'),rows)
            expanded=[f for r in rows for f in r['fields'] if f['field']=='stair-source-title']
            retained=[f for r in rows for f in r['fields'] if f['field']!='stair-source-title']
            records.append({'source_class':source_class,'condition':condition,'source':ref(source),'browser_rows':ref(probe/(source_class+'_'+condition+'.json')),
                'expanded_titles':len(expanded),'expanded_titles_fully_inside_source_block':sum(f['visible_in_block'] for f in expanded),
                'retained_text_nodes':len(retained),'retained_nodes_outside_block':sum(not f['visible_in_block'] for f in retained)})
    okay=all(r['expanded_titles']==r['expanded_titles_fully_inside_source_block'] for r in records if r['condition']!='raw')
    name='Standardiser_Materialised_Browser_Results.json' if materialised else 'Standardiser_Actual_Browser_Results.json'
    save(OUT/name,{'records':records,'all_expansions_fit':okay,
         'viewport':'1123x794 CSS pixels; offline CSP; source inline styles; screen geometry diagnostic, not print/PDF conformance',
         'source_bytes_preserved':True,'candidate_predictions':0,
         'release_decision':'NOT_RELEASED: derived representation must preserve visible evidence; browser visibility check alone cannot certify frozen pipeline compatibility.',
         'no_algorithm_optimisation_performed':True})
    print(json.dumps({'records':records,'all_expansions_fit':okay},indent=2))


if __name__=='__main__':run(materialised='--materialised' in sys.argv)
