"""Independent template baseline: tolerant separators, measured faint rules.

No P1 fields, graph, inference or references are used. Original B1/B2/v3 stay
unchanged. Threshold trials use source header completeness, never accuracy.
"""
import re
from backend.baselines.stacked_rule_v3 import load_rules,CLOCK
from backend.layout.clock_axis import resolve_axis

VERSION='B2-template-source-v4'
PAIR=re.compile(r'(?<!\d)('+CLOCK+r')\s*(?:[-–—|]|to|\s)+\s*('+CLOCK+r')(?!\d)',re.I)

class LiteralClockPair:
    """Two literal source clocks; non-clock separator OCR cannot supply a time."""
    clock=re.compile(r'(?<!\d)\d{1,2}:\d{2}(?:\s*[AP]M)?(?!\d)',re.I)
    def findall(self,text):
        ordered=list(dict.fromkeys(v.strip() for v in self.clock.findall(text)))
        return [tuple(ordered)] if len(ordered)==2 else []
    def search(self,text):
        pairs=self.findall(text)
        return (None,*pairs[0]) if pairs else None

class TemplateBaseline:
    def __init__(self,directory,*,faint_rules=True,literal_header_pairs=False):
        self.rules=load_rules(directory);self.rules.TIME=LiteralClockPair() if literal_header_pairs else PAIR
        self.version='B2-template-v5-literal-clocks' if literal_header_pairs else VERSION
        self.rules.CONFIG={**self.rules.CONFIG,'method':self.version,'threshold_selection':'first complete source clock axis',
            'literal_header_clocks':literal_header_pairs}
        self.faint_rules=faint_rules
    def predict(self,page):
        attempts=[];result=None
        for threshold in ((150,185,210,230) if self.faint_rules else (150,)):
            self.rules.CONFIG['pixel_threshold']=threshold
            result=self.rules.predict(page,clock_axis_resolver=resolve_axis)
            proofs=[x for x in result['issues'] if isinstance(x,dict) and x.get('code')=='SOURCE_CLOCK_AXIS_INTERPRETATION']
            complete=any(x['proof']['status']=='RESOLVED_UNIQUE' for x in proofs)
            attempts.append({'pixel_threshold':threshold,'unique_complete_source_axis':complete})
            if complete:break
        result['source_only_attempts']=attempts;result['variant']=self.version
        return result
