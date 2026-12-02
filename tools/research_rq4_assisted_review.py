"""Source/output-bound AI-assisted proposals, never independent human ratings."""
from pathlib import Path
from collections import Counter,defaultdict
from datetime import datetime,time,timedelta
import argparse,json,sys,os
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_combined_fields import OUT,DEST,read,save,ref,sha
from backend.reconstruction.models import digest

NEW=ROOT/'data/private_review/Research_Final_Freeze_20261201/Prospective_Execution_v1/Confirmed_Source_Release_v1'
OLD=ROOT/'data/private_review/Research_Phase3_20261201'
FOLDER=DEST/'RQ4_Assisted_Review_v2'


def window_check(value,cases):
    """Direct source-only duration, declared weekday availability and buffer."""
    a,b=(datetime.fromisoformat(value[k]) for k in ('start','end'))
    allowed=a.weekday()<5 and a.date()==b.date() and time(8)<=a.timetz().replace(tzinfo=None) and b.timetz().replace(tzinfo=None)<=time(18)
    busy=[(datetime.fromisoformat(c['expected_payload']['occurrences'][0]['start']),
           datetime.fromisoformat(c['expected_payload']['occurrences'][0]['end'])) for c in cases]
    collision=any(max(a,s-timedelta(minutes=15))<min(b,e+timedelta(minutes=15)) for s,e in busy)
    horizon=min(s.date() for s,e in busy)
    monday=horizon-timedelta(days=horizon.weekday())
    in_scope=monday<=a.date()<=monday+timedelta(days=6)
    okay=bool(allowed and in_scope and not collision and b-a==timedelta(minutes=60))
    return okay,{'duration_minutes':(b-a).total_seconds()/60,'weekday08_to18':allowed,'within_controlled_week':in_scope,
                 'buffer_collision':collision,'buffer_minutes':15,'source_busy_intervals':len(busy)}


def propose_claim(unit,expected,cases,source_binding):
    from tools.spring2026_r005_results import units
    semantic=unit['semantic_type'];value=unit['value'];pool=defaultdict(list)
    for kind,answer in expected.items():
        for key,v in units(kind,answer):pool[key].append(v)
    if semantic=='critical_recommendation_window':
        good,calculation=window_check(value,cases);suggested='SUPPORTED' if good else 'CONTRADICTED'
        reason='Source-derived busy intervals with15-minute buffers, declared weekday08:00–18:00 availability, controlled horizon and60-minute duration. '+json.dumps(calculation)
        reference=calculation
    else:
        reference=pool.get(semantic,[])
        good=any(digest(value)==digest(v) for v in reference)
        suggested='SUPPORTED' if good else 'CONTRADICTED' if reference else 'UNVERIFIABLE'
        reason={'hours_by_day':'Union scheduled intervals on the named source-local date; sum durations in hours.',
            'hours_by_course':'Union source intervals for the exact course identity; sum durations in hours.',
            'day_event_distribution':'Count source sessions starting on the named source-local date.',
            'total_scope_workload_hours':'Union all source intervals before summing hours; do not double count overlap.',
            'observed_candidate_count':'Count source-derived complete sessions in this fixed schedule.',
            'normalized_session_count':'Count source-derived complete sessions in this fixed schedule.',
            'occupied_interval':'Compare exact interval against independently source-derived occupancy intervals.',
            'confirmed_conflicts':'Compare strict half-open overlaps of source session pairs.',
            'observed_consecutive_sessions':'Compare source session pairs with equal end/start instants.',
            'long_scheduled_blocks':'Union source intervals and retain continuous blocks of at least180minutes.',
            'verified_available_windows':'Subtract source occupancy from the declared controlled availability; these are scenario assumptions, not personal/institutional facts.',
            'verified_free_days':'Use only declared whole-day availability; absence of classes alone does not establish a free day.',
            'earliest_latest_observed':'Compare minimum source start / maximum source end instant.',
            'tied_busiest_active_days':'Find all ties at maximum union daily workload among active days.',
            'tied_lightest_active_days':'Find all ties at minimum union daily workload among active days.'}.get(semantic.split(':')[0],
                'Compare the exact semantic unit with the separate source-derived arithmetic.')
        reason+=' Exact proposed value '+('agrees.' if good else 'requires discrepancy review; no favourable substitution.')
    return {'item_id':unit['review_unit_id'],'kind':'factuality','cohort':unit['cohort'],'case_id':unit['case_id'],
        'semantic_type':semantic,'claim':value,'AI_proposed_value':suggested,'AI_reason':reason,
        'source_expected':reference,'source_reference':source_binding,'source_session_ids':[c['reference_event_id'] for c in cases],
        'critical':semantic=='critical_recommendation_window','uncertainty':suggested!='SUPPORTED',
        'actual_human_value':None,'actual_human_checked':False,'actual_reviewer':None,'actual_date':None}


