"""Independent reference geometry: invented HTML, no actual held-out sources."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from tools.research_final_source_gold import source_axis,parse_source
from bs4 import BeautifulSoup


class SourceReferenceTests(unittest.TestCase):
    def test_ambiguous_short_axis_refuses_reference_times(self):
        table=BeautifulSoup('<table><thead><th class="ptime"><div>8:30</div><div>9:00</div></th></thead></table>','html.parser')
        with self.assertRaisesRegex(ValueError,'NOT_UNIQUE'):source_axis(table)

    def test_full_source_axis_and_no_venue_to_session_type_guess(self):
        minutes=list(range(510,1231,30));fmt=lambda m:f'{(m//60-1)%12+1}:{m%60:02d}'
        head=''.join(f'<th class="ptime"><div>{fmt(a)}</div><div>{fmt(b)}</div></th>' for a,b in zip(minutes,minutes[1:]))
        body='<tr><td class="daycol">Mo</td><td colspan="2"><div class="blk"><span class="code">ABC1</span><span class="room">Lab-A</span></div></td>'+('<td></td>'*22)+'</tr>'
        text=f'<table class="grid"><thead>{head}</thead><tbody>{body}</tbody></table><div class="courses"><div class="course"><span class="cc">ABC1</span> - Invented Course</div></div>'
        with TemporaryDirectory() as folder:
            path=Path(folder)/'FA26-SYNTHETIC.html';path.write_text(text,encoding='utf-8');result=parse_source(path)
        row=result['rows'][0]
        self.assertEqual((row['start_time'],row['end_time']),('08:30','09:30'))
        self.assertEqual(row['course_name'],'Invented Course');self.assertEqual(row['venue'],'Lab-A')
        self.assertIsNone(row['session_type']);self.assertEqual(row['field_states']['session_type'],'SOURCE_ABSENT')
        self.assertEqual(row['actual_HS_checked'],'');self.assertFalse(result['structurally_complete_week'])
