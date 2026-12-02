"""Source-only AI-assisted assessment and one consolidated actual-team interface.

No predictor, frozen algorithm or evaluation output is used to verify labels.
This remains machine-assisted preparation, not human or independent approval.
"""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import re,json,sys,csv
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_prospective_execute import OUT,PRIVATE,FINALPRIVATE,read,save,ref,sha
PUBLIC=OUT/'Source_Verification_544_v2'
REVIEW=FINALPRIVATE/'Source_First_Review'
DEST=PRIVATE/'Source_Verification_544_v2'


def inspect_source(path):
    """Walk literal source cells independently of the original proposal parser."""
    from bs4 import BeautifulSoup,NavigableString
    soup=BeautifulSoup(path.read_bytes(),'html.parser');table=soup.select_one('table.grid')
    if table is None:raise ValueError('GRID_ABSENT')
    axis=[[node.get_text(strip=True) for node in th.select('div')] for th in table.select('thead .ptime')]
    if not axis or any(len(pair)!=2 or any(not re.fullmatch(r'\d{1,2}:\d{2}',x) for x in pair) for pair in axis):
        raise ValueError('PRINTED_CLOCK_SHAPE')
    def minutes(raw):
        h,m=map(int,raw.split(':'))
        if not 1<=h<=12 or not 0<=m<60:raise ValueError('PRINTED_CLOCK_RANGE')
        return h%12*60+m
    alternatives=[]
    for first_half in (0,720):
        start=minutes(axis[0][0])+first_half;slots=[]
        for a,b in axis:
            if minutes(a)!=start%720:break
            possible=[minutes(b)+half for half in (0,720,1440) if start<minutes(b)+half<=1440]
            if not possible:break
            end=min(possible);slots.append((start,end));start=end
        if len(slots)==len(axis):alternatives.append(slots)
    unique=alternatives[0] if len(alternatives)==1 else None
    legends=defaultdict(list)
    for i,node in enumerate(soup.select('.courses .course')):
        code=node.select_one('.cc');group=node.select_one('.grp2');staff=node.select_one('.ct')
        if code is None:continue
        key=(code.get_text(' ',strip=True),group.get_text(' ',strip=True) if group else '')
        title=''.join(str(t) for t in node.children if isinstance(t,NavigableString)).strip(' -\r\n\t')
        legends[key].append({'title':title,'staff':staff.get_text(' ',strip=True) if staff else '',
                             'selector':f'.courses .course[{i}]','literal':node.get_text(' ',strip=True)})
    occupied=set();day=None;row=0;observed={};geometry=[];days=set()
    daylabels=dict(zip(('Mo','Tu','We','Th','Fr','Sa','Su'),range(1,8)))
    for tr in table.select('tbody > tr'):
        marker=tr.select_one('td.daycol')
        if marker:
            day=daylabels.get(marker.get_text(strip=True));row=0;days.add(day)
        if day is None:raise ValueError('DAY_NOT_ESTABLISHED')
        col=0
        for cell in tr.find_all('td',recursive=False):
            if 'daycol' in cell.get('class',[]):continue
            while (day,row,col) in occupied:col+=1
            width=int(cell.get('colspan',1));height=int(cell.get('rowspan',1))
            if width<1 or height<1 or col+width>len(axis):raise ValueError('SOURCE_SPAN_OUTSIDE_AXIS')
            for y in range(height):
                for x in range(width):
                    key=(day,row+y,col+x)
                    if key in occupied:raise ValueError('SOURCE_GEOMETRY_COLLISION')
                    occupied.add(key)
            for j,block in enumerate(cell.select('.blk')):
                code=block.select_one('.code');group=code.select_one('.grp') if code else None
                codeval=''.join(str(t) for t in code.children if isinstance(t,NavigableString)).strip() if code else ''
                qualifier=group.get_text(' ',strip=True).strip(' -') if group else ''
                lecturer=block.select_one('.mid2');venue=block.select_one('.room')
                matched=legends[(codeval,qualifier)]
                fields={'day_of_week':day,'course_code':codeval,'course_name':matched[0]['title'] if len(matched)==1 else None,
                    'lecturer':lecturer.get_text(' ',strip=True) if lecturer else None,'section':qualifier or None,
                    'session_type':None,'venue':venue.get_text(' ',strip=True) if venue else None,
                    'start_time':None,'end_time':None}
                if unique:
                    fmt=lambda t:f'{t//60:02d}:{t%60:02d}'
                    fields.update(start_time=fmt(unique[col][0]),end_time=fmt(unique[col+width-1][1]))
                selector=f'table.grid tbody day={day} row={row} col={col} span={width} block={j}'
                observed[selector]={'fields':fields,'legend_matches':matched,'literal_block':block.get_text(' ',strip=True),
                    'cell_html_sha256':sha256(str(block).encode()).hexdigest(),'printed_start':axis[col][0],'printed_end':axis[col+width-1][1],
                    'source_position':[day,row,col,j]}
            col+=width
        geometry.append(all((day,row,c) in occupied for c in range(len(axis))))
        row+=1
    warnings={selector:[x.get_text(' ',strip=True) for x in soup.select(selector)]
              for selector in ('.nogrid','.online-ledger','.wk-banner','.wk-note','.clashhead','.blk.wk-off','.blk.wk-booked') if soup.select(selector)}
    return {'observed':observed,'clock_paths':len(alternatives),'printed_axis':axis,'days':sorted(days),
        'all_rows_accounted':all(geometry),'source_class_heading':soup.select_one('.head .cls').get_text(strip=True),
        'version_heading':soup.select_one('.head .term').get_text(' ',strip=True),'out_of_grid_or_exception_notices':warnings}


