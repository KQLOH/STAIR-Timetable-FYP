"""The release-bound COMSATS development exception for two unknown venues."""

from collections import defaultdict
import json


POLICY_VERSION = 'spring2026-two-unknown-venues-v1'
SESSION_IDS = {
    'DEV-012-01': 'cui-sp26-13cb3fe7b5854c6b55c98c8386ea0fc94e2b2d542da4661a5b9d58d7755b5388',
    'DEV-012-02': 'cui-sp26-4463caa898dddb253b7a69461c77115fdb09454623c0c7617495dad4ec4e659f',
}


def validate_policy(record):
    if (record.get('schema_version') != POLICY_VERSION or record.get('partition') != 'development'
            or record.get('field') != 'location' or record.get('sessions') != SESSION_IDS
            or record.get('rule') != 'SKIP_UNKNOWN_REFERENCE_LOCATION_ONLY'):
        raise ValueError('Expected the two exact development-only unknown-location exceptions')


def bind_matcher(matcher, reference_ids, field='location'):
    """Keep strict behavior outside the opt-in record-level exception."""
    def evaluate(predictions, references, mandatory, conditional):
        if field not in conditional or field in mandatory or len(reference_ids) != 2:
            raise ValueError('The two unknown venues must be a conditional field')
        masked = {r['id'] for r in references if r['fields'].get(field) == {'state': 'UNKNOWN', 'value': None}}
        if masked != set(reference_ids):
            raise ValueError('Only the two authorised references may have an unknown venue')

        # This shape is used only for the original matcher's input validation and
        # supporting-field assignment. Exact edges are rebuilt against the true
        # states. Remove the temporary absence from the venue diagnostics below.
        diagnostic_refs = [
            {**r, 'fields': {**r['fields'], field: {'state': 'SOURCE_ABSENT', 'value': None}}}
            if r['id'] in masked else r for r in references
        ]
        result = matcher.evaluate(predictions, diagnostic_refs, mandatory, conditional)
        fields = (*mandatory, *conditional)
        def material(row):
            values = row.get('fields')
            return values if isinstance(values, dict) else {}
        refs_by_scope = defaultdict(list)
        for ref in references:
            refs_by_scope[json.dumps(ref['scope'], sort_keys=True, ensure_ascii=False)].append(ref)
        exact_pairs = []
        for refs in refs_by_scope.values():
            preds = [p for p in predictions if matcher.equal(p.get('scope'), refs[0]['scope'])]
            edges = {}
            for pred in preds:
                values = material(pred)
                if (pred.get('invalid') is True or set(values) - set(fields)
                        or not all(matcher.present(values.get(name)) for name in mandatory)):
                    continue
                for ref in refs:
                    if all(
                        (name == field and ref['id'] in masked)
                        or (matcher.equal(values.get(name), ref['fields'][name]['value'])
                            if ref['fields'][name]['state'] == 'PRESENT' else not matcher.present(values.get(name)))
                        for name in fields
                    ):
                        edges[pred['id'], ref['id']] = 1
            exact_pairs.extend(matcher.maximum_weight_pairs(preds, refs, edges))
        exact_pairs.sort()
        by_id = {r['id']: r for r in predictions}
        location = result['field_metrics'][field]
        for pid, rid in result['supporting_field_pairs']:
            if rid in masked:
                location['source_absence_cases'] -= 1
                key = 'fp' if matcher.present(material(by_id[pid]).get(field)) else 'correct_absence'
                location[key] -= 1
        location.update(matcher.rates(location['tp'], location['fp'], location['fn']))
        location['paired_source_absence_accuracy'] = (
            location['correct_absence'] / location['source_absence_cases'] if location['source_absence_cases'] else None)
        location['unscored_unknown_references'] = len(masked)
        matched = len(exact_pairs)
        result.update(
            exact_event=matcher.rates(matched, len(predictions) - matched, len(references) - matched),
            exact_pairs=exact_pairs,
            unmatched_exact_prediction_ids=sorted(by_id.keys() - {pid for pid, _ in exact_pairs}),
            unmatched_exact_reference_ids=sorted({r['id'] for r in references} - {rid for _, rid in exact_pairs}),
            unknown_venue_exact_match_exceptions=sorted(masked),
        )
        return result
    return evaluate
