"""Check confidence lineage and shared evidence on the exposed 20 graph captures."""
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.models.event import CanonicalTimetable, FieldState
from backend.reconstruction.models import development_settings
from backend.research.integrity import file_sha256
from backend.research.spring2026_evidence import shared_page_input
from backend.research.spring2026_pre02 import documented_axes
from backend.research.stacked_grid_ocr import stacked_graph, PROFILE

HANDOVER = ROOT / 'outputs/Chapter56_Experiment_Handover'


def read(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def main():
    boundary = read(HANDOVER/'data_boundary.json')
    seal_file = HANDOVER/'field_binding_final/inference_seal.json'
    seal = read(seal_file)
    entries = seal['files']
    assert {entry['page'] for entry in entries} == set(boundary['pages']) and len(entries) == 20
    counts, frames = Counter(), []
    settings = development_settings(profile_id=PROFILE)
    for entry in entries:
        page = entry['page']
        file = HANDOVER/entry['path']
        assert file_sha256(file) == entry['sha256']
        capture = read(HANDOVER/f'extraction/captures/page_{page:03d}.json')
        packet = CanonicalTimetable.model_validate(capture['packet'])
        frame = shared_page_input(packet, capture['sidecar']['pages'][0], page_id=f'page_{page:03d}',
                                  split='development', image_path=HANDOVER/f'inputs/page_{page:03d}.png')
        frames.append({'page': page, 'shared_evidence_digest': frame['evidence_digest']})
        readings = read(file)['readings']
        readings['day_crops'] = {int(key): value for key, value in readings['day_crops'].items()}
        graph = stacked_graph(packet, readings, settings, body_confidence=True)
        for group in graph.groups:
            for field in ('course_name', 'location', 'day_of_week', 'start_time', 'end_time'):
                for node in group.domains[field]:
                    if node.state != FieldState.PRESENT:
                        continue
                    counts[field+'_present'] += 1
                    counts[field+'_with_confidence'] += node.confidence is not None
                    if field in {'course_name','location'}:
                        assert any(t.startswith('ocr-token:') for t in node.transformations)
    assert (counts['course_name_present'], counts['course_name_with_confidence']) == (217, 217)
    assert (counts['location_present'], counts['location_with_confidence']) == (171, 171)
    assert all(counts[field+'_with_confidence'] == 0 for field in ('day_of_week','start_time','end_time'))
    disjoint = defaultdict(set)
    private = ROOT/'data/private_review/Spring2026_team_final/Team_Confirmed_Annotations.jsonl'
    confirmations = read(HANDOVER/'Final_Research_Execution/team_annotations_manifest.json')
    assert file_sha256(private) == confirmations['private_artifacts'][private.relative_to(ROOT).as_posix()]
    records = [json.loads(line) for line in private.read_text(encoding='utf-8').splitlines()]
    assert len(records) == len({r['region_candidate_id'] for r in records}) == 1034
    for row in records:
        assert row['review_status'] == 'TEAM_CONFIRMED_PROPOSAL' and not row['formal_gold']
        disjoint[row['dependency_group']].add(row['proposed_partition'])
    assert len(disjoint) == 93 and all(len(sides) == 1 for sides in disjoint.values())
    result = {'scope': 'TECHNICAL_BINDING_ONLY', 'git_head': subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(),
              'counts': counts, 'common_sparse_frame_pages': frames, 'team_rows_preserved': len(records),
              'preserved_groups': len(disjoint), 'registry_size': len(documented_axes()), 'formal_released': False,
              'validation_or_test_predictions_accessed': 0, 'stacked_input_seal_sha256': file_sha256(seal_file)}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
