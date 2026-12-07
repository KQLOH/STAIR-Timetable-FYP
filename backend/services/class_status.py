"""Existing timetable legend semantics; colour is never calendar authority."""
from colorsys import rgb_to_hsv
import re

LABELS={'normal':'Normal Class','replacement':'Replacement Class','clashed_or_public_holiday':'Clashed Class / Class on Public Holiday'}

def colour_status(rgb):
    h,s,v=rgb_to_hsv(*(c/255 for c in rgb));h*=360
    if s<.2 or v<.15:return None
    if h<=20 or h>=340:return 'clashed_or_public_holiday'
    if 35<=h<=75:return 'replacement'
    if 85<=h<=160:return 'normal'
    return None

def replaced_dates(text):
    return tuple(re.findall(r'\breplaced\s+class\s+for\s+(\d{4}-\d{2}-\d{2})',text,re.I))
