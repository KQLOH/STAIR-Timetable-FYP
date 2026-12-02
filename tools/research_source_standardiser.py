"""Shared source-only representation intervention, not a candidate generator.

Only exact source code + explicit subgroup associations are expanded. All
original bytes remain recoverable; raw clocks/spans/lecturers are untouched.
The development runner only admits the two prospectively excluded probe pages.
"""
from html import escape
from html.parser import HTMLParser
from hashlib import sha256
from pathlib import Path
import json,sys


def digest(raw):return sha256(raw).hexdigest()


class CodeEnds(HTMLParser):
    def __init__(self,text):
        super().__init__(convert_charrefs=False)
        self.text=text;self.lines=[0];self.stack=[];self.ends=[]
        self.lines += [i+1 for i,c in enumerate(text) if c=='\n']
    def handle_starttag(self,tag,attrs):
        if tag in {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}:return
        attrs=dict(attrs);self.stack.append((tag,tag=='span' and 'code' in attrs.get('class','').split()))
    def handle_startendtag(self,tag,attrs):pass
    def handle_endtag(self,tag):
        if not self.stack or self.stack[-1][0]!=tag:raise ValueError('SOURCE_TAG_NESTING_NOT_SUPPORTED')
        _,iscode=self.stack.pop()
        if iscode:
            line,col=self.getpos();offset=self.lines[line-1]+col
            end=self.text.find('>',offset)
            if end<0:raise ValueError('SOURCE_TAG_END_MISSING')
            self.ends.append(end+1)


def standardise(raw):
    from bs4 import BeautifulSoup,NavigableString
    text=raw.decode('utf-8');soup=BeautifulSoup(text,'html.parser');legend={}
    for index,item in enumerate(soup.select('.courses .course')):
        code=item.select_one('.cc');group=item.select_one('.grp2')
        if code is None:continue
        key=(code.get_text(' ',strip=True),group.get_text(' ',strip=True) if group else '')
        title=''.join(str(x) for x in item.children if isinstance(x,NavigableString)).strip(' -\r\n\t')
        legend.setdefault(key,[]).append({'literal':title,'selector':f'.courses .course[{index}]'})
    parser=CodeEnds(text);parser.feed(text);parser.close()
    codes=soup.select('.blk .code')
    if len(codes)!=len(parser.ends):raise ValueError('SOURCE_CODE_LOCATION_NOT_UNIQUE')
    patches=[];associations=[]
    for index,(code,offset) in enumerate(zip(codes,parser.ends,strict=True)):
        literal=''.join(str(x) for x in code.children if isinstance(x,NavigableString)).strip()
        group=code.select_one('.grp');qualifier=group.get_text(' ',strip=True).strip(' -') if group else ''
        matches=legend.get((literal,qualifier),[])
        record={'source_selector':f'.blk .code[{index}]','original_code':literal,'explicit_group':qualifier,
                'mapping_status':'UNRESOLVED','reason':'NO_UNIQUE_NONEMPTY_SOURCE_LEGEND'}
        if len(matches)==1 and matches[0]['literal']:
            match=matches[0]
            insertion=f'<span class="stair-source-title" data-source-association="{index}"> — {escape(match["literal"])}</span>'
            patches.append({'source_character_offset':offset,'inserted_text':insertion})
            record.update(mapping_status='EXACT_SOURCE_ASSOCIATION',literal_expansion=match['literal'],legend_selector=match['selector'])
            record.pop('reason')
        associations.append(record)
    derived=text
    for patch in reversed(patches):
        at=patch['source_character_offset'];derived=derived[:at]+patch['inserted_text']+derived[at:]
    result=derived.encode('utf-8')
    ledger={'version':'shared-source-literal-expansion-v1','raw_sha256':digest(raw),'derived_sha256':digest(result),
            'offset_basis':'Unicode character offsets in original UTF-8 document','patches':patches,'associations':associations,
            'temporal_interpretation':'NONE; all source clock strings, spans and ambiguity retained',
            'prohibited_inputs_used':False,'typed_event_or_candidate_answers_emitted':False}
    assert restore(result,ledger)==raw
    return result,ledger


def restore(derived,ledger):
    if digest(derived)!=ledger['derived_sha256']:raise ValueError('DERIVED_HASH_MISMATCH')
    text=derived.decode('utf-8');shift=0;locations=[]
    for p in ledger['patches']:
        locations.append((p['source_character_offset']+shift,p['inserted_text']));shift+=len(p['inserted_text'])
    for at,value in reversed(locations):
        if text[at:at+len(value)]!=value:raise ValueError('PATCH_CONTENT_MISMATCH')
        text=text[:at]+text[at+len(value):]
    raw=text.encode('utf-8')
    if digest(raw)!=ledger['raw_sha256']:raise ValueError('RESTORED_SOURCE_HASH_MISMATCH')
    return raw


def run_development():
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from tools.research_prospective_execute import OUT,PRIVATE,read,save,ref
    agreement=read(OUT/'Confirmed_Amendment_Agreement.json')
    assert agreement['standardiser_implementation_scope']=='Designated two-page development group and invented schema fixtures only.'
    assert digest((root/agreement['amendment']['path']).read_bytes())==agreement['amendment']['sha256']
    folder=PRIVATE/'standardiser_development';output=PRIVATE/'standardiser_derived';output.mkdir(exist_ok=True)
    expected={'FA26-BCS-A','FA26-BCS-B'}
    assert {p.stem for p in folder.glob('*.html')}==expected
    records=[]
    from bs4 import BeautifulSoup
    for name in sorted(expected):
        source=folder/(name+'.html');raw=source.read_bytes();derived,ledger=standardise(raw)
        target=output/(name+'.html');target.write_bytes(derived);save(output/(name+'.ledger.json'),ledger)
        # Remove only the injected nodes and compare the complete original DOM.
        before=BeautifulSoup(raw,'html.parser');after=BeautifulSoup(derived,'html.parser')
        for added in after.select('.stair-source-title'):added.decompose()
        assert str(before)==str(after)
        records.append({'source':ref(source),'derived':ref(target),'ledger':ref(output/(name+'.ledger.json')),
            'associations':len(ledger['associations']),'expanded':len(ledger['patches']),
            'unresolved':sum(a['mapping_status']=='UNRESOLVED' for a in ledger['associations']),
            'exact_byte_reversibility':True,'original_dom_preserved':True})
    save(OUT/'Standardiser_Development_Results.json',{'code':ref(Path(__file__)),'agreement':ref(OUT/'Confirmed_Amendment_Agreement.json'),
         'records':records,'candidate_test_sources_read':0,'candidate_predictions_generated':0,
         'baseline_evidence_contract':'All methods receive identical raw/derived source artifact in each paired condition; no privileged sidecar or source-first Gold.',
         'interface_status':'HTML artifact implemented; frozen image/candidate ingestion and new-source release not yet certified. No performance or compatibility claim.',
         'core_methods_changed':False})
    print(json.dumps(records,indent=2))


if __name__=='__main__':run_development()
