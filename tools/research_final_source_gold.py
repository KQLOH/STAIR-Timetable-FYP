"""Source-first reference proposals from published HTML; not system predictions.

No reconstruction/model code or experimental outputs are imported. Actual team
verification and publication completeness remain human judgements.
"""
from pathlib import Path
import csv,re,json,sys,hashlib
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.research_final import OUT,PRIVATE,read,save,ref,sha


def source_axis(table):
    periods=[]
    for th in table.select('thead th.ptime'):
        values=[d.get_text(strip=True) for d in th.select('div')]
        if len(values)!=2 or any(not re.fullmatch(r'\d{1,2}:\d{2}',s) for s in values):raise ValueError('SOURCE_CLOCK_SHAPE')
        periods.append(values)
    if not periods:raise ValueError('SOURCE_AXIS_ABSENT')
    def clock(s):
        h,m=map(int,s.split(':'))
        if not 1<=h<=12 or not 0<=m<60:raise ValueError('SOURCE_CLOCK_RANGE')
        return (h%12)*60+m
    paths=[]
    for half in (0,720):
        cursor=clock(periods[0][0])+half;resolved=[]
        for a,b in periods:
            if clock(a)!=cursor%720:break
            choices=[clock(b)+k*720 for k in range(3) if cursor<clock(b)+k*720<=1440]
            if not choices:break
            end=min(choices);resolved.append((cursor,end));cursor=end
        if len(resolved)==len(periods):paths.append(resolved)
    if len(paths)!=1:raise ValueError('SOURCE_AXIS_NOT_UNIQUE')
    return periods,paths[0]


def parse_source(path):
    from bs4 import BeautifulSoup,NavigableString
    raw=Path(path).read_bytes();soup=BeautifulSoup(raw,'html.parser');table=soup.select_one('table.grid')
    if table is None:raise ValueError('PUBLISHED_GRID_ABSENT')
    printed,axis=source_axis(table);width=len(axis);source_hash=hashlib.sha256(raw).hexdigest()
    legend=defaultdict(list)
    for item in soup.select('.courses .course'):
        code=item.select_one('.cc');group=item.select_one('.grp2');teacher=item.select_one('.ct')
        if code is None:continue
        title=''.join(str(c) for c in item.children if isinstance(c,NavigableString)).strip(' -\r\n\t')
        legend[(code.get_text(' ',strip=True),group.get_text(' ',strip=True) if group else '')].append(
            {'name':title,'lecturer':teacher.get_text(' ',strip=True) if teacher else '', 'raw':item.get_text(' ',strip=True)})
    daymap={'Mo':1,'Tu':2,'We':3,'Th':4,'Fr':5,'Sa':6,'Su':7}
    current=None;rownum=0;occupied=set();days=set();rows=[];problems=[];checks=[]
    for tr in table.select('tbody > tr'):
        marker=tr.select_one('td.daycol')
        if marker:
            label=marker.get_text(strip=True)
            if label not in daymap:raise ValueError('SOURCE_WEEKDAY_UNKNOWN')
            current=daymap[label];rownum=0;days.add(current)
        if current is None:raise ValueError('SOURCE_DAY_OWNERSHIP_MISSING')
        col=0
        for cell in tr.find_all('td',recursive=False):
            if 'daycol' in cell.get('class',[]):continue
            while (current,rownum,col) in occupied:col+=1
            span=int(cell.get('colspan',1));height=int(cell.get('rowspan',1))
            if span<1 or height<1 or col+span>width:raise ValueError('SOURCE_GRID_SPAN')
            for dy in range(height):
                for dx in range(span):occupied.add((current,rownum+dy,col+dx))
            for index,block in enumerate(cell.select('.blk')):
                c=block.select_one('.code');g=c.select_one('.grp') if c else None
                code=''.join(c.find_all(string=True,recursive=False)).strip() if c else ''
                qualifier=g.get_text(' ',strip=True).strip(' -') if g else ''
                matches=legend.get((code,qualifier),[])
                title=matches[0]['name'] if len(matches)==1 else None
                teacher=block.select_one('.mid2');venue=block.select_one('.room')
                lecturer=teacher.get_text(' ',strip=True) if teacher else None
                location=venue.get_text(' ',strip=True) if venue else None
                reasons=[]
                if not title:reasons.append('COURSE_LEGEND_NOT_UNIQUE')
                if location and re.search(r'\s(?:or|OR)\s|/|\|',location):reasons.append('VENUE_MAY_HAVE_MULTIPLE_READINGS')
                if len(matches)==1 and lecturer and matches[0]['lecturer'] and lecturer!=matches[0]['lecturer']:
                    reasons.append('CELL_LECTURER_DIFFERS_FROM_COURSE_LEGEND')
                start,end=axis[col][0],axis[col+span-1][1]
                fmt=lambda v:f'{v//60:02d}:{v%60:02d}'
                uid=hashlib.sha256(f'{source_hash}:{current}:{rownum}:{col}:{index}'.encode()).hexdigest()
                rows.append({'record_id':'source-'+uid,'source_class':Path(path).stem,'source_sha256':source_hash,
                    'source_file':str(Path(path).resolve().relative_to(ROOT)) if Path(path).resolve().is_relative_to(ROOT) else str(path),
                    'day_of_week':current,'start_time':fmt(start),'end_time':fmt(end),'course_code':code,
                    'course_name':title,'lecturer':lecturer,'section':qualifier or None,'session_type':None,'venue':location,
                    'field_states':{'course_name':'PRESENT' if title else 'UNRESOLVED',
                        'lecturer':'PRESENT' if lecturer else 'SOURCE_ABSENT', 'section':'PRESENT' if qualifier else 'SOURCE_ABSENT',
                        'session_type':'SOURCE_ABSENT','venue':'UNRESOLVED' if 'VENUE_MAY_HAVE_MULTIPLE_READINGS' in reasons else 'PRESENT' if location else 'SOURCE_ABSENT'},
                    'source_evidence':{'selector':f'table.grid tbody day={current} row={rownum} col={col} span={span} block={index}',
                        'raw_cell_text':block.get_text(' ',strip=True),'printed_start':printed[col][0],
                        'printed_end':printed[col+span-1][1],'course_legend':matches,
                        'cell_html_sha256':hashlib.sha256(str(block).encode()).hexdigest()},
                    'uncertainties':reasons,'suggested_decision':'REVIEW_UNCERTAINTY' if reasons else 'ACCEPT_SOURCE_PROPOSAL',
                    'actual_HS_checked':'','actual_KQ_checked':'','actual_adjudication':'','actual_review_date':''})
            col+=span
        complete=all((current,rownum,k) in occupied for k in range(width))
        checks.append({'day':current,'physical_row':rownum,'all_axis_columns_accounted':complete})
        if not complete:problems.append('INCOMPLETE_ROW_GEOMETRY')
        rownum+=1
    return {'source_class':Path(path).stem,'source_sha256':source_hash,'rows':rows,'source_days':sorted(days),
        'axis':{'printed':printed,'resolved':axis,'basis':'Independent source-only non-wrapping civil-day clock arithmetic; not a call to the system decoder.'},
        'geometry_checks':checks,'structurally_complete_week':days==set(range(1,8)) and not problems,
        'publication_completeness':'NOT_HUMAN_CONFIRMED','problems':problems}


