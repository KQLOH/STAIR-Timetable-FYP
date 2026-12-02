"""Offline judgement entry around unchanged source/output hashes; no AI scores."""
from pathlib import Path
import csv,json,sys,hashlib,os,html
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_execution_resolution import OUT,PRIVATE,read,save,ref,sha


def binding(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def validate_export(payload,expected):
    """Validate provenance, identities and real entries; missing stays missing."""
    if payload.get('test_fixture'):raise ValueError('TEST_FIXTURE_NOT_HUMAN_EVIDENCE')
    if payload.get('binding_id')!=expected['binding_id'] or payload.get('role')!=expected['role']:
        raise ValueError('WRONG_SOURCE_OR_REVIEW_ROLE')
    rows=payload.get('answers',[]);ids=[r['item_id'] for r in rows]
    allowed={r['item_id']:r for r in expected['items']}
    if len(ids)!=len(set(ids)) or not set(ids)<=allowed.keys():raise ValueError('DUPLICATE_OR_UNKNOWN_REVIEW_ITEM')
    filled=[]
    for row in rows:
        value=row.get('value','')
        if value in ('',None):continue
        if expected['kind']=='ratings':
            if type(value) is not int or not 1<=value<=5:raise ValueError('INVALID_ACTUAL_RATING')
        else:
            if value not in ('SUPPORTED','CONTRADICTED','UNVERIFIABLE'):raise ValueError('INVALID_ACTUAL_CLAIM_LABEL')
            if value!='SUPPORTED':
                if type(row.get('critical_failure')) is not bool or not row.get('note','').strip():
                    raise ValueError('NEGATIVE_CLAIM_NEEDS_CRITICAL_DISPOSITION_AND_REASON')
                kind=allowed[row['item_id']]['semantic_type']
                if (kind in ('occupied_interval','critical_recommendation_window') or kind.startswith('earliest_latest_observed:')) and not row['critical_failure']:
                    raise ValueError('EXPLICIT_DATE_TIME_WINDOW_FAILURE_IS_CRITICAL')
        filled.append(row)
    e=payload.get('eligibility',{})
    eligible=(e.get('independent_of_primary_claim_preparation') is True if expected['kind']=='claims' else
        all(e.get(k) is True for k in ('university_student','completed_semester','can_interpret_timetable')) and e.get('participated_in_excluded_roles') is False)
    from datetime import date
    reviewer=payload.get('reviewer','');review_date=payload.get('review_date','')
    if not isinstance(reviewer,str) or not isinstance(review_date,str):raise ValueError('INVALID_REVIEWER_IDENTITY')
    if review_date:
        try:date.fromisoformat(review_date)
        except ValueError:raise ValueError('INVALID_ACTUAL_REVIEW_DATE') from None
    identity=bool(reviewer.strip() and review_date.strip())
    guesses_complete=expected['kind']!='ratings' or all(r.get('condition_guess') in ('Facts only','Grounded analyser','Uncertain') and type(r.get('guess_confidence')) is int and 1<=r['guess_confidence']<=5 for r in filled)
    complete=len(filled)==len(allowed) and eligible and identity and guesses_complete
    return {'status':'COMPLETE_SUBMITTED_REVIEW_PENDING_RESEARCHER_LOCK' if complete else 'INCOMPLETE_OR_ELIGIBILITY_UNCONFIRMED',
        'filled':len(filled),'required':len(allowed),'eligible_self_report':eligible,'actual_identity_date_supplied':identity,
        'recognisability_answers_complete':guesses_complete,
        'missing_items':sorted(allowed.keys()-{r['item_id'] for r in filled}),
        'judgements':filled,'automatic_approval_created':False}


TEMPLATE=r'''<!doctype html><meta charset="utf-8"><title>Actual research review</title>
<style>body{font:17px/1.5 system-ui;margin:25px;color:#17212b;background:white}button,input,select,textarea{font:inherit;border:2px solid #465462;padding:6px;margin:4px}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #174fa3;outline-offset:3px}label{display:block}iframe{width:48%;height:58vh;border:2px solid #465462}pre{white-space:pre-wrap;max-height:35vh;overflow:auto;border:1px solid #bbb;padding:10px}textarea{width:85%;min-height:70px}.note{max-width:1050px}#qa{display:none}</style>
<h1 id="heading"></h1><p class="note" id="instructions"></p>
<details><summary>Actual reviewer details and eligibility</summary>
<label>Your actual name/ID <input id="who" autocomplete="off"></label><label>Actual review date <input id="when" type="date"></label><div id="eligibility"></div></details>
<p><button id="prev">Previous</button><button id="next">Next</button><select id="jump" aria-label="Review item"></select><strong id="progress"></strong></p>
<h2 id="itemTitle"></h2><pre id="claim"></pre><p><a id="sourceLink" target="_blank">Open source/context</a> | <a id="outputLink" target="_blank">Open output/reference PDF</a></p>
<iframe id="context" title="Common reference context"></iframe><iframe id="output" title="Masked output or original source"></iframe>
<label id="decisionLabel">Your actual judgement <select id="decision"><option value="">Unanswered</option></select></label>
<label id="criticalLabel">If contradicted/unverifiable, does the failure concern course identity, date, start/end time, recurrence or a recommendation window? <select id="critical"><option value="">Unanswered / not applicable</option><option value="true">Yes</option><option value="false">No</option></select></label>
<label id="guessLabel">Which output type do you believe this is? <select id="guess"><option value="">Unanswered</option><option>Facts only</option><option>Grounded analyser</option><option>Uncertain</option></select></label>
<label id="confidenceLabel">Confidence in that guess <select id="confidence"><option value="">Unanswered</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>
<label>Your reason, discrepancy or proposed correction <textarea id="note"></textarea></label>
<p><button id="download">Save actual entries / draft JSON</button> <label>Resume a saved draft <input id="resume" type="file" accept=".json"></label></p><p class="note">No answer is prefilled. Saving a draft creates no approval. All source/output files are read-only. Do not use another reviewer's answers. Return the exported JSON to the researcher; original records are not overwritten.</p><output id="qa"></output>
<script>const DATA=__DATA__;
const el=id=>document.getElementById(id);let at=0,answers={};
el('heading').textContent=DATA.title;el('instructions').textContent=DATA.instructions;
const checks=DATA.kind==='claims'?[['independent_of_primary_claim_preparation','I am an actual reviewer independent of the primary claim-scoring preparation. Source team Gold verification is a separate role, not an automatically disqualifying external-review requirement.']]:[['university_student','I am a current/former university student.'],['completed_semester','I used a weekly academic timetable for at least one completed semester.'],['can_interpret_timetable','I can independently interpret day, time and class identity.'],['participated_in_excluded_roles','I did NOT participate in system implementation, corpus annotation, schedule verification or claim/window checking.']];
checks.forEach(([k,t])=>{let l=document.createElement('label'),c=document.createElement('input');c.type='checkbox';c.id='e_'+k;l.append(c,document.createTextNode(t));el('eligibility').append(l)});
const options=DATA.kind==='claims'?['SUPPORTED','CONTRADICTED','UNVERIFIABLE']:['1','2','3','4','5'];options.forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;el('decision').append(o)});
['criticalLabel'].forEach(id=>el(id).hidden=DATA.kind!=='claims');['guessLabel','confidenceLabel'].forEach(id=>el(id).hidden=DATA.kind!=='ratings');el('claim').hidden=DATA.kind!=='claims';
DATA.items.forEach((q,i)=>{let o=document.createElement('option');o.value=i;o.textContent=q.caption;el('jump').append(o)});
function store(){const q=DATA.items[at],v=el('decision').value;answers[q.item_id]={item_id:q.item_id,value:DATA.kind==='ratings'&&v?Number(v):v,critical_failure:el('critical').value?el('critical').value==='true':null,note:el('note').value,condition_guess:el('guess').value,guess_confidence:el('confidence').value?Number(el('confidence').value):null}}
function show(){const q=DATA.items[at],a=answers[q.item_id]||{};el('jump').value=at;el('itemTitle').textContent=q.caption;el('claim').textContent=q.claim||'';el('context').src=q.context;el('output').src=q.output;el('sourceLink').href=q.context;el('outputLink').href=q.output;el('decision').value=a.value??'';el('critical').value=a.critical_failure==null?'':String(a.critical_failure);el('note').value=a.note||'';el('guess').value=a.condition_guess||'';el('confidence').value=a.guess_confidence||'';el('progress').textContent=`${Object.values(answers).filter(x=>x.value!==''&&x.value!=null).length}/${DATA.items.length} answered; current ${at+1}`;el('prev').disabled=at===0;el('next').disabled=at===DATA.items.length-1}
el('prev').onclick=()=>{store();if(at>0)at--;show()};el('next').onclick=()=>{store();if(at<DATA.items.length-1)at++;show()};el('jump').onchange=()=>{store();at=Number(el('jump').value);show()};
el('download').onclick=()=>{store();let eligibility={};checks.forEach(([k])=>eligibility[k]=el('e_'+k).checked?(k==='participated_in_excluded_roles'?false:true):null);const data={role:DATA.role,kind:DATA.kind,binding_id:DATA.binding_id,reviewer:el('who').value,review_date:el('when').value,eligibility,answers:Object.values(answers),status:'ACTUAL_ENTRIES_OR_INCOMPLETE_DRAFT_NOT_AUTOMATIC_APPROVAL'};const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.download=DATA.role+'_actual_entries.json';a.click();URL.revokeObjectURL(a.href)};
el('resume').onchange=async()=>{try{const d=JSON.parse(await el('resume').files[0].text());if(d.binding_id!==DATA.binding_id||d.role!==DATA.role)throw Error('Wrong source/output version or reviewer role');let seen=new Set();d.answers.forEach(a=>{if(seen.has(a.item_id)||!DATA.items.some(q=>q.item_id===a.item_id))throw Error('Unknown or duplicate item');seen.add(a.item_id)});answers=Object.fromEntries(d.answers.map(a=>[a.item_id,a]));el('who').value=d.reviewer||'';el('when').value=d.review_date||'';checks.forEach(([k])=>el('e_'+k).checked=d.eligibility?.[k]===(k==='participated_in_excluded_roles'?false:true));show()}catch(e){alert(e.message)}};
show();el('qa').textContent=JSON.stringify({items:DATA.items.length,initial_decision_value:el('decision').value,initial_reviewer_value:el('who').value,initial_review_date:el('when').value,actual_answers_in_memory:Object.keys(answers).length,automatic_approval:false,kind:DATA.kind});
</script>'''


def build():
    import numpy as np
    base=ROOT/'data/private_review/Research_Phase3_20261201';claims=ROOT/'data/private_review/Research_Phase4_20261201/Claim_Review'
    units=list(csv.DictReader((claims/'Unique_Claim_Review.csv').open(encoding='utf-8')))
    cohort=read(ROOT/'outputs/Chapter56_Experiment_Handover/PRE01_Final_Closure/complete_schedule_manifest_v1.json')['schedules']
    output=PRIVATE/'Human_Review_Workflow';output.mkdir(parents=True,exist_ok=True)
    link=lambda p:os.path.relpath(p,output).replace('\\','/')
    package=[]
    claim_items=[]
    for u in sorted(units,key=lambda r:(r['case_id'],r['semantic_type'],r['value'])):
        page=int(cohort[int(u['case_id'][1:])-1]['source_page_ids'][0].split('_')[1])
        claim_items.append({'item_id':u['review_unit_id'],'caption':u['case_id']+' — '+u['semantic_type'],'semantic_type':u['semantic_type'],
            'claim':json.dumps({'semantic_type':u['semantic_type'],'value':json.loads(u['value'])},ensure_ascii=False,indent=2),
            'context':link(base/'Human_Review'/('Context_'+u['case_id']+'.html')),
            'output':link(ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf')+'#page='+str(page)})
    package.append({'role':'Claim_Checker','kind':'claims','title':'Actual independent claim/window review — 517 units',
        'instructions':'Judge each assertion against the verified packet/source and controlled calendar context. The source PDF is weekly; the displayed dates are controlled test assumptions, not institutional effective-date claims. AI suggestions/condition identities are hidden. SUPPORTED requires evidence; CONTRADICTED and UNVERIFIABLE remain failures. Explain discrepancies and whether a negative judgement concerns a critical field. No external Gold review is requested.',
        'source_bindings':[ref(claims/'Unique_Claim_Review.csv'),ref(claims/'Occurrence_Map.csv')],'items':claim_items})
    keys=list(csv.DictReader((base/'condition_key_researcher_only.csv').open(encoding='utf-8')))
    private_items={}
    for role,seed in (('R1',20260905),('R2',20260906)):
        rng=np.random.Generator(np.random.PCG64(seed));order=rng.permutation(20)
        for scope,conditions in [('Primary',{'C1','AI'}),('Supplement',{'D'})]:
            items=[]
            for i in order:
                mid=f'M{i+1:02d}';allowed=[k for k in keys if k['masked_id']==mid and k['condition'] in conditions]
                rng.shuffle(allowed)
                for k in allowed:
                    name=f'Case_{mid}_{k["label"]}.html';p=base/'Human_Review'/name
                    if sha(p)!=k['output_sha256']:raise ValueError('OLD_OUTPUT_VERSION_CHANGED')
                    itemid=role+':'+mid+':'+k['label']
                    items.append({'item_id':itemid,'caption':mid+' — output '+k['label'],
                        'context':link(base/'Human_Review'/f'Context_{mid}.html'),'output':link(p)})
                    private_items[itemid]={'case':mid,'condition':k['condition'],'output_sha256':k['output_sha256']}
            package.append({'role':role+'_'+scope,'kind':'ratings','title':'Actual timetable-output usefulness assessment',
                'instructions':'Read shared context and each masked output. Score1 misleading/unusable;2 materially unclear/weakly relevant;3 understandable but generic/weakly actionable;4 clear,relevant,actionable,non-contradictory with minor limitations;5 exceptionally clear/directly actionable without unsupported content. Supply your own score, reason and identity guess/confidence. Missing answers remain missing. No explicit soft preferences were supplied in these availability-only cases. This supplement is used only under the applicable agreed study scope.' if scope=='Supplement' else
                'Read shared context and both masked outputs for each case. Score1 misleading/unusable;2 materially unclear/weakly relevant;3 understandable but generic/weakly actionable;4 clear,relevant,actionable,non-contradictory with minor limitations;5 exceptionally clear/directly actionable without unsupported content. Give your own score, reason and identity guess/confidence. No answers are suggested. No explicit soft preferences were supplied. Source context/dates are controlled; this is the existing post-exposure cohort, not a new held-out source study.',
                'source_bindings':[ref(base/'Human_Review/Ratings_Blank.csv'),ref(base/'condition_key_researcher_only.csv')],
                'items':items,'presentation_seed':seed})
    for p in package:
        p['binding_id']=binding({'role':p['role'],'items':p['items'],'sources':p['source_bindings']})
        safe={k:v for k,v in p.items() if k not in ('source_bindings',)}
        text=TEMPLATE.replace('__DATA__',json.dumps(safe,ensure_ascii=False).replace('</','<\\/'))
        with (output/(p['role']+'.html')).open('x',encoding='utf-8') as stream:stream.write(text)
    save(output/'Researcher_Import_Manifest_PRIVATE.json',{'roles':package,'condition_map_researcher_only':private_items,
        'claims_unique_reference':ref(claims/'Unique_Claim_Review.csv'),'claim_occurrences':ref(claims/'Occurrence_Map.csv'),
        'identity_masking':'Rater pages contain masked IDs/unchanged output links only, not true condition map or machine scores.'})
    save(OUT/'Human_Workflow_Completion.json',{'pages':[ref(output/(p['role']+'.html')) for p in package],
        'claims':517,'primary_ratings_required':80,'active_D_supplement_ratings':40,
        'roles':[{'role':p['role'],'items':len(p['items']),'binding_id':p['binding_id']} for p in package],
        'original_sources_and_outputs_unchanged':True,'actual_judgements_created':0,'suggested_scores_shown':False,
        'instruction':'Give each reviewer only their direct page; keep Researcher_Import_Manifest_PRIVATE.json from raters. Primary two-condition review can proceed independently of new data acquisition. SupplementaryDratings require applicable prospective scope; do not delay original80for unrelated dataset work.'})

if __name__=='__main__':build()