def build():
    PUBLIC.mkdir();DEST.mkdir()
    scope=read(OUT/'Candidate_Review_Scope_and_Release.json');ids=set(scope['record_ids'])
    proposals=read(REVIEW/'Source_First_Annotations_v2.json')['records'];records=[r for r in proposals if r['record_id'] in ids]
    assert len(records)==544 and len({r['record_id'] for r in records})==544
    assert all(not r[k] for r in records for k in ('actual_HS_checked','actual_KQ_checked','actual_adjudication','actual_review_date'))
    catalogue=FINALPRIVATE/'official_sources/room_catalogue.json';names=read(catalogue)['names']
    assessments=[];pages=[];signature_classes=defaultdict(set)
    for name in scope['review_only_source_classes']:
        source=FINALPRIVATE/'new_intake_sources'/(name+'.html');parsed=inspect_source(source);subset=[r for r in records if r['source_class']==name]
        mapped=set();failures=[]
        for row in subset:
            selector=row['source_evidence']['selector'];evidence=parsed['observed'].get(selector);issues=[];notes=[];corrections={};priority=[]
            if evidence is None:raise ValueError('PROPOSAL_SOURCE_CELL_NOT_FOUND:'+row['record_id'])
            mapped.add(selector);fields=evidence['fields']
            if sha(source)!=row['source_sha256']:issues.append('SOURCE_HASH_MISMATCH')
            if evidence['cell_html_sha256']!=row['source_evidence']['cell_html_sha256']:issues.append('SOURCE_BLOCK_HASH_MISMATCH')
            uid=sha256((sha(source)+':'+':'.join(map(str,evidence['source_position']))).encode()).hexdigest()
            if row['record_id']!='source-'+uid:issues.append('SOURCE_SESSION_ID_BINDING_MISMATCH')
            if len(evidence['legend_matches'])!=1:issues.append('COURSE_LEGEND_NOT_UNIQUE')
            for field,value in fields.items():
                if value!=row[field]:corrections[field]={'existing_proposal':row[field],'source_supported_proposal':value};issues.append('FIELD_DISCREPANCY:'+field)
            states={field:'PRESENT' if fields[field] else 'SOURCE_ABSENT' for field in ('course_name','lecturer','section','session_type','venue')}
            if not fields['course_name']:states['course_name']='UNRESOLVED'
            if parsed['clock_paths']!=1:issues.append('CLOCK_AXIS_NOT_UNIQUE')
            venue=fields['venue']
            if venue and re.search(r'\s(?:or|OR)\s|/|\|',venue):
                priority.append('COMPOUND_VENUE_LITERAL')
                if names.count(venue)==1:notes.append('Venue is one exact published room-catalogue entry; the slash is part of its literal name, not a choice between rooms.')
                else:states['venue']='UNRESOLVED';issues.append('VENUE_NOT_UNIQUE_IN_PUBLISHED_EVIDENCE')
            if fields['lecturer'] and len(evidence['legend_matches'])==1:
                staff=evidence['legend_matches'][0]['staff']
                if staff and staff!=fields['lecturer']:
                    priority.append('CELL_VS_AGGREGATE_STAFF')
                    if fields['lecturer'] in [s.strip() for s in staff.split(',')]:notes.append('Cell-specific lecturer is an exact member of the aggregate course staff list; retain the explicit cell value.')
                    else:issues.append('STAFF_ASSOCIATION_UNRESOLVED')
            for field,state in states.items():
                if state!=row['field_states'][field]:
                    corrections['field_state:'+field]={'existing_proposal':row['field_states'][field],'source_supported_proposal':state}
                    issues.append('FIELD_STATE_DISCREPANCY:'+field)
            if not fields['lecturer']:
                staff=evidence['legend_matches'][0]['staff'] if len(evidence['legend_matches'])==1 else ''
                if staff:
                    priority.append('LEGEND_STAFF_PRESENT_CELL_BLANK')
                    issues.append('LECTURER_SOURCE_ABSENCE_NOT_ESTABLISHED')
                    listed=[s.strip() for s in staff.split(',') if s.strip()]
                    if len(listed)==1:
                        states['lecturer']='PRESENT'
                        corrections['lecturer']={'existing_proposal':None,'source_supported_proposal':staff,
                            'scope':'Proposed exact course-code/subgroup-to-legend association, requiring actual team verification; not a staff inference from a different session.'}
                        notes.append('One lecturer is printed for this exact course/subgroup in the same source legend. Proposed correction: retain the literal name as PRESENT after HS/KQ verify the association scope.')
                    else:
                        states['lecturer']='UNRESOLVED'
                        corrections['lecturer']={'existing_proposal':None,'source_supported_proposal':None,
                            'source_candidates':listed,'scope':'Multiple course-associated staff are printed but the blank cell does not assign one uniquely. Keep unresolved; no guessed value.'}
                        notes.append('The source contains multiple staff for this course; blank cell text is not proof of whole-source absence. Proposed state UNRESOLVED; actual source disposition/adjudication is required without guessing.')
                    corrections['field_state:lecturer']={'existing_proposal':row['field_states']['lecturer'],'source_supported_proposal':states['lecturer']}
                else:notes.append('No lecturer is explicitly printed in the cell or associated course legend; retain SOURCE_ABSENT without inventing a person.')
            if fields['section']:priority.append('EXPLICIT_SUBGROUP')
            notes += ['Exact cell code and explicit subgroup resolve to the literal published course legend.',
                'Weekday and interval follow source row ownership, unchanged cell spans and the unique non-wrapping civil-day clock chain; raw clock strings are retained in evidence.',
                'Session type is not explicitly established: retain SOURCE_ABSENT; a lab room does not establish Practical.',
                'No class-specific effective dates, holiday/makeup exceptions, student-specific enrolment completeness or undocumented access history are inferred.']
            if issues:failures.append(row['record_id'])
            # Lecturer uncertainty does not erase a known shared time/title/room
            # dependency; never split groups just because another field is open.
            if fields['venue'] and fields['course_name'] and parsed['clock_paths']==1 and len(evidence['legend_matches'])==1 and states['venue']=='PRESENT':
                signature_classes[(fields['day_of_week'],fields['start_time'],fields['end_time'],fields['course_name'],fields['venue'])].add(name)
            assessment={'record_id':row['record_id'],'source_class':name,'original_proposal_sha256':sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                'original_proposed_annotation':{**{k:row[k] for k in fields},'field_states':row['field_states']},
                'ai_suggested_decision':'CORRECT_OR_ADJUDICATE' if issues else 'ACCEPT_SOURCE_SUPPORTED_PROPOSAL',
                'ai_assessment_basis':'AI-assisted source-only literal/geometry cross-check, not human confirmation or external independent verification.',
                'ai_proposed_annotation':{**fields,'lecturer':corrections.get('lecturer',{}).get('source_supported_proposal',fields['lecturer']),'field_states':states},
                'ai_reasons':notes,'ai_uncertainty_flags':issues,'ai_review_attention':priority,'ai_proposed_corrections':corrections,
                'source_evidence':{'source':ref(source),'selector':selector,**evidence,'room_catalogue':ref(catalogue) if 'COMPOUND_VENUE_LITERAL' in priority else None},
                'actual_HS_decision':'','actual_KQ_decision':'','actual_HS_confirmation':'','actual_KQ_confirmation':'','actual_adjudication':''}
            assessments.append(assessment)
        unmatched=set(parsed['observed'])-mapped
        pages.append({'source_class':name,'source':ref(source),'record_count':len(subset),'source_blocks':len(parsed['observed']),
            'unmatched_published_grid_selectors':sorted(unmatched),'ai_field_discrepancies':len(failures),
            'clock_interpretations':parsed['clock_paths'],'seven_day_rows_present':parsed['days']==list(range(1,8)),
            'all_row_geometry_accounted':parsed['all_rows_accounted'],'class_heading_matches':parsed['source_class_heading']==name,
            'source_notices':parsed['out_of_grid_or_exception_notices'],'source_version_heading':parsed['version_heading'],
            'ai_completeness_suggestion':'ACCEPT_PUBLISHED_GRID_ENUMERATION_ONLY' if not unmatched and not parsed['out_of_grid_or_exception_notices'] else 'REVIEW_EXTRA_SOURCE_MATERIAL',
            'actual_team_completeness_confirmation':'','institutional_student_completeness':'NOT_ESTABLISHED_BY_STRUCTURE_ALONE'})
    assessments.sort(key=lambda a:(not bool(a['ai_uncertainty_flags']),not bool(a['ai_review_attention']),a['source_class'],a['record_id']))
    save(DEST/'AI_Source_Assessments_544.json',{'records':assessments,'pages':pages,'actual_human_confirmations_created':0})
    with (DEST/'AI_Source_Assessments_544.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(assessments[0]));writer.writeheader()
        writer.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in assessments)
    # Source-only dependency reproduction, plus unknown links retained as unknown.
    parent={name:name for name in scope['review_only_source_classes']}
    def root(name):
        while parent[name]!=name:name=parent[name]
        return name
    edges=[]
    for signature,nameset in signature_classes.items():
        members=sorted(nameset)
        for name in members[1:]:parent[root(name)]=root(members[0])
        if len(members)>1:edges.append({'source_classes':members,'signature':list(signature)})
    components=defaultdict(list)
    for name in parent:components[root(name)].append(name)
    actual={tuple(sorted(v)) for v in components.values()}
    separation=read(OUT/'Prospective_Source_Separation.json')
    expected={tuple(sorted(g['source_classes'])) for g in separation['test_candidate_groups']}
    summary={'scope_pages':38,'records_assessed':len(assessments),'provisional_groups':24,
        'ai_source_supported_proposals':sum(not a['ai_uncertainty_flags'] for a in assessments),
        'ai_records_requiring_correction_or_adjudication':sum(bool(a['ai_uncertainty_flags']) for a in assessments),
        'records_with_nontrivial_source_associations':sum(bool(a['ai_review_attention']) for a in assessments),
        'single_legend_lecturer_corrections_proposed':sum('lecturer' in a['ai_proposed_corrections'] and a['ai_proposed_annotation']['field_states']['lecturer']=='PRESENT' for a in assessments),
        'multi_lecturer_unresolved_dispositions_proposed':sum(a['ai_proposed_annotation']['field_states']['lecturer']=='UNRESOLVED' for a in assessments),
        'superseded_preparation':ref(OUT/'Source_Verification_544_v1/AI_Source_Verification_Results.json'),
        'attention_types':dict(Counter(f for a in assessments for f in a['ai_review_attention'])),
        'field_states':dict(Counter(k+':'+v for a in assessments for k,v in a['original_proposed_annotation']['field_states'].items())),
        'source_blocks_unmatched':sum(len(p['unmatched_published_grid_selectors']) for p in pages),
        'source_notice_pages':[p['source_class'] for p in pages if p['source_notices']],
        'source_only_dependency_components':len(actual),'reproduces_existing_provisional_groups':actual==expected,
        'dependency_edges':edges,'unobserved_or_undocumented_links':'UNKNOWN, not proof of independence',
        'review_assessments':ref(DEST/'AI_Source_Assessments_544.json'),'review_csv':ref(DEST/'AI_Source_Assessments_544.csv'),
        'source_proposals_unchanged':ref(REVIEW/'Source_First_Annotations_v2.json'),'adapter_freeze':ref(OUT/'Standardiser_Development_Freeze.json'),
        'actual_HS_or_KQ_confirmations_created':0,'actual_new_Gold_frozen':False,'candidate_predictions_accessed':0,
        'disclosure':'AI-assisted checking reuses the same captured publications and source-first proposals. It is not an independent human accuracy estimate. Source structure establishes published grid enumeration, not complete individual enrolment or actual class effective dates.'}
    save(PUBLIC/'AI_Source_Verification_Results.json',summary)
    make_interface(assessments,pages)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('dependency_edges','review_assessments','review_csv')},indent=2))


def make_interface(records,pages):
    binding=ref(DEST/'AI_Source_Assessments_544.json')
    data={'assessment_binding':binding,'records':records,'pages':pages,'source_proposal_binding':ref(REVIEW/'Source_First_Annotations_v2.json')}
    template=Path(__file__).with_name('research_source_team_review_template.html').read_text(encoding='utf-8')
    target=REVIEW/'Consolidated_544_HS_KQ_v2.html'
    with target.open('x',encoding='utf-8') as stream:stream.write(template.replace('__SOURCE_DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
    save(PUBLIC/'Consolidated_Review_Entry.json',{'entry':ref(target),'assessment_binding':binding,'scope':544,
        'actual_personal_fields_prefilled':False,'existing_38_source_review_pages_reused':True,
        'human_confirmation_is_separate_from_AI_assessment':True})


if __name__=='__main__':build()