TEMPLATE=r'''<!doctype html><html lang="en"><meta charset="utf-8"><title>RQ4 AI-assisted team review</title>
<style>body{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 18px;color:#182735}button,select,input,textarea{font:inherit;padding:8px;margin:4px}button{cursor:pointer}section{border:1px solid #ccd4da;border-radius:7px;padding:14px;margin:14px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;padding:10px}a{margin-right:12px}.warning{background:#fff0cc;padding:12px}textarea{width:90%;min-height:65px}label{display:block}#items select{min-width:230px}</style>
<h1 id="title"></h1><p class="warning">AI-assisted proposals are shown. Actual human fields start blank. This is team review, NOT independent blinded rating. Original eligible reviewer interfaces remain unchanged. Do not export acceptance until you have actually checked the source/output.</p>
<label>Your actual name <input id="name" autocomplete="off"></label><label>Actual review date <input id="date" type="date"></label>
<button id="acceptAllExport" type="button">Accept All &amp; Export</button><p>After reviewing all assessments, use this button to confirm and export everything together. Existing entered corrections are retained. Your actual name, date and explicit confirmation are required.</p>
<label>Case <select id="case"></select></label><label>Item filter <select id="filter"><option value="priority">Uncertain/usefulness/critical first</option><option value="all">All items</option><option value="unconfirmed">Unconfirmed items only</option></select></label>
<p id="progress"></p><p id="links"></p><button id="acceptCase">I checked this case: accept all its proposed judgements</button><p>This case action is an explicit human confirmation, including all claims and all three usefulness outputs. Inspect the full source and outputs first; corrections can be made below.</p>
<div id="items"></div><button id="export">Export actual entries / draft JSON</button><label>Resume your export <input type="file" id="resume" accept=".json"></label><pre id="qa"></pre>
<script>
const DATA=__DATA__;const $=id=>document.getElementById(id);let answers={};let acceptAllConfirmation=null;
$('title').textContent=DATA.role+' — consolidated RQ4 team review';
const cases=[...new Set(DATA.items.map(x=>x.cohort+' / '+x.case_id))];cases.forEach(c=>{let o=document.createElement('option');o.textContent=c;o.value=c;$('case').append(o)});
function key(x){return x.cohort+' / '+x.case_id}function current(){return DATA.items.filter(x=>key(x)===$('case').value)}
function update(){let all=Object.values(answers).filter(x=>x.checked&&x.value!==null&&x.value!=='').length;$('progress').textContent=`${all}/${DATA.items.length} actually checked; ${cases.length} source-bound contexts. Drafts remain drafts.`}
function show(){let rows=current(),container=$('items');container.replaceChildren();$('links').replaceChildren();
const links=DATA.case_links[$('case').value]||[];links.forEach(x=>{let a=document.createElement('a');a.href=x.path;a.target='_blank';a.rel='noopener';a.textContent=x.label;$('links').append(a)});
rows=[...rows].sort((a,b)=>Number(b.uncertainty||b.critical||b.kind==='usefulness')-Number(a.uncertainty||a.critical||a.kind==='usefulness'));
if($('filter').value==='unconfirmed')rows=rows.filter(x=>!answers[x.item_id]?.checked);
rows.forEach(x=>{let card=document.createElement('section'),title=document.createElement('h3');title.textContent=x.kind+' — '+(x.semantic_type||x.condition);card.append(title);
let proposed=document.createElement('p');proposed.textContent='AI proposal: '+x.AI_proposed_value+' | '+x.AI_reason;card.append(proposed);
let evidence=document.createElement('details'),sum=document.createElement('summary'),pre=document.createElement('pre');sum.textContent='Claim, source calculation and evidence';pre.textContent=JSON.stringify({claim:x.claim,source_expected:x.source_expected,source:x.source_reference,source_session_ids:x.source_session_ids,output:x.output},null,2);evidence.append(sum,pre);card.append(evidence);
let select=document.createElement('select'),blank=document.createElement('option');blank.value='';blank.textContent='Actual human decision — blank';select.append(blank);let opts=x.kind==='factuality'?['SUPPORTED','CONTRADICTED','UNVERIFIABLE']:['1','2','3','4','5'];opts.forEach(v=>{let o=document.createElement('option');o.value=v;o.textContent=v;select.append(o)});
let note=document.createElement('textarea');note.placeholder='Your correction, disagreement or review note';let check=document.createElement('input');check.type='checkbox';let label=document.createElement('label');label.append(check,document.createTextNode(' I personally checked this judgement.'));
const old=answers[x.item_id]||{};select.value=old.value??'';note.value=old.note||'';check.checked=old.checked||false;
function store(){answers[x.item_id]={item_id:x.item_id,value:select.value===''?null:x.kind==='usefulness'?Number(select.value):select.value,checked:check.checked,note:note.value,AI_proposal_shown:true};update()}
select.onchange=store;note.oninput=store;check.onchange=store;let accept=document.createElement('button');accept.textContent='I checked: accept this proposal';accept.onclick=()=>{select.value=String(x.AI_proposed_value);check.checked=true;store()};card.append(select,accept,label,note);container.append(card)});update()}
$('case').onchange=show;$('filter').onchange=show;
$('acceptCase').onclick=()=>{if(!confirm('Have you personally checked all source claims and all three outputs for this case? This records AI-assisted team confirmation, not independent review.'))return;current().forEach(x=>{answers[x.item_id]={item_id:x.item_id,value:x.AI_proposed_value,checked:true,note:'Personally checked; accepted AI-assisted proposal.',AI_proposal_shown:true}});show()};
function exportEntries(){let data={schema:'rq4-ai-assisted-team-review-v1',role:DATA.role,binding_id:DATA.binding_id,reviewer:$('name').value.trim(),review_date:$('date').value,AI_assistance_disclosed:true,independent_blinded:false,accept_all_confirmation:acceptAllConfirmation,answers:Object.values(answers)};let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.download=DATA.role+'_actual_team_entries.json';a.click();URL.revokeObjectURL(a.href)}
$('export').onclick=exportEntries;
$('acceptAllExport').onclick=()=>{const reviewer=$('name').value.trim(),reviewDate=$('date').value;if(!reviewer||!reviewDate||!$('date').validity.valid){alert('Enter your actual reviewer name and actual review date before confirming.');return}const statement=`I, ${reviewer}, have personally reviewed all ${DATA.items.length} AI-assisted assessments across both cohorts. I accept the proposed judgements except for my entered corrections, which will be retained. This is AI-assisted team review, not independent blinded assessment. Actual review date: ${reviewDate}.`;if(!confirm(statement+'\n\nConfirm and export all reviewed assessments?'))return;DATA.items.forEach(x=>{const previous=answers[x.item_id]||{},hasValue=previous.value!==undefined&&previous.value!==null&&previous.value!=='';answers[x.item_id]={...previous,item_id:x.item_id,value:hasValue?previous.value:x.AI_proposed_value,checked:true,note:previous.note||'Personally reviewed; accepted through explicit Accept All & Export confirmation.',AI_proposal_shown:true}});acceptAllConfirmation={confirmed:true,statement,reviewer,review_date:reviewDate,reviewed_items:DATA.items.length,existing_corrections_preserved:true,AI_assistance_disclosed:true,independent_blinded:false};show();exportEntries()};
$('resume').onchange=async()=>{try{let d=JSON.parse(await $('resume').files[0].text());if(d.role!==DATA.role||d.binding_id!==DATA.binding_id)throw Error('Wrong role/version');if(!Array.isArray(d.answers))throw Error('Invalid answers');let ids=new Set();d.answers.forEach(a=>{if(ids.has(a.item_id)||!DATA.items.some(x=>x.item_id===a.item_id))throw Error('Unknown/duplicate item');ids.add(a.item_id)});answers=Object.fromEntries(d.answers.map(x=>[x.item_id,x]));$('name').value=d.reviewer||'';$('date').value=d.review_date||'';show()}catch(e){alert(e.message)}};
show();$('qa').textContent=JSON.stringify({role:DATA.role,items:DATA.items.length,contexts:cases.length,actual_answers:Object.keys(answers).length,actual_name:$('name').value,actual_date:$('date').value,AI_proposals_shown:true,independent_blinded:false,automatic_approval:false});
</script></html>'''


