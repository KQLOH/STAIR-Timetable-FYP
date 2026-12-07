"""Invented source fixtures for existing legend and replacement-date semantics."""
from PIL import Image,ImageDraw
from backend.services.class_status import colour_status
from backend.layout.block_capture import detect_regions
from backend.layout.block_grid import reconstruct_blocks
from backend.services.event_adapter import adapt_tarumt_response
from backend.services.timetable_parser import parse_intranet_response
from tests.fixtures import timetable_html
from tests.s2b_fixtures import packet

def key(rgb):
    r,g,b=(v//8 for v in rgb)
    return 1+r*1024+g*32+b

def test_existing_legend_three_colours_and_unknown():
    assert colour_status((174,164,52))=='replacement'
    assert colour_status((70,133,77))=='normal'
    assert colour_status((166,49,52))=='clashed_or_public_holiday'
    assert colour_status((255,255,255)) is None

def test_yellow_and_red_do_not_merge_into_one_dominant_red_bucket():
    image=Image.new('RGB',(500,240),'white');draw=ImageDraw.Draw(image)
    draw.rectangle((25,30,220,210),fill='#aea434');draw.rectangle((250,30,450,210),fill='#a63134')
    regions,*_=detect_regions(image,'invented',1)
    assert len(regions)==2
    def status(region):
        n=region.pixel_color_key-1
        return colour_status(((n//1024)*8,((n//32)%32)*8,(n%32)*8))
    assert {status(r) for r in regions}=={'replacement','clashed_or_public_holiday'}

def test_html_yellow_keeps_row_date_not_original_replaced_date():
    source=timetable_html(style='background-color:#aea434',header='Tue 2033-02-08',visible='TEST1001 (L) 9:00 AM - 11:00 AM (Replaced class for 2033-02-05)')
    event=adapt_tarumt_response(parse_intranet_response(source)).events[0]
    assert str(event.revision.content.date)=='2033-02-08'
    assert event.revision.content.source_class_status=='replacement'

def test_coloured_reader_uses_current_header_date_and_yellow_status():
    p,s=packet([dict(code='QA1701',kind='L',name='Replaced class for 2033-02-05',start=9,end=11,row=0,col=1,span=2)])
    page=s.pages[0];region=page.regions[0].model_copy(update={'pixel_color_key':key((174,164,52))})
    s=s.model_copy(update={'pages':(page.model_copy(update={'regions':(region,)}),)})
    result,graph,_=reconstruct_blocks(p,s)
    groups=graph.groups
    assert {n.value for g in groups for n in g.domains['date'] if n.value is not None}=={'2033-02-07'}
    output=result['canonical_output']
    events=output['packet']['events']+output['unresolved_candidates']
    assert len(events)==1
    assert events[0]['revision']['content']['date']=='2033-02-07'
    assert events[0]['revision']['content']['source_class_status']=='replacement'
    details=output['layout']['regions']
    assert details[0]['source_class_status']=='replacement'
    assert 'RED_REGION_REQUIRES_CLASH_OR_HOLIDAY_REVIEW' not in details[0]['issues']
