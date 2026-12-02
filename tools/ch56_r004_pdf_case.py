"""Replay the supplied two-page TAR UMT timetable through the local upload API."""

import argparse
from collections import Counter
from datetime import date, datetime, time, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.main import app


TERM = ('2026-11-02', '2026-12-20')
ZONE = 'Asia/Kuala_Lumpur'
SOURCE_SHA256 = '13113072a1b822bad26924e12b13e23b16a22af086846d1f7f8091a6f4d510f1'
# Visually transcribed from the dated week grid on PDF page 1. The course
# overview on page 2 is a second view, including undated replacement markers.
WEEK_CASES = (
    ('2026-11-24', '15:00', '17:00', 'replacement'),
    ('2026-11-24', '17:00', '19:00', 'normal'),
    ('2026-11-26', '10:00', '12:00', 'normal'),
    ('2026-11-26', '12:00', '13:00', 'replacement'),
    ('2026-11-26', '13:00', '14:00', 'replacement'),
    ('2026-11-26', '14:00', '16:00', 'replacement'),
)


def week_reference():
    zone = ZoneInfo(ZONE)
    result = []
    for day, starts, ends, status in WEEK_CASES:
        if not TERM[0] <= day <= TERM[1]:
            raise ValueError('The controlled reference is outside the semester')
        local_day = date.fromisoformat(day)
        bounds = [datetime.combine(local_day, time.fromisoformat(value), zone).astimezone(timezone.utc)
                  for value in (starts, ends)]
        if bounds[0] >= bounds[1] or any(value.astimezone(zone).date() != local_day for value in bounds):
            raise ValueError('Invalid source date or time conversion')
        result.append({'page': 1, 'local_date': day, 'start': starts, 'end': ends, 'status': status,
                       'replaces_source_date': '2026-11-28' if status == 'replacement' else None,
                       'utc_start': bounds[0].isoformat(), 'utc_end': bounds[1].isoformat()})
    return result


def compare(events, reference):
    expected = Counter((r['local_date'], r['start'], r['end']) for r in reference)
    observed = Counter()
    for event in events:
        content = event['revision']['content']
        observed[(content.get('date'), content.get('start_time'), content.get('end_time'))] += 1
    matched = sum((expected & observed).values())
    return {'reference_intervals': sum(expected.values()), 'candidate_intervals': len(events),
            'matched_date_start_end': matched, 'unmatched_reference': sum(expected.values()) - matched}


def replay(raw):
    trace, private = [], {}
    reference = week_reference()
    with TestClient(app) as client:
        def post(path, **kwargs):
            response = client.post(path, follow_redirects=False, **kwargs)
            content = response.json()
            trace.append({'route': path, 'status': response.status_code, 'response_bytes': len(response.content),
                          'cache_control': response.headers.get('cache-control')})
            private[path] = content
            return response, content

        resp, extraction = post('/api/extract?layout_profile=auto', content=raw, headers={
            'Content-Type': 'application/pdf', 'X-Filename': 'tarc.pdf'})
        if not resp.is_success:
            return {'trace': trace}, private
        packet = extraction['data']
        profile = extraction['layout_profile'] or 'm4-development-v1'
        sidecar = {'layout_evidence': extraction['layout_evidence']} if extraction['layout_profile'] else {}
        resp, result = post('/api/reconstruct', json={'packet': packet, 'decoder_mode': 'constrained',
                                                     'profile': profile, 'context': {}, **sidecar})
        events, policy_count = [], None
        if resp.is_success:
            # Keep the original JSON serialization embedded in the assessment request.
            body = ('{"source_packet":' + json.dumps(packet) + ',"reconstruction":' + resp.text +
                    ',"decoder_mode":"constrained","reconstruction_context":{},'
                    '"policy_profile":"m5-source-review-v1"}')
            resp, policy = post('/api/policy/assess', content=body, headers={'Content-Type': 'application/json'})
            if resp.is_success:
                policy_count = dict(Counter(row['decision'] for row in policy['decisions']))
            output = result['canonical_output']
            if output:
                events = output['packet']['events'] + output['unresolved_candidates']
                packet = {**output['packet'], 'events': events}
        bundle = {'packet': packet, 'reconstruction_status': (result.get('canonical_output') or {}).get('status',
                                                                                                         'NOT_PROVIDED')}
        # The PDF does not authorise any calendar write. Capture the actual read-only response.
        resp, eligibility = post('/api/calendar/v1/eligibility', json=bundle)
        resp, preview = post('/api/calendar/v1/preview', json={'bundle': bundle})
        return {
            'trace': trace, 'source_route': extraction['data']['source']['route'],
            'layout_profile': extraction['layout_profile'], 'reconstruction_profile': profile,
            'evidence_spans': len(extraction['data']['evidence']),
            'extraction_events': len(extraction['data']['events']),
            'reconstruction_status': bundle['reconstruction_status'],
            'source_temporal_comparison': compare(events, reference),
            'policy_decisions': policy_count, 'eligibility_rows': len(eligibility.get('events', [])),
            'preview_operations': dict(Counter(op['action'] for op in preview.get('preview', {}).get('operations', []))),
            'write_authorized': preview.get('write_authorized'),
        }, private


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--private-raw', type=Path, required=True)
    args = parser.parse_args()
    raw = args.pdf.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        parser.error('The hand-transcribed reference applies only to the supplied tarc.pdf')
    report, private = replay(raw)
    report.update(source_sha256=SOURCE_SHA256, source_pages=2, semester=TERM, timezone=ZONE,
                  scope='R004_SUPPLEMENTARY_CONTROLLED_PDF_UPLOAD', institution_retrieval_exercised=False,
                  production_calendar_mutation_exercised=False, source_reference=week_reference(),
                  git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip())
    for path, value in ((args.private_raw, private), (args.summary, report)):
        with path.open('x', encoding='utf-8') as file:
            json.dump(value, file, indent=2, ensure_ascii=False)
            file.write('\n')
    print(json.dumps(report['trace'], ensure_ascii=False))


if __name__ == '__main__':
    main()
