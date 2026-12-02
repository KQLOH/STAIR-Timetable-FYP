"""Additional native-source disagreement check; never a correction or write permit."""
import unicodedata

FIELDS=('course_name','location','session_type')
def literal(value):
    return ' '.join(unicodedata.normalize('NFC',str(value)).split())

def crosscheck(content, group):
    reasons=[];checked=[]
    for field in FIELDS:
        domain=group.domains.get(field,())
        values={literal(n.value) for n in domain if n.state=='PRESENT' and n.value is not None}
        if any(n.state in {'UNRESOLVED','CONFLICTING'} for n in domain) or len(values)>1:
            reasons.append('NATIVE_SOURCE_UNRESOLVED:'+field)
        elif values:
            checked.append(field)
            if content.get(field) is None or literal(content[field]) not in values:
                reasons.append('NATIVE_SOURCE_DISAGREEMENT:'+field)
    return {'additional_gate_passed':not reasons,'checked_fields':checked,'reason_codes':reasons,
            'calendar_authority':False,'values_changed':False,'reference_values_used':False}
