"""Source-only same-day clock-axis disambiguation for development evaluation.

An ordered daily axis can supply clock authority only when exactly one
contiguous, strictly increasing interpretation fits within that printed day.
No default meridiem, start time, period length, label or reference is used.
Callers must prove the measured axis and weekday ownership before opting in.
"""
import re

VERSION='source-same-day-clock-axis-v1'
POLICY={'version':VERSION,'max_ranges':32,'missing_clock_policy':'UNRESOLVED',
    'requirements':['measured ordered header cells','corroborated weekday rows',
                    'contiguous intervals','one same-day solution'],
    'default_meridiem':None,'default_period_minutes':None}
CLOCK=re.compile(r'\s*(\d{1,2})(?::(\d{2}))?\s*([AP]\.?M\.?)?\s*',re.I)


def readings(raw,*,end=False,explicit_24=False):
    if not isinstance(raw,str):return ()
    match=CLOCK.fullmatch(raw)
    if not match:return ()
    h,m=int(match[1]),int(match[2] or 0);period=(match[3] or '').replace('.','').upper()
    if not 0<=m<60:return ()
    if period:
        if not 1<=h<=12:return ()
        return (60*(h%12+(12 if period=='PM' else 0))+m,)
    if h==24:return (1440,) if end and m==0 else ()
    if not 0<=h<24:return ()
    if explicit_24 or h==0 or h>12:return (60*h+m,)
    result={60*(h%12)+m,60*(h%12+12)+m}
    if end and h==12 and m==0:result.add(1440)
    return tuple(sorted(result))


def resolve_axis(ranges,*,same_day_axis_confirmed=False,explicit_24=False):
    """Return a value only for a unique interpretation of the full local axis.

Keep up to two distinct paths per end minute. Paths with the same endpoint
have identical future feasibility, so two witnesses suffice to preserve
ambiguity without exponential search. Returned counts are explicitly capped.
"""
    result={'version':VERSION,'status':'UNRESOLVED','reason':None,
        'intervals':None,'solution_count_capped_at_two':0,'operations':0}
    if not same_day_axis_confirmed:
        return {**result,'reason':'SAME_DAY_AXIS_NOT_ESTABLISHED'}
    if not isinstance(ranges,(list,tuple)) or not 1<=len(ranges)<=32:
        return {**result,'reason':'AXIS_RANGE_COUNT_INVALID'}
    states={None:[()]}
    for item in ranges:
        if not isinstance(item,(tuple,list)) or len(item)!=2:
            return {**result,'reason':'AXIS_RANGE_INVALID'}
        starts=readings(item[0],explicit_24=explicit_24)
        ends=readings(item[1],end=True,explicit_24=explicit_24)
        if not starts or not ends:return {**result,'reason':'CLOCK_UNREADABLE'}
        next_states={}
        for previous,paths in states.items():
            for a in starts:
                for b in ends:
                    result['operations']+=1
                    if not 0<=a<b<=1440 or previous is not None and a!=previous:continue
                    options=next_states.setdefault(b,[])
                    for path in paths:
                        candidate=path+((a,b),)
                        if candidate not in options and len(options)<2:options.append(candidate)
        if not next_states:return {**result,'reason':'NO_CONTIGUOUS_SAME_DAY_INTERPRETATION'}
        states=next_states
    paths=[path for options in states.values() for path in options]
    result['solution_count_capped_at_two']=min(2,len(paths))
    if len(paths)!=1:return {**result,'reason':'MULTIPLE_SAME_DAY_INTERPRETATIONS'}
    def clock(value):return f'{value//60:02d}:{value%60:02d}'
    return {**result,'status':'RESOLVED_UNIQUE','reason':'UNIQUE_CONTIGUOUS_SAME_DAY_AXIS',
        'intervals':[[clock(a),clock(b)] for a,b in paths[0]]}
