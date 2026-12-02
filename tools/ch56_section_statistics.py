"""Export section-specific supporting statistics from preserved evidence."""

from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import random

from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter


ROOT = Path('outputs/Chapter56_Experiment_Handover')
ROBUSTNESS = ROOT / 'Section_Mapped_Robustness'
OUT = ROOT / 'Section_Mapped_Results'
PILOT = ROOT / 'rq4/per_schedule.csv'
TARC = Path('data/private_review/R004_tarc/api_raw.json')


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open('x', encoding='utf-8') as file:
        json.dump(data, file, indent=2)
        file.write('\n')


def csv_table(path, rows):
    with path.open('x', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def paired_pilot():
    records = defaultdict(dict)
    with PILOT.open(newline='', encoding='utf-8-sig') as file:
        for row in csv.DictReader(file):
            key, method = row['id'], row['condition']
            if method in records[key]:
                raise ValueError('Duplicate pilot condition')
            records[key][method] = row['raw_preferred'] == 'True'
    pairs = [(pair['baseline_prompt'], pair['ranked_prompt']) for pair in records.values()]
    if len(pairs) != 20:
        raise ValueError('Expected 20 already exposed paired pilot schedules')
    counts = Counter(pairs)
    deltas = [int(right) - int(left) for left, right in pairs]
    n = counts[False, True] + counts[True, False]
    lower = min(counts[False, True], counts[True, False])
    p = min(1, 2 * sum(comb(n, k) for k in range(lower + 1)) / 2**n)
    rng = random.Random(20261128)
    boot = sorted(sum(rng.choices(deltas, k=len(deltas))) / len(deltas) for _ in range(10000))
    return {'section': '5.3.2, 5.8 RQ4, 6.2 RO4', 'scope': 'paired exposed development prompt comparison',
            'schedules': len(pairs), 'baseline_matches': sum(left for left, _ in pairs),
            'ranked_matches': sum(right for _, right in pairs), 'gain': sum(deltas) / len(deltas),
            'neither': counts[False, False], 'both': counts[True, True],
            'ranked_only': counts[False, True], 'baseline_only': counts[True, False],
            'paired_bootstrap_95_descriptive': [boot[250], boot[9749]],
            'exact_mcnemar_p_two_sided_exploratory': p, 'seed': 20261128,
            'input_sha256': sha256(PILOT.read_bytes()).hexdigest()}


def tarc_failures():
    raw = read(TARC)
    reconstruction = raw['/api/reconstruct']['canonical_output']
    unresolved = reconstruction['unresolved_candidates']
    counts = {}
    for field in ('date', 'day_of_week', 'start_time', 'end_time', 'course_code'):
        counts[field] = dict(Counter(next(item['state'] for item in row['revision']['observations']
                                         if item['field_name'] == field) for row in unresolved))
    decisions = raw['/api/policy/assess']['decisions']
    return {'section': '5.3.2 / 5.6', 'scope': 'supplied PDF, local controlled integration',
            'complete_reconstructions': len(reconstruction['packet']['events']),
            'unresolved_candidates': len(unresolved), 'candidate_field_states': counts,
            'policy_reason_counts': dict(Counter(reason for decision in decisions for reason in decision['reason_codes'])),
            'input_sha256': sha256(TARC.read_bytes()).hexdigest()}


def figures(robustness, pilot):
    methods = ('B2', 'P1')
    variants = ('clean', 'blur', 'jpeg', 'half')
    names = ('Original', 'Gaussian blur', 'JPEG quality 40', 'Half resolution')
    colors = ('#17608A', '#C05527')
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'savefig.dpi': 220})
    fig, ax = plt.subplots(figsize=(8.1, 4.3), layout='constrained')
    for offset, method, color in zip((-.18, .18), methods, colors, strict=True):
        lookup = {row['variant']: row['f1'] for row in robustness if row['method'] == method}
        bars = ax.bar([i + offset for i in range(4)], [lookup[v] for v in variants], .34,
                      label=method, color=color)
        ax.bar_label(bars, labels=[f'{lookup[v]:.1%}' for v in variants], padding=3, fontsize=9)
    ax.set_xticks(range(4), names)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.set_ylabel('Exact four-field micro F1')
    ax.set_title('Image degradation on 15 additional Spring 2024 development pages', loc='left', fontsize=11)
    ax.legend(frameon=False)
    ax.spines[['top', 'right']].set_visible(False)
    fig.savefig(OUT / '5_5_degradation_extension.png')
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7.5, 3.7), layout='constrained')
    bars = ax.bar(('Original prompt', 'Ranked prompt', 'Guarded output\n(either prompt)'),
                  [pilot['baseline_matches'], pilot['ranked_matches'], pilot['schedules']], color=[*colors, '#417A60'])
    ax.bar_label(bars, labels=['6/20', '14/20', '20/20'], padding=4)
    ax.set_ylim(0, 24)
    ax.set_ylabel('Schedules matching the preference')
    ax.set_title('Exposed Spring 2026 pilot on the same 20 schedules', loc='left')
    ax.spines[['top', 'right']].set_visible(False)
    fig.savefig(OUT / '5_3_local_prompt_comparison.png')
    plt.close(fig)


def main():
    OUT.mkdir()
    robustness = read(ROBUSTNESS / 'robustness.json')['results']
    pilot = paired_pilot()
    write(OUT / '5_3_local_paired_statistics.json', pilot)
    write(OUT / '5_3_r004_failure_counts.json', tarc_failures())
    csv_table(OUT / '5_5_degradation_table.csv', robustness)
    csv_table(OUT / '5_3_local_prompt_table.csv', [
        {'condition': 'original_raw', 'preferred': pilot['baseline_matches'], 'schedules': pilot['schedules']},
        {'condition': 'ranked_raw', 'preferred': pilot['ranked_matches'], 'schedules': pilot['schedules']},
        {'condition': 'guarded_either_prompt', 'preferred': 20, 'schedules': pilot['schedules']},
    ])
    figures(robustness, pilot)
    print(json.dumps(pilot))


if __name__ == '__main__':
    main()
