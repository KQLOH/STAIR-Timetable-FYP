from backend.research.spring2026_evidence import refresh_exact_line_support, corroborate_line_text, corroborate_spatial_words
from backend.research.spring2026_evidence import apply_native_glyph_support


def fixture(alternative='Hybrid-Ideology', confidence=.91):
    region={'bbox':[1,2,3,4], 'raw':'Hybrid-Ideology', 'ocr_words':[
        {'text':'Hybrid-Ideology','confidence':.17,'line':[1,1,1],'tile_x':0}]}
    diagnostic={'bbox':[1,2,3,4],'original':region['raw'],'lines':[
        {'original':region['raw'],'alternatives':[{'psm':7,'text':alternative,
         'tokens':[{'text':alternative,'confidence':confidence}]}]}]}
    return region,diagnostic


def test_native_confidence_requires_identical_source_text_and_preserves_input():
    region, diagnostic=fixture()
    updated=refresh_exact_line_support(region,diagnostic)
    assert updated['ocr_words'][0]['confidence']==.91
    assert region['ocr_words'][0]['confidence']==.17
    assert updated['raw']==region['raw']
    assert updated['line_support_acquisition']['changes'][0]['old_confidences']==[.17]


def test_different_text_and_still_weak_readings_cannot_clear_support_gate():
    for alternative, confidence in [('Hybrid-Ideoiogy',.99),('Hybrid-Ideology',.49)]:
        region, diagnostic=fixture(alternative,confidence)
        updated=refresh_exact_line_support(region,diagnostic)
        assert updated['ocr_words'][0]['confidence']==.17
        assert not updated['line_support_acquisition']['changes']


def test_two_modes_can_supply_new_text_without_reference_and_retain_alignment():
    region, diagnostic=fixture('Hybrid-Ideology',.91)
    region.update(raw='Hybrid-Ideoiogy',course='Hybrid-Ideoiogy',venue=None)
    region['ocr_words'][0]['text']=region['raw']
    diagnostic.update(original=region['raw'])
    line=diagnostic['lines'][0];line['original']=region['raw']
    line['alternatives'].append({**line['alternatives'][0],'psm':13})
    updated=corroborate_line_text(region,diagnostic)
    assert updated['raw']=='Hybrid-Ideology'
    assert updated['course']==updated['raw']
    assert updated['ocr_words'][0]['geometry_origin']=='retained-source-token-alignment'
    assert region['raw']=='Hybrid-Ideoiogy'
    line['alternatives'][1]['text']='Hybrid-Ideoiogy'
    assert corroborate_line_text(region,diagnostic)['raw']==region['raw']


def test_spatial_word_support_does_not_discard_valid_word_with_noisy_context():
    region={'bbox':[1,2,3,4],'raw':'Mechanics |','course':'Mechanics |','venue':None,
            'ocr_words':[{'text':'Mechanics','confidence':.96,'line':[1,1,1],'tile_x':10,'tile_y':20},
                         {'text':'|','confidence':.95,'line':[1,1,1],'tile_x':100,'tile_y':20}]}
    words=[{'text':'Mechanics','x':10,'y':10,'width':80,'height':20},
           {'text':'I','x':100,'y':10,'width':5,'height':20}]
    windows={'lines':[{'words':words}]}
    context=[{'original':'Mechanics |','alternatives':[{'psm':13,'tokens':[
        {'text':'‘Mechanics','confidence':.4},{'text':'I','confidence':.8}]}]}]
    updated=corroborate_spatial_words(region,windows,[],context)
    assert updated['raw']=='Mechanics I'
    assert updated['ocr_words'][0]['confidence']==.96
    assert updated['ocr_words'][1]['confidence']==.8
    assert region['raw']=='Mechanics |'
    # A high-confidence alternative that disagrees with Windows cannot replace it.
    context[0]['alternatives'][0]['tokens'][1]['text']='1'
    assert corroborate_spatial_words(region,windows,[],context)['raw']==region['raw']


def test_spatial_word_support_rejects_split_lines_and_weak_readings():
    region={'bbox':[1,2,3,4],'raw':'Lab-l','course':'Lab-l','venue':None,
            'ocr_words':[{'text':'Lab-l','confidence':.3,'line':[1,1,1],'tile_x':10,'tile_y':20}]}
    word={'text':'Lab-I','x':10,'y':10,'width':80,'height':20}
    readings=[{'windows_word':word,'alternatives':[{'psm':7,'tokens':[{'text':'Lab-I','confidence':.49}]}]}]
    assert corroborate_spatial_words(region,{'lines':[{'words':[word]}]},readings,[])['raw']=='Lab-l'
    readings[0]['alternatives'][0]['tokens'][0]['confidence']=.9
    split={'lines':[{'words':[word,{**word,'text':'extra','x':95}]}]}
    assert corroborate_spatial_words(region,split,readings,[])['raw']=='Lab-l'


def test_character_composition_requires_native_support_and_changed_glyph_shape():
    region={'bbox':[1,2,3,4],'raw':'0-3','course':'0-3','venue':None,
            'ocr_words':[{'text':'0-3','confidence':.9,'line':[1,1,1],'tile_x':10,'tile_y':20}]}
    row={'supported':True,'word':{'text':'0-3','x':10,'y':10,'width':50,'height':20},
         'composed':'O-3','glyphs':[{'native':{'text':c,'confidence':.84},
          'changed':i==0,'shape_supported':True} for i,c in enumerate('O-3')]}
    updated=apply_native_glyph_support(region,[row])
    assert updated['raw']=='O-3' and updated['ocr_words'][0]['confidence']==.84
    row['glyphs'][0]['shape_supported']=False
    assert apply_native_glyph_support(region,[row])['raw']=='0-3'
    row['glyphs'][0]['shape_supported']=True
    row['glyphs'][0]['native']['confidence']=.49
    assert apply_native_glyph_support(region,[row])['raw']=='0-3'


def test_glyph_shape_matching_distinguishes_letter_and_digit_without_forcing_letter():
    from pathlib import Path
    import pytest
    from PIL import Image, ImageDraw, ImageFont
    from tools.spring2026_glyph_evidence import trim, rank, templates
    font=Path('C:/Windows/Fonts/arialbd.ttf')
    if not font.exists():pytest.skip('Windows source font is not installed')
    prototypes=templates(font,[35])
    for character in ('0','O'):
        image=Image.new('L',(80,80),255)
        ImageDraw.Draw(image).text((10,0),character,font=ImageFont.truetype(str(font),35),fill=0)
        assert rank(trim(image),prototypes)[0]['character']==character
