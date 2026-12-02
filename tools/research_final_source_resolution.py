"""Resolve source questions with additional published evidence, before review."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,json,sys,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,read,save,sha,ref


def main():
    folder=PRIVATE/'Source_First_Review';catalogue=PRIVATE/'official_sources/room_catalogue.json'
    names=read(catalogue)['names'];rows=[];resolutions=[];pages=[]
    for path in sorted(folder.glob('FA26-*.json')):
        page=read(path);pages.append(page)
        for row in page['rows']:
            removed=[]
            if 'CELL_LECTURER_DIFFERS_FROM_COURSE_LEGEND' in row['uncertainties']:
                staff=row['source_evidence']['course_legend'][0]['lecturer']
                if row['lecturer'] in [p.strip() for p in staff.split(',')]:
                    removed.append('CELL_LECTURER_DIFFERS_FROM_COURSE_LEGEND')
                    row['source_evidence']['lecturer_resolution']='The cell explicitly names one exact member of the aggregate course-legend staff list. Retain the cell-specific name; no conflict or invented lecturer.'
            if 'VENUE_MAY_HAVE_MULTIPLE_READINGS' in row['uncertainties'] and names.count(row['venue'])==1:
                removed.append('VENUE_MAY_HAVE_MULTIPLE_READINGS')
                row['field_states']['venue']='PRESENT'
                row['source_evidence']['venue_catalogue']={'binding':ref(catalogue),'exact_published_room_name':row['venue'],
                    'matching_catalogue_entries':1,'reason':'Slash occurs inside one published room name, not two selectable rooms.'}
            row['uncertainties']=[p for p in row['uncertainties'] if p not in removed]
            row['suggested_decision']='REVIEW_UNCERTAINTY' if row['uncertainties'] else 'ACCEPT_SOURCE_PROPOSAL'
            if removed:resolutions.append({'record_id':row['record_id'],'source_class':row['source_class'],
                'resolved_source_questions':removed,'field_values_changed':False,'actual_team_approval_created':False})
            rows.append(row)
    # New source Gold is still not human-confirmed. The original v1 proposals
    # remain untouched alongside this completed source-evidence resolution.
    save(folder/'Source_First_Annotations_v2.json',{'records':rows,'actual_verified':False,'source_resolution':resolutions})
    fields=list(rows[0])
    with (folder/'Source_First_Annotations_v2.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        writer.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)
    # Recompute shared-session source groups after resolving published room names.
    parent={p['source_class']:p['source_class'] for p in pages}
    def root(x):
        while parent[x]!=x:x=parent[x]
        return x
    events=defaultdict(set)
    for row in rows:
        if row['venue'] and row['course_name'] and not row['uncertainties']:
            events[(row['day_of_week'],row['start_time'],row['end_time'],row['course_name'],row['venue'])].add(row['source_class'])
    edges=[]
    for key,classes in events.items():
        classes=sorted(classes)
        for name in classes[1:]:parent[root(name)]=root(classes[0]);edges.append({'classes':classes,'source_session_signature':list(key)})
    groups=defaultdict(list)
    for name in sorted(parent):groups[root(name)].append(name)
    grouped=[{'dependency_group':'candidate-'+hashlib.sha256('|'.join(v).encode()).hexdigest()[:20],'source_classes':v} for v in groups.values()]
    save(folder/'Proposed_Dependency_Groups_v2.json',{'groups':grouped,'shared_session_edges':edges,
        'status':'SOURCE_PROPOSED_NOT_FINAL_AUDIT','unobserved_dependencies':'UNKNOWN; no assertion that absent exact matches prove independence.'})
    # Controlled source-reference event labels, never predictions or real dates.
    from datetime import date,timedelta
    first=date(2026,12,7)
    proposed_events=[]
    for row in rows:
        day=first+timedelta(days=row['day_of_week']-1)
        proposed_events.append({'reference_id':row['record_id'],'source_class':row['source_class'],
            'date':day.isoformat(),'start':day.isoformat()+'T'+row['start_time']+':00+05:00',
            'end':day.isoformat()+'T'+row['end_time']+':00+05:00','timezone':'Asia/Karachi',
            'title':row['course_name'],'venue':row['venue'],'source_sha256':row['source_sha256'],
            'status':'PROPOSED_CONTROLLED_REFERENCE_NOT_RELEASED','institutional_effective_date_asserted':False})
    save(folder/'Controlled_Calendar_Reference_Proposals.json',{'events':proposed_events,
        'period':{'start':'2026-12-07','end':'2026-12-13','timezone':'Asia/Karachi'},
        'official_semester_bounds':{'start':'2026-09-07','last_class_day':'2026-12-28',
            'source':ref(PRIVATE/'official_sources/Academic-Calendar-2026-2027.pdf'),'physical_pdf_page':2},
        'assumption':'One controlled recurrence week within the official semester. Not a claim these574 classes actually meet on these dates or that holidays/makeups/exceptions are absent.',
        'actual_Gold_verified':False,'calendar_writes':0,'system_predictions_used':False})
    save(OUT/'Resolved_Source_Gold_Preparation.json',{'sources':len(pages),'proposed_records':len(rows),
        'source_questions_resolved':len(resolutions),'remaining_source_questions':sum(bool(r['uncertainties']) for r in rows),
        'resolved_types':dict(Counter(p for r in resolutions for p in r['resolved_source_questions'])),
        'dependency_groups':len(groups),'actual_verified_Gold_records':0,'predictions_performed':0,
        'records':ref(folder/'Source_First_Annotations_v2.csv'),'reference_json':ref(folder/'Source_First_Annotations_v2.json'),
        'dependencies':ref(folder/'Proposed_Dependency_Groups_v2.json'),'controlled_reference':ref(folder/'Controlled_Calendar_Reference_Proposals.json'),
        'gold_status':'SOURCE_PREPARED_AWAITING_ACTUAL_D2_TEAM_VERIFICATION_AND_RELEASE'})

if __name__=='__main__':main()
