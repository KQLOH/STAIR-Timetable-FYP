"""Compile independently authored source-calendar cases into PRE-02 states."""

import argparse
from datetime import timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from backend.calendar.models import CalendarPayload, Entry
from backend.models.event import stable_session_key
from backend.reconstruction.models import digest
from backend.research.integrity import file_sha256, safe_path
from backend.research.spring2026_release import FileEvidence


VERSION = 'spring2026-independent-source-oracle-v1'
PROVENANCE_FIELDS = {'candidate_id', 'revision_id', 'revision_digest', 'mapping_evidence',
                     'source_document_id', 'source_content_sha256'}
AUTHORITY_ROLES = {'edition_effective_interval', 'timezone', 'class_exceptions', 'independent_reference'}
STATE_FIELDS = set(CalendarPayload.model_fields) - PROVENANCE_FIELDS


def snapshot_state(entries):
    entries = [Entry.model_validate(entry) for entry in entries]
    if len({e.entry_id for e in entries}) != len(entries):
        raise ValueError('Initial snapshot contains duplicate entry IDs')
    return {entry.entry_id: (entry.payload.stable_key,
                             digest(entry.payload.model_dump(mode='json', exclude=PROVENANCE_FIELDS)))
            for entry in entries}


def compile_oracle(evidence_root, source_cases):
    """Use authored occurrences and dispositions, with no decoder, mapper or calendar plan."""
    source_cases.verify(evidence_root)
    document = json.loads(safe_path(evidence_root, source_cases.path).read_bytes())
    if document['schema_version'] != VERSION or document['basis'] != 'INDEPENDENT_SOURCE_REFERENCE':
        raise ValueError('A versioned independent source reference is required')
    evidence = {key: FileEvidence.model_validate(value) for key, value in document['evidence'].items()}
    for item in evidence.values():
        item.verify(evidence_root)
    if len({item.sha256 for item in evidence.values()}) < 2:
        raise ValueError('Source authority and independent reference evidence are both required')
    snapshots, rows, references = {}, [], {}
    for page in document['pages']:
        page_id = page['page_id']
        authority = page['authority']
        if page_id in snapshots or set(authority) != AUTHORITY_ROLES or not set(authority.values()) <= evidence.keys():
            raise ValueError('Every page needs separately identified source and independent reference authority')
        if evidence[authority['independent_reference']].sha256 in {
            evidence[authority[key]].sha256 for key in AUTHORITY_ROLES - {'independent_reference'}
        }:
            raise ValueError('The independently authored decisions need their own evidence record')
        initial = snapshot_state(page['initial_snapshot'])
        snapshots[page_id] = page['initial_snapshot']
        keys = set()
        for case in page['cases']:
            row_id = case['row_id']
            if row_id in references or not case['evidence_ids'] or not set(case['evidence_ids']) <= evidence.keys():
                raise ValueError('Each oracle case needs unique ID and source evidence')
            key, target = case['stable_key'], case['target']
            if not isinstance(key, str) or len(key) != 64 or any(c not in '0123456789abcdef' for c in key) or key in keys:
                raise ValueError('Each named oracle case needs a unique source session key on its page')
            keys.add(key)
            before = {entry: sha for entry, (stable, sha) in initial.items() if stable == key}
            after = before.copy()
            payload = case['expected_payload']
            if target == 'EVENT':
                if (set(payload or {}) != STATE_FIELDS or payload['stable_key'] != key or len(before) > 1
                        or not case['reference_event_id']):
                    raise ValueError('An expected event needs a complete, unambiguous reference state')
                # Use the public calendar payload schema only to validate/serialize authored values.
                validated = CalendarPayload.model_validate({
                    **payload, 'candidate_id': 'reference', 'revision_id': '00000000-0000-0000-0000-000000000000',
                    'revision_digest': '', 'mapping_evidence': [], 'source_document_id': 'reference',
                    'source_content_sha256': '',
                })
                zone = ZoneInfo(validated.source_timezone)
                if key != stable_session_key(validated.source_family_id, validated.timetable_id, validated.source_session_id):
                    raise ValueError('Expected event key must reflect the independently verified source identity')
                if any(o.end <= o.start or o.start.astimezone(zone).date() != o.source_local_date
                       for o in validated.occurrences):
                    raise ValueError('Expected occurrences need positive duration and the verified source-local date')
                utc_occurrences = tuple(o.model_copy(update={'start': o.start.astimezone(timezone.utc),
                                                             'end': o.end.astimezone(timezone.utc)})
                                        for o in validated.occurrences)
                validated = validated.model_copy(update={'occurrences': utc_occurrences})
                entry_id = next(iter(before), 'local-' + digest({'target': 'test:pre02-memory', 'stable_key': key}))
                after = {entry_id: digest(validated.model_dump(mode='json', exclude=PROVENANCE_FIELDS))}
            elif target != 'NO_ACTION' or payload is not None:
                raise ValueError('An independently specified no-action case must preserve its initial state')
            rows.append({'row_id': row_id, 'page_id': page_id, 'stable_key': key, 'target': target,
                         'initial_entries': before, 'expected_entries': after})
            references[row_id] = case['reference_event_id']
        remainder = {entry: sha for entry, (stable, sha) in initial.items() if stable not in keys}
        rows.append({'row_id': f'{page_id}:remainder', 'page_id': page_id, 'stable_key': None,
                     'target': 'NO_ACTION', 'initial_entries': remainder, 'expected_entries': remainder})
    if not snapshots or len({r['row_id'] for r in rows}) != len(rows):
        raise ValueError('Oracle must have a nonempty page frame and unique row IDs')
    return {'schema_version': VERSION, 'source_cases': source_cases.model_dump(),
            'gold_sha256': document['gold_sha256'], 'rows': rows, 'initial_snapshots': snapshots,
            'reference_event_ids': references}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-root', required=True, type=Path)
    parser.add_argument('--source-cases', required=True, help='Relative path under evidence root')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    source_cases = FileEvidence(path=args.source_cases, sha256=file_sha256(safe_path(args.evidence_root, args.source_cases)))
    oracle = compile_oracle(args.evidence_root, source_cases)
    with args.out.open('x', encoding='utf-8') as file:
        json.dump(oracle, file, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