def main():
    acquired=read(OUT/'Candidate_Source_Acquisition.json');folder=PRIVATE/'Source_First_Review';folder.mkdir(parents=True,exist_ok=True)
    parsed=[];rows=[]
    for record in acquired['sources']:
        if 'file' not in record:continue
        try:
            page=parse_source(ROOT/record['file']['path']);save(folder/(page['source_class']+'.json'),page);parsed.append(page);rows+=page['rows']
        except ValueError as error:parsed.append({'source_class':record['class_id'],'parse_error':str(error),'rows':[]})
    fields=['record_id','source_class','day_of_week','start_time','end_time','course_code','course_name','lecturer','section','session_type','venue',
            'field_states','source_file','source_sha256','source_evidence','uncertainties','suggested_decision','actual_HS_checked','actual_KQ_checked','actual_adjudication','actual_review_date']
    with (folder/'Source_First_Annotations.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        writer.writerows({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],(dict,list)) else r[k] for k in fields} for r in rows)
    # Shared published session signature joins source pages conservatively.
    parent={p['source_class']:p['source_class'] for p in parsed}
    def root(x):
        while parent[x]!=x:x=parent[x]
        return x
    bysession=defaultdict(set)
    for r in rows:
        if not r['venue'] or not r['course_name'] or r['uncertainties']:continue
        key=(r['day_of_week'],r['start_time'],r['end_time'],r['course_name'],r['venue'])
        bysession[key].add(r['source_class'])
    for names in bysession.values():
        names=sorted(names)
        for name in names[1:]:parent[root(name)]=root(names[0])
    groups=defaultdict(list)
    for name in sorted(parent):groups[root(name)].append(name)
    group_rows=[{'dependency_group':'candidate-'+hashlib.sha256('|'.join(v).encode()).hexdigest()[:20],
        'source_classes':v,'basis':'Exact shared published day/time/course/venue sessions joined; no predictions. Absence of this match is not proof of no hidden dependency.'} for v in groups.values()]
    save(folder/'Proposed_Dependency_Groups.json',{'groups':group_rows,'status':'PROVISIONAL_SOURCE_AUDIT; not released partition'})
    save(OUT/'Source_First_Gold_Preparation.json',{'candidate_sources':len(acquired['sources']),'parsed_sources':sum('parse_error' not in p for p in parsed),
        'annotation_records':len(rows),'structurally_complete_week_sources':sum(p.get('structurally_complete_week',False) for p in parsed),
        'proposed_dependency_groups':len(groups),'uncertain_records':sum(bool(r['uncertainties']) for r in rows),
        'source_parse_errors':[{'class':p['source_class'],'error':p['parse_error']} for p in parsed if 'parse_error' in p],
        'source_first_annotations':ref(folder/'Source_First_Annotations.csv'),
        'dependency_groups':ref(folder/'Proposed_Dependency_Groups.json'),'actual_verified_Gold_records':0,
        'formal_predictions':0,'Gold_freeze':'NOT_VERIFIED_NOT_RELEASED','annotation_implementation':ref(Path(__file__)),
        'scope':'New actual Fall2026 source content acquired after final method freeze. HTML source reference preparation only; no frozen method applied to candidate sources.',
        'exceptions':'Venue ambiguity and cell/legend discrepancies retained. Missing explicit session type or local lecturer is source absence, not an invented value or automatic source error. Institutional completeness/effective dates remain unconfirmed.'})

if __name__=='__main__':main()