def build():
    from tools.spring2026_r005_results import expected_facts
    from bs4 import BeautifulSoup
    FOLDER.mkdir(parents=True,exist_ok=True)
    allitems=[];case_links={};inputs=[];ratings=[]
    # Both existing cohorts are reused unchanged; never combine their sample sizes.
    cohorts=read(ROOT/'outputs/Chapter56_Experiment_Handover/PRE01_Final_Closure/complete_schedule_manifest_v1.json')['schedules']
    oldsourcepath=ROOT/'data/private_review/Spring2026_Formal_v1/test_source_cases.json';oldsource=read(oldsourcepath)
    oldmanifestpath=ROOT/'data/private_review/Research_Final_Freeze_20261201/Execution_Resolution/Human_Review_Workflow/Researcher_Import_Manifest_PRIVATE.json'
    oldmanifest=read(oldmanifestpath);oldclaims=next(r for r in oldmanifest['roles'] if r['kind']=='claims')['items']
    oldgold=ROOT/'data/private_review/Spring2026_corpus_closure_v1/closed_corpus_v2/test_gold_manifest.json'
    newclaims=read(NEW/'RQ4_Partial_Claim_Proposals.json')['units'];key=read(NEW/'RQ4_Partial_Private_Condition_Key.json')
    parsed_cases=[]
    for i,schedule in enumerate(cohorts):
        mid=f'M{i+1:02d}';recordpath=OLD/'cohort'/(mid+'.json');r=read(recordpath)
        cases=[c for p in oldsource['pages'] if p['page_id'] in schedule['source_page_ids'] for c in p['cases']]
        units=[]
        for u in oldclaims:
            if u['caption'].split(' — ')[0]!=mid:continue
            claim=json.loads(u['claim']);units.append({'review_unit_id':'historical:'+u['item_id'],'case_id':mid,'cohort':'historical20',
                'semantic_type':u['semantic_type'],'value':claim['value']})
        # Existing masked output files stay byte-identical; extract only for suggested assessment.
        import csv
        # The condition map is private presentation metadata, not human scores.
        with (OLD/'condition_key_researcher_only.csv').open(encoding='utf-8') as f:maprows=list(csv.DictReader(f))
        links=[{'label':'Source/context','path':os.path.relpath(OLD/'Human_Review'/('Context_'+mid+'.html'),FOLDER).replace('\\','/')}]
        links.append({'label':'Original source PDF','path':os.path.relpath(ROOT/'data/private_review/Spring2026_PRE02_Binding/original_comsats.pdf',FOLDER).replace('\\','/')+'#page='+str(int(schedule['source_page_ids'][0].split('_')[1]))})
        outputs={'AI':r['model'],'C1':r['C1'],'D':r['deterministic']}
        for condition,answer in outputs.items():
            maprow=next(x for x in maprows if x['masked_id']==mid and x['condition']==condition)
            # Name varies by original exporter; derive the preserved masked filename.
            label=maprow.get('label') or maprow.get('output_label') or maprow.get('masked_label')
            if label is None:
                candidates=[p for p in (OLD/'Human_Review').glob('Case_'+mid+'_*.html') if json.loads(BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser').select_one('pre').get_text()).get('recommendations')==answer.get('recommendations')]
                outputpath=candidates[0] if len(candidates)==1 else None
            else:outputpath=OLD/'Human_Review'/('Case_'+mid+'_'+label+'.html')
            if outputpath is not None and outputpath.exists():links.append({'label':condition+' unchanged output','path':os.path.relpath(outputpath,FOLDER).replace('\\','/')})
        parsed_cases.append({'cohort':'historical20','case_id':mid,'units':units,'cases':cases,'expected':expected_facts(cases),
            'source_reference':ref(oldgold),'record':r,'outputs':outputs,'links':links,'input':ref(recordpath)})
    for mid in sorted({u['case_id'] for u in newclaims}):
        arithmeticpath=NEW/'Human_Review_18'/(mid+'_source_arithmetic.json');a=read(arithmeticpath);recordpath=NEW/'rq4_partial'/(mid+'.json');r=read(recordpath)
        units=[{**u,'cohort':'new18','review_unit_id':'new:'+u['review_unit_id']} for u in newclaims if u['case_id']==mid]
        outputs={'AI':r['response']['grounded']['output'],'C1':{'claims':[{'type':f['type'],'value':f['value']} for f in r['response']['facts'] if f['status']=='COMPUTED'],'recommendations':[]},'D':r['deterministic']}
        links=[{'label':'Source/context','path':os.path.relpath(NEW/'Human_Review_18'/(mid+'_context.html'),FOLDER).replace('\\','/')}]
        source_class=next(u['source_class'] for u in newclaims if u['case_id']==mid)
        links.append({'label':'Original captured source','path':os.path.relpath(NEW.parent.parent/'new_intake_sources'/(source_class+'.html'),FOLDER).replace('\\','/')})
        links.extend({'label':k['condition']+' unchanged output','path':os.path.relpath(ROOT/k['output']['path'],FOLDER).replace('\\','/')} for k in key if k['case_id']==mid)
        parsed_cases.append({'cohort':'new18','case_id':mid,'units':units,'cases':a['source_cases'],'expected':a['expected'],
            'source_reference':ref(NEW/'Frozen_Gold_530.json'),'record':r,'outputs':outputs,'links':links,'input':ref(recordpath)})
        inputs.append(ref(arithmeticpath))
    for case in parsed_cases:
        cohort,mid=case['cohort'],case['case_id'];allitems.extend(propose_claim(u,case['expected'],case['cases'],case['source_reference']) for u in case['units'])
        case_links[cohort+' / '+mid]=case['links'];inputs.extend([case['input'],case['source_reference']])
        inputs.extend(ref((FOLDER/link['path'].split('#')[0]).resolve()) for link in case['links'])
        for condition,answer in case['outputs'].items():
            windows=answer.get('recommendations',[]);checks=[window_check(w,case['cases']) for w in windows]
            safe=bool(windows) and all(c[0] for c in checks)
            if condition=='C1':optimal=None;score=3;why='Clear source-grounded workload facts but no explicit study slot; understandable/relevant, weakly actionable under the existing1–5rubric.'
            else:
                if condition=='D':optimal=True
                elif cohort=='new18':optimal=case['record']['summary']['model_policy_optimal']
                else:
                    selected={w.get('window_id') for w in windows};optimal=bool(selected) and selected<=set(case['record']['optimal_option_ids'])
                score=4 if safe and optimal else 3 if safe else 1
                why=('Explicit source-feasible60-minute study window, no buffered collision; ' if safe else 'Window not established safe/actionable; ')
                why+=('matches the registered minimum-load objective. ' if optimal else 'does not match the minimum-load objective, limiting relevance/actionability. ')
                why+='No genuine personal soft preference was supplied; exceptional personal usefulness is unestablished. Human may correct this preliminary score.'
            item={'item_id':'usefulness:'+digest([cohort,mid,condition,case['input']]),'kind':'usefulness','cohort':cohort,'case_id':mid,
                'condition':condition,'AI_proposed_value':score,'AI_reason':why,'claim':{'recommendations':windows},
                'source_expected':{'safe_window_checks':[c[1] for c in checks],'policy_optimal':optimal},
                'source_reference':case['source_reference'],'output':case['input'],'source_session_ids':[c['reference_event_id'] for c in case['cases']],
                'critical':False,'uncertainty':True,'actual_human_value':None,'actual_human_checked':False,'actual_reviewer':None,'actual_date':None}
            allitems.append(item);ratings.append(item)
    assert len([i for i in allitems if i['kind']=='factuality'])==1647 and len(ratings)==114
    proposal={'scope':'AI_ASSISTED_TEAM_REVIEW_NOT_INDEPENDENT_BLINDED','items':allitems,'source_bindings':list({(r['path'],r['sha256']):r for r in inputs}.values()),
        'original_review_interfaces_unchanged':True,'actual_confirmations':0,'actual_ratings':0,
        'rubric':'Existing1–5 clarity/relevance/actionability/non-contradiction anchors. Suggestions are AI judgements, not predicted human observations.',
        'historical517_and_new1130_not_interchangeable':True}
    save(FOLDER/'AI_Proposed_Assessments.json',proposal)
    binding=digest(proposal);roles=[]
    for role in ('HS','KQ'):
        data={'role':role+'_AI_Assisted_Team','binding_id':binding,'items':allitems,'case_links':case_links}
        text=TEMPLATE.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
        (FOLDER/(role+'_Review.html')).write_text(text,encoding='utf-8')
        roles.append({'role':data['role'],'page':ref(FOLDER/(role+'_Review.html'))})
    start='<!doctype html><meta charset="utf-8"><h1>RQ4 AI-assisted team review</h1><p>38 existing contexts,1647factual units and114usefulness proposals per reviewer. Historical20 and new18 are separate evidence frames. Human answers start blank. This does not replace independent eligible ratings.</p><p><a href="HS_Review.html">HS review</a> · <a href="KQ_Review.html">KQ review</a></p>'
    (FOLDER/'Start_Review.html').write_text(start,encoding='utf-8')
    save(FOLDER/'Import_Manifest.json',{'binding_id':binding,'proposal':ref(FOLDER/'AI_Proposed_Assessments.json'),'roles':roles,
        'actual_human_statements_recorded':0,'independent_blinded':False})
    summary={'factual_units':1647,'historical_factual_units':517,'new_factual_units':1130,'usefulness_proposals':114,
        'proposed_claim_labels':dict(Counter(i['AI_proposed_value'] for i in allitems if i['kind']=='factuality')),
        'actual_human_confirmations':0,'actual_human_ratings':0,'independent_blinded':False,'entry':ref(FOLDER/'Start_Review.html')}
    summary['correction']='Preserves v1 proposals. Historical output window_id is matched to frozen optimal_option_ids; the former option_id lookup incorrectly marked all historical AI choices nonoptimal. Actual source/output links are now hash-bound too. No human answer existed or was changed.'
    save(OUT/'RQ4_Assisted_Review_Status_v2.json',summary);print(json.dumps(summary,indent=2))


def intake(path,out):
    from tools.research_review_import import unique_object
    payload=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique_object)
    if payload.get('test_fixture'):
        raise ValueError('TEST_FIXTURE_NOT_HUMAN_EVIDENCE')
    manifest=read(FOLDER/'Import_Manifest.json');proposal=read(FOLDER/'AI_Proposed_Assessments.json')
    if payload.get('schema')!='rq4-ai-assisted-team-review-v1' or payload.get('role') not in {r['role'] for r in manifest['roles']}:
        raise ValueError('WRONG_TEAM_REVIEW_SCHEMA_OR_ROLE')
    if payload.get('binding_id')!=manifest['binding_id'] or digest(proposal)!=manifest['binding_id']:
        raise ValueError('SOURCE_OUTPUT_PROPOSAL_BINDING_CHANGED')
    if payload.get('AI_assistance_disclosed') is not True or payload.get('independent_blinded') is not False:
        raise ValueError('AI_ASSISTANCE_MUST_BE_DISCLOSED_NOT_BLINDED')
    for source in proposal['source_bindings']:
        if sha(ROOT/source['path'])!=source['sha256']:raise ValueError('BOUND_SOURCE_CHANGED')
    allowed={i['item_id']:i for i in proposal['items']};seen=set();actual=[]
    for row in payload.get('answers',[]):
        if row.get('item_id') in seen or row.get('item_id') not in allowed:raise ValueError('UNKNOWN_OR_DUPLICATE_ITEM')
        seen.add(row['item_id']);item=allowed[row['item_id']];v=row.get('value')
        if row.get('checked') is not True or v in ('',None):continue
        if row.get('AI_proposal_shown') is not True:raise ValueError('PROVENANCE_MUST_DISCLOSE_VISIBLE_AI_PROPOSAL')
        if item['kind']=='usefulness' and (type(v) is not int or not 1<=v<=5):raise ValueError('INVALID_ACTUAL_SCORE')
        if item['kind']=='factuality' and v not in {'SUPPORTED','CONTRADICTED','UNVERIFIABLE'}:raise ValueError('INVALID_ACTUAL_LABEL')
        actual.append({**row,'cohort':item['cohort'],'case_id':item['case_id'],'kind':item['kind'],
            'condition':item.get('condition'),'AI_proposed_value':item['AI_proposed_value'],'corrected':v!=item['AI_proposed_value']})
    if actual and (not str(payload.get('reviewer','')).strip() or not payload.get('review_date')):
        raise ValueError('ACTUAL_NAME_AND_DATE_REQUIRED_NO_IMPUTATION')
    if payload.get('review_date'):datetime.strptime(payload['review_date'],'%Y-%m-%d')
    bulk=payload.get('accept_all_confirmation')
    if bulk is not None:
        if (bulk.get('confirmed') is not True or bulk.get('reviewer')!=payload.get('reviewer')
            or bulk.get('review_date')!=payload.get('review_date') or bulk.get('reviewed_items')!=len(allowed)
            or len(actual)!=len(allowed) or not bulk.get('statement')
            or bulk.get('AI_assistance_disclosed') is not True or bulk.get('independent_blinded') is not False):
            raise ValueError('INVALID_BULK_CONFIRMATION_OR_INCOMPLETE_REVIEW')
    save(out,{'scope':'ACTUAL_AI_ASSISTED_TEAM_ENTRIES_NOT_INDEPENDENT_BLIND_RATINGS','source_submission':ref(path),
        'binding_id':manifest['binding_id'],'role':payload['role'],'actual_reviewer':payload.get('reviewer'),
        'actual_date_supplied':payload.get('review_date'),'actual_entries':actual,'filled':len(actual),'required':len(allowed),
        'complete':len(actual)==len(allowed),'formal_H4_pass':False,'AI_assistance_disclosed':True,
        'independent_rater_eligibility_not_established':True,'accept_all_confirmation':bulk})
    print(json.dumps({'actual_checked':len(actual),'required':len(allowed),'formal_H4_pass':False}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--review',type=Path);p.add_argument('--out',type=Path);args=p.parse_args()
    if args.review:
        if not args.out:p.error('--out required for actual intake')
        intake(args.review,args.out)
    else:build()
