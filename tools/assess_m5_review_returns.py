"""Verify actual M5 returns and compute the registered schedule-level summaries."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.prepare_m5_outstanding_reviews import (
    OUT, PACK, PHASE3, PHASE4, csv_rows, read, scoring_input_digests, sha, write_json,
)
from tools.research_final_human_analysis import rating_statistics


LABELS = {'SUPPORTED', 'CONTRADICTED', 'UNVERIFIABLE'}
TEAM_ROLES = {'hs', 'kq', 'yonghansiang', 'lohkherqin', 'hansiang', 'kherqin'}


def attest(directory, role, expected):
    row, = csv_rows(directory / 'Role_Eligibility.csv')
    if row['role'] != role or row['assignment_digest'] != expected:
        raise ValueError(f'WRONG_FROZEN_ASSIGNMENT: {role}')
    identity = re.sub(r'[^\w]', '', row['actual_reviewer'].casefold())
    if not identity or identity in TEAM_ROLES or row['eligibility_statement_confirmed_yes'].strip().lower() != 'yes':
        raise ValueError(f'ELIGIBLE_ACTUAL_REVIEWER_REQUIRED: {role}')
    when = date.fromisoformat(row['review_date_iso'])
    return identity, when


def analyse_claims(returned, units, occurrences):
    if returned is None:
        return {'status': 'PENDING_ACTUAL_INDEPENDENT_REVIEW', 'filled': 0, 'required': len(units)}
    answers = csv_rows(returned / 'Claim_Checks.csv')
    source = {row['review_unit_id']: row for row in units}
    labels = {}
    seen = set()
    for item in answers:
        key = item['review_unit_id']
        if key in seen or key not in source or any(
            source[key][name] != item[name] for name in ('case_id', 'semantic_type', 'value')
        ):
            raise ValueError('CLAIM_UNIT_DUPLICATED_OR_CHANGED')
        seen.add(key)
        label = item['actual_label'].strip().upper()
        if not label:
            continue
        if label not in LABELS:
            raise ValueError('UNRECOGNISED_CLAIM_LABEL')
        labels[key] = label
    counts = Counter(labels.values())
    pending = sorted(
        item['review_unit_id'] for item in answers
        if item['review_unit_id'] in labels
        and labels[item['review_unit_id']] != source[item['review_unit_id']]['suggested_label']
        and not item['adjudication'].strip()
    )
    report = {'filled': len(labels), 'required': len(units), 'actual_label_counts': dict(counts),
              'differences_needing_documented_resolution': pending}
    if len(labels) != len(units):
        return {**report, 'status': 'INCOMPLETE_INDEPENDENT_REVIEW'}
    if pending:
        return {**report, 'status': 'RECORDED_LABELS_PENDING_DISAGREEMENT_RESOLUTION'}
    groups = defaultdict(set)
    for occurrence in occurrences:
        key = occurrence['review_unit_id']
        case, condition = occurrence['case_id'], occurrence['condition']
        if source[key]['case_id'] != case:
            raise ValueError('FROZEN_OCCURRENCE_MOVED_BETWEEN_CASES')
        groups[case, condition].add(key)
    results = []
    for (case, condition), ids in sorted(groups.items()):
        fact = Counter(labels[k] for k in ids)
        critical = [k for k in ids if
                    source[k]['semantic_type'].split(':')[0] in {
                        'critical_recommendation_window', 'occupied_interval', 'earliest_latest_observed',
                    } and labels[k] != 'SUPPORTED']
        results.append({'case_id': case, 'condition': condition, 'unique_units': len(ids),
                        'FC': fact.get('SUPPORTED', 0) / len(ids), 'labels': dict(fact),
                        'critical_failures': sorted(critical)})
    primary = [row for row in results if row['condition'] == 'AI']
    if len(primary) != 20:
        raise ValueError('FROZEN_PRIMARY_CLAIM_FRAME_CHANGED')
    return {
        **report, 'status': 'COMPLETE_ACTUAL_CHECKER_LABELS',
        'AI_schedules_with_FC_at_least_095': sum(r['FC'] >= .95 for r in primary),
        'AI_critical_failures': sum(len(r['critical_failures']) for r in primary),
        'case_and_condition': results,
    }


def analyse_ratings(returns, definition, conditions):
    scores = defaultdict(lambda: defaultdict(dict))
    counts = {}
    guesses = Counter()
    raw_scores = []
    for role in ('R1', 'R2'):
        counts[role] = 0
        directory = returns[role]
        if directory is None:
            continue
        expected = {tuple(row) for row in definition[role]['expected_rows']}
        seen = set()
        for row in csv_rows(directory / 'Ratings.csv'):
            case, label = row['case_id'], row['output_label']
            key = (case, label)
            if key not in expected or key in seen or row['file'] != f'Case_{case}_{label}.html':
                raise ValueError(f'MASKED_RATING_ROW_DUPLICATED_OR_CHANGED: {role}')
            seen.add(key)
            rating = row['usefulness_1_to_5'].strip()
            if not rating:
                continue
            if rating not in '12345' or len(rating) != 1:
                raise ValueError(f'INVALID_USEFULNESS_CATEGORY: {role}')
            condition = conditions[key]
            scores[case][condition][role] = int(rating)
            counts[role] += 1
            guess = row['condition_guess'].strip()
            confidence = row['guess_confidence_1_to_5'].strip()
            if confidence and (confidence not in '12345' or len(confidence) != 1):
                raise ValueError(f'INVALID_GUESS_CONFIDENCE: {role}')
            guesses[role, condition, guess.casefold() or 'missing'] += 1
            raw_scores.append({'role': role, 'case_id': case, 'condition': condition,
                               'score': int(rating), 'reason': row['reason'],
                               'guess': guess or None, 'guess_confidence': int(confidence) if confidence else None})
    return {**rating_statistics(scores), 'actual_scores_per_role': counts,
            'raw_masked_rating_rows': raw_scores,
            'recognisability': [{'role': role, 'condition': condition, 'guess': guess, 'count': n}
                                for (role, condition, guess), n in guesses.items()]}


def assess(returns):
    binding = read(OUT / 'm5_review_binding.json')
    if scoring_input_digests() != binding['scoring_inputs']:
        raise ValueError('FROZEN_SCORING_BINDING_CHANGED')
    assignment = binding['manifest']
    identities = []
    for role, directory in returns.items():
        archive = {'CHECKER': 'Claim_Checker', 'R1': 'Usefulness_R1', 'R2': 'Usefulness_R2'}[role]
        if sha(PACK / f'{archive}.zip') != binding['zip_sha256'][role]:
            raise ValueError('FROZEN_OUTBOUND_REVIEW_ARCHIVE_CHANGED')
        if directory is not None:
            expected = assignment['checker_digest'] if role == 'CHECKER' else assignment['raters'][role]['assignment_digest']
            identity, _ = attest(directory, role, expected)
            identities.append(identity)
    if len(set(identities)) != len(identities):
        raise ValueError('CLAIM_CHECKER_AND_TWO_USEFULNESS_RATERS_MUST_BE_DISTINCT')
    units = csv_rows(PHASE4 / 'Unique_Claim_Review.csv')
    occurrences = csv_rows(PHASE4 / 'Occurrence_Map.csv')
    if len(units) != binding['claim_units'] or len(occurrences) != binding['mapped_occurrences']:
        raise ValueError('FROZEN_CLAIM_SCOPE_CHANGED')
    key = {(r['masked_id'], r['label']): r['condition']
           for r in csv_rows(PHASE3 / 'condition_key_researcher_only.csv')}
    results = analyse_claims(returns['CHECKER'], units, occurrences)
    ratings = analyse_ratings(returns, assignment['raters'], key)
    cases = binding['exact_objective_precheck']
    feasible = sum(r['feasible'] for r in cases)
    return {
        'scope': binding['scope'], 'new_formal_H4_release': False,
        'reviewer_basis': 'Actual submitted records, with separate eligibility declarations. The owner verifies reviewer identity and independence.',
        'claims': results, 'ratings': ratings,
        'machine': {'schedules': len(cases), 'feasible': feasible,
                    'validated_recommendation_schedules': sum(r['validated_actionable_windows'] > 0 for r in cases),
                    'no_window_denominator': len(cases) - feasible,
                    'no_window_correctness': None if feasible == len(cases) else 'REQUIRES_CASE_ASSESSMENT'},
        'verdict_boundary': 'M5 adds independent human evidence about the exact reused Phase 3 outputs only. Preserve the original registered R005 result, and its structurally unavailable no-window endpoint.',
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--checker', type=Path)
    cli.add_argument('--rater1', type=Path)
    cli.add_argument('--rater2', type=Path)
    cli.add_argument('--output', type=Path)
    args = cli.parse_args()
    returns = {'CHECKER': args.checker, 'R1': args.rater1, 'R2': args.rater2}
    result = assess(returns)
    if any(returns.values()):
        if args.output is None or not args.output.resolve().is_relative_to(OUT.resolve()):
            cli.error('Store actual assessment inside the private Formal_Research_Closure_20261202 directory.')
        write_json(args.output, result)
    print(result['claims']['status'], result['ratings']['status'], result['machine'])


if __name__ == '__main__':
    main()
