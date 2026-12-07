"""Invented OCR lines verify generality and refusal of unsupported glyphs."""
from PIL import Image,ImageDraw,ImageFont
from backend.layout.cell_fields import reread

def image(lines):
    out=Image.new('RGB',(500,270),'white');draw=ImageDraw.Draw(out)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',27)
    for i,line in enumerate(lines):draw.text((30,20+i*45),line,font=font,fill='black')
    return out

def test_different_printed_room_code_is_read_without_a_source_answer_table():
    source=image(['TEST1001 (L)','AB204Q','Test Lecturer','9:00 AM - 10:00 AM'])
    result=reread(source,(0,0,*source.size),venue=True)
    assert result['location']['value']=='AB204Q'
    assert result['location']['readings']==['AB204Q','AB204Q']

def test_unreadable_room_and_unregistered_type_are_not_guessed():
    source=image(['TEST1001','(Z)','???','Test Lecturer'])
    assert reread(source,(0,0,*source.size),venue=True,session_type=True)=={}
