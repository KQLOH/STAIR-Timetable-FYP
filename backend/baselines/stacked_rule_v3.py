"""Competitive opt-in B2 variant: measured cells and source clock pairs.

Reuses the independent frozen report parser's primitives; never imports P1,
its candidate graph, inferred fields, references or a selective policy.
The registered original B2 implementation/results are not replaced.
"""
import importlib.util
from pathlib import Path
import re,sys,types
from backend.layout.clock_axis import resolve_axis

VERSION='B2-stacked-rule-v3-exploratory'
CLOCK=r'\d{1,2}:\d{2}(?:\s*[AP]M)?'
PAIR=re.compile(r'(?<!\d)('+CLOCK+r')\s*(?:[-–—|]|to|\s)\s*('+CLOCK+r')(?!\d)',re.I)
ROOM=re.compile(r'(?:[A-Z0-9]+-\d+[A-Z]?|[A-Z]+\d+[A-Z]?|(?:[\w-]+\s+)*Lab(?:-[\w]+)?(?:\s*\([A-Z]+-\d+\))?)',re.I)

def load_rules(directory):
    name='_stair_independent_report_baselines'
    if name not in sys.modules:
        package=types.ModuleType(name);package.__path__=[str(directory)];sys.modules[name]=package
    # The retained module uses the historical package name in its imports.
    historical=sys.modules.get('baselines')
    if historical is None:
        package=types.ModuleType('baselines');package.__path__=[str(directory)];sys.modules['baselines']=package
    spec=importlib.util.spec_from_file_location(name+'.b2v3',Path(directory)/'baseline_b2_axis_v2.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.TIME=PAIR
    original=module.parse_fields
    def body_fields(words,**kwargs):
        fields,reasons=original(words,**kwargs)
        rows=module.row_groups(words,.45)
        lines=[module.text(row).strip() for row in rows]
        if len(lines)>1 and ROOM.fullmatch(lines[-1]):
            fields['venue']=module.observation(lines[-1],lines[-1],rows[-1])
            title_rows=rows[:-1]
        else:title_rows=rows
        title=module.text([w for row in title_rows for w in row]).strip()
        prefix=re.match(r'^Lab\s*[-:]\s*',title,re.I)
        if prefix:
            title=title[prefix.end():]
            fields['class_type']=module.observation('Practical',prefix.group(),words)
        if title and not re.search(r'\b(?:room|venue|lecturer)\s*:',title,re.I) and not PAIR.search(title):
            fields['subject']=module.observation(title,title,[w for row in title_rows for w in row])
        kinds={'lab':'Practical','laboratory':'Practical','practical':'Practical','lecture':'Lecture','tutorial':'Tutorial'}
        kind=fields['class_type']['value']
        if isinstance(kind,str) and kind.lower() in kinds:fields['class_type']['value']=kinds[kind.lower()]
        return fields,reasons
    module.parse_fields=body_fields
    return module

class StackedRuleBaseline:
    def __init__(self,rules_directory):self.rules=load_rules(rules_directory)
    def predict(self,page):
        result=self.rules.predict(page,clock_axis_resolver=resolve_axis)
        result['variant']=VERSION
        result['fairness']='Native shared OCR tokens and measured pixels only; no P1 values or Gold labels.'
        return result
